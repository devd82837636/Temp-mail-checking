from dataclasses import dataclass
from typing import Optional

from . import config
from .payments import is_premium


@dataclass
class Limits:
    max_addresses: int
    expiry: int  # seconds
    daily_mails: Optional[int]  # None = unlimited
    extends: Optional[int]  # None = unlimited
    daily_addresses: Optional[int] = None  # new addresses per 24h, None = unlimited


FREE = Limits(
    config.FREE_MAX_ADDRESSES,
    config.FREE_EXPIRY_MIN * 60,
    config.FREE_DAILY_MAILS,
    config.FREE_EXTENDS,
    config.FREE_DAILY_ADDRESSES,
)
PREMIUM = Limits(config.PREMIUM_MAX_ADDRESSES, config.PREMIUM_EXPIRY_HOURS * 3600, None, None)


def for_user(premium: bool) -> Limits:
    return PREMIUM if premium else FREE


async def is_user_premium(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS or await is_premium(user_id)
