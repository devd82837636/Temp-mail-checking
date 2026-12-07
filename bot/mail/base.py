from dataclasses import dataclass, field

from .textutil import clean_body


class MailError(Exception):
    """Friendly error that can be shown to the user."""


@dataclass
class Mailbox:
    address: str
    provider: str
    secret: str = ""  # password / session token, provider specific


@dataclass
class Mail:
    uid: str
    sender: str
    subject: str
    body: str
    date: str = ""
    attachments: list = field(default_factory=list)  # [(filename, bytes | None)]
    links: list = field(default_factory=list)
    recipients: list = field(default_factory=list)

    def __post_init__(self):
        self.body = clean_body(self.body)  # never show raw HTML to users


class Provider:
    key = ""
    label = ""
    kind = "pull"  # pull = we poll an API, push = webhook, imap = shared inbox
    premium_only = False

    def available(self) -> bool:
        return True

    async def create(self, username=None) -> Mailbox:  # pragma: no cover
        raise NotImplementedError

    async def fetch(self, box: Mailbox, known: set, with_files: bool = False):
        return []

    async def delete(self, box: Mailbox):
        return None
