"""Per-provider rate limits, health tracking and optional proxy for every provider HTTP call.

install() replaces providers.http, so no provider code needs to change.

Optional env vars:
  PROVIDER_USER_AGENT=...                  User-Agent sent to the mail APIs (default: TempMailBot/1.0)
  PROXY_URL=http://user:pass@host:port     proxy used for provider calls (for hosts that block Render's IP)
  PROXY_FOR=mailtm,mailgw                  only these providers use it (empty = all)"""
import asyncio
import os
import time
from urllib.parse import urlparse

import aiohttp

from .. import config  # noqa: F401  (makes sure .env is loaded)
from . import health

# host -> (provider key, minimum seconds between two calls)
HOSTS = {
    "api.mail.tm": ("mailtm", 0.15),  # Mail.tm allows 8 requests/second per IP
    "api.mail.gw": ("mailgw", 0.15),
    "api.catchmail.io": ("catchmail", 1.1),  # Catchmail allows 1 request/second per IP
    "api.guerrillamail.com": ("guerrilla", 0.6),
    "dropmail.me": ("dropmail", 0.5),
    "api.maildrop.cc": ("maildrop", 0.8),
    "api.tempmail.lol": ("tempmaillol", 1.0),
}

# connection refused / DNS / SSL / timeout: the host is unreachable, not just unhappy
_HARD = (aiohttp.ClientConnectionError, asyncio.TimeoutError)

# Some APIs sit behind Cloudflare, which refuses the default "Python/aiohttp" User-Agent.
DEFAULT_HEADERS = {
    "User-Agent": os.getenv("PROVIDER_USER_AGENT", "Mozilla/5.0 (compatible; TempMailBot/1.0)"),
    "Accept": "application/json, text/plain, */*",
}


def _proxy_for(key):
    url = os.getenv("PROXY_URL", "").strip()
    if not url:
        return None
    only = {x.strip() for x in os.getenv("PROXY_FOR", "").split(",") if x.strip()}
    return url if (not only or key in only) else None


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
    HttpError = providers_module.HttpError

    async def _request(method, url, *, proxy=None, params=None, json=None, headers=None, raw=False, ok=(200,)):
        timeout = aiohttp.ClientTimeout(total=20, connect=8)
        merged = {**DEFAULT_HEADERS, **(headers or {})}
        async with aiohttp.ClientSession(timeout=timeout) as s:
            async with s.request(method, url, params=params, json=json, headers=merged, proxy=proxy) as r:
                if r.status not in ok:
                    # who answered? ("cloudflare" = a bot/IP block page, not the mail API itself)
                    who = r.headers.get("Server", "")
                    body = (await r.text())[:100].replace("\n", " ")
                    raise HttpError(r.status, f"[{who}] {body}")
                if raw:
                    return await r.read()
                if r.status == 204:
                    return None
                return await r.json(content_type=None)

    async def wrapped(method, url, **kw):
        host = urlparse(url).netloc
        info = HOSTS.get(host)
        if not info:
            return await original(method, url, **kw)
        key = info[0]
        await _limiters[host].wait()
        try:
            res = await _request(method, url, proxy=_proxy_for(key), **kw)
        except Exception as e:
            status = getattr(e, "status", None)
            # other 4xx (name taken, not found...) is not the provider's fault
            if status is None or status >= 500 or status in (429, 403):
                # 403 = our server IP is blocked: it will not fix itself in 5 minutes, so pause
                # with growing delays (1m, 2m, 4m ... 15m) instead of retrying again and again
                health.fail(key, e, hard=isinstance(e, _HARD) or status == 403)
            raise
        health.ok(key)
        return res

    wrapped._wrapped = True
    providers_module.http = wrapped
