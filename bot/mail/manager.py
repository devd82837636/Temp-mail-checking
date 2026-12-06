"""One place that knows every provider. 'Auto' rotates between healthy providers."""
import logging
import random

from . import health, ratelimit
from . import providers as P
from .base import Mailbox, MailError
from .catchmail import Catchmail
from .providers import AliasProvider, Guerrilla, MailTm, OneSecMail, OwnDomain

log = logging.getLogger(__name__)

ratelimit.install(P)  # rate limits + health tracking for every HTTP call

PROVIDERS = {
    p.key: p
    for p in (
        MailTm(),
        Catchmail(),
        OneSecMail(),
        Guerrilla(),
        OwnDomain(),
        AliasProvider("gmail", "📧 Gmail"),
        AliasProvider("outlook", "📨 Outlook"),
        AliasProvider("hotmail", "📩 Hotmail"),
    )
}
AUTO_POOL = ["own", "mailtm", "catchmail", "onesec", "guerrilla"]
PULL_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "pull"]
IMAP_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "imap"]
PUBLIC_INBOX = ("onesec", "guerrilla", "catchmail")  # anyone who knows the address can read it


def _auto_order():
    pool = [k for k in AUTO_POOL if PROVIDERS[k].available()]
    random.shuffle(pool)  # rotate, so users do not always get the same domain
    pool.sort(key=lambda k: not health.healthy(k))  # healthy ones first (stable)
    return pool


async def create_mailbox(provider: str, username=None) -> Mailbox:
    order = _auto_order() if provider == "auto" else [provider]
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


async def list_domains() -> dict:
    out = {}
    for key in ("own", "mailtm", "catchmail", "onesec"):
        p = PROVIDERS[key]
        if not p.available():
            continue
        try:
            out[p.label] = await p.domains()
        except Exception:
            continue
    return out


def provider_health():
    return health.report(["mailtm", "catchmail", "onesec", "guerrilla"])
