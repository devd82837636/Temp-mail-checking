import re
import time

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import BufferedInputFile, CallbackQuery
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup

from .. import config, db, limits, poller
from ..fmt import esc, left, mail_text, sender_name, short
from ..limits import is_user_premium
from ..mail import manager
from ..mail.base import MailError
from ..payments import _show_plans, grant_premium, premium_until

router = Router()

MAIN_KB = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📧 New Email"), KeyboardButton(text="📥 Inbox")],
        [KeyboardButton(text="📋 My Emails"), KeyboardButton(text="💎 Premium")],
        [KeyboardButton(text="👤 Profile"), KeyboardButton(text="🎁 Invite")],
    ],
    resize_keyboard=True,
)

WELCOME = (
    "👋 <b>Welcome to Temp Mail Bot</b>\n\n"
    "Get a disposable email in one tap. Mails (and OTP codes) arrive right here in Telegram.\n\n"
    "📧 <b>New Email</b> - create an address\n"
    "📥 <b>Inbox</b> - read your mails\n"
    "💎 <b>Premium</b> - unlimited addresses, Gmail/Outlook/Hotmail, attachments\n\n"
    "Tip: <code>/new myname</code> for a custom name."
)

HELP = (
    "ℹ️ <b>Help</b>\n\n"
    "/new [name] - create email\n/inbox - current inbox\n/my - all your emails\n"
    "/domains - available domains\n/profile - plan &amp; usage\n/premium - upgrade\n/invite - referral link\n\n"
    "🆓 <b>Free</b>: {fda} new addresses/day, {fe} min expiry, {fd} mails/day, OTP detection, "
    "1 custom name per {fc} days.\n"
    "💎 <b>Premium</b>: {pa} addresses, {pe} days expiry, unlimited mails, Gmail/Outlook/Hotmail, "
    "attachments, verify-link buttons, faster refresh, custom domain choice.\n\n"
    "⚠️ Never use temp mail for banking or important accounts."
)

_last_refresh = {}


def clean_username(s: str) -> str:
    s = (s or "").strip().lower()
    return s if re.fullmatch(r"[a-z0-9._-]{3,24}(@[a-z0-9.-]{4,30})?", s) else ""


def upgrade_kb() -> Kb:
    return Kb(inline_keyboard=[[Btn(text="💎 Get Premium", callback_data="buy_premium")]])


async def daily_block(uid: int):
    """Free users: max N new addresses per rolling 24 hours. Returns a message or None."""
    n, oldest = await db.created_since(uid, time.time() - 86400)
    if n >= config.FREE_DAILY_ADDRESSES:
        return (
            f"⛔ <b>Daily limit reached</b>\nFree plan allows {config.FREE_DAILY_ADDRESSES} new addresses "
            f"per 24 hours.\n\n⏳ You can create the next one in <b>{left((oldest or time.time()) + 86400)}</b>.\n"
            "💎 Or get Premium for unlimited addresses."
        )
    return None


async def custom_block(uid: int):
    """Free users: one custom name per N days. Returns a message or None."""
    u = await db.get_user(uid)
    used = (u or {}).get("custom_used")
    if used and time.time() < used + config.FREE_CUSTOM_DAYS * 86400:
        return (
            f"🔒 <b>Custom name limit</b>\nFree plan allows only 1 custom name every "
            f"{config.FREE_CUSTOM_DAYS} days.\n\n⏳ Next custom name in "
            f"<b>{left(used + config.FREE_CUSTOM_DAYS * 86400)}</b>.\n"
            "💎 Premium = unlimited custom names. (You can still use 📧 New Email without a name.)"
        )
    return None


async def safe_edit(c: CallbackQuery, text: str, kb=None):
    try:
        await c.message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest:
        pass


async def joined(bot: Bot, uid: int) -> bool:
    if not config.FORCE_JOIN:
        return True
    try:
        m = await bot.get_chat_member(config.FORCE_JOIN, uid)
        return m.status in ("member", "administrator", "creator")
    except Exception:
        return True  # never lock users out because of a bad config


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
async def start(m: Message, command: CommandObject, is_new_user: bool = False):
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
    await m.answer(WELCOME, reply_markup=MAIN_KB)


@router.message(Command("help"))
async def help_(m: Message):
    await m.answer(
        HELP.format(
            fda=config.FREE_DAILY_ADDRESSES, fe=config.FREE_EXPIRY_MIN, fd=config.FREE_DAILY_MAILS,
            fc=config.FREE_CUSTOM_DAYS, pa=config.PREMIUM_MAX_ADDRESSES, pe=config.PREMIUM_EXPIRY_HOURS // 24,
        ),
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
async def cmd_new(m: Message, bot: Bot, command: CommandObject | None = None):
    uid = m.from_user.id
    prem = await is_user_premium(uid)
    if not prem and not await joined(bot, uid):
        ch = config.FORCE_JOIN.lstrip("@")
        await m.answer(
            "📢 Please join our channel to use the free plan, then tap 📧 New Email again.",
            reply_markup=Kb(inline_keyboard=[[Btn(text="Join channel", url=f"https://t.me/{ch}")]]),
        )
        return
    if not prem and (msg := await daily_block(uid)):
        await m.answer(msg, reply_markup=upgrade_kb())
        return
    raw = (command.args or "") if command else ""
    username = clean_username(raw)
    if raw and not username:
        await m.answer("❌ Name must be 3-24 chars: letters, numbers, dot, dash, underscore.")
        return
    if username and not prem and (msg := await custom_block(uid)):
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
async def cb_new(c: CallbackQuery):
    _, provider, username = (c.data.split(":", 2) + [""])[:3]
    uid = c.from_user.id
    prem = await is_user_premium(uid)
    lim = limits.for_user(prem)
    prov = manager.PROVIDERS.get(provider)
    if provider != "auto" and (not prov or not prov.available()):
        await c.answer("Not available right now", show_alert=True)
        return
    if (prov and prov.premium_only and not prem) or ("@" in username and not prem):
        await c.answer("🔒 Premium feature. Tap 💎 Premium to unlock.", show_alert=True)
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
        msg = await daily_block(uid) or (await custom_block(uid) if username else None)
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
    if box.provider in ("onesec", "guerrilla"):
        note = "\n\n⚠️ Public inbox: anyone who knows this address can read it. Use random names."
    if box.provider in manager.IMAP_KEYS:
        note = "\n\nℹ️ Use this exact address (aliases land in one shared inbox)."
    await safe_edit(
        c,
        f"✅ <b>Your temp email is ready</b>\n\n<code>{esc(box.address)}</code>\n\n"
        f"⏳ Expires in {left(expires)}\nTap the address to copy. Mails arrive here automatically.{note}",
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
async def cmd_inbox(m: Message):
    a = await current_address(m.from_user.id)
    if not a:
        await m.answer("You have no active email. Tap 📧 New Email.")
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
    until = await premium_until(uid)
    u = await db.get_user(uid) or {}
    used = await db.daily_count(uid)
    plan = f"💎 Premium (till {time.strftime('%d %b %Y', time.localtime(until))})" if until > time.time() else (
        "💎 Premium (admin)" if prem else "🆓 Free"
    )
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
