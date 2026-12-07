"""Force-subscribe with several channels. Every channel has its own mode:

join    - normal/public channel: the user must be a member
request - join-request channel: a pending request is enough (the bot never approves it,
          requests stay pending like a backup list)
auto    - join-request channel: the bot approves the request automatically
"""
import asyncio
import os
import time

import aiosqlite
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, CallbackQuery, ChatJoinRequest, Message
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from .. import config, dbx
from ..db import _run
from ..fmt import esc
from ..limits import is_user_premium

router = Router()

MODES = ("join", "request", "auto")
MAX_SPONSORS = int(os.getenv("MAX_SPONSORS", "10"))
_ok_cache = {}  # (chat, user) -> time until a positive check is trusted (saves API calls)


def is_admin(m: Message) -> bool:
    return m.from_user.id in config.ADMIN_IDS


# ---------------------------------------------------------------- storage (own small tables)
async def _ensure():
    async with aiosqlite.connect(config.DB_PATH, timeout=30) as conn:
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS join_requests ("
            "chat_id INTEGER, user_id INTEGER, ts INTEGER, PRIMARY KEY (chat_id, user_id))"
        )
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS sponsors ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER UNIQUE, mode TEXT NOT NULL, "
            "url TEXT, title TEXT, added INTEGER)"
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


async def _legacy():
    """The single channel from the older version (settings table / FORCE_JOIN env)."""
    ident = await dbx.get_setting("force_join", None)
    if ident is None:
        ident = config.FORCE_JOIN
    if not ident:
        return []
    url = await dbx.get_setting("force_join_url", "")
    mode = await dbx.get_setting("force_join_mode", "join")
    ref = int(ident) if ident.lstrip("-").isdigit() else ident
    if not url and isinstance(ref, str):
        url = f"https://t.me/{ref.lstrip('@')}"
    return [{"chat_id": ref, "mode": mode, "url": url, "title": str(ident)}]


async def list_sponsors():
    await _ensure()
    rows = await _run("SELECT chat_id, mode, url, title FROM sponsors ORDER BY id", (), "all")
    return rows or await _legacy()


async def save_sponsor(chat_id: int, mode: str, url: str, title: str):
    await _ensure()
    await _run(
        "INSERT INTO sponsors(chat_id, mode, url, title, added) VALUES(?,?,?,?,strftime('%s','now')) "
        "ON CONFLICT(chat_id) DO UPDATE SET mode=excluded.mode, url=excluded.url, title=excluded.title",
        (chat_id, mode, url, title),
    )


async def delete_sponsor(chat_id: int) -> int:
    await _ensure()
    return await _run("DELETE FROM sponsors WHERE chat_id=?", (chat_id,))


async def _find(chat_id: int):
    for sp in await list_sponsors():
        if str(sp["chat_id"]) == str(chat_id):
            return sp
    return None


async def _migrate_legacy():
    await _ensure()
    if await _run("SELECT 1 x FROM sponsors LIMIT 1", (), "one"):
        return
    for sp in await _legacy():
        if isinstance(sp["chat_id"], int):
            await save_sponsor(sp["chat_id"], sp["mode"], sp["url"], sp["title"])
    await dbx.set_setting("force_join", "")


# ---------------------------------------------------------------- the check
async def _satisfied(bot: Bot, sp: dict, user_id: int) -> bool:
    ref = sp["chat_id"]
    key = (str(ref), user_id)
    if _ok_cache.get(key, 0) > time.time():
        return True
    ok = False
    try:
        m = await bot.get_chat_member(ref, user_id)
        ok = m.status in ("member", "administrator", "creator") or (
            m.status == "restricted" and getattr(m, "is_member", False)
        )
    except Exception:
        return True  # the bot cannot check this channel (bad setup): never lock users out
    if not ok and sp["mode"] in ("request", "auto") and isinstance(ref, int):
        ok = await has_request(ref, user_id)  # a pending request is enough
    if ok:
        _ok_cache[key] = time.time() + 300
    return ok


