"""Background jobs: fetch mails, expire addresses, back up the database."""
import asyncio
import logging
import sqlite3
import time

from aiogram import Bot
from aiogram.types import FSInputFile

from . import config, db
from .delivery import deliver
from .limits import is_user_premium
from .mail import imap_reader, manager
from .mail.base import Mailbox, MailError
from .mail.mimeparse import parse_mime

log = logging.getLogger(__name__)
IMAP_EVERY_TICKS = 3


async def poll_address(bot: Bot, a: dict, premium: bool) -> int:
    p = manager.PROVIDERS.get(a["provider"])
    if not p or p.kind != "pull":
        return 0
    known = await db.known_uids(a["id"])
    box = Mailbox(a["address"], a["provider"], a.get("secret") or "")
    n = 0
    try:
        mails = await p.fetch(box, known, premium)
    except MailError as e:
        if "session expired" in str(e):
            await _drop_dead(bot, a)
        raise
    for m in mails:
        if await deliver(bot, a, m, premium):
            n += 1
    return n


async def _drop_dead(bot: Bot, a: dict):
    """The provider closed this inbox: it can never receive again, so tell the user."""
    changed = await db._run(
        "UPDATE addresses SET active=0, ended=? WHERE id=? AND active=1", (int(time.time()), a["id"])
    )
    if changed:
        try:
            await bot.send_message(
                a["user_id"],
                f"⌛ <code>{a['address']}</code> was closed by the mail service. Create a new one with /new.",
            )
        except Exception:
            pass


async def _poll_pull(bot: Bot, tick: int, sem: asyncio.Semaphore):
    rows = await db.active_by_providers(manager.PULL_KEYS)
    cache = {}

    async def one(a):
        uid = a["user_id"]
        if uid not in cache:
            cache[uid] = await is_user_premium(uid)
        prem = cache[uid]
        if not prem and tick % 3:  # free users: every 3rd tick
            return
        async with sem:
            try:
                await poll_address(bot, a, prem)
            except Exception as e:
                log.debug("poll %s failed: %s", a["address"], e)

    await asyncio.gather(*(one(a) for a in rows))


async def poll_imap(bot: Bot, key: str):
    acc = config.ALIAS_ACCOUNTS.get(key)
    if not acc or not await db.count_active_provider(key):
        return
    try:
        raws = await imap_reader.fetch_unseen(acc["host"], acc["user"], acc["password"])
    except Exception as e:
        log.warning("IMAP %s failed: %s", key, e)
        return
    for raw in raws:
        mail = parse_mime(raw)
        for rcpt in mail.recipients:
            for a in await db.find_active_by_address(rcpt):
                if a["provider"] == key:
                    await deliver(bot, a, mail, await is_user_premium(a["user_id"]))


_warned: set = set()


async def warn_expiring(bot: Bot):
    """Tell the user 5 minutes before an address expires (once per address), with an Extend button."""
    from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb

    for a in await db.expiring_addresses(time.time(), 300):
        if a["id"] in _warned or (a.get("pinned") and await is_user_premium(a["user_id"])):
            continue
        _warned.add(a["id"])
        if len(_warned) > 5000:
            _warned.clear()
        try:
            await bot.send_message(
                a["user_id"],
                f"⏳ <code>{a['address']}</code> expires in about 5 minutes.",
                reply_markup=Kb(inline_keyboard=[[Btn(text="⏱ Extend", callback_data=f"extend:{a['id']}")]]),
            )
        except Exception:
            pass


async def expire_old(bot: Bot):
    for a in await db.expired_addresses(time.time()):
        if a.get("pinned") and await is_user_premium(a["user_id"]):
            continue  # pinned by a Premium user: never expires (until the premium ends)
        await db.deactivate(a["id"])
        await manager.delete_mailbox(a)
        try:
            await bot.send_message(
                a["user_id"], f"⌛ Your temp email <code>{a['address']}</code> has expired."
            )
        except Exception:
            pass
    await db.purge_old(time.time() - 7 * 86400)


def _backup_sync(dst):
    src = sqlite3.connect(config.DB_PATH)
    out = sqlite3.connect(dst)
    try:
        src.backup(out)
    finally:
        out.close()
        src.close()


async def send_backup(bot: Bot, chat_id: int):
    dst = config.DB_PATH + ".bak"
    await asyncio.to_thread(_backup_sync, dst)
    await bot.send_document(
        chat_id,
        FSInputFile(dst, filename=f"backup-{time.strftime('%Y%m%d-%H%M')}.db"),
        caption="🗄 Database backup.\nAfter a redeploy: reply to this file with /restore",
    )


async def backup_loop(bot: Bot):
    if not config.ADMIN_IDS or config.BACKUP_HOURS <= 0:
        return
    while True:
        await asyncio.sleep(config.BACKUP_HOURS * 3600)
        try:
            await send_backup(bot, config.ADMIN_IDS[0])
        except Exception as e:
            log.warning("backup failed: %s", e)


async def run(bot: Bot):
    sem = asyncio.Semaphore(8)
    tick = 0
    while True:
        started = time.time()
        try:
            await _poll_pull(bot, tick, sem)
            if tick % IMAP_EVERY_TICKS == 0:
                for key in config.ALIAS_ACCOUNTS:
                    await poll_imap(bot, key)
            if tick % 12 == 0:
                await warn_expiring(bot)
                await expire_old(bot)
        except Exception:
            log.exception("poll loop error")
        tick += 1
        await asyncio.sleep(max(1.0, config.POLL_TICK - (time.time() - started)))
        
