from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import pytest

from clipweaver.config import ConfigError
from clipweaver.studio import accounts as module
from clipweaver.studio.accounts import AccountError, Accounts, SignInError

if TYPE_CHECKING:
    from pathlib import Path

PASSWORD = "correct horse"


@pytest.fixture
def accounts(tmp_path: Path) -> Accounts:
    accounts = Accounts(tmp_path)
    accounts.set_up(accounts.setup_code, "Jean", PASSWORD)
    return accounts


def test_setup_code_is_kept_until_the_first_user_exists(tmp_path: Path) -> None:
    (tmp_path / module.OLD_ACCESS_FILE).write_text("old", encoding="utf-8")
    code = Accounts(tmp_path).setup_code
    accounts = Accounts(tmp_path)
    assert accounts.setup_code == code
    accounts.set_up(f" {code.lower().replace('-', ' ')}", "Jean", PASSWORD)
    assert [path.name for path in tmp_path.iterdir() if path.is_file()] == [module.USERS_FILE]
    assert Accounts(tmp_path).setup_code == ""


def test_users_and_sessions_survive_a_restart(accounts: Accounts, tmp_path: Path) -> None:
    session = accounts.new_session(accounts.list()[0])
    again = Accounts(tmp_path)
    assert again.sign_in("jean", PASSWORD).name == "Jean"
    assert again.session_user(session) == accounts.list()[0]


def test_file_is_private_and_holds_no_password(accounts: Accounts, tmp_path: Path) -> None:
    path = tmp_path / module.USERS_FILE
    assert PASSWORD not in path.read_text(encoding="utf-8")
    if sys.platform != "win32":
        assert path.stat().st_mode & 0o077 == 0


def test_damaged_file_does_not_start_a_new_setup(accounts: Accounts, tmp_path: Path) -> None:
    (tmp_path / module.USERS_FILE).write_text("{", encoding="utf-8")
    with pytest.raises(ConfigError, match="damaged"):
        Accounts(tmp_path)
    assert not (tmp_path / module.SETUP_FILE).exists()


def test_same_password_typed_on_another_system(accounts: Accounts) -> None:
    accounts.add("Anna", "Gr\u00fc\u00dfe aus K\u00f6ln")
    assert accounts.sign_in("Anna", "Gru\u0308\u00dfe aus Ko\u0308ln").name == "Anna"


def test_too_many_wrong_tries_have_to_wait(
    accounts: Accounts, monkeypatch: pytest.MonkeyPatch
) -> None:
    for _ in range(module.MAX_FAILURES):
        with pytest.raises(SignInError, match="is wrong"):
            accounts.sign_in("Jean", "wrong")
    with pytest.raises(SignInError, match="Wait a minute"):
        accounts.sign_in("jean", PASSWORD)
    later = module.time.monotonic() + module.WAIT_SECONDS + 1
    monkeypatch.setattr(module.time, "monotonic", lambda: later)
    assert accounts.sign_in("Jean", PASSWORD).name == "Jean"


def test_setup_code_cannot_be_guessed_quickly(tmp_path: Path) -> None:
    accounts = Accounts(tmp_path)
    for _ in range(module.MAX_FAILURES):
        with pytest.raises(SignInError, match="is wrong"):
            accounts.set_up("ä", "Jean", PASSWORD)
    with pytest.raises(SignInError, match="Wait a minute"):
        accounts.set_up(accounts.setup_code, "Jean", PASSWORD)


def test_last_user_stays(accounts: Accounts) -> None:
    with pytest.raises(AccountError, match="last user"):
        accounts.remove(accounts.list()[0].id)


def test_sessions_expire_and_cannot_be_forged(
    accounts: Accounts, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = accounts.list()[0]
    session = accounts.new_session(user)
    assert accounts.session_user(session) == user
    other = accounts.add("Anna", PASSWORD)
    for forged in ("", ".", "ä", f"{user.id}.", session[:-1], session.replace(user.id, other.id)):
        assert accounts.session_user(forged) is None
    later = module.time.time() + module.SESSION_SECONDS + 1
    monkeypatch.setattr(module.time, "time", lambda: later)
    assert accounts.session_user(session) is None
