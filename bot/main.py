import asyncio
import logging
import os

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand
from aiohttp import web

from . import config, db, poller, webhook
from .handlers import admin, user
from .payments import init_payments_db
from .payments import router as payments_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("tempmail")


class AccessMiddleware(BaseMiddleware):
    """Registers users, blocks banned ones."""

    async def __call__(self, handler, event, data):
        u = data.get("event_from_user")
        if u and not u.is_bot:
            data["is_new_user"] = await db.ensure_user(u)
            row = await db.get_user(u.id)
            if row and row["banned"]:
                return None
        return await handler(event, data)


async def main():
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is missing. Copy .env.example to .env and fill it.")

    fresh_db = not os.path.exists(config.DB_PATH)
    await db.init()
    await init_payments_db()

    bot = Bot(
        config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.outer_middleware(AccessMiddleware())
    dp.include_router(admin.router)
    dp.include_router(user.router)
    dp.include_router(payments_router)  # keep last: it has the UPI screenshot state handlers

    await bot.set_my_commands([
        BotCommand(command="new", description="Create a temp email"),
        BotCommand(command="inbox", description="Open inbox"),
        BotCommand(command="my", description="Your emails"),
        BotCommand(command="premium", description="Upgrade to Premium"),
        BotCommand(command="profile", description="Plan and usage"),
        BotCommand(command="invite", description="Invite friends"),
        BotCommand(command="help", description="Help"),
    ])

    runner = web.AppRunner(webhook.make_app(bot))
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()
    log.info("web server on :%s", config.PORT)

    tasks = [asyncio.create_task(poller.run(bot)), asyncio.create_task(poller.backup_loop(bot))]

    if config.ADMIN_IDS:
        msg = "✅ Bot started."
        if fresh_db:
            msg += "\n⚠️ Database is NEW. If this was a redeploy, reply to your last backup file with /restore"
        try:
            await bot.send_message(config.ADMIN_IDS[0], msg)
        except Exception:
            pass

    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        for t in tasks:
            t.cancel()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
