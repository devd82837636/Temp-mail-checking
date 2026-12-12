"""Newer features: settings panel, block list, search, pin, inline mode, coupons, /mydata,
FAQ / privacy / what's new, scheduled broadcasts and the admin button panel."""
import calendar
import json
import re
import secrets
import time

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BufferedInputFile, CallbackQuery, InlineQuery, InlineQueryResultArticle,
    InlineQueryResultsButton, InputTextMessageContent, Message,
)
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from .. import config, db, dbf, dbx, i18n, poller
from ..i18n_y import ty
from ..fmt import esc, left, short, sender_name
from ..limits import is_user_premium
from ..mail import manager
from ..payments import grant_premium
from .extra import ADMIN_HELP
from .user import owned_address, providers_kb, render_inbox, safe_edit

router = Router()
IST = 19800  # seconds


def _is_admin(uid: int) -> bool:
    return uid in config.ADMIN_IDS


# ---------------------------------------------------------------- settings panel
def _onoff(v) -> str:
    return "✅ " + ty("on") if v else "❌ " + ty("off")


async def settings_view(uid: int, lang: str):
    p = await dbf.get_prefs(uid)
    nblocked = len(await dbf.list_blocks(uid))
    text = (
        f"⚙️ <b>{ty('s_title')}</b>\n\n"
        f"🔕 {ty('s_silent')}: {_onoff(p['silent'])}\n"
        f"🌙 {ty('s_quiet')}: {_onoff(p['quiet'])}\n"
        f"🗑 {ty('s_auto')}: {_onoff(p['autodel'])}\n"
        f"📊 {ty('s_sum')}: {_onoff(p['summary'])}\n"
        f"🚫 {ty('s_block')}: {nblocked}\n"
        f"🌐 {ty('s_lang')}: {i18n.LANG_NAMES.get(lang, lang)}\n\n"
        f"{ty('s_tap')}"
    )
    kb = Kb(inline_keyboard=[
        [Btn(text="🔕 " + ty("b_silent"), callback_data="set:silent"), Btn(text="🌙 " + ty("b_quiet"), callback_data="set:quiet")],
        [Btn(text="🗑 " + ty("b_auto"), callback_data="set:autodel"), Btn(text="📊 " + ty("b_sum"), callback_data="set:summary")],
        [Btn(text="🚫 " + ty("b_block"), callback_data="set:blocked"), Btn(text="🌐 " + ty("b_lang"), callback_data="set:lang")],
    ])
    return text, kb


@router.message(Command("settings"))
async def cmd_settings(m: Message, lang: str = "en"):
    text, kb = await settings_view(m.from_user.id, lang)
    await m.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("set:"))
async def cb_settings(c: CallbackQuery, lang: str = "en"):
    key = c.data.split(":", 1)[1]
    uid = c.from_user.id
    if key in dbf.PREF_FIELDS:
        await dbf.toggle_pref(uid, key)
        text, kb = await settings_view(uid, lang)
        await safe_edit(c, text, kb)
        await c.answer(ty("saved"))
        return
    if key == "lang":
        names = list(i18n.LANG_NAMES.items())
        rows = [
            [Btn(text=n, callback_data=f"lang:{code}") for code, n in names[i:i + 2]]
            for i in range(0, len(names), 2)
        ]
        await safe_edit(c, "🌐 Choose language / भाषा चुनें:", Kb(inline_keyboard=rows))
        await c.answer()
        return
    if key == "blocked":
        blocks = await dbf.list_blocks(uid)
        if not blocks:
            await c.answer("No blocked senders. Use /block address@example.com", show_alert=True)
            return
        await c.message.answer(
            "🚫 <b>Blocked senders</b>\n\n" + "\n".join(f"• <code>{esc(b)}</code>" for b in blocks)
            + "\n\nUnblock: /unblock address"
        )
    await c.answer()


