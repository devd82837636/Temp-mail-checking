"""SQLite storage (aiosqlite). One short connection per call - simple and safe."""
import os
import time

import aiosqlite

from . import config

IntegrityError = aiosqlite.IntegrityError

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, joined INTEGER,
  banned INTEGER DEFAULT 0, current_addr INTEGER,
  daily_date TEXT, daily_count INTEGER DEFAULT 0, limit_notified TEXT,
  ref_by INTEGER, ref_count INTEGER DEFAULT 0, custom_used INTEGER
);
CREATE TABLE IF NOT EXISTS addresses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, address TEXT, provider TEXT,
  secret TEXT, created INTEGER, expires INTEGER, active INTEGER DEFAULT 1,
  extended INTEGER DEFAULT 0, ended INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_addr ON addresses(address) WHERE active=1;
CREATE INDEX IF NOT EXISTS ix_addr_user ON addresses(user_id, active);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, addr_id INTEGER, uid TEXT, sender TEXT,
  subject TEXT, body TEXT, date TEXT, otp TEXT, created INTEGER, hidden INTEGER DEFAULT 0,
  UNIQUE(addr_id, uid)
);
CREATE INDEX IF NOT EXISTS ix_msg_addr ON messages(addr_id, id);
"""


def today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


async def _run(sql, args=(), mode="count"):
    async with aiosqlite.connect(config.DB_PATH, timeout=30) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(sql, args)
        if mode == "one":
            r = await cur.fetchone()
            return dict(r) if r else None
        if mode == "all":
            return [dict(r) for r in await cur.fetchall()]
        await db.commit()
        return cur.lastrowid if mode == "id" else cur.rowcount


async def init():
    os.makedirs(os.path.dirname(config.DB_PATH) or ".", exist_ok=True)
    async with aiosqlite.connect(config.DB_PATH, timeout=30) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.executescript(SCHEMA)
        try:  # upgrade older databases
            await db.execute("ALTER TABLE users ADD COLUMN custom_used INTEGER")
        except Exception:
            pass
        await db.commit()


# ---------------- users ----------------
async def ensure_user(user) -> bool:
    """Insert user if new (returns True) and refresh name fields."""
    n = await _run(
        "INSERT OR IGNORE INTO users(user_id, username, first_name, joined) VALUES(?,?,?,?)",
        (user.id, user.username, user.first_name, int(time.time())),
    )
    if not n:
        await _run(
            "UPDATE users SET username=?, first_name=? WHERE user_id=?",
            (user.username, user.first_name, user.id),
        )
    return bool(n)


async def get_user(uid):
    return await _run("SELECT * FROM users WHERE user_id=?", (uid,), "one")


async def set_ban(uid, flag: bool):
    return await _run("UPDATE users SET banned=? WHERE user_id=?", (1 if flag else 0, uid))


async def set_current(uid, addr_id):
    await _run("UPDATE users SET current_addr=? WHERE user_id=?", (addr_id, uid))


async def all_user_ids():
    rows = await _run("SELECT user_id FROM users WHERE banned=0", (), "all")
    return [r["user_id"] for r in rows]


async def add_referral(new_uid, ref_uid) -> bool:
    ref = await get_user(ref_uid)
    if not ref or ref["ref_count"] >= config.REF_MAX:
        return False
    n = await _run("UPDATE users SET ref_by=? WHERE user_id=? AND ref_by IS NULL", (ref_uid, new_uid))
    if not n:
        return False
    await _run("UPDATE users SET ref_count=ref_count+1 WHERE user_id=?", (ref_uid,))
    return True


# ---------------- daily limit ----------------
async def daily_count(uid) -> int:
    u = await get_user(uid)
    return u["daily_count"] if u and u["daily_date"] == today() else 0


async def bump_daily(uid):
    await _run(
        "UPDATE users SET daily_count = CASE WHEN daily_date=? THEN daily_count+1 ELSE 1 END, "
        "daily_date=? WHERE user_id=?",
        (today(), today(), uid),
    )


async def mark_limit_notified(uid) -> bool:
    n = await _run(
        "UPDATE users SET limit_notified=? WHERE user_id=? AND (limit_notified IS NULL OR limit_notified!=?)",
        (today(), uid, today()),
    )
    return bool(n)


# ---------------- addresses ----------------
async def add_address(uid, address, provider, secret, expires) -> int:
    aid = await _run(
        "INSERT INTO addresses(user_id, address, provider, secret, created, expires) VALUES(?,?,?,?,?,?)",
        (uid, address.lower(), provider, secret, int(time.time()), int(expires)),
        "id",
    )
    await set_current(uid, aid)
    return aid


async def get_address(aid):
    return await _run("SELECT * FROM addresses WHERE id=?", (aid,), "one")


async def list_addresses(uid):
    return await _run(
        "SELECT * FROM addresses WHERE user_id=? AND active=1 ORDER BY id DESC", (uid,), "all"
    )


async def count_active(uid) -> int:
    r = await _run("SELECT COUNT(*) c FROM addresses WHERE user_id=? AND active=1", (uid,), "one")
    return r["c"]


async def created_since(uid, since):
    """(how many addresses the user created after `since`, time of the oldest of them)"""
    r = await _run(
        "SELECT COUNT(*) c, MIN(created) o FROM addresses WHERE user_id=? AND created>?",
        (uid, int(since)),
        "one",
    )
    return r["c"], r["o"]


async def mark_custom_used(uid):
    await _run("UPDATE users SET custom_used=? WHERE user_id=?", (int(time.time()), uid))


async def deactivate(aid):
    await _run("UPDATE addresses SET active=0, ended=? WHERE id=?", (int(time.time()), aid))


async def extend(aid, new_expires, inc_counter=True):
    await _run(
        "UPDATE addresses SET expires=?, extended=extended+? WHERE id=?",
        (int(new_expires), 1 if inc_counter else 0, aid),
    )


async def active_by_providers(providers):
    q = ",".join("?" * len(providers))
    return await _run(
        f"SELECT * FROM addresses WHERE active=1 AND provider IN ({q}) AND user_id NOT IN (SELECT user_id FROM users WHERE banned=1)", tuple(providers), "all"
    )


async def count_active_provider(provider) -> int:
    r = await _run(
        "SELECT COUNT(*) c FROM addresses WHERE active=1 AND provider=?", (provider,), "one"
    )
    return r["c"]


async def find_active_by_address(address):
    return await _run(
        "SELECT * FROM addresses WHERE active=1 AND address=? AND user_id NOT IN (SELECT user_id FROM users WHERE banned=1)", (address.lower(),), "all"
    )


async def expired_addresses(now):
    return await _run("SELECT * FROM addresses WHERE active=1 AND expires<=?", (int(now),), "all")


async def expiring_addresses(now, within):
    return await _run(
        "SELECT * FROM addresses WHERE active=1 AND expires>? AND expires<=?", (int(now), int(now + within)), "all"
    )


async def purge_old(cutoff):
    await _run(
        "DELETE FROM messages WHERE addr_id IN (SELECT id FROM addresses WHERE active=0 AND ended<?)",
        (int(cutoff),),
    )
    await _run("DELETE FROM addresses WHERE active=0 AND ended<?", (int(cutoff),))


# ---------------- messages ----------------
async def known_uids(addr_id) -> set:
    rows = await _run("SELECT uid FROM messages WHERE addr_id=?", (addr_id,), "all")
    return {r["uid"] for r in rows}


async def insert_message(addr_id, uid, sender, subject, body, date, otp, hidden=False):
    """Returns new message id, or None if it was already stored."""
    try:
        return await _run(
            "INSERT INTO messages(addr_id, uid, sender, subject, body, date, otp, created, hidden) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (addr_id, uid, sender, subject, body, date, otp, int(time.time()), 1 if hidden else 0),
            "id",
        )
    except IntegrityError:
        return None


async def list_messages(addr_id, limit=10):
    return await _run(
        "SELECT id, sender, subject, date, otp FROM messages WHERE addr_id=? AND hidden=0 "
        "ORDER BY id DESC LIMIT ?",
        (addr_id, limit),
        "all",
    )


async def get_message(mid):
    return await _run("SELECT * FROM messages WHERE id=?", (mid,), "one")


# ---------------- admin ----------------
async def stats() -> dict:
    now = int(time.time())
    one = lambda sql, a=(): _run(sql, a, "one")  # noqa: E731
    out = {
        "users": (await one("SELECT COUNT(*) c FROM users"))["c"],
        "new_24h": (await one("SELECT COUNT(*) c FROM users WHERE joined>?", (now - 86400,)))["c"],
        "banned": (await one("SELECT COUNT(*) c FROM users WHERE banned=1"))["c"],
        "active_addr": (await one("SELECT COUNT(*) c FROM addresses WHERE active=1"))["c"],
        "mails": (await one("SELECT COUNT(*) c FROM messages"))["c"],
        "premium": (await one("SELECT COUNT(*) c FROM premium WHERE until>?", (now,)))["c"],
    }
    out["pay"] = await _run(
        "SELECT method, COUNT(*) n, SUM(amount) total FROM payments WHERE status='approved' GROUP BY method",
        (),
        "all",
    )
    return out
