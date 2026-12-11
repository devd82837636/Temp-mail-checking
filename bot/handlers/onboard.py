"""First-time tutorial and the "Mail not received?" help."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from ..i18n_x import tr
from ..limits import is_user_premium
from .user import owned_address, providers_kb, safe_edit

router = Router()

ICONS = ("👋", "📥", "⚙️")


def _step(i: int) -> str:
    return f"{ICONS[i]} {tr(f'ob{i + 1}')}"


def _kb(i: int) -> Kb:
    if i == 2:
        return Kb(inline_keyboard=[[Btn(text="📧 " + tr("create"), callback_data="ob:go")]])
    return Kb(inline_keyboard=[[
        Btn(text=tr("skip"), callback_data="ob:skip"),
        Btn(text=tr("next") + " ➡️", callback_data=f"ob:{i + 1}"),
    ]])


async def start_tutorial(m: Message):
    await m.answer(_step(0), reply_markup=_kb(0))


@router.callback_query(F.data.startswith("ob:"))
async def cb_tutorial(c: CallbackQuery):
    step = c.data[3:]
    if step == "skip":
        await safe_edit(c, "👍 " + tr("skipped"))
    elif step == "go":
        await safe_edit(c, "📧 " + tr("choose"), await providers_kb(await is_user_premium(c.from_user.id), ""))
    elif step in ("1", "2"):
        await safe_edit(c, _step(int(step)), _kb(int(step)))
    await c.answer()


@router.callback_query(F.data.startswith("nomail:"))
async def cb_nomail(c: CallbackQuery):
    a = await owned_address(c, int(c.data.split(":")[1]))
    if not a:
        return
    kb = await providers_kb(await is_user_premium(c.from_user.id), "")
    kb.inline_keyboard.append([
        Btn(text="🔄 " + tr("refresh"), callback_data=f"refresh:{a['id']}"),
        Btn(text="🗑 " + tr("delete"), callback_data=f"del:{a['id']}"),
    ])
    await safe_edit(
        c,
        f"❓ <b>{tr('nomail')}</b>\n\n{tr('help')}",
        kb,
    )
    await c.answer()
