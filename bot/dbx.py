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
    await _run("UPDATE users SET lang=? WHERE user_id=?", (lang, uid))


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