async def missing_for(bot: Bot, user_id: int):
    sponsors = await list_sponsors()
    if not sponsors:
        return []
    results = await asyncio.gather(*(_satisfied(bot, sp, user_id) for sp in sponsors))
    return [sp for sp, ok in zip(sponsors, results) if not ok]


_T = {
    "en": {
        "title": "📢 <b>To use the free plan, please join:</b>",
        "hint": "📨 = join-request channel: tap the button, then <b>Request to join</b>. "
                "You do not need to wait for approval.",
        "btn_join": "➕ Join",
        "btn_request": "📨 Request to join",
        "btn_check": "✅ I did it - check again",
        "received": "✅ <b>Request received!</b>",
        "all_set": "✅ <b>All set!</b> You can use the bot now. Send /start and tap 📧 New Email.",
        "still": "Not finished yet. Please do all the steps.",
    },
    "hi": {
        "title": "📢 <b>फ्री प्लान इस्तेमाल करने के लिए ये जॉइन करें:</b>",
        "hint": "📨 = रिक्वेस्ट वाला चैनल: बटन दबाएं, फिर <b>Request to join</b>। "
                "अप्रूवल का इंतज़ार करने की ज़रूरत नहीं।",
        "btn_join": "➕ जॉइन करें",
        "btn_request": "📨 रिक्वेस्ट भेजें",
        "btn_check": "✅ मैंने कर लिया - फिर से जांचें",
        "received": "✅ <b>रिक्वेस्ट मिल गई!</b>",
        "all_set": "✅ <b>सब ठीक है!</b> अब बॉट इस्तेमाल कर सकते हैं। /start भेजें और 📧 New Email दबाएं।",
        "still": "अभी पूरा नहीं हुआ। सभी स्टेप पूरे करें।",
    },
}


async def gate(bot: Bot, user_id: int, lang: str = "en"):
    """None if the user may continue, else (text, keyboard) listing what is still missing."""
    missing = await missing_for(bot, user_id)
    if not missing:
        return None
    tx = _T.get(lang, _T["en"])
    lines, rows, has_request_channel = [tx["title"], ""], [], False
    for i, sp in enumerate(missing, 1):
        is_req = sp["mode"] in ("request", "auto")
        has_request_channel |= is_req
        lines.append(f"{i}. {'📨' if is_req else '➕'} {esc(sp['title'] or '')}")
        if sp["url"]:
            label = (tx["btn_request"] if is_req else tx["btn_join"]) + f": {(sp['title'] or '')[:24]}"
            rows.append([Btn(text=label, url=sp["url"])])
    if has_request_channel:
        lines += ["", tx["hint"]]
    rows.append([Btn(text=tx["btn_check"], callback_data="sponsor_check")])
    return "\n".join(lines), Kb(inline_keyboard=rows)


@router.callback_query(F.data == "sponsor_check")
async def sponsor_check(c: CallbackQuery, bot: Bot, lang: str = "en"):
    tx = _T.get(lang, _T["en"])
    uid = c.from_user.id
    g = None if await is_user_premium(uid) else await gate(bot, uid, lang)
    if not g:
        try:
            await c.message.edit_text(tx["all_set"])
        except TelegramBadRequest:
            pass
        await c.answer()
        return
    try:
        await c.message.edit_text(g[0], reply_markup=g[1])
    except TelegramBadRequest:
        pass
    await c.answer(tx["still"], show_alert=True)


