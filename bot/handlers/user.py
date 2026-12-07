import re
import time

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import BufferedInputFile, CallbackQuery
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup

from .. import config, db, dbx, limits, poller
from ..fmt import esc, left, mail_text, sender_name, short
from ..i18n import CREDIT, t
from ..limits import has_tier, is_user_premium
from ..mail import manager
from ..mail.base import MailError
from ..payments import TIER_NAME, _show_plans, get_plan, grant_premium
from .sponsor import get_sponsor, is_joined

router = Router()

MAIN_KB = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📧 New Email"), KeyboardButton(text="📥 Inbox")],
        [KeyboardButton(text="📋 My Emails"), KeyboardButton(text="💎 Premium")],
        [KeyboardButton(text="👤 Profile"), KeyboardButton(text="🎁 Invite")],
    ],
    resize_keyboard=True,
)

_last_refresh = {}


def clean_username(s: str) -> str:
    s = (s or "").strip().lower()
    return s if re.fullmatch(r"[a-z0-9._-]{3,24}(@[a-z0-9.-]{4,30})?", s) else ""


def upgrade_kb() -> Kb:
    return Kb(inline_keyboard=[[Btn(text="💎 Get Premium", callback_data="buy_premium")]])


async def daily_block(uid: int, lang: str = "en"):
    """Free users: max N new addresses per rolling 24 hours. Returns a message or None."""
    n, oldest = await db.created_since(uid, time.time() - 86400)
    if n >= config.FREE_DAILY_ADDRESSES:
        return t(lang, "daily_block", n=config.FREE_DAILY_ADDRESSES,
                 left=left((oldest or time.time()) + 86400))
    return None


async def custom_block(uid: int, lang: str = "en"):
    """Free users: one custom name per N days. Returns a message or None."""
    u = await db.get_user(uid)
    used = (u or {}).get("custom_used")
    if used and time.time() < used + config.FREE_CUSTOM_DAYS * 86400:
        return t(lang, "custom_block", days=config.FREE_CUSTOM_DAYS,
                 left=left(used + config.FREE_CUSTOM_DAYS * 86400))
    return None


async def safe_edit(c: CallbackQuery, text: str, kb=None):
    try:
        await c.message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest:
        pass


async def owned_address(c: CallbackQuery, aid: int):
    a = await db.get_address(aid)
    if not a or a["user_id"] != c.from_user.id:
        await c.answer("Not found", show_alert=True)
        return None
    if not a["active"]:
        await c.answer("This address has expired or was deleted.", show_alert=True)
        return None
    return a


async def current_address(uid: int):
    u = await db.get_user(uid)
    if u and u["current_addr"]:
        a = await db.get_address(u["current_addr"])
        if a and a["active"] and a["user_id"] == uid:
            return a
    lst = await db.list_addresses(uid)
    return lst[0] if lst else None


# ---------------------------------------------------------------- start / help
@router.message(CommandStart())
async def start(m: Message, command: CommandObject, is_new_user: bool = False, lang: str = "en"):
    arg = command.args or ""
    if is_new_user and arg.startswith("ref_") and arg[4:].isdigit() and config.REF_REWARD_DAYS:
        ref = int(arg[4:])
        if ref != m.from_user.id and await db.add_referral(m.from_user.id, ref):
            await grant_premium(ref, config.REF_REWARD_DAYS)
            try:
                await m.bot.send_message(
                    ref, f"🎉 New referral! +{config.REF_REWARD_DAYS} days Premium added to your account."
                )
            except Exception:
                pass
    await m.answer(t(lang, "welcome"), reply_markup=MAIN_KB)


@router.message(Command("help"))
async def help_(m: Message, lang: str = "en"):
    await m.answer(
        t(lang, "help",
            fda=config.FREE_DAILY_ADDRESSES, fe=config.FREE_EXPIRY_MIN, fd=config.FREE_DAILY_MAILS,
            fc=config.FREE_CUSTOM_DAYS, pa=config.PREMIUM_MAX_ADDRESSES, pe=config.PREMIUM_EXPIRY_HOURS // 24,
        ) + "\n\n" + CREDIT,
        reply_markup=MAIN_KB,
    )


@router.message(F.text == "💎 Premium")
async def premium_btn(m: Message):
    await _show_plans(m)


