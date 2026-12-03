"""create_volunteer: staff account in a volunteer group, password never printed (stage R2,
AC-6, AC-7)."""

import logging
import stat
import sys
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from tests.group_helpers import BOARD_GROUP, EDITOR_GROUP

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def _run(*args):
    out, err = StringIO(), StringIO()
    call_command("create_volunteer", *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def _password_in(path, username: str) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    (line,) = [ln for ln in lines if ln.startswith(f"{username}\t")]
    return line.split("\t", 1)[1]


def _file_is_empty_or_missing(path) -> bool:
    return not path.exists() or path.read_text(encoding="utf-8") == ""


def test_create_volunteer_editor_makes_staff_non_superuser_in_the_editor_group(tmp_path):
    _run("ana", "--group", "editor", "--password-file", str(tmp_path / "v.txt"))
    user = get_user_model().objects.get(username="ana")
    assert user.is_staff is True
    assert user.is_superuser is False
    assert user.is_active is True
    assert list(user.groups.values_list("name", flat=True)) == [EDITOR_GROUP]


def test_create_volunteer_board_puts_the_user_in_the_board_group(tmp_path):
    _run("milan", "--group", "board", "--password-file", str(tmp_path / "v.txt"))
    user = get_user_model().objects.get(username="milan")
    assert user.is_staff is True
    assert user.is_superuser is False
    assert list(user.groups.values_list("name", flat=True)) == [BOARD_GROUP]


def test_create_volunteer_email_option_is_saved(tmp_path):
    args = ("ana", "--group", "editor", "--email", "ana@adrb.test")
    _run(*args, "--password-file", str(tmp_path / "v.txt"))
    assert get_user_model().objects.get(username="ana").email == "ana@adrb.test"


def test_create_volunteer_password_file_has_tab_separated_line_and_the_password_works(tmp_path):
    path = tmp_path / "v.txt"
    _run("ana", "--group", "editor", "--password-file", str(path))
    password = _password_in(path, "ana")
    assert len(password) >= 20  # secrets.token_urlsafe(18) gives 24 characters
    assert password == password.strip()
    user = get_user_model().objects.get(username="ana")
    assert user.check_password(password)
    assert user.password != password
    assert password not in user.password  # stored as a hash (the test hasher is fast, not plain)
    assert "$" in user.password


def test_create_volunteer_password_is_not_in_stdout_stderr_or_log(tmp_path, caplog):
    path = tmp_path / "v.txt"
    with caplog.at_level(logging.DEBUG):
        out, err = _run("ana", "--group", "editor", "--password-file", str(path))
    password = _password_in(path, "ana")
    assert password not in out
    assert password not in err
    assert password not in caplog.text
    assert password not in "".join(r.getMessage() for r in caplog.records)


def test_create_volunteer_creates_missing_directory_and_restricts_the_file(tmp_path):
    path = tmp_path / "nested" / ".local" / "volunteers.txt"
    _run("ana", "--group", "editor", "--password-file", str(path))
    assert path.is_file()
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_create_volunteer_appends_to_an_existing_file_with_distinct_passwords(tmp_path):
    path = tmp_path / "v.txt"
    _run("ana", "--group", "editor", "--password-file", str(path))
    _run("milan", "--group", "board", "--password-file", str(path))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert [ln.split("\t")[0] for ln in lines] == ["ana", "milan"]
    assert _password_in(path, "ana") != _password_in(path, "milan")


def test_create_volunteer_existing_username_raises_and_changes_nothing(tmp_path):
    existing = get_user_model().objects.create_user("ana", "old@adrb.test", "old-password-1")
    path = tmp_path / "v.txt"
    with pytest.raises(CommandError, match="ana"):
        _run("ana", "--group", "editor", "--password-file", str(path))
    existing.refresh_from_db()
    assert existing.check_password("old-password-1")
    assert existing.is_staff is False
    assert existing.email == "old@adrb.test"
    assert existing.groups.count() == 0
    assert get_user_model().objects.count() == 1
    assert _file_is_empty_or_missing(path)


def test_create_volunteer_unknown_group_raises_and_creates_nothing(tmp_path):
    path = tmp_path / "v.txt"
    with pytest.raises(CommandError):
        _run("ana", "--group", "admins", "--password-file", str(path))
    assert get_user_model().objects.count() == 0
    assert _file_is_empty_or_missing(path)


def test_create_volunteer_without_password_file_and_without_tty_raises(monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(CommandError):
        _run("ana", "--group", "editor")
    assert get_user_model().objects.count() == 0


@pytest.mark.parametrize(
    ("username", "extra"),
    [
        ("an\ta", []),
        ("an\na", []),
        ("a" * 151, []),
        ("ana", ["--email", "not-an-email"]),
    ],
    ids=["tab-in-name", "newline-in-name", "name-over-150", "bad-email"],
)
def test_create_volunteer_invalid_input_raises_and_creates_nothing(tmp_path, username, extra):
    path = tmp_path / "v.txt"
    with pytest.raises(CommandError):
        _run(username, "--group", "editor", *extra, "--password-file", str(path))
    assert get_user_model().objects.count() == 0
    assert _file_is_empty_or_missing(path)