# ---------------------------------------------------------------- block list
@router.message(Command("block"))
async def cmd_block(m: Message, command: CommandObject):
    pat = dbf.clean_pattern(command.args or "")
    if not pat:
        await m.answer(
            "Usage: <code>/block spam@example.com</code> or <code>/block example.com</code>\n"
            "Mails from a blocked sender are hidden. /blocked shows your list."
        )
        return
    if not await dbf.add_block(m.from_user.id, pat):
        await m.answer("⛔ You can block at most 50 senders. Remove some with /unblock.")
        return
    await m.answer(f"🚫 Blocked <code>{esc(pat)}</code>. Its mails will not be shown.")


@router.message(Command("unblock"))
async def cmd_unblock(m: Message, command: CommandObject):
    pat = dbf.clean_pattern(command.args or "")
    if pat and await dbf.del_block(m.from_user.id, pat):
        await m.answer(f"✅ Unblocked <code>{esc(pat)}</code>.")
    else:
        await m.answer("Usage: <code>/unblock spam@example.com</code> (see /blocked)")


@router.message(Command("blocked"))
async def cmd_blocked(m: Message):
    blocks = await dbf.list_blocks(m.from_user.id)
    if not blocks:
        await m.answer("You have not blocked anyone. Use /block address@example.com")
        return
    await m.answer("🚫 <b>Blocked senders</b>\n\n" + "\n".join(f"• <code>{esc(b)}</code>" for b in blocks))


@router.callback_query(F.data.startswith("blk:"))
async def cb_block_sender(c: CallbackQuery):
    mm = await db.get_message(int(c.data.split(":")[1]))
    a = await db.get_address(mm["addr_id"]) if mm else None
    if not mm or not a or a["user_id"] != c.from_user.id:
        await c.answer("Not found", show_alert=True)
        return
    addr = dbf.sender_address(mm["sender"])
    if not addr:
        await c.answer("Could not read the sender address.", show_alert=True)
        return
    if not await dbf.add_block(c.from_user.id, addr):
        await c.answer("You can block at most 50 senders (/unblock some).", show_alert=True)
        return
    await c.answer(f"🚫 Blocked {addr}", show_alert=True)


# ---------------------------------------------------------------- search
@router.message(Command("search"))
async def cmd_search(m: Message, command: CommandObject):
    q = (command.args or "").strip()[:50]
    if len(q) < 2:
        await m.answer("Usage: <code>/search keyword</code>\nSearches the subject, sender and text of your mails.")
        return
    rows = await dbf.search_messages(m.from_user.id, q, 10)
    if not rows:
        await m.answer(f"🔎 No mails found for <b>{esc(q)}</b>.")
        return
    kb = Kb(inline_keyboard=[
        [Btn(text=f"✉️ {short(r['subject'] or '(no subject)', 26)} · {short(sender_name(r['sender']), 14)}",
             callback_data=f"msg:{r['id']}")]
        for r in rows
    ])
    await m.answer(f"🔎 <b>{len(rows)} result(s)</b> for <b>{esc(q)}</b>:", reply_markup=kb)


