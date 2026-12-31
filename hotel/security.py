"""Authentication: salted PBKDF2 password hashes + lock-out after failures."""
import hashlib
import hmac
import os
import time

from .errors import AuthError
from .validation import validate_password_strength, validate_username

ITERATIONS = 200_000
MAX_ATTEMPTS = 3
LOCKOUT_SECONDS = 60


def hash_password(password: str, salt: bytes = None) -> dict:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return {"salt": salt.hex(), "hash": digest.hex(), "iter": ITERATIONS}


def verify_password(password: str, record: dict) -> bool:
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"),
        bytes.fromhex(record["salt"]), record["iter"])
    # constant-time comparison prevents timing attacks
    return hmac.compare_digest(digest.hex(), record["hash"])


class AuthManager:
    def __init__(self, data: dict, clock=time.time):
        self.users = data["users"]
        self.clock = clock
        self._failures = {}   # username -> (count, locked_until)

    def has_users(self) -> bool:
        return bool(self.users)

    def create_user(self, username: str, password: str, role: str = "staff") -> None:
        username = validate_username(username)
        validate_password_strength(password)
        if username in self.users:
            raise AuthError("Username already exists.")
        record = hash_password(password)
        record["role"] = role
        self.users[username] = record

    def login(self, username: str, password: str) -> dict:
        username = username.strip().lower()
        count, locked_until = self._failures.get(username, (0, 0))
        if locked_until > self.clock():
            raise AuthError("Account temporarily locked. Try again later.")
        record = self.users.get(username)
        # same error for unknown user / wrong password (no user enumeration)
        if record is None or not verify_password(password, record):
            count += 1
            locked = self.clock() + LOCKOUT_SECONDS if count >= MAX_ATTEMPTS else 0
            self._failures[username] = (0 if locked else count, locked)
            raise AuthError("Invalid username or password.")
        self._failures.pop(username, None)
        return {"username": username, "role": record["role"]}
