"""One place that knows every provider. 'Auto' rotates between healthy providers
and falls back to the next one at once when a provider is down."""
import asyncio
import logging
import random
import time

from . import health, ratelimit
from . import providers as P
from .base import Mailbox, MailError
from .catchmail import Catchmail
from .more import DropMail, MailGw, Maildrop, TempMailLol
from .more3 import (
    GrabMail, HarakiriMail, InboxesCom, Mail123, MailCx, Mailosaur, MailForSpam, Mailsac, MailSlurp, MeowMail, TempMailGrab,
    TempMailPlus, TempMailPortal, Testmail, CatchThis, DevMail, UnCorreoTemporal, DuckMail,
)
from .providers import AliasProvider, Guerrilla, MailTm, OwnDomain

log = logging.getLogger(__name__)

ratelimit.install(P)  # rate limits + health tracking (+ optional proxy / relay) for every HTTP call

PROVIDERS = {
    p.key: p
    for p in (
        MailTm(),
        MailGw(),
        Catchmail(),
        DropMail(),
        Maildrop(),
        TempMailLol(),
        Guerrilla(),
        GrabMail(),
        Mailsac(),
        Mail123(),
        InboxesCom(),
        TempMailPlus(),
        MailForSpam(),
        HarakiriMail(),
        MailCx(),
        Testmail(),
        TempMailGrab(),
        Mailosaur(),
        MailSlurp(),
        MeowMail(),
        DevMail(),
        CatchThis(),
        TempMailPortal(),
        UnCorreoTemporal(),
        DuckMail(),
        OwnDomain(),
        AliasProvider("gmail", "📧 Gmail"),
        AliasProvider("outlook", "📨 Outlook"),
        AliasProvider("hotmail", "📩 Hotmail"),
    )
}

# Providers that are blocked / dead from Render (Cloudflare challenge, daily limit, no connection).
# They are switched off unless you list them in the env var ENABLE_PROVIDERS (comma separated), e.g. "grabmail,meowmail".
import os as _os
_ON = {x.strip() for x in _os.getenv("ENABLE_PROVIDERS", "").split(",") if x.strip()}
for _k in ("mailtm", "mailgw", "grabmail", "mailforspam", "harakiri", "meowmail", "devmail"):
    if _k not in _ON:
        PROVIDERS.pop(_k, None)

# Small free quota -> only for premium users (the bot already hides premium_only providers from free users).
PREMIUM_ONLY = ("mailsac", "testmail", "tmgrab", "mailosaur", "mailslurp", "grabmail", "catchthis", "devmail", "mail123")
for _k in PREMIUM_ONLY:
    if _k in PROVIDERS:
        PROVIDERS[_k].premium_only = True

# The poller asks every mailbox every few seconds. Providers with a small free quota must be asked far less
# often: seconds between two fetches of the SAME mailbox (in between, fetch() just returns "no new mail").
FETCH_EVERY = {
    "mailsac": 1800,  # 1,500 operations / MONTH
    "testmail": 20, "tmgrab": 20, "mailosaur": 20, "mailslurp": 30, "catchthis": 15, "tmportal": 15, "uncorreo": 10,
    "meowmail": 20, "mail123": 20, "inboxes": 10, "tmplus": 10, "grabmail": 30,
    "devmail": 600, "mailforspam": 600, "harakiri": 600,  # blocked / broken right now
}


def _throttle(provider, every):
    original = provider.fetch
    last = {}

    async def fetch(box, known, with_files=False):
        now = time.monotonic()
        if now - last.get(box.address, -1e9) < every:
            return []
        last[box.address] = now
        if len(last) > 5000:
            last.clear()
        return await original(box, known, with_files)

    provider.fetch = fetch


for _k, _every in FETCH_EVERY.items():
    if _k in PROVIDERS:
        _throttle(PROVIDERS[_k], _every)

