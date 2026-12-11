"""Extra tables for the newer features: blocked senders, prefs, coupons, scheduled broadcasts, pins."""
import re
import sqlite3
import time
from email.utils import parseaddr

import aiosqlite

from . import config
from .db import _run as _raw

PREF_FIELDS = ("silent", "quiet", "autodel", "summary")
PREF_DEFAULTS = {"silent": 0, "quiet": 0, "autodel": 0, "summary": 1}


async def _run(sql, args=(), mode="count"):
    """Like db._run, but creates the new tables if the database file was replaced by an older backup."""
    try:
        return await _raw(sql, args, mode)
    except sqlite3.OperationalError as e:
        if "no such table" in str(e) or "no such column" in str(e):
            await init()
            return await _raw(sql, args, mode)
        raise


async def init():
    async with aiosqlite.connect(config.DB_PATH, timeout=30) as conn:
        await conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS blocked (
              user_id INTEGER, pattern TEXT, PRIMARY KEY (user_id, pattern));
            CREATE TABLE IF NOT EXISTS prefs (
              user_id INTEGER PRIMARY KEY, silent INTEGER DEFAULT 0, quiet INTEGER DEFAULT 0,
              autodel INTEGER DEFAULT 0, summary INTEGER DEFAULT 1);
            CREATE TABLE IF NOT EXISTS coupons (
              code TEXT PRIMARY KEY, days INTEGER, uses_left INTEGER, created INTEGER);
            CREATE TABLE IF NOT EXISTS coupon_uses (
              code TEXT, user_id INTEGER, at INTEGER, PRIMARY KEY (code, user_id));
            CREATE TABLE IF NOT EXISTS sched (
              id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER, text TEXT, done INTEGER DEFAULT 0);
            """
        )
        try:  # upgrade older databases
            await conn.execute("ALTER TABLE addresses ADD COLUMN pinned INTEGER DEFAULT 0")
        except Exception:
            pass
        await conn.commit()


# ---------------- prefs ----------------
async def get_prefs(uid) -> dict:
    r = await _run("SELECT * FROM prefs WHERE user_id=?", (uid,), "one")
    out = dict(PREF_DEFAULTS)
    if r:
        for k in PREF_FIELDS:
            if r.get(k) is not None:
                out[k] = r[k]
    return out


async def toggle_pref(uid, field) -> dict:
    if field not in PREF_FIELDS:
        return await get_prefs(uid)
    await _run("INSERT OR IGNORE INTO prefs(user_id) VALUES(?)", (uid,))
    await _run(f"UPDATE prefs SET {field} = 1 - COALESCE({field}, 0) WHERE user_id=?", (uid,))
    return await get_prefs(uid)


async def summary_users() -> set:
    """Users who switched the daily summary OFF."""
    rows = await _run("SELECT user_id FROM prefs WHERE summary=0", (), "all")
    return {r["user_id"] for r in rows}


# ---------------- blocked senders ----------------
_PATTERN = re.compile(r"^(?:[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}|[a-z0-9.\-]+\.[a-z]{2,})$")


def clean_pattern(s: str) -> str:
    s = (s or "").strip().lower().lstrip("@")
    return s if _PATTERN.fullmatch(s) else ""


async def add_block(uid, pattern) -> bool:
    n = await _run("SELECT COUNT(*) c FROM blocked WHERE user_id=?", (uid,), "one")
    if n["c"] >= 50:
        return False
    await _run("INSERT OR IGNORE INTO blocked(user_id, pattern) VALUES(?,?)", (uid, pattern))
    return True


async def del_block(uid, pattern) -> bool:
    return bool(await _run("DELETE FROM blocked WHERE user_id=? AND pattern=?", (uid, pattern)))


async def list_blocks(uid):
    rows = await _run("SELECT pattern FROM blocked WHERE user_id=? ORDER BY pattern", (uid,), "all")
    return [r["pattern"] for r in rows]


def sender_address(sender: str) -> str:
    return (parseaddr(sender or "")[1] or "").lower()


async def is_blocked(uid, sender) -> bool:
    addr = sender_address(sender)
    if not addr:
        return False
    for p in await list_blocks(uid):
        if "@" in p:
            if addr == p:
                return True
        elif addr.endswith("@" + p) or addr.endswith("." + p):
            return True
    return False


# ---------------- pins ----------------
async def toggle_pin(aid) -> int:
    await _run("UPDATE addresses SET pinned = 1 - COALESCE(pinned, 0) WHERE id=?", (aid,))
    r = await _run("SELECT pinned FROM addresses WHERE id=?", (aid,), "one")
    return int(r["pinned"] or 0) if r else 0


async def unpin(aid):
    await _run("UPDATE addresses SET pinned=0 WHERE id=?", (aid,))


# ---------------- search / export ----------------
def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


async def search_messages(uid, q, limit=10):
    like = _like(q)
    return await _run(
        "SELECT m.id, m.sender, m.subject, m.date FROM messages m JOIN addresses a ON a.id=m.addr_id "
        "WHERE a.user_id=? AND m.hidden=0 AND (m.subject LIKE ? ESCAPE '\\' OR m.sender LIKE ? ESCAPE '\\' "
        "OR m.body LIKE ? ESCAPE '\\') ORDER BY m.id DESC LIMIT ?",
        (uid, like, like, like, limit),
        "all",
    )


async def export_user(uid) -> dict:
    user = await _run("SELECT * FROM users WHERE user_id=?", (uid,), "one") or {}
    addrs = await _run(
        "SELECT id, address, provider, created, expires, active, extended, pinned FROM addresses WHERE user_id=?",
        (uid,), "all",
    )
    msgs = await _run(
        "SELECT m.id, a.address AS to_address, m.sender, m.subject, m.date, m.otp, substr(m.body, 1, 5000) AS body "
        "FROM messages m JOIN addresses a ON a.id=m.addr_id WHERE a.user_id=? ORDER BY m.id DESC LIMIT 500",
        (uid,), "all",
    )
    return {
        "exported_at": int(time.time()),
        "user": {k: user.get(k) for k in ("user_id", "username", "first_name", "joined", "lang", "ref_count")},
        "preferences": await get_prefs(uid),
        "blocked_senders": await list_blocks(uid),
        "addresses": addrs,
        "messages": msgs,
    }


# ---------------- coupons ----------------
async def add_coupon(code, days, uses):
    await _run(
        "INSERT OR REPLACE INTO coupons(code, days, uses_left, created) VALUES(?,?,?,?)",
        (code, int(days), int(uses), int(time.time())),
    )


async def del_coupon(code) -> bool:
    return bool(await _run("DELETE FROM coupons WHERE code=?", (code,)))


async def list_coupons():
    return await _run("SELECT * FROM coupons ORDER BY created DESC LIMIT 30", (), "all")


async def redeem(code, uid):
    """Returns (days, '') on success or (0, reason)."""
    c = await _run("SELECT * FROM coupons WHERE code=?", (code,), "one")
    if not c or c["uses_left"] <= 0:
        return 0, "invalid"
    if not await _run("INSERT OR IGNORE INTO coupon_uses(code, user_id, at) VALUES(?,?,?)", (code, uid, int(time.time()))):
        return 0, "used"
    if not await _run("UPDATE coupons SET uses_left = uses_left - 1 WHERE code=? AND uses_left > 0", (code,)):
        await _run("DELETE FROM coupon_uses WHERE code=? AND user_id=?", (code, uid))
        return 0, "invalid"
    return c["days"], ""


# ---------------- scheduled broadcasts ----------------
async def add_sched(at, text) -> int:
    return await _run("INSERT INTO sched(at, text) VALUES(?,?)", (int(at), text), "id")


async def list_sched():
    return await _run("SELECT * FROM sched WHERE done=0 ORDER BY at", (), "all")


async def del_sched(sid) -> bool:
    return bool(await _run("DELETE FROM sched WHERE id=? AND done=0", (sid,)))


async def due_sched(now):
    return await _run("SELECT * FROM sched WHERE done=0 AND at<=?", (int(now),), "all")


async def mark_sched_done(sid) -> bool:
    return bool(await _run("UPDATE sched SET done=1 WHERE id=? AND done=0", (sid,)))


# ---------------- daily jobs ----------------
async def mail_counts_since(ts):
    return await _run(
        "SELECT a.user_id AS user_id, COUNT(*) AS c FROM messages m JOIN addresses a ON a.id=m.addr_id "
        "WHERE m.created>? AND m.hidden=0 GROUP BY a.user_id",
        (int(ts),), "all",
    )


async def report_numbers(ts) -> dict:
    one = lambda sql, a=(): _run(sql, a, "one")  # noqa: E731
    return {
        "new_users": (await one("SELECT COUNT(*) c FROM users WHERE joined>?", (int(ts),)))["c"],
        "mails": (await one("SELECT COUNT(*) c FROM messages WHERE created>?", (int(ts),)))["c"],
        "new_addr": (await one("SELECT COUNT(*) c FROM addresses WHERE created>?", (int(ts),)))["c"],
        "active_addr": (await one("SELECT COUNT(*) c FROM addresses WHERE active=1"))["c"],
        "users": (await one("SELECT COUNT(*) c FROM users"))["c"],
    }
