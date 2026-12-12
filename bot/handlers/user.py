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
from ..i18n_x import tr
from ..i18n_y import labels, ty
from .rewards import invite_kb
from ..limits import has_tier, is_user_premium
from ..mail import manager
from ..mail.base import MailError
from ..ux import friendly, retry_kb
from ..payments import TIER_NAME, _show_plans, get_plan, grant_premium
from .sponsor import gate

router = Router()

def main_kb(lang: str = "en") -> ReplyKeyboardMarkup:
    k = lambda key: KeyboardButton(text=ty(key, lang))  # noqa: E731
    return ReplyKeyboardMarkup(
        keyboard=[[k("k_new"), k("k_inbox")], [k("k_my"), k("k_prem")], [k("k_prof"), k("k_inv")]],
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
    await m.answer(t(lang, "welcome"), reply_markup=main_kb(lang))
    if is_new_user:
        from .onboard import start_tutorial

        await start_tutorial(m)


@router.message(Command("help"))
async def help_(m: Message, lang: str = "en"):
    await m.answer(
        t(lang, "help",
            fda=config.FREE_DAILY_ADDRESSES, fe=config.FREE_EXPIRY_MIN, fd=config.FREE_DAILY_MAILS,
            fc=config.FREE_CUSTOM_DAYS, pa=config.PREMIUM_MAX_ADDRESSES, pe=config.PREMIUM_EXPIRY_HOURS // 24,
        ) + "\n\n" + CREDIT,
        reply_markup=main_kb(lang),
    )


@router.message(F.text.in_(labels("k_prem")))
async def premium_btn(m: Message):
    await _show_plans(m)


# ---------------------------------------------------------------- new email
async def providers_kb(prem: bool, username: str) -> Kb:
    rows = [[Btn(text="⚡ Auto (best available)", callback_data=f"new:auto:{username}")]]
    row = []
    for p in manager.PROVIDERS.values():
        if not p.available():
            continue
        parts = p.label.split(" ", 1)
        name = parts[-1][:8]  # short name so 4 buttons fit in one row
        icon = "🔒" if (p.premium_only and not prem) else (parts[0] if len(parts) > 1 else "")
        row.append(Btn(text=f"{icon}{name}", callback_data=f"new:{p.key}:{username}"))
        if len(row) == 4:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return Kb(inline_keyboard=rows)


@router.message(Command("new"))
@router.message(F.text.in_(labels("k_new")))
async def cmd_new(m: Message, bot: Bot, command: CommandObject | None = None, lang: str = "en"):
    uid = m.from_user.id
    prem = await is_user_premium(uid)
    if not prem:
        g = await gate(bot, uid, lang)  # force-subscribe (one or many channels)
        if g:
            await m.answer(g[0], reply_markup=g[1])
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
        await safe_edit(
            c,
            f"⛔ You already have {lim.max_addresses} active addresses.\n"
            "Delete one in 📋 My Emails" + ("." if prem else " or get Premium for more."),
            None if prem else upgrade_kb(),
        )
        return
    if not prem:
        msg = await daily_block(uid, lang) or (await custom_block(uid, lang) if username else None)
        if msg:
            await c.answer()
            await safe_edit(c, msg, upgrade_kb())
            return
    await c.answer("Creating…")

    expires = time.time() + lim.expiry
    aid = box = None
    for _ in range(8):
        try:
            box = await manager.create_mailbox(provider, username or None)
        except MailError as e:
            await safe_edit(c, f"❌ {esc(friendly(str(e)))}", retry_kb(provider, username))
            return
        try:
            aid = await db.add_address(uid, box.address, box.provider, box.secret, expires)
            break
        except db.IntegrityError:
            continue
    if not aid:
        await safe_edit(c, "❌ Could not create an address, please try again.", retry_kb(provider, username))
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
        f"📥 <b>{tr('inbox')}</b>\n<code>{esc(a['address'])}</code>\n⏳ {tr('left', t=left(a['expires']))}\n\n"
        + (tr("empty") if not msgs else tr("latest", n=len(msgs)))
    )
    rows = [
        [Btn(
            text=f"✉️ {short(x['subject'] or '(no subject)', 26)} · {short(sender_name(x['sender']), 14)}",
            callback_data=f"msg:{x['id']}",
        )]
        for x in msgs
    ]
    rows.append([
        Btn(text="🔄 " + tr("refresh"), callback_data=f"refresh:{a['id']}"),
        Btn(text="⏱ " + tr("extend"), callback_data=f"extend:{a['id']}"),
        Btn(text="🗑 " + tr("delete"), callback_data=f"del:{a['id']}"),
    ])
    rows.append([
        Btn(text=("📍 " + tr("unpin") if a.get("pinned") else "📌 " + tr("pin")), callback_data=f"pin:{a['id']}"),
        Btn(text="❓ " + tr("nomail"), callback_data=f"nomail:{a['id']}"),
    ])
    return text, Kb(inline_keyboard=rows)


