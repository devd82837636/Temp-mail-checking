"""/read /lang /export /apikey and extra admin commands."""
import csv
import io
import json
import os
import re
import time

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from .. import config, db, dbx, i18n
from ..fmt import esc, mail_text
from ..limits import is_user_premium
from ..mail import manager
from ..mail.textutil import extract_links
from .user import current_address, upgrade_kb

try:
    from aiogram.types import CopyTextButton
except ImportError:  # very old aiogram
    CopyTextButton = None

router = Router()


def is_admin(m: Message) -> bool:
    return m.from_user.id in config.ADMIN_IDS


# ---------------------------------------------------------------- language
@router.message(Command("lang"))
async def cmd_lang(m: Message):
    kb = Kb(inline_keyboard=[[
        Btn(text="🇬🇧 English", callback_data="lang:en"),
        Btn(text="🇮🇳 हिन्दी", callback_data="lang:hi"),
    ]])
    await m.answer("🌐 Choose language / भाषा चुनें:", reply_markup=kb)


@router.callback_query(F.data.startswith("lang:"))
async def cb_lang(c: CallbackQuery):
    code = c.data.split(":")[1]
    if code not in ("en", "hi"):
        await c.answer()
        return
    await dbx.set_lang(c.from_user.id, code)
    try:
        await c.message.edit_text(i18n.t(code, "lang_set"))
    except TelegramBadRequest:
        pass
    await c.answer()


# ---------------------------------------------------------------- /read
@router.message(Command("read"))
async def cmd_read(m: Message, command: CommandObject, lang: str = "en"):
    uid = m.from_user.id
    a = await current_address(uid)
    if not a:
        await m.answer(i18n.t(lang, "no_email"))
        return
    arg = (command.args or "1").strip()
    n = int(arg) if arg.isdigit() and int(arg) > 0 else 1
    msgs = await db.list_messages(a["id"], 10)
    if not msgs:
        await m.answer("No mails yet.")
        return
    if n > len(msgs):
        await m.answer(f"Only {len(msgs)} mail(s) available. Use /read 1 to /read {len(msgs)}.")
        return
    mm = await db.get_message(msgs[n - 1]["id"])
    text = mail_text(a["address"], mm["sender"], mm["subject"], mm["date"], mm["otp"], mm["body"])
    rows = []
    if mm["otp"] and CopyTextButton:
        rows.append([Btn(text=f"📋 Copy {mm['otp']}", copy_text=CopyTextButton(text=mm["otp"]))])
    if await is_user_premium(uid):
        for u in extract_links(mm["body"])[:3]:
            rows.append([Btn(text="🔗 " + u.split("://", 1)[-1][:40], url=u)])
    rows.append([Btn(text="📥 Inbox", callback_data=f"inbox:{a['id']}")])
    try:
        await m.answer(text, reply_markup=Kb(inline_keyboard=rows))
    except TelegramBadRequest:
        await m.answer(text, reply_markup=Kb(inline_keyboard=rows[-1:]))


# ---------------------------------------------------------------- premium: export + api key
@router.message(Command("export"))
async def cmd_export(m: Message, command: CommandObject):
    uid = m.from_user.id
    if not await is_user_premium(uid):
        await m.answer("🔒 Export is a Premium feature.", reply_markup=upgrade_kb())
        return
    a = await current_address(uid)
    if not a:
        await m.answer(i18n.t("en", "no_email"))
        return
    rows = await db._run(
        "SELECT id, sender, subject, date, otp, body FROM messages WHERE addr_id=? AND hidden=0 ORDER BY id",
        (a["id"],),
        "all",
    )
    if not rows:
        await m.answer("No mails to export yet.")
        return
    fmt = (command.args or "json").strip().lower()
    base = re.sub(r"[^a-z0-9._-]", "_", a["address"])
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "from", "subject", "date", "otp", "body"])
        for r in rows:
            w.writerow([r["id"], r["sender"], r["subject"], r["date"], r["otp"] or "", r["body"]])
        data, name = buf.getvalue().encode("utf-8-sig"), f"{base}.csv"
    else:
        data, name = json.dumps(rows, ensure_ascii=False, indent=2).encode(), f"{base}.json"
    await m.answer_document(
        BufferedInputFile(data, filename=name), caption=f"📦 {len(rows)} mails from {a['address']}"
    )


