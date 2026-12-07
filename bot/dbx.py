"""Extra tables: settings (sponsor channel), API keys, language."""
import secrets
import time

import aiosqlite

from . import config
from .db import _run


async def init():
    async with aiosqlite.connect(config.DB_PATH, timeout=30) as conn:
        await conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS api_keys (
              user_id INTEGER PRIMARY KEY, key TEXT UNIQUE, created INTEGER);
            CREATE TABLE IF NOT EXISTS api_usage (
              user_id INTEGER, period TEXT, calls INTEGER DEFAULT 0,
              PRIMARY KEY (user_id, period));
            """
        )
        try:  # upgrade older databases
            await conn.execute("ALTER TABLE users ADD COLUMN lang TEXT")
        except Exception:
            pass
        await conn.commit()


async def get_setting(k, default=""):
    r = await _run("SELECT v FROM settings WHERE k=?", (k,), "one")
    return r["v"] if r and r["v"] is not None else default


async def set_setting(k, v):
    await _run("INSERT OR REPLACE INTO settings(k, v) VALUES(?,?)", (k, v))


async def set_lang(uid, lang):
    try:
        await _run("UPDATE users SET lang=? WHERE user_id=?", (lang, uid))
    except Exception:  # old database without the column: never break the bot for this
        pass


async def get_api_key(uid):
    r = await _run("SELECT key FROM api_keys WHERE user_id=?", (uid,), "one")
    return r["key"] if r else None


async def new_api_key(uid) -> str:
    key = "tm_" + secrets.token_urlsafe(24)
    await _run(
        "INSERT OR REPLACE INTO api_keys(user_id, key, created) VALUES(?,?,?)",
        (uid, key, int(time.time())),
    )
    return key


async def user_by_key(key):
    r = await _run("SELECT user_id FROM api_keys WHERE key=?", (key,), "one")
    return r["user_id"] if r else None


async def all_api_keys():
    return await _run("SELECT user_id, key, created FROM api_keys ORDER BY created DESC", (), "all")


async def api_hit(uid, daily, monthly):
    """Counts one API call. Returns (allowed, which_limit_was_hit)."""
    day = "d:" + time.strftime("%Y-%m-%d", time.gmtime())
    mon = "m:" + time.strftime("%Y-%m", time.gmtime())
    rows = await _run(
        "SELECT period, calls FROM api_usage WHERE user_id=? AND period IN (?,?)", (uid, day, mon), "all"
    )
    used = {r["period"]: r["calls"] for r in rows}
    if daily is not None and used.get(day, 0) >= daily:
        return False, "daily"
    if monthly is not None and used.get(mon, 0) >= monthly:
        return False, "monthly"
    for p in (day, mon):
        await _run(
            "INSERT INTO api_usage(user_id, period, calls) VALUES(?,?,1) "
            "ON CONFLICT(user_id, period) DO UPDATE SET calls=calls+1",
            (uid, p),
        )
    return True, ""


async def api_usage_now(uid):
    day = "d:" + time.strftime("%Y-%m-%d", time.gmtime())
    mon = "m:" + time.strftime("%Y-%m", time.gmtime())
    rows = await _run(
        "SELECT period, calls FROM api_usage WHERE user_id=? AND period IN (?,?)", (uid, day, mon), "all"
    )
    used = {r["period"]: r["calls"] for r in rows}
    return used.get(day, 0), used.get(mon, 0)
