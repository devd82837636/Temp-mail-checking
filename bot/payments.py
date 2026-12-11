"""Premium payments: Telegram Stars (automatic) + UPI (admin approves).

Plans: Basic (7/30/365 days), Pro (30 days), Business (30 days)."""
import io
import re
import time
from urllib.parse import quote

import aiosqlite
import qrcode
from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

# ---------------- CONFIG ----------------
from . import config

DB_PATH = config.DB_PATH
ADMIN_IDS = config.ADMIN_IDS
UPI_ID = config.UPI_ID
UPI_NAME = config.UPI_NAME

# UPI price is lower, Stars price is higher (Stars cost more + store fees)
PLANS = {
    "week":  {"label": "7 Days",   "btn": "7 Days",   "days": 7,   "upi": 29,  "stars": 60,   "tier": "basic"},
    "month": {"label": "30 Days",  "btn": "30 Days",  "days": 30,  "upi": 79,  "stars": 160,  "tier": "basic"},
    "year":  {"label": "365 Days", "btn": "365 Days", "days": 365, "upi": 599, "stars": 1200, "tier": "basic"},
    "pro":   {"label": "Pro Premium (30 days)", "btn": "🚀 Pro Premium", "days": 30,
              "upi": 199, "stars": 300, "tier": "pro"},
    "business": {"label": "Business (30 days)", "btn": "🏢 Business", "days": 30,
                 "upi": 499, "stars": 750, "tier": "business"},
}
TIER_RANK = {"basic": 1, "pro": 2, "business": 3}
TIER_NAME = {"basic": "Basic Premium", "pro": "Pro Premium", "business": "Business"}
# -----------------------------------------------------

router = Router()


class UpiFlow(StatesGroup):
    waiting_screenshot = State()


