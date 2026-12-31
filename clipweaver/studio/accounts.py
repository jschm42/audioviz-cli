"""Who may use a studio that others could reach: names, passwords and signed sessions."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
import unicodedata
from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from clipweaver.config import ConfigError
from clipweaver.studio.projects import write_json

if TYPE_CHECKING:
    from pathlib import Path

USERS_FILE = "users.json"
SETUP_FILE = "studio-setup-code"
# Was part of the address in earlier versions and has no use any more.
OLD_ACCESS_FILE = "studio-token"
SESSION_SECONDS = 30 * 24 * 3600
# Without characters that look alike, because the code is typed from another screen.
CODE_CHARACTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
MAX_FAILURES = 5
WAIT_SECONDS = 60
# Names share these counters, so that made up names can neither fill the memory nor be told
# apart from real ones.
COUNTERS = 1024

Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^\x00-\x1f]*$"
    ),
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=200)]


class AccountError(Exception):
    """A change to the users that is not possible."""


class SignInError(Exception):
    """Wrong password or setup code, or too many tries."""


class User(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    salt: str
    password: str  # only the hash


class UsersData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    secret: str = Field(min_length=32)  # signs the sessions
    users: list[User] = []


def _hash(password: str, salt: str) -> str:
    # Phones and computers can send the same umlaut in different ways.
    data = unicodedata.normalize("NFKC", password).encode()
    # What OWASP recommends for 16 MB of memory.
    return hashlib.scrypt(data, salt=bytes.fromhex(salt), n=2**14, r=8, p=5).hex()


def _key(name: str) -> str:
    return unicodedata.normalize("NFKC", name).strip().casefold()


def _same(first: str, second: str) -> bool:
    return secrets.compare_digest(first.encode(), second.encode())


class Accounts:
    """The users in the data folder. All of them have the same rights."""

    def __init__(self, folder: Path) -> None:
        self._path = folder / USERS_FILE
        self._setup_path = folder / SETUP_FILE
        self._lock = threading.RLock()
        # Checking a password takes much memory, so only one at a time.
        self._sign_in_lock = threading.Lock()
        self._failures: dict[int, tuple[int, float]] = {}  # counter: failures, time of the last
        self._data = self._read()
        (folder / OLD_ACCESS_FILE).unlink(missing_ok=True)
        self.setup_code = "" if self._data.users else self._read_setup_code()
        if not self.setup_code:
            self._setup_path.unlink(missing_ok=True)

    def _read(self) -> UsersData:
        if not self._path.exists():
            return UsersData(secret=secrets.token_hex(32))
        try:
            return UsersData.model_validate_json(self._path.read_text(encoding="utf-8"))
        except (ValidationError, UnicodeDecodeError) as exc:
            # Never start over by itself, else a broken file would let others in.
            raise ConfigError(
                f"{self._path} is damaged. Restore it, or delete it to create new accounts."
            ) from exc

    def _read_setup_code(self) -> str:
        path = self._setup_path
        if path.exists() and (code := path.read_text(encoding="utf-8").strip()):
            return code
        letters = "".join(secrets.choice(CODE_CHARACTERS) for _ in range(8))
        code = f"{letters[:4]}-{letters[4:]}"
        path.touch(mode=0o600)
        path.write_text(code, encoding="utf-8")
        return code

    def _save(self, users: list[User]) -> None:
        data = UsersData(secret=self._data.secret, users=users)
        # write_json keeps the mode of the file it writes to first.
        self._path.with_name(f".{self._path.name}.partial").touch(mode=0o600)
        write_json(self._path, data.model_dump())
        self._data = data

    def list(self) -> list[User]:
        return self._data.users

    def _get(self, user_id: str) -> User:
        for user in self._data.users:
            if user.id == user_id:
                return user
        raise AccountError("This user does not exist any more. Reload the page.")

    def add(self, name: str, password: str) -> User:
        with self._lock:
            if any(_key(user.name) == _key(name) for user in self._data.users):
                raise AccountError(f"There is already a user named {name}.")
            salt = secrets.token_hex(16)
            user = User(
                id=secrets.token_hex(8), name=name, salt=salt, password=_hash(password, salt)
            )
            self._save([*self._data.users, user])
            return user

    def set_password(self, user_id: str, password: str) -> User:
        """Also ends all sessions of the user, because the password is part of the signature."""
        with self._lock:
            salt = secrets.token_hex(16)
            changes = {"salt": salt, "password": _hash(password, salt)}
            changed = self._get(user_id).model_copy(update=changes)
            self._save([changed if user.id == user_id else user for user in self._data.users])
            return changed

    def remove(self, user_id: str) -> None:
        with self._lock:
            self._get(user_id)
            rest = [user for user in self._data.users if user.id != user_id]
            if not rest:
                raise AccountError("The last user cannot be deleted.")
            self._save(rest)

    def _recent_failures(self, name: str) -> int:
        count, last = self._failures.get(hash(name) % COUNTERS, (0, 0.0))
        return count if time.monotonic() - last <= WAIT_SECONDS else 0

    def _check_limit(self, name: str) -> None:
        if self._recent_failures(name) >= MAX_FAILURES:
            raise SignInError("Too many wrong tries. Wait a minute, then try again.")

    def _count(self, name: str, passes: bool) -> None:
        failures = 0 if passes else self._recent_failures(name) + 1
        self._failures[hash(name) % COUNTERS] = (failures, time.monotonic())

    def sign_in(self, name: str, password: str) -> User:
        with self._sign_in_lock:
            self._check_limit(_key(name))
            user = next((user for user in self._data.users if _key(user.name) == _key(name)), None)
            # Unknown names take as long as wrong passwords.
            found = _hash(password, user.salt if user else "00" * 16)
            passes = user is not None and _same(found, user.password)
            self._count(_key(name), passes)
            if user is None or not passes:
                raise SignInError("The name or the password is wrong.")
            return user

    def set_up(self, code: str, name: str, password: str) -> User:
        """Creates the first user. The code shows that it is the owner of the studio."""
        with self._sign_in_lock:
            if not self.setup_code:
                raise SignInError("The studio is already set up. Reload the page and sign in.")
            self._check_limit("")
            typed = "".join(letter for letter in code.upper() if letter.isalnum())
            passes = _same(typed, self.setup_code.replace("-", ""))
            self._count("", passes)
            if not passes:
                raise SignInError("The setup code is wrong.")
            user = self.add(name, password)
            self.setup_code = ""
            self._setup_path.unlink(missing_ok=True)
            return user

    def _signature(self, user: User, content: str) -> str:
        message = f"session.{user.password}.{content}".encode()
        return hmac.new(self._data.secret.encode(), message, hashlib.sha256).hexdigest()

    def new_session(self, user: User) -> str:
        """A pass that expires. It is signed instead of stored, so it survives a restart."""
        expires = int(time.time()) + SESSION_SECONDS
        content = f"{user.id}.{expires}.{secrets.token_urlsafe(16)}"
        return f"{content}.{self._signature(user, content)}"

    def session_user(self, session: str) -> User | None:
        content, _, signature = session.rpartition(".")
        user_id = content.partition(".")[0]
        user = next((user for user in self._data.users if user.id == user_id), None)
        if user is None or not _same(signature, self._signature(user, content)):
            return None
        return user if int(content.split(".")[1]) > time.time() else None
