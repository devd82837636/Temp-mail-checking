import asyncio
import os
import sqlite3
import time

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from .. import config, db, dbf, dbx, poller
from ..payments import TIER_NAME, get_plan, init_payments_db

router = Router()


def is_admin(m: Message) -> bool:
    return m.from_user.id in config.ADMIN_IDS


ADMIN_HELP = (
    "🛠 <b>Admin</b>\n\n/stats\n/broadcast text (or reply to a message)\n/ban id\n/unban id\n"
    "/userinfo id\n/give id days\n/revoke id\n/refund user_id charge_id\n/backup\n"
    "/restore (reply to a backup file)"
)


@router.message(Command("admin"))
async def admin_help(m: Message):
    if is_admin(m):
        await m.answer(ADMIN_HELP)


@router.message(Command("stats"))
async def stats(m: Message):
    if not is_admin(m):
        return
    s = await db.stats()
    pay = "\n".join(
        f"  {p['method']}: {p['n']} payments, total {p['total']}" for p in s["pay"]
    ) or "  none yet"
    await m.answer(
        f"📊 <b>Stats</b>\n\nUsers: {s['users']} (+{s['new_24h']} in 24h, banned {s['banned']})\n"
        f"Premium active: {s['premium']}\nActive addresses: {s['active_addr']}\n"
        f"Mails stored: {s['mails']}\n\n💰 Approved payments:\n{pay}"
    )


async def _arg_id(m: Message, command: CommandObject):
    a = (command.args or "").split()
    if not a or not a[0].lstrip("-").isdigit():
        await m.answer("Usage: /command &lt;user_id&gt;")
        return None
    return int(a[0])


@router.message(Command("ban"))
async def ban(m: Message, command: CommandObject):
    if is_admin(m) and (uid := await _arg_id(m, command)):
        await db.set_ban(uid, True)
        await m.answer(f"🚫 Banned {uid}")


@router.message(Command("unban"))
async def unban(m: Message, command: CommandObject):
    if is_admin(m) and (uid := await _arg_id(m, command)):
        await db.set_ban(uid, False)
        await m.answer(f"✅ Unbanned {uid}")


@router.message(Command("revoke"))
async def revoke(m: Message, command: CommandObject):
    if is_admin(m) and (uid := await _arg_id(m, command)):
        await db._run("DELETE FROM premium WHERE user_id=?", (uid,))
        await db._run("DELETE FROM tier_until WHERE user_id=?", (uid,))
        await m.answer(f"Premium removed for {uid}")


@router.message(Command("userinfo"))
async def userinfo(m: Message, command: CommandObject):
    if not is_admin(m) or not (uid := await _arg_id(m, command)):
        return
    u = await db.get_user(uid)
    if not u:
        await m.answer("User not found")
        return
    tier, until_ts = await get_plan(uid)
    until = f"{TIER_NAME[tier]} till {time.strftime('%d %b %Y', time.localtime(until_ts))}" if tier else "no"
    await m.answer(
        f"👤 {uid} @{u['username']} {u['first_name']}\nBanned: {bool(u['banned'])}\n"
        f"Plan: {until}\nActive addresses: {await db.count_active(uid)}\n"
        f"Referrals: {u['ref_count']}"
    )


async def _broadcast(bot: Bot, admin_chat: int, users, reply, text):
    ok = fail = 0
    for uid in users:
        try:
            try:
                if reply:
                    await bot.copy_message(uid, reply.chat.id, reply.message_id)
                else:
                    await bot.send_message(uid, text)
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
                if reply:
                    await bot.copy_message(uid, reply.chat.id, reply.message_id)
                else:
                    await bot.send_message(uid, text)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await bot.send_message(admin_chat, f"📣 Broadcast finished. Sent: {ok}, failed: {fail}")


@router.message(Command("broadcast"))
async def broadcast(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    reply, text = m.reply_to_message, command.args
    if not reply and not text:
        await m.answer("Usage: /broadcast your text   (or reply to any message with /broadcast)")
        return
    users = await db.all_user_ids()
    await m.answer(f"📣 Sending to {len(users)} users…")
    asyncio.create_task(_broadcast(bot, m.chat.id, users, reply, text))


@router.message(Command("backup"))
async def backup(m: Message, bot: Bot):
    if is_admin(m):
        await poller.send_backup(bot, m.chat.id)


@router.message(Command("restore"))
@router.message(F.document, F.caption.startswith("/restore"))
async def restore(m: Message, bot: Bot):
    if not is_admin(m):
        return
    doc = m.document or (m.reply_to_message.document if m.reply_to_message else None)
    if not doc:
        await m.answer("Reply to a backup file with /restore")
        return
    tmp = config.DB_PATH + ".restore"
    await bot.download(doc, destination=tmp)
    try:
        con = sqlite3.connect(tmp)
        con.execute("SELECT COUNT(*) FROM users").fetchone()
        con.close()
    except Exception:
        os.remove(tmp)
        await m.answer("❌ That file is not a valid backup.")
        return
    for suffix in ("-wal", "-shm"):
        if os.path.exists(config.DB_PATH + suffix):
            os.remove(config.DB_PATH + suffix)
    os.replace(tmp, config.DB_PATH)
    # an older backup may miss newer tables/columns: bring it up to date
    await db.init()
    await init_payments_db()
    await dbx.init()
    await dbf.init()
    await m.answer("✅ Database restored and upgraded. Everything is back.")
