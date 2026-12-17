"""Encryption for the few secrets the hub must keep in a usable form (spec decision 102).

Most of what the hub keeps of a secret is its hash. Members' Discord tokens are the
exception: the hub sends them back to Discord for the hourly role check, so it needs the
tokens themselves. With ``HUB_SECRET_KEY`` set they are stored encrypted, and a copy of the
database alone is no longer a set of working tokens. The key stays out of the database and
out of its backups; without one the hub works as before and says so.
"""

from __future__ import annotations

import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

PREFIX = "enc:v1:"
"""What a sealed value starts with. Anything else is as it was stored before there was a
key (plain), and is sealed the next time the hub starts with one."""
MIN_KEY = 32
"""Characters. Shorter isn't a key: the hub says so and runs without one."""


class Vault:
    def __init__(self, key: str | None) -> None:
        key = (key or "").strip()
        self._fernet: Fernet | None = None
        # Long enough, and not one character over and over: `openssl rand -base64 32`
        # (deploy/.env.example) is neither.
        if len(key) >= MIN_KEY and len(set(key)) >= 8:
            derived = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=None,
                info=b"starglance hub: members' Discord tokens",
            ).derive(key.encode())
            self._fernet = Fernet(base64.urlsafe_b64encode(derived))

    @property
    def on(self) -> bool:
        return self._fernet is not None

    @staticmethod
    def sealed(stored: str | None) -> bool:
        return bool(stored) and stored.startswith(PREFIX)  # type: ignore[union-attr]

    def seal(self, text: str | None) -> str | None:
        """``text`` as it goes into the database: encrypted with a key, as it is without."""
        if not text or self._fernet is None or self.sealed(text):
            return text
        return PREFIX + self._fernet.encrypt(text.encode()).decode()

    def open(self, stored: str | None) -> tuple[str | None, bool]:
        """What was stored, and whether it could be read. A sealed value with no key, or
        with another key than it was sealed with, can't: (None, False)."""
        if not stored or not self.sealed(stored):
            return stored, True
        if self._fernet is None:
            return None, False
        try:
            return self._fernet.decrypt(stored[len(PREFIX) :].encode()).decode(), True
        except (InvalidToken, ValueError):
            return None, False