@router.message(Command("apikey"))
async def cmd_apikey(m: Message, command: CommandObject):
    uid = m.from_user.id
    if not await is_user_premium(uid):
        await m.answer("🔒 API access is a Premium feature.", reply_markup=upgrade_kb())
        return
    key = await dbx.get_api_key(uid)
    if not key or (command.args or "").strip().lower() == "new":
        key = await dbx.new_api_key(uid)
    base = os.getenv("PUBLIC_URL", "https://YOUR-APP.onrender.com")
    await m.answer(
        f"🔑 <b>Your API key</b>\n<code>{key}</code>\n\nKeep it secret. /apikey new creates a new one.\n\n"
        f"<b>Endpoints</b> (header <code>X-API-Key</code>, 30 requests/min)\n"
        f"POST {base}/api/v1/address\n"
        f"GET {base}/api/v1/inbox?address=EMAIL\n"
        f"GET {base}/api/v1/message/ID"
    )


# ---------------------------------------------------------------- admin extras
ADMIN_HELP = (
    "🛠 <b>Admin</b>\n\n/stats\n/broadcast text (or reply to a message)\n/ban id\n/unban id\n"
    "/userinfo id\n/give id days\n/revoke id\n/refund user_id charge_id\n"
    "/providerhealth\n/addsponsor @channel (or off)\n/api_keys\n/backup\n"
    "/restore (reply to a backup file)"
)


@router.message(Command("admin"))
async def admin_help(m: Message):
    if is_admin(m):
        await m.answer(ADMIN_HELP)


@router.message(Command("providerhealth"))
async def providerhealth(m: Message):
    if not is_admin(m):
        return
    lines = ["🩺 <b>Provider health</b>\n"]
    for r in manager.provider_health():
        icon = "🟢" if r["healthy"] else "🔴 (paused)"
        line = f"{icon} <b>{r['key']}</b>  ok {r['ok']} / failed {r['bad']}"
        if r["error"]:
            line += f"\n    last error: {esc(r['error'])}"
        lines.append(line)
    for key in ("own", "gmail", "outlook", "hotmail"):
        ok = manager.PROVIDERS[key].available()
        lines.append(f"{'🟢 configured' if ok else '⚪ not configured'}: <b>{key}</b>")
    await m.answer("\n".join(lines))


@router.message(Command("addsponsor"))
async def addsponsor(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    arg = (command.args or "").strip()
    current = await dbx.get_setting("force_join", None)
    if current is None:
        current = config.FORCE_JOIN
    current = current or "off"
    if not arg:
        await m.answer(
            f"Current sponsor channel: <code>{esc(current)}</code>\n\n"
            "Set: /addsponsor @yourchannel (or the -100... id)\nTurn off: /addsponsor off\n"
            "The bot must be an admin of that channel."
        )
        return
    if arg.lower() == "off":
        await dbx.set_setting("force_join", "")
        await dbx.set_setting("force_join_url", "")
        await m.answer("✅ Force-join is OFF.")
        return
    try:
        chat = await bot.get_chat(arg)
    except Exception:
        await m.answer("❌ Channel not found. Add the bot as an admin there first, then try again.")
        return
    url = f"https://t.me/{chat.username}" if chat.username else (chat.invite_link or "")
    await dbx.set_setting("force_join", str(chat.id))
    await dbx.set_setting("force_join_url", url)
    await m.answer(f"✅ Sponsor channel set: <b>{esc(chat.title or arg)}</b>\nUsers must join it to use the free plan.")


@router.message(Command("api_keys"))
async def api_keys(m: Message):
    if not is_admin(m):
        return
    rows = await dbx.all_api_keys()
    if not rows:
        await m.answer("No API keys yet.")
        return
    lines = [f"🔑 <b>API keys ({len(rows)})</b>\n"]
    for r in rows[:50]:
        k = r["key"]
        lines.append(
            f"{r['user_id']} · <code>{k[:7]}…{k[-4:]}</code> · {time.strftime('%d %b', time.localtime(r['created']))}"
        )
    await m.answer("\n".join(lines))
