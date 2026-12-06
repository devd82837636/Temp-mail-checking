"""Reads UNSEEN mails from a real mailbox (Gmail / Outlook / Hotmail) over IMAP."""
import asyncio
import imaplib


def _fetch_sync(host, user, password, limit):
    M = imaplib.IMAP4_SSL(host, timeout=30)
    out = []
    try:
        M.login(user, password)
        M.select("INBOX")
        typ, data = M.search(None, "UNSEEN")
        if typ != "OK" or not data or not data[0]:
            return out
        for num in data[0].split()[-limit:]:
            typ, d = M.fetch(num, "(RFC822)")  # also marks the mail as seen
            if typ == "OK" and d and isinstance(d[0], tuple):
                out.append(d[0][1])
    finally:
        try:
            M.logout()
        except Exception:
            pass
    return out


async def fetch_unseen(host, user, password, limit=30):
    return await asyncio.to_thread(_fetch_sync, host, user, password, limit)