# ---------------------------------------------------------------- new email
async def providers_kb(prem: bool, username: str) -> Kb:
    rows = [[Btn(text="⚡ Auto (best available)", callback_data=f"new:auto:{username}")]]
    row = []
    for p in manager.PROVIDERS.values():
        if not p.available():
            continue
        label = f"🔒 {p.label}" if (p.premium_only and not prem) else p.label
        row.append(Btn(text=label, callback_data=f"new:{p.key}:{username}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return Kb(inline_keyboard=rows)


@router.message(Command("new"))
@router.message(F.text == "📧 New Email")
async def cmd_new(m: Message, bot: Bot, command: CommandObject | None = None, lang: str = "en"):
    uid = m.from_user.id
    prem = await is_user_premium(uid)
    if not prem and not await is_joined(bot, uid):
        sp = await get_sponsor()
        if sp["mode"] == "request":
            text = (
                "📢 To use the free plan, send a join request to our channel: tap the button, then "
                "<b>Request to join</b>. You do not need to wait for approval - I unlock the bot as "
                "soon as I see your request."
            )
            label = "Send join request"
        else:
            text = "📢 Please join our channel to use the free plan, then tap 📧 New Email again."
            label = "Join channel"
        await m.answer(
            text,
            reply_markup=Kb(inline_keyboard=[[Btn(text=label, url=sp["url"])]]) if sp["url"] else None,
        )
        return
    if not prem and (msg := await daily_block(uid, lang)):
        await m.answer(msg, reply_markup=upgrade_kb())
        return
    raw = (command.args or "") if command else ""
    username = clean_username(raw)
    if raw and not username:
        await m.answer("❌ Name must be 3-24 chars: letters, numbers, dot, dash, underscore.")
        return
    if "@" in username and not await has_tier(uid, "pro"):
        await m.answer(
            "🔒 Choosing a domain (<code>name@domain</code>) is a <b>Pro Premium</b> feature.",
            reply_markup=upgrade_kb(),
        )
        return
    if username and not prem and (msg := await custom_block(uid, lang)):
        await m.answer(msg, reply_markup=upgrade_kb())
        return
    text = "Choose email type:"
    if username:
        text += f"\nCustom name: <code>{esc(username)}</code>"
        if not prem:
            text += f"\n(Free plan: 1 custom name per {config.FREE_CUSTOM_DAYS} days)"
    else:
        text += "\n💡 Tip: /new myname for a custom name"
    await m.answer(text, reply_markup=await providers_kb(prem, username))


@router.callback_query(F.data.startswith("new:"))
async def cb_new(c: CallbackQuery, lang: str = "en"):
    _, provider, username = (c.data.split(":", 2) + [""])[:3]
    uid = c.from_user.id
    prem = await is_user_premium(uid)
    lim = limits.for_user(prem)
    prov = manager.PROVIDERS.get(provider)
    if provider != "auto" and (not prov or not prov.available()):
        await c.answer("Not available right now", show_alert=True)
        return
    if prov and prov.premium_only and not prem:
        await c.answer("🔒 Premium feature. Tap 💎 Premium to unlock.", show_alert=True)
        return
    if "@" in username and not await has_tier(uid, "pro"):
        await c.answer("🔒 Choosing a domain needs Pro Premium or higher.", show_alert=True)
        return
    if await db.count_active(uid) >= lim.max_addresses:
        await c.answer()
        await c.message.answer(
            f"⛔ You already have {lim.max_addresses} active addresses.\n"
            "Delete one in 📋 My Emails" + ("." if prem else " or get Premium for more."),
            reply_markup=None if prem else upgrade_kb(),
        )
        return
    if not prem:
        msg = await daily_block(uid, lang) or (await custom_block(uid, lang) if username else None)
        if msg:
            await c.answer()
            await c.message.answer(msg, reply_markup=upgrade_kb())
            return
    await c.answer("Creating…")

    expires = time.time() + lim.expiry
    aid = box = None
    for _ in range(8):
        try:
            box = await manager.create_mailbox(provider, username or None)
        except MailError as e:
            await c.message.answer(f"❌ {esc(str(e))}")
            return
        try:
            aid = await db.add_address(uid, box.address, box.provider, box.secret, expires)
            break
        except db.IntegrityError:
            continue
    if not aid:
        await c.message.answer("❌ Could not create an address, please try again.")
        return

    if username and not prem:
        await db.mark_custom_used(uid)
    note = ""
    if box.provider in manager.PUBLIC_INBOX:
        note = "\n\n⚠️ Public inbox: anyone who knows this address can read it. Use random names."
    if box.provider in manager.IMAP_KEYS:
        note = "\n\nℹ️ Use this exact address (aliases land in one shared inbox)."
    if box.provider == "mailtm":
        note += "\n\n" + CREDIT
    await safe_edit(
        c,
        t(lang, "ready", addr=esc(box.address), left=left(expires), note=note),
        Kb(inline_keyboard=[[
            Btn(text="📥 Inbox", callback_data=f"inbox:{aid}"),
            Btn(text="⏱ Extend", callback_data=f"extend:{aid}"),
            Btn(text="🗑 Delete", callback_data=f"del:{aid}"),
        ]]),
    )


# ---------------------------------------------------------------- inbox
async def render_inbox(a: dict):
    msgs = await db.list_messages(a["id"], 10)
    text = (
        f"📥 <b>Inbox</b>\n<code>{esc(a['address'])}</code>\n⏳ {left(a['expires'])} left\n\n"
        + ("No mails yet. New mails appear here automatically." if not msgs else f"Latest {len(msgs)} mail(s):")
    )
    rows = [
        [Btn(
            text=f"✉️ {short(x['subject'] or '(no subject)', 26)} · {short(sender_name(x['sender']), 14)}",
            callback_data=f"msg:{x['id']}",
        )]
        for x in msgs
    ]
    rows.append([
        Btn(text="🔄 Refresh", callback_data=f"refresh:{a['id']}"),
        Btn(text="⏱ Extend", callback_data=f"extend:{a['id']}"),
        Btn(text="🗑 Delete", callback_data=f"del:{a['id']}"),
    ])
    return text, Kb(inline_keyboard=rows)


@router.message(Command("inbox"))
@router.message(F.text == "📥 Inbox")
async def cmd_inbox(m: Message, lang: str = "en"):
    a = await current_address(m.from_user.id)
    if not a:
        await m.answer(t(lang, "no_email"))
        return
    text, kb = await render_inbox(a)
    await m.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("inbox:"))
async def cb_inbox(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    await db.set_current(c.from_user.id, a["id"])
    text, kb = await render_inbox(a)
    await safe_edit(c, text, kb)
    await c.answer()


@router.callback_query(F.data.startswith("refresh:"))
async def cb_refresh(c: CallbackQuery, bot: Bot):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    now = time.time()
    if now - _last_refresh.get(c.from_user.id, 0) < 3:
        await c.answer("Slow down 🙂")
        return
    _last_refresh[c.from_user.id] = now
    try:
        await poller.poll_address(bot, a, await is_user_premium(c.from_user.id))
    except Exception:
        pass
    text, kb = await render_inbox(a)
    await safe_edit(c, text, kb)
    await c.answer("Refreshed")


@router.callback_query(F.data.startswith("msg:"))
async def cb_msg(c: CallbackQuery):
    mm = await db.get_message(int(c.data.split(":")[1]))
    a = await db.get_address(mm["addr_id"]) if mm else None
    if not mm or not a or a["user_id"] != c.from_user.id:
        await c.answer("Not found", show_alert=True)
        return
    text = mail_text(a["address"], mm["sender"], mm["subject"], mm["date"], mm["otp"], mm["body"])
    await safe_edit(c, text, Kb(inline_keyboard=[[Btn(text="⬅️ Back", callback_data=f"inbox:{a['id']}")]]))
    if len(mm["body"] or "") > 3000:
        await c.message.answer_document(
            BufferedInputFile(mm["body"].encode(), filename="full-mail.txt"), caption="📄 Full mail text"
        )
    await c.answer()


# ---------------------------------------------------------------- my emails / extend / delete
@router.message(Command("my"))
@router.message(F.text == "📋 My Emails")
async def cmd_my(m: Message):
    lst = await db.list_addresses(m.from_user.id)
    if not lst:
        await m.answer("No active emails. Tap 📧 New Email.")
        return
    text = "📋 <b>Your emails</b>\n\n" + "\n".join(
        f"{i}. <code>{esc(a['address'])}</code> · {left(a['expires'])}" for i, a in enumerate(lst, 1)
    )
    rows = [
        [
            Btn(text=f"📥 {i}", callback_data=f"inbox:{a['id']}"),
            Btn(text=f"⏱ {i}", callback_data=f"extend:{a['id']}"),
            Btn(text=f"🗑 {i}", callback_data=f"del:{a['id']}"),
        ]
        for i, a in enumerate(lst[:10], 1)
    ]
    await m.answer(text, reply_markup=Kb(inline_keyboard=rows))


@router.callback_query(F.data.startswith("extend:"))
async def cb_extend(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    prem = await is_user_premium(c.from_user.id)
    if prem:
        new, add = max(a["expires"], time.time()) + 86400, "1 day"
    else:
        if a["extended"] >= config.FREE_EXTENDS:
            await c.answer("🔒 Free plan allows only one extension. Go Premium for unlimited.", show_alert=True)
            return
        new, add = a["expires"] + config.FREE_EXTEND_MIN * 60, f"{config.FREE_EXTEND_MIN} min"
    await db.extend(a["id"], new)
    await c.answer(f"✅ Extended by {add}", show_alert=True)


@router.callback_query(F.data.startswith("del:"))
async def cb_del(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    await db.deactivate(a["id"])
    await manager.delete_mailbox(a)
    await safe_edit(c, f"🗑 Deleted <code>{esc(a['address'])}</code>")
    await c.answer("Deleted")


@router.message(Command("delete"))
async def cmd_delete(m: Message, lang: str = "en"):
    a = await current_address(m.from_user.id)
    if not a:
        await m.answer(t(lang, "no_email"))
        return
    kb = Kb(inline_keyboard=[[
        Btn(text="🗑 Yes, delete", callback_data=f"del:{a['id']}"),
        Btn(text="❌ Cancel", callback_data="delcancel"),
    ]])
    await m.answer(
        f"Delete this email?\n<code>{esc(a['address'])}</code>\nThe address will stop receiving mails.",
        reply_markup=kb,
    )


@router.callback_query(F.data == "delcancel")
async def cb_delcancel(c: CallbackQuery):
    await safe_edit(c, "Cancelled.")
    await c.answer()


# ---------------------------------------------------------------- misc
@router.message(Command("domains"))
async def cmd_domains(m: Message):
    data = await manager.list_domains()
    if not data:
        await m.answer("No domain info available right now.")
        return
    await m.answer(
        "🌍 <b>Domains</b>\n\n"
        + "\n".join(f"{k}: " + ", ".join(esc(x) for x in v[:8]) for k, v in data.items())
    )


@router.message(Command("profile"))
@router.message(F.text == "👤 Profile")
async def cmd_profile(m: Message):
    uid = m.from_user.id
    prem = await is_user_premium(uid)
    lim = limits.for_user(prem)
    tier, until = await get_plan(uid)
    u = await db.get_user(uid) or {}
    used = await db.daily_count(uid)
    if until > time.time():
        plan = f"💎 {TIER_NAME[tier]} (till {time.strftime('%d %b %Y', time.localtime(until))})"
    elif prem:
        plan = "💎 Business (admin)"
    else:
        plan = "🆓 Free"
    daily = "unlimited" if lim.daily_mails is None else f"{used}/{lim.daily_mails}"
    if prem:
        new_addr, custom = "unlimited", "unlimited"
    else:
        n, _ = await db.created_since(uid, time.time() - 86400)
        new_addr = f"{n}/{lim.daily_addresses} (last 24h)"
        custom = "available" if not await custom_block(uid) else "used (1 per 30 days)"
    await m.answer(
        f"👤 <b>Profile</b>\n\nID: <code>{uid}</code>\nPlan: {plan}\n"
        f"Active addresses: {await db.count_active(uid)}/{lim.max_addresses}\n"
        f"New addresses: {new_addr}\nCustom name: {custom}\n"
        f"Mails today: {daily}\nReferrals: {u.get('ref_count', 0)}"
        + ("" if prem else "\n\n💎 Upgrade: /premium")
    )


@router.message(Command("invite"))
@router.message(F.text == "🎁 Invite")
async def cmd_invite(m: Message):
    me = await m.bot.me()
    link = f"https://t.me/{me.username}?start=ref_{m.from_user.id}"
    reward = (
        f"Every friend who joins gives you +{config.REF_REWARD_DAYS} days Premium (max {config.REF_MAX} friends)."
        if config.REF_REWARD_DAYS else "Share the bot with your friends!"
    )
    await m.answer(f"🎁 <b>Invite friends</b>\n\n{reward}\n\nYour link:\n{link}")
