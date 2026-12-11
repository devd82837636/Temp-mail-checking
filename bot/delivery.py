"""Stores an incoming mail and pushes it to the user on Telegram."""
import logging
import time

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import BufferedInputFile
from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup as Kb

from . import config, db, dbf
from .i18n_x import tr
from .handlers.sponsor import missing_for
from .fmt import mail_text, short
from .mail import manager
from .mail.base import Mail
from .mail.textutil import find_otp

try:
    from aiogram.types import CopyTextButton
except ImportError:  # very old aiogram
    CopyTextButton = None

log = logging.getLogger(__name__)


async def deliver(bot: Bot, addr: dict, mail: Mail, premium: bool) -> bool:
    uid = addr["user_id"]
    blocked = await dbf.is_blocked(uid, mail.sender)  # stored (so it is not fetched again) but never shown
    hidden = blocked or ((not premium) and await db.daily_count(uid) >= config.FREE_DAILY_MAILS)
    otp = find_otp(mail.subject, mail.body)
    mid = await db.insert_message(
        addr["id"], mail.uid, mail.sender[:200], mail.subject[:300],
        mail.body[:20000], mail.date[:100], otp, hidden,
    )
    if mid is None:  # already stored earlier
        return False
    if blocked:
        return False

    if not premium and await missing_for(bot, uid):
        return True  # the user left a required channel: keep the mail, but do not push it

    if hidden:
        if await db.mark_limit_notified(uid):
            try:
                await bot.send_message(
                    uid,
                    f"⚠️ Daily limit reached: the free plan shows {config.FREE_DAILY_MAILS} mails per day.\n"
                    "Mails that arrive now will NOT be shown. The counter resets daily at 5:30 AM IST.\n\n"
                    "💎 Get Premium (/premium) for unlimited mails.",
                )
            except Exception:
                pass
        return False

    await db.bump_daily(uid)
    text = mail_text(addr["address"], mail.sender, mail.subject, mail.date, otp, mail.body,
                     new=True, max_body=1200)
    if mail.attachments and not premium:
        text += f"\n\n📎 {len(mail.attachments)} attachment(s) - 🔒 Premium"
    if mail.links and not premium:
        text += "\n🔗 Verify-link buttons - 🔒 Premium"

    lang = (await db.get_user(uid) or {}).get("lang") or "en"
    rows = [
        [Btn(text="📖 " + tr("open", lang), callback_data=f"msg:{mid}")],
        [
            Btn(text="🚫 " + tr("block", lang), callback_data=f"blk:{mid}"),
            Btn(text="🗑 " + tr("deladdr", lang), callback_data=f"drop:{addr['id']}"),
        ],
    ]
    pref = await dbf.get_prefs(uid)
    ist_hour = time.gmtime(time.time() + 19800).tm_hour
    quiet = bool(pref["silent"] or (pref["quiet"] and (ist_hour >= 23 or ist_hour < 7)))
    copy_rows = []
    if otp and CopyTextButton:
        copy_rows = [[Btn(text=f"📋 Copy {otp}", copy_text=CopyTextButton(text=otp))]]
    link_rows = []
    if premium:
        for u in mail.links[:3]:
            link_rows.append([Btn(text="🔗 " + short(u.split("://", 1)[-1], 40), url=u)])
    try:
        try:
            await bot.send_message(uid, text, reply_markup=Kb(inline_keyboard=copy_rows + rows + link_rows),
                                   disable_notification=quiet)
        except TelegramBadRequest:  # a bad URL must never block the mail itself
            await bot.send_message(uid, text, reply_markup=Kb(inline_keyboard=rows), disable_notification=quiet)
        if premium:
            for name, data in mail.attachments:
                if data:
                    await bot.send_document(uid, BufferedInputFile(data, filename=name[:100]))
                else:
                    await bot.send_message(uid, f"📎 {name} (too large to forward)")
        if otp and pref["autodel"]:  # user asked: delete the address as soon as the OTP arrived
            await db.deactivate(addr["id"])
            await manager.delete_mailbox(addr)
            await bot.send_message(
                uid, f"🗑 <code>{addr['address']}</code> was deleted after your OTP (Settings → Auto-delete).",
                disable_notification=True,
            )
    except TelegramForbiddenError:  # user blocked the bot
        await db.deactivate(addr["id"])
    except Exception as e:
        log.warning("deliver failed: %s", e)
    return True
    