# ---------------------------------------------------------------- pin / drop address
@router.callback_query(F.data.startswith("pin:"))
async def cb_pin(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    if not await is_user_premium(c.from_user.id):
        await c.answer("🔒 Pinning is a Premium feature (/premium).", show_alert=True)
        return
    state = await dbf.toggle_pin(a["id"])
    a = await db.get_address(a["id"])
    text, kb = await render_inbox(a)
    await safe_edit(c, text, kb)
    await c.answer("📌 Pinned: this address will not expire" if state else "Unpinned")


@router.callback_query(F.data.startswith("drop:"))
async def cb_drop(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    await db.deactivate(a["id"])
    await manager.delete_mailbox(a)
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await c.answer(f"🗑 Deleted {a['address']}", show_alert=True)


# ---------------------------------------------------------------- inline mode + deep link
@router.inline_query()
async def inline_addresses(q: InlineQuery):
    addrs = await db.list_addresses(q.from_user.id)
    results = [
        InlineQueryResultArticle(
            id=str(a["id"]),
            title=a["address"],
            description=f"⏳ {left(a['expires'])} left · tap to send this address",
            input_message_content=InputTextMessageContent(message_text=a["address"]),
        )
        for a in addrs[:20]
    ]
    await q.answer(
        results, cache_time=0, is_personal=True,
        button=InlineQueryResultsButton(text="➕ Create a new email", start_parameter="new"),
    )


@router.message(CommandStart(deep_link=True), F.text.regexp(r"^/start(?:@\w+)?\s+new$"))
async def start_new(m: Message):
    prem = await is_user_premium(m.from_user.id)
    await m.answer("Choose email type:", reply_markup=await providers_kb(prem, ""))


# ---------------------------------------------------------------- /mydata
@router.message(Command("mydata"))
async def cmd_mydata(m: Message):
    data = await dbf.export_user(m.from_user.id)
    raw = json.dumps(data, ensure_ascii=False, indent=2, default=str).encode()
    await m.answer_document(
        BufferedInputFile(raw, filename="my-data.json"),
        caption="🗂 Everything this bot stores about you (mail text is cut at 5000 characters, newest 500 mails).",
    )


# ---------------------------------------------------------------- coupons
_CODE = re.compile(r"^[A-Z0-9_-]{3,32}$")


@router.message(Command("redeem"))
async def cmd_redeem(m: Message, command: CommandObject):
    code = (command.args or "").strip().upper()
    if not _CODE.fullmatch(code):
        await m.answer("Usage: <code>/redeem CODE</code>")
        return
    days, why = await dbf.redeem(code, m.from_user.id)
    if not days:
        await m.answer("❌ You already used this code." if why == "used" else "❌ Invalid or finished code.")
        return
    await grant_premium(m.from_user.id, days)
    await m.answer(f"🎉 Code accepted! <b>+{days} days</b> of Premium added to your account.")


@router.message(Command("gift"))
async def cmd_gift(m: Message, command: CommandObject):
    if not _is_admin(m.from_user.id):
        return
    a = (command.args or "").split()
    try:
        code, days = a[0].upper(), int(a[1])
        uses = int(a[2]) if len(a) > 2 else 1
    except (IndexError, ValueError):
        await m.answer(
            "Usage: <code>/gift CODE DAYS [USES]</code>\nExample: <code>/gift NEWYEAR 7 100</code> "
            "(7 days Premium, 100 people can use it).\nUse <code>/gift auto 7 1</code> for a random code."
        )
        return
    if code == "AUTO":
        code = secrets.token_hex(4).upper()
    if not _CODE.fullmatch(code) or not (1 <= days <= 3650) or not (1 <= uses <= 100000):
        await m.answer("❌ Code: 3-32 letters/numbers. Days: 1-3650. Uses: 1-100000.")
        return
    await dbf.add_coupon(code, days, uses)
    await m.answer(f"✅ Coupon <code>{code}</code> created: {days} days, {uses} use(s).\nUsers redeem it with /redeem {code}")


@router.message(Command("gifts"))
async def cmd_gifts(m: Message):
    if not _is_admin(m.from_user.id):
        return
    rows = await dbf.list_coupons()
    if not rows:
        await m.answer("No coupons yet. Create one with /gift CODE DAYS USES")
        return
    await m.answer("🎟 <b>Coupons</b>\n\n" + "\n".join(
        f"<code>{r['code']}</code> · {r['days']}d · {r['uses_left']} left" for r in rows))


@router.message(Command("delgift"))
async def cmd_delgift(m: Message, command: CommandObject):
    if not _is_admin(m.from_user.id):
        return
    code = (command.args or "").strip().upper()
    await m.answer("🗑 Deleted." if code and await dbf.del_coupon(code) else "Usage: /delgift CODE (see /gifts)")


# ---------------------------------------------------------------- scheduled broadcast
@router.message(Command("schedule"))
async def cmd_schedule(m: Message, command: CommandObject):
    if not _is_admin(m.from_user.id):
        return
    parts = (command.args or "").split(None, 2)
    try:
        tm = time.strptime(f"{parts[0]} {parts[1]}", "%Y-%m-%d %H:%M")
        at = calendar.timegm(tm) - IST
        text = parts[2].strip()
    except (IndexError, ValueError):
        await m.answer("Usage: <code>/schedule 2026-12-25 21:30 your message</code>\nTime is IST (India).")
        return
    if not text or at <= time.time():
        await m.answer("❌ Give a message and a time in the future.")
        return
    sid = await dbf.add_sched(at, text)
    await m.answer(f"📅 Scheduled #{sid} for {parts[0]} {parts[1]} IST. See /schedules, cancel with /unschedule {sid}")


def _sched_text(rows) -> str:
    if not rows:
        return "No scheduled broadcasts."
    return "📅 <b>Scheduled broadcasts</b>\n\n" + "\n".join(
        f"#{r['id']} · {time.strftime('%d %b %H:%M', time.gmtime(r['at'] + IST))} IST · {esc(short(r['text'], 50))}"
        for r in rows
    )


@router.message(Command("schedules"))
async def cmd_schedules(m: Message):
    if _is_admin(m.from_user.id):
        await m.answer(_sched_text(await dbf.list_sched()))


@router.message(Command("unschedule"))
async def cmd_unschedule(m: Message, command: CommandObject):
    if not _is_admin(m.from_user.id):
        return
    a = (command.args or "").strip()
    await m.answer("🗑 Cancelled." if a.isdigit() and await dbf.del_sched(int(a)) else "Usage: /unschedule id (see /schedules)")


# ---------------------------------------------------------------- FAQ / privacy / what's new
FAQ = (
    "❓ <b>FAQ</b>\n\n"
    "<b>The mail did not arrive. What now?</b>\nWait up to a minute, then tap 🔄 Refresh in 📥 Inbox. "
    "Some websites block temp-mail domains: create another address with a different provider.\n\n"
    "<b>How long does an address live?</b>\nFree: {fe} minutes (you can extend it). Premium: {pe} days.\n\n"
    "<b>Can I send mail from it?</b>\nNo. Temp addresses only receive mail.\n\n"
    "<b>Can others read my inbox?</b>\nSome providers use public inboxes. The bot warns you when that is the case, "
    "so use a random name and never use temp mail for important accounts.\n\n"
    "<b>I want fewer notifications.</b>\n/settings → Silent mode or Quiet hours.\n\n"
    "<b>How do I stop spam from one sender?</b>\n/block address@example.com\n\n"
    "More: /help · Support: /support"
)

PRIVACY = (
    "🔒 <b>Privacy</b>\n\n"
    "• We store your Telegram ID, name, your temp addresses and the mails they receive, only to show them to you.\n"
    "• Mails of a deleted or expired address are removed within 7 days.\n"
    "• We never read or sell your mails. Do not use temp mail for banking or important accounts.\n"
    "• /mydata sends you a file with everything stored about you.\n"
    "• To delete your data, contact /support."
)

WHATSNEW_DEFAULT = (
    "🆕 <b>What's new</b>\n\n"
    "• ⚙️ /settings: silent mode, quiet hours, auto-delete after OTP, daily summary\n"
    "• 🚫 /block unwanted senders · 🔎 /search your mails\n"
    "• 📌 Pin an address so it never expires (Premium)\n"
    "• 🎟 /redeem coupon codes\n"
    "• 🗂 /mydata · ❓ /faq · 🔒 /privacy\n"
    "• 🌍 10 languages: /lang\n"
    "• ⌨️ Inline mode: type @{bot} in any chat to insert your address"
)


@router.message(Command("faq"))
async def cmd_faq(m: Message):
    await m.answer(ty("faq", fe=config.FREE_EXPIRY_MIN, pe=config.PREMIUM_EXPIRY_HOURS // 24))


@router.message(Command("privacy"))
async def cmd_privacy(m: Message):
    await m.answer(ty("privacy"))


@router.message(Command("whatsnew"))
async def cmd_whatsnew(m: Message):
    me = await m.bot.me()
    text = await dbx.get_setting("whatsnew", "") or WHATSNEW_DEFAULT
    await m.answer(text.replace("{bot}", me.username or "bot"))


@router.message(Command("setwhatsnew"))
async def cmd_setwhatsnew(m: Message, command: CommandObject):
    if not _is_admin(m.from_user.id):
        return
    text = (command.args or "").strip()
    if not text:
        await m.answer("Usage: /setwhatsnew your text (HTML allowed). Send <code>/setwhatsnew default</code> to reset.")
        return
    await dbx.set_setting("whatsnew", "" if text.lower() == "default" else text)
    await m.answer("✅ Saved. Users see it with /whatsnew.")


# ---------------------------------------------------------------- admin button panel
NEW_ADMIN_HELP = (
    "\n\n🆕 <b>More admin commands</b>\n"
    "/gift CODE DAYS [USES] - Create a Premium coupon (code <code>auto</code> = random)\n"
    "/gifts - List coupons · /delgift CODE - Delete one\n"
    "/schedule YYYY-MM-DD HH:MM text - Schedule a broadcast (IST)\n"
    "/schedules - List · /unschedule id - Cancel\n"
    "/setwhatsnew text - Edit the /whatsnew page"
)


def _panel_kb() -> Kb:
    return Kb(inline_keyboard=[
        [Btn(text="📊 Stats", callback_data="adm:stats"), Btn(text="🩺 Health", callback_data="adm:health")],
        [Btn(text="⚡ Speed", callback_data="adm:speed"), Btn(text="📈 Report", callback_data="adm:report")],
        [Btn(text="📅 Scheduled", callback_data="adm:sched"), Btn(text="💾 Backup", callback_data="adm:backup")],
        [Btn(text="📋 All commands", callback_data="adm:help")],
    ])


@router.message(Command("admin"))
async def admin_panel(m: Message):
    if _is_admin(m.from_user.id):
        await m.answer("⚙️ <b>Admin panel</b>\nChoose:", reply_markup=_panel_kb())


async def _stats_text() -> str:
    s = await db.stats()
    pay = "\n".join(f"  {p['method']}: {p['n']} payments, total {p['total']}" for p in s["pay"]) or "  none yet"
    return (
        f"📊 <b>Stats</b>\n\nUsers: {s['users']} (+{s['new_24h']} in 24h, banned {s['banned']})\n"
        f"Premium active: {s['premium']}\nActive addresses: {s['active_addr']}\n"
        f"Mails stored: {s['mails']}\n\n💰 Approved payments:\n{pay}"
    )


def _health_text() -> str:
    lines = ["🩺 <b>Provider health</b>\n"]
    for r in manager.provider_health():
        icon = "🟢" if r["healthy"] else "🔴 (paused)"
        line = f"{icon} <b>{r['key']}</b>  ok {r['ok']} / failed {r['bad']}"
        if r["error"]:
            line += f"\n    last error: {esc(r['error'][:80])}"
        lines.append(line)
    for key in ("own", "gmail", "outlook", "hotmail"):
        p = manager.PROVIDERS.get(key)
        if p:
            lines.append(f"{'🟢 configured' if p.available() else '⚪ not configured'}: <b>{key}</b>")
    return "\n".join(lines)


@router.callback_query(F.data.startswith("adm:"))
async def cb_admin(c: CallbackQuery, bot: Bot):
    if not _is_admin(c.from_user.id):
        await c.answer("Admins only", show_alert=True)
        return
    what = c.data.split(":", 1)[1]
    if what == "stats":
        text = await _stats_text()
    elif what == "health":
        text = _health_text()
    elif what == "speed":
        text = manager.speed_text()
    elif what == "sched":
        text = _sched_text(await dbf.list_sched())
    elif what == "report":
        from .. import jobs
        text = await jobs.report_text()
    elif what == "backup":
        await poller.send_backup(bot, c.from_user.id)
        await c.answer("Backup sent")
        return
    elif what == "help":
        text = ADMIN_HELP + NEW_ADMIN_HELP
    else:
        await c.answer()
        return
    await c.message.answer(text[:4000])
    await c.answer()
