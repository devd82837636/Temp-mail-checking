"""Timed jobs: scheduled broadcasts, the 11 PM (IST) daily summary for users and the report for admins."""
import asyncio
import logging
import time

from aiogram import Bot
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from . import config, db, dbf, dbx
from .mail import manager

log = logging.getLogger(__name__)
IST = 19800
SUMMARY_HOUR = 23  # 11 PM IST


def _ist_midnight() -> int:
    return int(time.time() + IST) // 86400 * 86400 - IST


def _ist_date() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + IST))


async def report_text() -> str:
    n = await dbf.report_numbers(_ist_midnight())
    s = await db.stats()
    bad = [r["key"] for r in manager.provider_health() if not r["healthy"]]
    return (
        f"📈 <b>Daily report</b> ({_ist_date()})\n\n"
        f"New users today: {n['new_users']} (total {n['users']})\n"
        f"Addresses created today: {n['new_addr']} · active now: {n['active_addr']}\n"
        f"Mails received today: {n['mails']}\n"
        f"Premium active: {s['premium']}\n\n"
        + ("🔴 Paused providers: " + ", ".join(bad) if bad else "🟢 All providers healthy")
    )


async def _send_summaries(bot: Bot):
    off = await dbf.summary_users()
    for row in await dbf.mail_counts_since(_ist_midnight()):
        uid = row["user_id"]
        if uid in off:
            continue
        u = await db.get_user(uid)
        if not u or u["banned"]:
            continue
        try:
            await bot.send_message(
                uid,
                f"📊 <b>Daily summary</b>\n\n📩 Mails received today: {row['c']}\n"
                f"📬 Active addresses: {await db.count_active(uid)}\n\nTurn this off in /settings.",
                disable_notification=True,
            )
        except Exception:
            pass
        await asyncio.sleep(0.05)


async def _daily(bot: Bot):
    ist = time.gmtime(time.time() + IST)
    if ist.tm_hour < SUMMARY_HOUR:
        return
    today = _ist_date()
    if await dbx.get_setting("daily_done", "") == today:
        return
    await dbx.set_setting("daily_done", today)  # first, so a crash can never send it twice
    for admin in config.ADMIN_IDS:
        try:
            await bot.send_message(admin, await report_text())
        except Exception:
            pass
    await _send_summaries(bot)


async def _premium_reminders(bot: Bot):
    """3 days and 1 day before Premium ends. Only 10 AM to 9 PM IST."""
    if not 10 <= time.gmtime(time.time() + IST).tm_hour < 21:
        return
    now = int(time.time())
    rows = await db._run(
        "SELECT user_id, until FROM premium WHERE until>? AND until<=?", (now, now + 3 * 86400), "all"
    )
    for r in rows:
        uid, until = r["user_id"], r["until"]
        days = 1 if until - now <= 86400 else 3
        key = f"prem_rem:{uid}:{until}:{days}"
        if await dbx.get_setting(key, ""):
            continue
        await dbx.set_setting(key, "1")  # first, so it is never sent twice
        u = await db.get_user(uid)
        if not u or u["banned"]:
            continue
        end = time.strftime("%d %b, %I:%M %p", time.gmtime(until + IST))
        try:
            await bot.send_message(
                uid,
                f"⏰ <b>Premium ends within {days} day{'s' if days > 1 else ''}</b>\n\nValid till {end} IST.",
                reply_markup=Kb(inline_keyboard=[[Btn(text="💎 Renew", callback_data="buy_premium")]]),
            )
        except Exception:
            pass
        await asyncio.sleep(0.05)


async def _scheduled(bot: Bot):
    if not config.ADMIN_IDS:
        return
    from .handlers.admin import _broadcast

    for row in await dbf.due_sched(time.time()):
        if not await dbf.mark_sched_done(row["id"]):
            continue
        users = await db.all_user_ids()
        asyncio.create_task(_broadcast(bot, config.ADMIN_IDS[0], users, None, row["text"]))


async def run(bot: Bot):
    await asyncio.sleep(20)
    while True:
        for job in (_scheduled, _daily, _premium_reminders):
            try:
                await job(bot)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("job %s failed: %s", job.__name__, e)
        await asyncio.sleep(30)
      
