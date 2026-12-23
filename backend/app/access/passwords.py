"""Scrambles passwords, so that nobody can read them in the data file.

scrypt comes with Python. It is slow and needs much memory on purpose, which makes guessing slow.
"""

import base64
import hashlib
import hmac
import secrets
import threading

COST, BLOCK, PARALLEL = 2**15, 8, 1
MEMORY = 64 * 1024 * 1024
# Each check needs 32 MB, so many at once could slow down a service.
_few_at_once = threading.Semaphore(2)


def _scramble(password: str, salt: bytes, cost: int, block: int, parallel: int) -> bytes:
    with _few_at_once:
        return hashlib.scrypt(
            password.encode(), salt=salt, n=cost, r=block, p=parallel, maxmem=MEMORY, dklen=32
        )


def scramble(password: str) -> str:
    salt = secrets.token_bytes(16)
    result = _scramble(password, salt, COST, BLOCK, PARALLEL)
    packed = (base64.b64encode(part).decode() for part in (salt, result))
    return "$".join(["scrypt", str(COST), str(BLOCK), str(PARALLEL), *packed])


def matches(password: str, saved: str) -> bool:
    _, cost, block, parallel, salt, result = saved.split("$")
    again = _scramble(password, base64.b64decode(salt), int(cost), int(block), int(parallel))
    return hmac.compare_digest(again, base64.b64decode(result))


# Checked when the user name does not exist, so that the answer takes as long as for a real one.
NOBODY = scramble(secrets.token_urlsafe(16))
