"""Tracks which mail providers are working. 3 failures in a row = paused for 5 minutes."""
import time

FAIL_LIMIT = 3
COOLDOWN = 300  # seconds

_state = {}


def _s(key):
    return _state.setdefault(
        key, {"fails": 0, "down_until": 0.0, "ok": 0, "bad": 0, "error": "", "last_ok": 0.0}
    )


def ok(key):
    s = _s(key)
    s["fails"] = 0
    s["down_until"] = 0.0
    s["ok"] += 1
    s["last_ok"] = time.time()


def fail(key, err=""):
    s = _s(key)
    s["fails"] += 1
    s["bad"] += 1
    s["error"] = str(err)[:120]
    if s["fails"] >= FAIL_LIMIT:
        s["down_until"] = time.time() + COOLDOWN


def healthy(key) -> bool:
    return time.time() >= _s(key)["down_until"]


def report(keys):
    out = []
    for k in keys:
        s = _s(k)
        out.append({"key": k, "healthy": healthy(k), **s})
    return out