# ---------------------------------------------------------------- a join request arrives
@router.chat_join_request()
async def on_join_request(req: ChatJoinRequest, bot: Bot, lang: str = "en"):
    sp = await _find(req.chat.id)
    if not sp or sp["mode"] not in ("request", "auto"):
        return  # not one of our channels: do nothing (and never approve)
    await add_request(req.chat.id, req.from_user.id)
    if sp["mode"] == "auto":  # approve automatically; "request" mode leaves it pending
        try:
            await bot.approve_chat_join_request(req.chat.id, req.from_user.id)
        except Exception:
            pass
    tx = _T.get(lang, _T["en"])
    g = await gate(bot, req.from_user.id, lang)
    try:  # Telegram lets the bot message the user for a few minutes after the request
        if g:
            await bot.send_message(req.user_chat_id, tx["received"] + "\n\n" + g[0], reply_markup=g[1])
        else:
            await bot.send_message(req.user_chat_id, tx["all_set"])
    except Exception:
        pass


# ---------------------------------------------------------------- admin commands
ADD_HELP = (
    "📢 <b>Force-subscribe channels</b>\n\n"
    "Add a channel (the bot must be an admin there, with 'Invite users via link'):\n"
    "/addsponsor @publicchannel - normal channel, user must join\n"
    "/addsponsor -100123456789 request - join-request channel, requests stay pending\n"
    "/addsponsor -100123456789 auto - join-request channel, bot approves automatically\n\n"
    "/sponsors - list channels and check the bot setup\n"
    "/delsponsor @channel (or id, or all) - remove a channel\n"
    "/addsponsor off - remove all channels\n"
    f"Up to {MAX_SPONSORS} channels."
)


