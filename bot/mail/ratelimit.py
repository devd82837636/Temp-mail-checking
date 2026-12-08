"""Global per-provider rate limits + health tracking, applied to every HTTP call.

install() wraps providers.http, so no provider code needs to change."""
import asyncio
import time
from urllib.parse import urlparse

from . import health

# host -> (provider key, minimum seconds between two calls)
HOSTS = {
    "api.mail.tm": ("mailtm", 0.15),  # Mail.tm allows 8 requests/second per IP
    "api.mail.gw": ("mailgw", 0.15),  # same API as Mail.tm
    "api.catchmail.io": ("catchmail", 1.1),  # Catchmail allows 1 request/second per IP
    "api.guerrillamail.com": ("guerrilla", 0.6),
    "dropmail.me": ("dropmail", 0.5),
    "api.maildrop.cc": ("maildrop", 0.5),
    "api.tempmail.lol": ("tempmaillol", 0.5),
}


class Limiter:
    def __init__(self, interval):
        self.interval = interval
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            now = time.monotonic()
            delay = self._next - now
            if delay > 0:
                await asyncio.sleep(delay)
                now = time.monotonic()
            self._next = now + self.interval


_limiters = {host: Limiter(iv) for host, (_, iv) in HOSTS.items()}


def install(providers_module):
    original = providers_module.http
    if getattr(original, "_wrapped", False):
        return

    async def wrapped(method, url, **kw):
        host = urlparse(url).netloc
        info = HOSTS.get(host)
        if not info:
            return await original(method, url, **kw)
        key = info[0]
        await _limiters[host].wait()
        try:
            res = await original(method, url, **kw)
        except Exception as e:
            status = getattr(e, "status", None)
            # 4xx (name taken, not found...) is not the provider's fault
            if status is None or status >= 500 or status == 429:
                health.fail(key, e)
            raise
        health.ok(key)
        return res

    wrapped._wrapped = True
    providers_module.http = wrapped
