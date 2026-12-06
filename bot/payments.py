"""Premium payments: Telegram Stars (automatic) + UPI (admin approves)."""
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
    "week":  {"label": "7 Days",   "days": 7,   "upi": 29,  "stars": 60},
    "month": {"label": "30 Days",  "days": 30,  "upi": 79,  "stars": 160},
    "year":  {"label": "365 Days", "days": 365, "upi": 599, "stars": 1200},
}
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
            """CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, plan TEXT, method TEXT, amount INTEGER,
                utr TEXT, status TEXT, created INTEGER)"""
        )
        await db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_utr ON payments(utr) WHERE utr IS NOT NULL"
        )
        await db.commit()


async def is_premium(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT until FROM premium WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
    return bool(row and row[0] > time.time())


async def premium_until(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT until FROM premium WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
    return row[0] if row else 0


async def grant_premium(user_id: int, days: int):
    """Adds days on top of any remaining premium time."""
    start = max(int(time.time()), await premium_until(user_id))
    until = start + days * 86400
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO premium(user_id, until) VALUES(?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET until=excluded.until",
            (user_id, until),
        )
        await db.commit()
    return until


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


async def _set_status(pid: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE payments SET status=? WHERE id=?", (status, pid))
        await db.commit()


def _fmt(ts: int) -> str:
    return time.strftime("%d %b %Y", time.localtime(ts))


# ---------------- PLAN MENU ----------------
@router.message(Command("premium"))
async def cmd_premium(m: Message):
    await _show_plans(m)


@router.callback_query(F.data == "buy_premium")
async def cb_premium(c: CallbackQuery):
    await _show_plans(c.message)
    await c.answer()


async def _show_plans(m: Message):
    rows = []
    text = "💎 <b>Premium Plans</b>\nUnlimited addresses, Gmail/Outlook aliases, long expiry, no ads.\n\n"
    for key, p in PLANS.items():
        text += f"• {p['label']}: ₹{p['upi']} (UPI) / ⭐{p['stars']} (Stars)\n"
        rows.append([InlineKeyboardButton(text=f"{p['label']}", callback_data=f"plan:{key}")])
    until = await premium_until(m.chat.id)
    if until > time.time():
        text += f"\n✅ Your premium is active till {_fmt(until)}"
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
        title=f"Premium - {p['label']}",
        description="Unlimited temp mail, Gmail/Outlook aliases, no limits.",
        payload=f"premium:{key}",
        currency="XTR",
        prices=[LabeledPrice(label=f"Premium {p['label']}", amount=p["stars"])],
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
    until = await grant_premium(m.from_user.id, p["days"])
    await _new_payment(m.from_user.id, key, "stars", sp.total_amount, "approved")
    await m.answer(f"🎉 Premium activated till {_fmt(until)}. Thank you!")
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
    if action == "ok":
        until = await grant_premium(user_id, p["days"])
        await _set_status(int(pid), "approved")
        await bot.send_message(user_id, f"🎉 Payment verified! Premium active till {_fmt(until)}.")
        await c.message.edit_caption(caption=c.message.caption + "\n\n✅ APPROVED", parse_mode="HTML")
    else:
        await _set_status(int(pid), "rejected")
        await bot.send_message(user_id, "❌ Payment could not be verified. Contact support with a proper screenshot.")
        await c.message.edit_caption(caption=c.message.caption + "\n\n❌ REJECTED", parse_mode="HTML")
    await c.answer("Done")


# Manual grant for you: /give <user_id> <days>
@router.message(Command("give"))
async def cmd_give(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        return
    try:
        _, uid, days = m.text.split()
        until = await grant_premium(int(uid), int(days))
        await m.answer(f"Done. Premium till {_fmt(until)}")
    except Exception:
        await m.answer("Usage: /give &lt;user_id&gt; &lt;days&gt;")