# Auto rotation. New providers (mail123, inboxes, tmplus, mailforspam, harakiri, mailcx, meowmail, devmail, tmportal) are kept OUT until
# each one is tested by hand. Mailsac / Testmail / TempMailGrab have tiny free quotas, so they stay manual.
AUTO_POOL = ["own", "mailtm", "mailgw", "catchmail", "dropmail", "maildrop", "tempmaillol", "guerrilla"]
PULL_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "pull"]
IMAP_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "imap"]
# anyone who knows the address can read it
PUBLIC_INBOX = (
    "guerrilla", "catchmail", "maildrop", "grabmail", "mailsac", "mail123", "inboxes", "tmplus",
    "mailforspam", "harakiri", "testmail", "mailosaur",
    "meowmail", "devmail", "tmportal", "uncorreo", "duckmail",
)
CREATE_TIMEOUT = 25  # seconds per provider, so one slow provider cannot block the others


# Average time (seconds) each provider needed to create an address. Auto prefers the fast ones.
_LAT = {}


def _note_latency(key, seconds):
    n, avg = _LAT.get(key, (0, seconds))
    n = min(n + 1, 20)
    _LAT[key] = (n, avg + (seconds - avg) / n)


def speed_text() -> str:
    if not _LAT:
        return "⚡ No data yet. Speeds appear after addresses were created."
    rows = sorted(_LAT.items(), key=lambda kv: kv[1][1])
    return "⚡ <b>Provider speed</b> (time to create an address)\n\n" + "\n".join(
        f"{i}. <b>{k}</b> · {avg:.1f}s · {n} sample(s)" for i, (k, (n, avg)) in enumerate(rows, 1)
    )


def _auto_order():
    pool = [k for k in AUTO_POOL if k in PROVIDERS and PROVIDERS[k].available()]
    random.shuffle(pool)  # rotate, so users do not always get the same domain
    pool.sort(key=lambda k: (not health.healthy(k), int(_LAT.get(k, (0, 0.0))[1] // 2)))  # healthy first, then fast (2s buckets)
    return pool


async def create_mailbox(provider: str, username=None) -> Mailbox:
    auto = provider == "auto"
    order = _auto_order() if auto else [provider]
    last = None
    for key in order:
        p = PROVIDERS.get(key)
        if not p or not p.available():
            continue
        if not health.healthy(key):
            if auto:
                continue  # paused: try the others first (they are sorted before it anyway)
            raise MailError("This provider is paused for a few minutes. Please use ⚡ Auto or another one.")
        try:
            started = time.monotonic()
            box = await asyncio.wait_for(p.create(username), CREATE_TIMEOUT)
            _note_latency(key, time.monotonic() - started)
            return box
        except MailError as e:
            last = e
            if not auto:
                raise
        except Exception as e:  # network down, timeout, ...
            log.warning("provider %s failed: %s", key, e)
            if isinstance(e, asyncio.TimeoutError):
                health.fail(key, "timeout", hard=True)
            last = MailError("Provider is busy right now. Try another one.")
            if not auto:
                raise last
    if auto:
        # nothing healthy worked: give the paused ones one last try
        for key in order:
            p = PROVIDERS.get(key)
            if p and p.available() and not health.healthy(key):
                try:
                    return await asyncio.wait_for(p.create(username), CREATE_TIMEOUT)
                except Exception as e:
                    last = last or MailError(str(e))
        raise MailError("All mail providers are busy right now. Please try again in a minute.")
    raise last or MailError("No mail provider is available right now.")


async def delete_mailbox(addr_row: dict):
    p = PROVIDERS.get(addr_row["provider"])
    if p:
        try:
            await p.delete(Mailbox(addr_row["address"], addr_row["provider"], addr_row.get("secret") or ""))
        except Exception:
            pass


async def list_domains() -> dict:
    out = {}
    for key in ("own", "mailtm", "mailgw", "catchmail", "grabmail"):
        p = PROVIDERS.get(key)
        if not p or not p.available():
            continue
        try:
            out[p.label] = await p.domains()
        except Exception:
            continue
    return out


def provider_health():
    keys = [k for k in PULL_KEYS if PROVIDERS[k].available()]
    return health.report(keys)
    
