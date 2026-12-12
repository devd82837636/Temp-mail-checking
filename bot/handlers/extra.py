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
from ..limits import API_QUOTA, has_tier, is_user_premium, user_tier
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
    names = list(i18n.LANG_NAMES.items())
    kb = Kb(inline_keyboard=[
        [Btn(text=n, callback_data=f"lang:{code}") for code, n in names[i:i + 2]]
        for i in range(0, len(names), 2)
    ])
    await m.answer("🌐 Choose language / भाषा चुनें:", reply_markup=kb)


@router.callback_query(F.data.startswith("lang:"))
async def cb_lang(c: CallbackQuery):
    code = c.data.split(":")[1]
    if code not in i18n.S:
        await c.answer()
        return
    await dbx.set_lang(c.from_user.id, code)
    try:
        await c.message.edit_text(i18n.t(code, "lang_set"))
    except TelegramBadRequest:
        pass
    from .user import main_kb  # new bottom keyboard in the chosen language

    await c.message.answer("✅", reply_markup=main_kb(code))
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
    if not await has_tier(uid, "pro"):
        await m.answer(
            "🔒 API access is included in <b>Pro Premium</b> (₹199/mo) and <b>Business</b> (₹499/mo).",
            reply_markup=upgrade_kb(),
        )
        return
    tier = await user_tier(uid)
    q = API_QUOTA[tier]
    key = await dbx.get_api_key(uid)
    if not key or (command.args or "").strip().lower() == "new":
        key = await dbx.new_api_key(uid)
    day, mon = await dbx.api_usage_now(uid)
    limit_line = f"{q['daily']} calls/day" + (f", {q['monthly']}/month" if q["monthly"] else "")
    base = os.getenv("PUBLIC_URL", "https://YOUR-APP.onrender.com")
    await m.answer(
        f"🔑 <b>Your API key</b>\n<code>{key}</code>\n\nKeep it secret. /apikey new creates a new one.\n\n"
        f"<b>Your limits</b>: {limit_line}, {q['per_min']} requests/min, {q['new_per_hour']} new addresses/hour\n"
        f"<b>Used</b>: {day} today, {mon} this month\n\n"
        f"<b>Endpoints</b> (header <code>X-API-Key</code>)\n"
        f"POST {base}/api/v1/address\n"
        f"GET {base}/api/v1/inbox?address=EMAIL\n"
        f"GET {base}/api/v1/message/ID"
    )


# ---------------------------------------------------------------- support (Business = priority)
_last_support = {}


@router.message(Command("support"))
async def cmd_support(m: Message, command: CommandObject):
    uid = m.from_user.id
    text = (command.args or "").strip()
    if not text:
        extra = f"\nOr contact {esc(config.SUPPORT_USERNAME)}" if config.SUPPORT_USERNAME else ""
        await m.answer(
            "🆘 <b>Support</b>\nSend: <code>/support your message</code>\n"
            "Business plan messages are answered first." + extra
        )
        return
    now = time.time()
    if now - _last_support.get(uid, 0) < 60:
        await m.answer("Please wait a minute before sending another message.")
        return
    _last_support[uid] = now
    tier = await user_tier(uid)
    tag = {"business": "🔴 PRIORITY (Business)", "pro": "🟠 Pro", "basic": "🟡 Basic Premium"}.get(tier, "⚪ Free")
    body = (
        f"🆘 {tag}\nFrom: {esc(m.from_user.full_name)} (<code>{uid}</code>)\n\n{esc(text[:1500])}\n\n"
        f"Reply with: /reply {uid} your message"
    )
    sent = 0
    for a in config.ADMIN_IDS:
        try:
            await m.bot.send_message(a, body)
            sent += 1
        except Exception:
            pass
    await m.answer("✅ Your message was sent to support." if sent else "Support is not available right now.")


@router.message(Command("reply"))
async def cmd_reply(m: Message, bot: Bot, command: CommandObject):
    if not is_admin(m):
        return
    parts = (command.args or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[0].isdigit():
        await m.answer("Usage: /reply user_id your message")
        return
    try:
        await bot.send_message(int(parts[0]), f"💬 <b>Support reply</b>\n\n{esc(parts[1])}")
        await m.answer("✅ Sent.")
    except Exception:
        await m.answer("❌ Could not send (user may have blocked the bot).")


# ---------------------------------------------------------------- admin extras
ADMIN_HELP = (
    "⚙️ <b>Admin Panel</b>\n\n"
    "📊 <b>Stats &amp; users</b>\n"
    "/stats - Users, premium, addresses, mails, earnings\n"
    "/userinfo id - Details of one user\n"
    "/ban id - Block a user\n"
    "/unban id - Unblock a user\n\n"
    "💎 <b>Premium &amp; payments</b>\n"
    "/give id days [basic|pro|business] - Give premium manually (use for UPI)\n"
    "/revoke id - Remove a user's premium\n"
    "/refund user_id charge_id - Refund a Stars payment\n"
    "UPI payments: tap ✅ Approve / ❌ Reject under the screenshot\n\n"
    "📣 <b>Messages</b>\n"
    "/broadcast text - Send to all users (or reply to any message with /broadcast)\n"
    "/reply user_id text - Answer a support message\n\n"
    "📢 <b>Force-subscribe (many channels)</b>\n"
    "/sponsors - List channels, their type and bot status\n"
    "/addsponsor @channel - Add a public channel (users must join)\n"
    "/addsponsor -100123... request - Join-request channel, requests stay pending\n"
    "/addsponsor -100123... auto - Join-request channel, bot approves automatically\n"
    "/delsponsor @channel|id|all - Remove a channel\n"
    "/addsponsor off - Remove all channels\n"
    "/requests [export] - Stored join requests\n"
    "/approverequests [channel_id] [n] - Approve stored requests later\n\n"
    "🔧 <b>System</b>\n"
    "/providerhealth - Which mail providers are working\n"
    "/api_keys - List all API keys\n"
    "/backup - Send a database backup now\n"
    "/restore - Reply to a backup file to restore it"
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
