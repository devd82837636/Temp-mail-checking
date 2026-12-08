"""Tracks which mail providers are working.

- 3 failures in a row            -> provider paused for COOLDOWN seconds
- connection error / timeout     -> paused at once (host unreachable, e.g. blocked from Render)
- every repeated hard failure doubles the pause (60s, 2m, 4m ... max 15m); one success resets it."""
import time

FAIL_LIMIT = 3
COOLDOWN = 300  # seconds, for 3 soft failures in a row
HARD_BASE = 60  # seconds, first pause after a connection error
HARD_MAX = 900

_state = {}


def _s(key):
    return _state.setdefault(
        key,
        {"fails": 0, "strikes": 0, "down_until": 0.0, "ok": 0, "bad": 0, "error": "", "last_ok": 0.0},
    )


def ok(key):
    s = _s(key)
    s["fails"] = 0
    s["strikes"] = 0
    s["down_until"] = 0.0
    s["ok"] += 1
    s["last_ok"] = time.time()


def fail(key, err="", hard=False):
    s = _s(key)
    s["fails"] += 1
    s["bad"] += 1
    s["error"] = str(err)[:120]
    if hard:
        s["strikes"] += 1
        s["down_until"] = time.time() + min(HARD_BASE * 2 ** (s["strikes"] - 1), HARD_MAX)
    elif s["fails"] >= FAIL_LIMIT:
        s["down_until"] = time.time() + COOLDOWN


def healthy(key) -> bool:
    return time.time() >= _s(key)["down_until"]


def retry_in(key) -> int:
    return max(0, int(_s(key)["down_until"] - time.time()))


def report(keys):
    out = []
    for k in keys:
        s = _s(k)
        out.append({"key": k, "healthy": healthy(k), "retry_in": retry_in(k), **s})
    return out
