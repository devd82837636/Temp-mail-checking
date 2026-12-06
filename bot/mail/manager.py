"""One place that knows every provider, with automatic fallback for 'Auto'."""
import logging

from .base import Mailbox, MailError
from .providers import AliasProvider, Guerrilla, MailTm, OneSecMail, OwnDomain

log = logging.getLogger(__name__)

PROVIDERS = {
    p.key: p
    for p in (
        MailTm(),
        OneSecMail(),
        Guerrilla(),
        OwnDomain(),
        AliasProvider("gmail", "📧 Gmail"),
        AliasProvider("outlook", "📨 Outlook"),
        AliasProvider("hotmail", "📩 Hotmail"),
    )
}
AUTO_ORDER = ["own", "mailtm", "onesec", "guerrilla"]
PULL_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "pull"]
IMAP_KEYS = [k for k, p in PROVIDERS.items() if p.kind == "imap"]


async def create_mailbox(provider: str, username=None) -> Mailbox:
    order = AUTO_ORDER if provider == "auto" else [provider]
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
    for key in ("own", "mailtm", "onesec"):
        p = PROVIDERS[key]
        if not p.available():
            continue
        try:
            out[p.label] = await p.domains()
        except Exception:
            continue
    return out