# ---------------- DB ----------------
async def init_payments_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "CREATE TABLE IF NOT EXISTS premium (user_id INTEGER PRIMARY KEY, until INTEGER)"
        )
        await db.execute(
            "CREATE TABLE IF NOT EXISTS tier_until ("
            "user_id INTEGER, tier TEXT, until INTEGER, PRIMARY KEY (user_id, tier))"
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, plan TEXT, method TEXT, amount INTEGER,
                utr TEXT, status TEXT, created INTEGER)"""
        )
        await db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_utr ON payments(utr) WHERE utr IS NOT NULL"
        )
        await db.commit()


async def premium_until(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT until FROM premium WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
    return row[0] if row else 0


async def is_premium(user_id: int) -> bool:
    return await premium_until(user_id) > time.time()


async def get_plan(user_id: int):
    """(tier, until) of the best active plan, or (None, 0)."""
    now = time.time()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT tier, until FROM tier_until WHERE user_id=? AND until>?", (user_id, now)
        )
        active = {r[0]: r[1] for r in await cur.fetchall()}
    for tier in ("business", "pro"):
        if tier in active:
            return tier, active[tier]
    until = await premium_until(user_id)
    return ("basic", until) if until > now else (None, 0)


async def grant_premium(user_id: int, days: int, tier: str = "basic"):
    """Adds days. Pro/Business keep their own expiry (so a cheap plan can't be stacked into them).
    Every paid tier also includes the Basic features. Returns the end date of the plan bought."""
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        shown = None
        if tier in ("pro", "business"):
            cur = await db.execute(
                "SELECT until FROM tier_until WHERE user_id=? AND tier=?", (user_id, tier)
            )
            row = await cur.fetchone()
            shown = max(now, row[0] if row else 0) + days * 86400
            await db.execute(
                "INSERT INTO tier_until(user_id, tier, until) VALUES(?,?,?) "
                "ON CONFLICT(user_id, tier) DO UPDATE SET until=excluded.until",
                (user_id, tier, shown),
            )
        cur = await db.execute("SELECT until FROM premium WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        old = row[0] if row else 0
        until = max(now, old) + days * 86400 if tier == "basic" else max(old, shown)
        await db.execute(
            "INSERT INTO premium(user_id, until) VALUES(?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET until=excluded.until",
            (user_id, until),
        )
        await db.commit()
    return shown or until


async def _new_payment(user_id, plan, method, amount, status, utr=None) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO payments(user_id, plan, method, amount, utr, status, created) "
            "VALUES(?,?,?,?,?,?,?)",
            (user_id, plan, method, amount, utr, status, int(time.time())),
        )
        await db.commit()
        return cur.lastrowid


async def _get_payment(pid: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT id, user_id, plan, status FROM payments WHERE id=?", (pid,)
        )
        return await cur.fetchone()


async def _claim(pid: int, status: str) -> bool:
    """Moves a payment out of 'pending' exactly once, even if two admins tap together."""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("UPDATE payments SET status=? WHERE id=? AND status='pending'", (status, pid))
        await db.commit()
        return cur.rowcount == 1


def _fmt(ts: int) -> str:
    return time.strftime("%d %b %Y", time.localtime(ts))


# ---------------- PLAN MENU ----------------
def _plans_text() -> str:
    pro, biz = PLANS["pro"], PLANS["business"]
    lines = [
        "💎 <b>Basic Premium Plans</b>",
        "Unlimited addresses, Unlimited mailboxes, attachments, Gmail/Outlook aliases, long expiry, no ads.",
    ]
    for key in ("week", "month", "year"):
        p = PLANS[key]
        lines.append(f"• {p['label']}: ₹{p['upi']} (UPI) / ⭐{p['stars']} (Stars)")
    lines += [
        "",
        f"🚀 <b>Pro Premium</b> - ₹{pro['upi']}/mo (UPI) / ⭐{pro['stars']}",
        "Basic + API access (6,000 calls/month, 200/day) + Custom domain",
        "",
        f"🏢 <b>Business</b> - ₹{biz['upi']}/mo (UPI) / ⭐{biz['stars']}",
        "Pro + High-volume API (1,000 calls/day) + Priority support (/support) + Higher rate limits",
    ]
    return "\n".join(lines)


@router.message(Command("premium"))
async def cmd_premium(m: Message):
    await _show_plans(m)


@router.callback_query(F.data == "buy_premium")
async def cb_premium(c: CallbackQuery):
    await _show_plans(c.message)
    await c.answer()


async def _show_plans(m: Message):
    text = _plans_text()
    rows = [[InlineKeyboardButton(text=p["btn"], callback_data=f"plan:{key}")] for key, p in PLANS.items()]
    tier, until = await get_plan(m.chat.id)
    if tier:
        text += f"\n\n✅ Your plan: {TIER_NAME[tier]} - active till {_fmt(until)}"
    await m.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")


@router.callback_query(F.data.startswith("plan:"))
async def cb_plan(c: CallbackQuery):
    key = c.data.split(":")[1]
    p = PLANS[key]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"⭐ Pay {p['stars']} Stars (instant)", callback_data=f"stars:{key}")],
            [InlineKeyboardButton(text=f"🇮🇳 Pay ₹{p['upi']} via UPI (cheaper)", callback_data=f"upi:{key}")],
        ]
    )
    await c.message.answer(f"<b>{p['label']}</b> - choose payment method:", reply_markup=kb, parse_mode="HTML")
    await c.answer()


# ---------------- STARS (automatic) ----------------
@router.callback_query(F.data.startswith("stars:"))
async def cb_stars(c: CallbackQuery):
    key = c.data.split(":")[1]
    p = PLANS[key]
    await c.message.answer_invoice(
        title=f"{TIER_NAME[p['tier']]} - {p['label']}"[:32],
        description=f"{TIER_NAME[p['tier']]} for the temp mail bot ({p['label']}).",
        payload=f"premium:{key}",
        currency="XTR",
        prices=[LabeledPrice(label=f"{TIER_NAME[p['tier']]} {p['label']}"[:60], amount=p["stars"])],
        provider_token="",
    )
    await c.answer()


@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    await q.answer(ok=True)


@router.message(F.successful_payment)
async def stars_paid(m: Message):
    sp = m.successful_payment
    key = sp.invoice_payload.split(":")[1]
    p = PLANS[key]
    until = await grant_premium(m.from_user.id, p["days"], p["tier"])
    await _new_payment(m.from_user.id, key, "stars", sp.total_amount, "approved")
    await m.answer(f"🎉 {TIER_NAME[p['tier']]} activated till {_fmt(until)}. Thank you!")
    for a in ADMIN_IDS:
        try:
            await m.bot.send_message(
                a,
                f"⭐ Stars payment\nUser: {m.from_user.id}\nPlan: {p['label']}\n"
                f"Stars: {sp.total_amount}\nCharge ID: <code>{sp.telegram_payment_charge_id}</code>",
                parse_mode="HTML",
            )
        except Exception:
            pass


@router.message(Command("refund"))
async def cmd_refund(m: Message, bot: Bot):
    if m.from_user.id not in ADMIN_IDS:
        return
    try:
        _, uid, charge = m.text.split()
        await bot.refund_star_payment(user_id=int(uid), telegram_payment_charge_id=charge)
        await m.answer("Refunded.")
    except Exception:
        await m.answer("Usage: /refund &lt;user_id&gt; &lt;charge_id&gt;")


# ---------------- UPI (admin approves) ----------------
@router.callback_query(F.data.startswith("upi:"))
async def cb_upi(c: CallbackQuery, state: FSMContext):
    key = c.data.split(":")[1]
    p = PLANS[key]
    await state.set_state(UpiFlow.waiting_screenshot)
    await state.update_data(plan=key)

    link = f"upi://pay?pa={UPI_ID}&pn={quote(UPI_NAME)}&am={p['upi']}&cu=INR&tn=Premium"
    img = qrcode.make(link)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    await c.message.answer_photo(
        BufferedInputFile(buf.getvalue(), filename="upi.png"),
        caption=(
            f"<b>Pay ₹{p['upi']}</b> for {p['label']}\n\n"
            f"UPI ID: <code>{UPI_ID}</code>\n\n"
            "1. Scan QR or pay to the UPI ID\n"
            "2. Send the <b>payment screenshot</b> here\n"
            "   (put the 12-digit UTR in the caption if you can)\n\n"
            "Send /cancel to stop."
        ),
        parse_mode="HTML",
    )
    await c.answer()


@router.message(Command("cancel"))
async def cmd_cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Cancelled.")


@router.message(UpiFlow.waiting_screenshot, F.photo)
async def upi_screenshot(m: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    key = data["plan"]
    p = PLANS[key]

    utr = None
    found = re.search(r"\b\d{12}\b", m.caption or "")
    if found:
        utr = found.group(0)

    try:
        pid = await _new_payment(m.from_user.id, key, "upi", p["upi"], "pending", utr)
    except aiosqlite.IntegrityError:
        await m.answer("❌ This UTR was already used. Contact support if this is a mistake.")
        return

    await state.clear()
    await m.answer("✅ Received. Admin will verify and activate your premium soon.")

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="✅ Approve", callback_data=f"ok:{pid}"),
            InlineKeyboardButton(text="❌ Reject", callback_data=f"no:{pid}"),
        ]]
    )
    cap = (
        f"💳 UPI payment #{pid}\nUser: <a href='tg://user?id={m.from_user.id}'>{m.from_user.id}</a>\n"
        f"Plan: {p['label']}\nAmount: ₹{p['upi']}\nUTR: {utr or 'not given'}"
    )
    for a in ADMIN_IDS:
        try:
            await bot.send_photo(a, m.photo[-1].file_id, caption=cap, reply_markup=kb, parse_mode="HTML")
        except Exception:
            pass


@router.message(UpiFlow.waiting_screenshot)
async def upi_wrong(m: Message):
    await m.answer("Please send the payment screenshot as a photo, or /cancel.")


@router.callback_query(F.data.startswith(("ok:", "no:")))
async def admin_decide(c: CallbackQuery, bot: Bot):
    if c.from_user.id not in ADMIN_IDS:
        await c.answer("Not allowed", show_alert=True)
        return
    action, pid = c.data.split(":")
    row = await _get_payment(int(pid))
    if not row or row[3] != "pending":
        await c.answer("Already handled.", show_alert=True)
        return
    _, user_id, key, _ = row
    p = PLANS[key]
    if not await _claim(int(pid), "approved" if action == "ok" else "rejected"):
        await c.answer("Already handled.", show_alert=True)
        return
    if action == "ok":
        until = await grant_premium(user_id, p["days"], p["tier"])
        await bot.send_message(
            user_id, f"🎉 Payment verified! {TIER_NAME[p['tier']]} active till {_fmt(until)}."
        )
        await c.message.edit_caption(caption=c.message.caption + "\n\n✅ APPROVED", parse_mode="HTML")
    else:
        await bot.send_message(user_id, "❌ Payment could not be verified. Contact support with a proper screenshot.")
        await c.message.edit_caption(caption=c.message.caption + "\n\n❌ REJECTED", parse_mode="HTML")
    await c.answer("Done")


# Manual grant for you: /give user_id days [basic|pro|business]
@router.message(Command("give"))
async def cmd_give(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        return
    try:
        parts = m.text.split()
        uid, days = int(parts[1]), int(parts[2])
        tier = parts[3].lower() if len(parts) > 3 else "basic"
        if tier not in TIER_RANK:
            raise ValueError
        until = await grant_premium(uid, days, tier)
        await m.answer(f"Done. {TIER_NAME[tier]} till {_fmt(until)}")
    except Exception:
        await m.answer("Usage: /give &lt;user_id&gt; &lt;days&gt; [basic|pro|business]")
