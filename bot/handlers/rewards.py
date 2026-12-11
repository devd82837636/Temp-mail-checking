"""Referral leaderboard and daily check-in."""
import time

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from .. import config, db, dbx
from ..fmt import esc
from ..i18n_x import tr
from ..payments import grant_premium

router = Router()
IST = 19800


def _day(offset: int = 0) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + IST - offset * 86400))


async def top_text(bot, uid: int) -> str:
    skip = list(config.ADMIN_IDS) or [0]
    where = f"banned=0 AND ref_count>0 AND user_id NOT IN ({','.join('?' * len(skip))})"
    rows = await db._run(
        f"SELECT first_name, ref_count FROM users WHERE {where} ORDER BY ref_count DESC, user_id LIMIT 10",
        tuple(skip), "all",
    )
    me = await db.get_user(uid) or {}
    n = me.get("ref_count") or 0
    lines = [f"🏆 <b>{tr('top')}</b>", ""]
    for i, r in enumerate(rows, 1):
        medal = ("🥇", "🥈", "🥉")[i - 1] if i <= 3 else f"{i}."
        lines.append(f"{medal} {esc((r['first_name'] or 'User')[:3])}*** · {r['ref_count']}")
    if not rows:
        lines.append(tr("topnone"))
    if n and uid not in config.ADMIN_IDS:
        above = await db._run(
            f"SELECT COUNT(*) c FROM users WHERE {where} AND ref_count>?", (*skip, n), "one"
        )
        lines += ["", tr("rank", r=above["c"] + 1, n=n)]
    name = (await bot.me()).username
    lines += ["", tr("link"), f"https://t.me/{name}?start=ref_{uid}"]
    return "\n".join(lines)


async def check_in(uid: int) -> str:
    # created here so it also works after /restore of an older backup
    await db._run("CREATE TABLE IF NOT EXISTS checkins (user_id INTEGER PRIMARY KEY, day TEXT, streak INTEGER)")
    await db._run("INSERT OR IGNORE INTO checkins VALUES(?, '', 0)", (uid,))
    today = _day()
    changed = await db._run(  # one statement, so a double tap counts once
        "UPDATE checkins SET streak = CASE WHEN day=? THEN streak % 7 + 1 ELSE 1 END, day=? "
        "WHERE user_id=? AND day!=?",
        (_day(1), today, uid, today),
    )
    row = await db._run("SELECT streak FROM checkins WHERE user_id=?", (uid,), "one")
    n = row["streak"]
    text = f"📅 <b>{tr('ci')}</b>\n\n🔥 {tr('streak', n=n)}\n{'🟢' * n}{'⚪' * (7 - n)}"
    if not changed:
        return text + "\n\n" + tr("already")
    if n == 7:
        old = await db._run("SELECT until FROM premium WHERE user_id=?", (uid,), "one")
        await grant_premium(uid, 1)
        if not old or old["until"] <= time.time():  # a 1 day reward needs no "ending soon" reminder
            new = await db._run("SELECT until FROM premium WHERE user_id=?", (uid,), "one")
            for days in (1, 3):
                await dbx.set_setting(f"prem_rem:{uid}:{new['until']}:{days}", "1")
        text += "\n\n🎉 " + tr("reward")
    return text


@router.message(Command("top"))
async def cmd_top(m: Message):
    await m.answer(await top_text(m.bot, m.from_user.id))


@router.message(Command("checkin"))
async def cmd_checkin(m: Message):
    await m.answer(await check_in(m.from_user.id))


@router.callback_query(F.data.in_({"rw:top", "rw:ci"}))
async def cb_rewards(c: CallbackQuery):
    uid = c.from_user.id
    text = await top_text(c.bot, uid) if c.data == "rw:top" else await check_in(uid)
    await c.message.answer(text)
    await c.answer()


def invite_kb() -> Kb:
    return Kb(inline_keyboard=[[
        Btn(text="🏆 " + tr("topbtn"), callback_data="rw:top"),
        Btn(text="📅 " + tr("ci"), callback_data="rw:ci"),
    ]])
