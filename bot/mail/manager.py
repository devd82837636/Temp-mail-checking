"""One place that knows every provider. 'Auto' rotates between healthy providers."""
import asyncio
import logging
import random

from . import health, ratelimit
from . import providers as P
from .base import Mailbox, MailError
from .catchmail import Catchmail
from .more import DropMail, MailGw, Maildrop, TempMailLol
from .providers import AliasProvider, Guerrilla, MailTm, OwnDomain

log = logging.getLogger(__name__)

ratelimit.install(P)  # rate limits + health tracking for every HTTP call

# 1secmail is dead, so it is no longer registered (old rows of it simply expire).
PROVIDERS = {
    p.key: p
    for p in (
        MailTm(),
        MailGw(),
        Catchmail(),
        Guerrilla(),
        DropMail(),
        Maildrop(),
        TempMailLol(),  # only shows up when TEMPMAIL_LOL_KEY is set
        OwnDomain(),
        AliasProvider("gmail", "📧 Gmail"),
        AliasProvider("outlook", "📨 Outlook"),
        AliasProvider("hotmail", "📩 Hotmail"),
    )
}
AUTO_POOL = ["own", "mailtm", "mailgw", "catchmail", "guerrilla", "dropmail", "maildrop", "tempmaillol"]
PULL_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "pull"]
IMAP_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "imap"]
PUBLIC_INBOX = ("guerrilla", "catchmail", "maildrop")  # anyone who knows the address can read it
DOMAIN_KEYS = ("own", "mailtm", "mailgw", "catchmail", "dropmail", "maildrop", "tempmaillol")
HEALTH_KEYS = ["mailtm", "mailgw", "catchmail", "guerrilla", "dropmail", "maildrop", "tempmaillol"]


def _auto_order(custom_name: bool = False):
    pool = [
        k for k in AUTO_POOL
        if PROVIDERS[k].available()
        and (not custom_name or getattr(PROVIDERS[k], "custom_names", True))  # DropMail = random names only
    ]
    random.shuffle(pool)  # rotate, so users do not always get the same domain
    pool.sort(key=lambda k: not health.healthy(k))  # healthy ones first (stable)
    return pool


async def create_mailbox(provider: str, username=None) -> Mailbox:
    order = _auto_order(bool(username)) if provider == "auto" else [provider]
    last = None
    for key in order:
        p = PROVIDERS.get(key)
        if not p or not p.available():
            continue
        try:
            return await p.create(username)
        except MailError as e:
            last = e
            if provider != "auto":
                raise
        except Exception as e:  # network down etc.
            log.warning("provider %s failed: %s", key, e)
            last = MailError("Provider is busy right now. Try another one.")
            if provider != "auto":
                raise last
    raise last or MailError("No mail provider is available right now.")


async def delete_mailbox(addr_row: dict):
    p = PROVIDERS.get(addr_row["provider"])
    if p:
        try:
            await p.delete(Mailbox(addr_row["address"], addr_row["provider"], addr_row.get("secret") or ""))
        except Exception:
            pass


async def _domains_of(key):
    p = PROVIDERS[key]
    if not p.available() or not hasattr(p, "domains"):
        return None
    try:
        v = await asyncio.wait_for(p.domains(), 10)
    except Exception:
        return None
    return list(dict.fromkeys(v or [])) or None


async def list_domains() -> dict:
    results = await asyncio.gather(*(_domains_of(k) for k in DOMAIN_KEYS))
    out = {}
    for key, v in zip(DOMAIN_KEYS, results):
        if not v:
            continue
        if len(v) > 8:  # /domains shows 8 entries per provider: 7 domains + a "more" line
            v = v[:7] + [f"…+{len(v) - 7} more"]
        out[PROVIDERS[key].label] = v
    return out


def provider_health():
    return health.report([k for k in HEALTH_KEYS if PROVIDERS[k].available()])
