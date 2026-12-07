"""Force-subscribe: normal join, or 'join request' mode (requests stay pending - like a backup channel)."""
import asyncio
import io

import aiosqlite
from aiogram import Bot, Router
from aiogram.exceptions import TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, ChatJoinRequest, Message

from .. import config, dbx
from ..db import _run
from ..fmt import esc

router = Router()


def is_admin(m: Message) -> bool:
    return m.from_user.id in config.ADMIN_IDS


# ---------------------------------------------------------------- storage (own small table)
async def _ensure():
    async with aiosqlite.connect(config.DB_PATH, timeout=30) as conn:
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS join_requests ("
            "chat_id INTEGER, user_id INTEGER, ts INTEGER, PRIMARY KEY (chat_id, user_id))"
        )
        await conn.commit()


async def add_request(chat_id: int, user_id: int):
    await _ensure()
    await _run("INSERT OR IGNORE INTO join_requests(chat_id, user_id, ts) VALUES(?,?,strftime('%s','now'))",
               (chat_id, user_id))


async def has_request(chat_id: int, user_id: int) -> bool:
    await _ensure()
    r = await _run("SELECT 1 x FROM join_requests WHERE chat_id=? AND user_id=?", (chat_id, user_id), "one")
    return bool(r)


async def request_users(chat_id: int):
    await _ensure()
    rows = await _run("SELECT user_id FROM join_requests WHERE chat_id=? ORDER BY ts", (chat_id,), "all")
    return [r["user_id"] for r in rows]


async def remove_request(chat_id: int, user_id: int):
    await _ensure()
    await _run("DELETE FROM join_requests WHERE chat_id=? AND user_id=?", (chat_id, user_id))


# ---------------------------------------------------------------- settings + check
async def get_sponsor() -> dict:
    """{'ident': channel id or @name ('' = off), 'url': join link, 'mode': 'join' | 'request'}"""
    ident = await dbx.get_setting("force_join", None)
    if ident is None:
        ident = config.FORCE_JOIN
    url = await dbx.get_setting("force_join_url", "")
    mode = await dbx.get_setting("force_join_mode", "join")
    if not url and ident.startswith("@"):
        url = f"https://t.me/{ident[1:]}"
    return {"ident": ident, "url": url, "mode": mode}


async def is_joined(bot: Bot, user_id: int) -> bool:
    sp = await get_sponsor()
    if not sp["ident"]:
        return True
    try:
        m = await bot.get_chat_member(sp["ident"], user_id)
        if m.status in ("member", "administrator", "creator"):
            return True
    except Exception:
        return True  # never lock users out because of a bad config
    if sp["mode"] == "request":  # a pending join request is enough
        try:
            return await has_request(int(sp["ident"]), user_id)
        except ValueError:
            return False
    return False


# ---------------------------------------------------------------- join request arrives
_RECEIVED = {
    "en": "✅ <b>Request received!</b>\nYou can use the bot now. Send /start and tap 📧 New Email.",
    "hi": "✅ <b>रिक्वेस्ट मिल गई!</b>\nअब आप बॉट इस्तेमाल कर सकते हैं। /start भेजें और 📧 New Email दबाएं।",
}


@router.chat_join_request()
async def on_join_request(req: ChatJoinRequest, bot: Bot, lang: str = "en"):
    sp = await get_sponsor()
    if sp["mode"] != "request" or str(req.chat.id) != str(sp["ident"]):
        return  # not our sponsor channel: do nothing (and never approve)
    await add_request(req.chat.id, req.from_user.id)
    try:  # Telegram lets the bot message the user for a few minutes after the request
        await bot.send_message(req.user_chat_id, _RECEIVED.get(lang, _RECEIVED["en"]))
    except Exception:
        pass