@router.message(Command("addsponsor"))
async def addsponsor(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    args = (command.args or "").split()
    if not args:
        await m.answer(ADD_HELP)
        return
    if args[0].lower() == "off":
        await _ensure()
        await _run("DELETE FROM sponsors")
        await dbx.set_setting("force_join", "")
        await m.answer("✅ Force-subscribe is OFF (all channels removed).")
        return
    mode = args[1].lower() if len(args) > 1 else "join"
    if mode not in MODES:
        await m.answer("Mode must be: join, request or auto.\n\n" + ADD_HELP)
        return
    try:
        chat = await bot.get_chat(args[0])
    except Exception:
        await m.answer("❌ Channel not found. Add the bot as an admin there first, then try again.")
        return
    await _migrate_legacy()
    existing = await list_sponsors()
    if chat.id not in [s["chat_id"] for s in existing] and len(existing) >= MAX_SPONSORS:
        await m.answer(f"❌ Limit reached ({MAX_SPONSORS} channels). Remove one with /delsponsor first.")
        return
    try:
        if mode == "join":
            url = f"https://t.me/{chat.username}" if chat.username else (
                (await bot.create_chat_invite_link(chat.id, name="Temp Mail Bot")).invite_link
            )
        else:
            url = (await bot.create_chat_invite_link(
                chat.id, name="Temp Mail Bot", creates_join_request=True
            )).invite_link
    except Exception as e:
        await m.answer(
            "❌ Could not create the invite link. Make the bot an admin of the channel with the "
            f"'Invite users via link' permission.\n<code>{esc(str(e))[:150]}</code>"
        )
        return
    await save_sponsor(chat.id, mode, url, chat.title or str(chat.id))
    kind = {
        "join": "normal channel (users must join)",
        "request": "join-request channel (requests stay pending)",
        "auto": "join-request channel (bot approves automatically)",
    }[mode]
    await m.answer(
        f"✅ Added: <b>{esc(chat.title or args[0])}</b>\nType: {kind}\n"
        f"Channels now: {len(existing) + (0 if chat.id in [s['chat_id'] for s in existing] else 1)}\n\n"
        "Check everything with /sponsors"
    )


@router.message(Command("delsponsor"))
async def delsponsor(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    arg = (command.args or "").strip()
    if not arg:
        await m.answer("Usage: /delsponsor @channel   (or the -100... id, or: all)")
        return
    await _migrate_legacy()
    if arg.lower() == "all":
        await _run("DELETE FROM sponsors")
        await m.answer("✅ All channels removed.")
        return
    try:
        chat_id = int(arg)
    except ValueError:
        try:
            chat_id = (await bot.get_chat(arg)).id
        except Exception:
            await m.answer("❌ Channel not found.")
            return
    removed = await delete_sponsor(chat_id)
    await m.answer("✅ Removed." if removed else "That channel is not in the list.")


@router.message(Command("sponsors"))
async def sponsors_cmd(m: Message, bot: Bot):
    if not is_admin(m):
        return
    sponsors = await list_sponsors()
    if not sponsors:
        await m.answer("No force-subscribe channel yet.\n\n" + ADD_HELP)
        return
    me = await bot.me()
    lines = [f"📢 <b>Force-subscribe channels ({len(sponsors)})</b>\n"]
    for i, sp in enumerate(sponsors, 1):
        status = "⚠️ bot cannot check this channel"
        try:
            member = await bot.get_chat_member(sp["chat_id"], me.id)
            status = "✅ bot is admin" if member.status in ("administrator", "creator") else "⚠️ bot is NOT admin"
        except Exception:
            pass
        extra = ""
        if sp["mode"] in ("request", "auto") and isinstance(sp["chat_id"], int):
            extra = f" · requests: {len(await request_users(sp['chat_id']))}"
        lines.append(
            f"{i}. <b>{esc(sp['title'] or '')}</b> - {sp['mode']}\n"
            f"   id: <code>{sp['chat_id']}</code> · {status}{extra}"
        )
    await m.answer("\n".join(lines))


@router.message(Command("requests"))
async def requests_cmd(m: Message, command: CommandObject):
    if not is_admin(m):
        return
    chans = [s for s in await list_sponsors()
             if s["mode"] in ("request", "auto") and isinstance(s["chat_id"], int)]
    if not chans:
        await m.answer("No join-request channel. Add one: /addsponsor -100... request")
        return
    lines, export = ["📨 <b>Stored join requests</b>\n"], []
    for s in chans:
        users = await request_users(s["chat_id"])
        lines.append(f"• {esc(s['title'] or '')} ({s['mode']}): <b>{len(users)}</b>")
        export += [f"{s['chat_id']} {u}" for u in users]
    lines.append("\n/requests export - get chat_id and user ids as a file")
    lines.append("/approverequests [channel_id] [n] - approve stored requests later (request channels)")
    await m.answer("\n".join(lines))
    if (command.args or "").strip().lower() == "export" and export:
        await m.answer_document(BufferedInputFile("\n".join(export).encode(), filename="join-requests.txt"))


async def _approve(bot: Bot, chat_id: int, users):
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
    return ok, fail


async def _approve_many(bot: Bot, admin_chat: int, jobs):
    ok = fail = 0
    for chat_id, users in jobs:
        o, f = await _approve(bot, chat_id, users)
        ok, fail = ok + o, fail + f
    await bot.send_message(admin_chat, f"✅ Approved: {ok}, skipped: {fail}")


@router.message(Command("approverequests"))
async def approve_requests(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    chat_filter = limit = None
    for a in (command.args or "").split():
        if a.lstrip("-").isdigit():
            if a.startswith("-"):
                chat_filter = int(a)
            else:
                limit = int(a)
    chans = [s for s in await list_sponsors() if s["mode"] == "request" and isinstance(s["chat_id"], int)
             and (chat_filter is None or s["chat_id"] == chat_filter)]
    if not chans:
        await m.answer("No join-request ('request' mode) channel found.")
        return
    jobs = []
    for s in chans:
        users = await request_users(s["chat_id"])
        jobs.append((s["chat_id"], users[:limit] if limit else users))
    total = sum(len(u) for _, u in jobs)
    if not total:
        await m.answer("No stored requests.")
        return
    await m.answer(f"Approving {total} requests in the background…")
    asyncio.create_task(_approve_many(bot, m.chat.id, jobs))
