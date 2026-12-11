import asyncio
import logging
import os
import time

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, CallbackQuery, Message
from aiohttp import web

from .i18n_x import LANG
from . import api, config, db, dbf, dbx, i18n, jobs, poller, webhook
from .handlers import admin, extra, features, onboard, rewards, sponsor, user
from .payments import init_payments_db
from .payments import router as payments_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("tempmail")


class AccessMiddleware(BaseMiddleware):
    """Registers users, blocks banned ones, passes the user's language to handlers."""

    async def __call__(self, handler, event, data):
        u = data.get("event_from_user")
        if u and not u.is_bot:
            data["is_new_user"] = await db.ensure_user(u)
            row = await db.get_user(u.id)
            if row and row["banned"]:
                return None
            lang = (row or {}).get("lang")
            if not lang:  # first time: detect from the Telegram app language
                code = (u.language_code or "")[:2].lower()
                lang = code if code in i18n.S else "en"
                await dbx.set_lang(u.id, lang)
            data["lang"] = lang
            LANG.set(lang)
        return await handler(event, data)


class ThrottleMiddleware(BaseMiddleware):
    """Max 1 use of the same command per user every few seconds (admins are exempt)."""

    def __init__(self, seconds: float = 3.0):
        self.seconds = seconds
        self.last = {}

    async def __call__(self, handler, event, data):
        u = event.from_user
        if u and event.text and u.id not in config.ADMIN_IDS:
            key = (u.id, event.text.split()[0].lower())
            now = time.monotonic()
            if now - self.last.get(key, 0) < self.seconds:
                return None
            self.last[key] = now
            if len(self.last) > 5000:
                self.last = {k: v for k, v in self.last.items() if now - v < self.seconds}
        return await handler(event, data)


class FloodMiddleware(BaseMiddleware):
    """Too many messages/taps in a short time: ignore the user for a short while (admins are exempt)."""

    def __init__(self, limit: int = 12, window: float = 10.0, mute: float = 30.0):
        self.limit, self.window, self.mute = limit, window, mute
        self.hits = {}
        self.muted = {}

    async def __call__(self, handler, event, data):
        u = data.get("event_from_user")
        if not u or u.id in config.ADMIN_IDS:
            return await handler(event, data)
        now = time.monotonic()
        if self.muted.get(u.id, 0) > now:
            if isinstance(event, CallbackQuery):
                try:
                    await event.answer("Slow down 🙂")
                except Exception:
                    pass
            return None
        q = [t for t in self.hits.get(u.id, []) if now - t < self.window]
        q.append(now)
        self.hits[u.id] = q
        if len(self.hits) > 5000:
            self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < self.window}
            self.muted = {k: v for k, v in self.muted.items() if v > now}
        if len(q) > self.limit:
            self.muted[u.id] = now + self.mute
            self.hits[u.id] = []
            if isinstance(event, Message):
                try:
                    await event.answer(f"⏳ Too many requests. Please wait {int(self.mute)} seconds.")
                except Exception:
                    pass
            return None
        return await handler(event, data)


async def main():
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is missing. Copy .env.example to .env and fill it.")

    fresh_db = not os.path.exists(config.DB_PATH)
    await db.init()
    await init_payments_db()
    await dbx.init()
    await dbf.init()

    bot = Bot(
        config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.outer_middleware(AccessMiddleware())
    dp.message.outer_middleware(FloodMiddleware())
    dp.callback_query.outer_middleware(FloodMiddleware())
    dp.message.outer_middleware(ThrottleMiddleware(3.0))
    dp.message.outer_middleware(sponsor.SponsorGate())  # force-subscribe on every command
    dp.callback_query.outer_middleware(sponsor.SponsorGate())  # ... and every button
    dp.include_router(sponsor.router)  # force-subscribe + join requests
    dp.include_router(onboard.router)
    dp.include_router(rewards.router)
    dp.include_router(features.router)  # settings, block, search, pin, coupons, new admin panel (before extra)
    dp.include_router(extra.router)  # its /admin help replaces the old one in admin.py
    dp.include_router(admin.router)
    dp.include_router(user.router)
    dp.include_router(payments_router)  # keep last: it has the UPI screenshot state handlers

    await bot.set_my_commands([
        BotCommand(command="start", description="🚀 Start the bot / Main Menu"),
        BotCommand(command="help", description="❓ How to use this bot"),
        BotCommand(command="new", description="📧 Generate a new temp email"),
        BotCommand(command="inbox", description="📥 Check your inbox messages"),
        BotCommand(command="delete", description="🗑️ Delete current email address"),
        BotCommand(command="read", description="📖 Read a specific message"),
        BotCommand(command="my", description="👤 Show your active mailboxes"),
        BotCommand(command="premium", description="👑 Buy Premium (UPI/Stars)"),
        BotCommand(command="profile", description="📊 View your profile and usage stats"),
        BotCommand(command="invite", description="🔗 Get your referral link"),
        BotCommand(command="lang", description="🌐 Change language"),
        BotCommand(command="domains", description="🌍 List available email domains"),
        BotCommand(command="apikey", description="🔑 Get your Developer API Key (Pro/Business)"),
        BotCommand(command="export", description="📤 Export mailbox data (Premium)"),
        BotCommand(command="search", description="🔎 Search your mails"),
        BotCommand(command="block", description="🚫 Block a sender"),
        BotCommand(command="settings", description="⚙️ Settings (silent, quiet hours, summary)"),
        BotCommand(command="redeem", description="🎟 Redeem a coupon code"),
        BotCommand(command="mydata", description="🗂 Download your data"),
        BotCommand(command="checkin", description="📅 Daily check-in"),
        BotCommand(command="top", description="🏆 Referral leaderboard"),
        BotCommand(command="faq", description="❓ Frequently asked questions"),
        BotCommand(command="privacy", description="🔒 Privacy"),
        BotCommand(command="whatsnew", description="🆕 What's new"),
        BotCommand(command="admin", description="⚙️ Admin Panel (Owner Only)"),
    ])

    app = webhook.make_app(bot)
    api.add_routes(app)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()
    log.info("web server on :%s", config.PORT)

    tasks = [asyncio.create_task(poller.run(bot)), asyncio.create_task(poller.backup_loop(bot)),
             asyncio.create_task(jobs.run(bot))]

    if config.ADMIN_IDS:
        msg = "✅ Bot started."
        if fresh_db:
            msg += "\n⚠️ Database is NEW. If this was a redeploy, reply to your last backup file with /restore"
        try:
            await bot.send_message(config.ADMIN_IDS[0], msg)
        except Exception:
            pass

    await bot.delete_webhook(drop_pending_updates=False)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        for t in tasks:
            t.cancel()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
