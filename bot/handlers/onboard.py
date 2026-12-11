"""First-time tutorial and the "Mail not received?" help."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from ..limits import is_user_premium
from .user import owned_address, providers_kb, safe_edit

router = Router()

STEPS = (
    "👋 <b>Step 1/3: Get an email</b>\n\nTap <b>📧 New Email</b> and pick ⚡ Auto. Your temporary address is ready in seconds.",
    "📥 <b>Step 2/3: Receive your code</b>\n\nPaste that address on any website. Mails and OTPs arrive right here in the chat.",
    "⚙️ <b>Step 3/3: More tools</b>\n\n/settings: silent mode, quiet hours\n/search: find old mails\n/premium: more addresses, longer expiry",
)


def _kb(i: int) -> Kb:
    if i == len(STEPS) - 1:
        return Kb(inline_keyboard=[[Btn(text="📧 Create my email", callback_data="ob:go")]])
    return Kb(inline_keyboard=[[
        Btn(text="Skip", callback_data="ob:skip"),
        Btn(text="Next ➡️", callback_data=f"ob:{i + 1}"),
    ]])


async def start_tutorial(m: Message):
    await m.answer(STEPS[0], reply_markup=_kb(0))


@router.callback_query(F.data.startswith("ob:"))
async def cb_tutorial(c: CallbackQuery):
    step = c.data[3:]
    if step == "skip":
        await safe_edit(c, "👍 Skipped. Tap <b>📧 New Email</b> whenever you are ready.")
    elif step == "go":
        await safe_edit(c, "📧 Choose a mail service:", await providers_kb(await is_user_premium(c.from_user.id), ""))
    elif step in ("1", "2"):
        await safe_edit(c, STEPS[int(step)], _kb(int(step)))
    await c.answer()


@router.callback_query(F.data.startswith("nomail:"))
async def cb_nomail(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    kb = await providers_kb(await is_user_premium(c.from_user.id), "")
    kb.inline_keyboard.append([
        Btn(text="🔄 Refresh inbox", callback_data=f"refresh:{a['id']}"),
        Btn(text="🗑 Delete this one", callback_data=f"del:{a['id']}"),
    ])
    await safe_edit(
        c,
        "❓ <b>Mail not received?</b>\n\n"
        "1. Wait a minute, then refresh.\n"
        "2. Press \"Resend code\" on the website.\n"
        "3. Some sites block temp domains: pick another service below.\n\n"
        "At your address limit? Delete this one first.",
        kb,
    )
    await c.answer()