@router.message(Command("inbox"))
@router.message(F.text.in_(labels("k_inbox")))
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
@router.message(F.text.in_(labels("k_my")))
async def cmd_my(m: Message):
    lst = await db.list_addresses(m.from_user.id)
    if not lst:
        await m.answer(tr("none"))
        return
    text = f"📋 <b>{tr('my')}</b>\n\n" + "\n".join(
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
    await safe_edit(c, f"🗑 {tr('deleted')}: <code>{esc(a['address'])}</code>")
    await c.answer("Deleted")


@router.message(Command("delete"))
async def cmd_delete(m: Message, lang: str = "en"):
    a = await current_address(m.from_user.id)
    if not a:
        await m.answer(t(lang, "no_email"))
        return
    kb = Kb(inline_keyboard=[[
        Btn(text="🗑 " + tr("yes"), callback_data=f"del:{a['id']}"),
        Btn(text="❌ " + tr("cancel"), callback_data="delcancel"),
    ]])
    await m.answer(
        f"{tr('delq')}\n<code>{esc(a['address'])}</code>",
        reply_markup=kb,
    )


@router.callback_query(F.data == "delcancel")
async def cb_delcancel(c: CallbackQuery):
    await safe_edit(c, tr("cancelled"))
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
@router.message(F.text.in_(labels("k_prof")))
async def cmd_profile(m: Message):
    uid = m.from_user.id
    prem = await is_user_premium(uid)
    lim = limits.for_user(prem)
    tier, until = await get_plan(uid)
    u = await db.get_user(uid) or {}
    used = await db.daily_count(uid)
    if until > time.time():
        plan = f"💎 {TIER_NAME[tier]} ({ty('p_till', d=time.strftime('%d %b %Y', time.localtime(until)))})"
    elif prem:
        plan = "💎 Business (admin)"
    else:
        plan = "🆓 " + ty("p_free")
    daily = ty("p_unl") if lim.daily_mails is None else f"{used}/{lim.daily_mails}"
    if prem:
        new_addr, custom = ty("p_unl"), ty("p_unl")
    else:
        n, _ = await db.created_since(uid, time.time() - 86400)
        new_addr = f"{n}/{lim.daily_addresses} ({ty('p_24')})"
        custom = ty("p_avail") if not await custom_block(uid) else ty("p_used")
    await m.answer(
        f"👤 <b>{ty('p_title')}</b>\n\nID: <code>{uid}</code>\n{ty('p_plan')}: {plan}\n"
        f"{ty('p_act')}: {await db.count_active(uid)}/{lim.max_addresses}\n"
        f"{ty('p_new')}: {new_addr}\n{ty('p_custom')}: {custom}\n"
        f"{ty('p_mails')}: {daily}\n{ty('p_ref')}: {u.get('ref_count', 0)}"
        + ("" if prem else f"\n\n💎 {ty('p_up')}: /premium"),
        reply_markup=invite_kb(),
    )


@router.message(Command("invite"))
@router.message(F.text.in_(labels("k_inv")))
async def cmd_invite(m: Message):
    me = await m.bot.me()
    link = f"https://t.me/{me.username}?start=ref_{m.from_user.id}"
    reward = (
        ty("i_reward", d=config.REF_REWARD_DAYS, m=config.REF_MAX)
        if config.REF_REWARD_DAYS else ty("i_share")
    )
    await m.answer(f"🎁 <b>{ty('i_title')}</b>\n\n{reward}\n\n{tr('link')}\n{link}", reply_markup=invite_kb())