# ---------------------------------------------------------------- admin commands
@router.message(Command("addsponsor"))
async def addsponsor(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    args = (command.args or "").split()
    sp = await get_sponsor()
    if not args:
        cur = f"{sp['ident']} ({sp['mode']} mode)" if sp["ident"] else "off"
        await m.answer(
            f"Current sponsor channel: <code>{esc(cur)}</code>\n\n"
            "Normal join:\n/addsponsor @yourchannel\n\n"
            "Join-request mode (requests stay pending, nobody is approved):\n"
            "/addsponsor -100123456789 request\n\n"
            "Turn off: /addsponsor off\n\n"
            "The bot must be an admin of the channel with the 'Invite users via link' permission."
        )
        return
    if args[0].lower() == "off":
        await dbx.set_setting("force_join", "")
        await dbx.set_setting("force_join_url", "")
        await dbx.set_setting("force_join_mode", "join")
        await m.answer("✅ Force-join is OFF.")
        return
    request_mode = len(args) > 1 and args[1].lower() == "request"
    try:
        chat = await bot.get_chat(args[0])
    except Exception:
        await m.answer("❌ Channel not found. Add the bot as an admin there first, then try again.")
        return
    if request_mode:
        try:
            link = await bot.create_chat_invite_link(
                chat.id, name="Temp Mail Bot", creates_join_request=True
            )
        except Exception as e:
            await m.answer(
                "❌ Could not create a join-request link. Make the bot an admin of the channel with the "
                f"'Invite users via link' permission.\n<code>{esc(str(e))[:150]}</code>"
            )
            return
        url = link.invite_link
    else:
        url = f"https://t.me/{chat.username}" if chat.username else (chat.invite_link or "")
    await dbx.set_setting("force_join", str(chat.id))
    await dbx.set_setting("force_join_url", url)
    await dbx.set_setting("force_join_mode", "request" if request_mode else "join")
    if request_mode:
        await m.answer(
            f"✅ Sponsor channel set: <b>{esc(chat.title or args[0])}</b> (join-request mode)\n"
            "Users tap the link, send a join request, and the bot unlocks them at once. "
            "Requests are NOT approved.\n\nNote: people who already have an old pending request "
            "cannot be detected. Decline those in the channel so they can request again."
        )
    else:
        await m.answer(
            f"✅ Sponsor channel set: <b>{esc(chat.title or args[0])}</b>\n"
            "Users must join it to use the free plan."
        )


async def _numeric_sponsor(m: Message):
    sp = await get_sponsor()
    if sp["mode"] != "request":
        await m.answer("Join-request mode is not on. Use /addsponsor -100... request")
        return None
    try:
        return int(sp["ident"])
    except ValueError:
        await m.answer("Set the sponsor channel with its numeric id (-100...).")
        return None


@router.message(Command("requests"))
async def requests_cmd(m: Message, command: CommandObject):
    if not is_admin(m):
        return
    chat_id = await _numeric_sponsor(m)
    if chat_id is None:
        return
    users = await request_users(chat_id)
    await m.answer(f"📨 Stored join requests: <b>{len(users)}</b>\n\n/requests export - get the user ids as a file\n"
                   "/approverequests - approve them later (optional)")
    if (command.args or "").strip().lower() == "export" and users:
        data = "\n".join(str(u) for u in users).encode()
        await m.answer_document(BufferedInputFile(data, filename="join-requests.txt"))


async def _approve(bot: Bot, admin_chat: int, chat_id: int, users):
    ok = fail = 0
    for uid in users:
        try:
            try:
                await bot.approve_chat_join_request(chat_id, uid)
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
                await bot.approve_chat_join_request(chat_id, uid)
            ok += 1
        except Exception:  # request withdrawn / already handled
            fail += 1
        await remove_request(chat_id, uid)
        await asyncio.sleep(0.2)
    await bot.send_message(admin_chat, f"✅ Approved: {ok}, skipped: {fail}")


@router.message(Command("approverequests"))
async def approve_requests(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    chat_id = await _numeric_sponsor(m)
    if chat_id is None:
        return
    users = await request_users(chat_id)
    arg = (command.args or "").strip()
    if arg.isdigit():
        users = users[: int(arg)]
    if not users:
        await m.answer("No stored requests.")
        return
    await m.answer(f"Approving {len(users)} requests in the background…")
    asyncio.create_task(_approve(bot, m.chat.id, chat_id, users))
