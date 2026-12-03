"""Create a staff (non-superuser) account in one of the volunteer groups."""

from __future__ import annotations

import getpass
import logging
import os
import secrets
import sys
from pathlib import Path
from typing import Any

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

from apps.core.groups import VOLUNTEER_GROUPS, sync_volunteer_groups

logger = logging.getLogger(__name__)


def _append_credentials(path: Path, username: str, password: str) -> None:
    """Append ``username<TAB>password`` to the file, which is kept at mode 0600."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        # Before writing: also fixes the mode of a pre-existing file.
        os.fchmod(fd, 0o600)
    except (AttributeError, OSError):  # pragma: no cover - platforms without POSIX modes
        logger.warning("Could not set mode 0600 on %s", path)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        handle.write(f"{username}\t{password}\n")


def _validate_username(user_model: Any, username: str) -> None:
    """Validate the username with the model field and reject characters that break the file."""
    if any(char in username for char in "\t\r\n"):
        raise CommandError("The username must not contain tab or line break characters.")
    try:
        user_model._meta.get_field(user_model.USERNAME_FIELD).clean(username, None)
    except ValidationError as exc:
        raise CommandError(f"Invalid username: {'; '.join(exc.messages)}") from exc


class Command(BaseCommand):
    help = (
        "Create a staff account (not a superuser) in a volunteer group. With --password-file "
        "a random password is generated and appended to that file; otherwise it is asked twice."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("username")
        parser.add_argument("--group", required=True, choices=sorted(VOLUNTEER_GROUPS))
        parser.add_argument("--email", default="")
        parser.add_argument(
            "--password-file",
            default=None,
            help="Generate a password and append 'username<TAB>password' to this file (mode 0600).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        user_model = get_user_model()
        username: str = options["username"]
        group_name = VOLUNTEER_GROUPS[options["group"]][0]
        password_file = options["password_file"]

        _validate_username(user_model, username)
        if options["email"]:
            try:
                validate_email(options["email"])
            except ValidationError as exc:
                raise CommandError(f"Invalid email: {'; '.join(exc.messages)}") from exc
        if not password_file and not sys.stdin.isatty():
            raise CommandError("No terminal to ask the password; use --password-file.")

        user = user_model(**{user_model.USERNAME_FIELD: username})
        user.email = options["email"]
        user.is_staff = True
        user.is_superuser = False

        password = secrets.token_urlsafe(18) if password_file else self._ask_password(user)

        try:
            with transaction.atomic():
                sync_volunteer_groups()
                lookup = {user_model.USERNAME_FIELD: username}
                if user_model._default_manager.filter(**lookup).exists():
                    raise CommandError(f"User '{username}' already exists.")
                user.set_password(password)
                user.save()
                user.groups.add(Group.objects.get(name=group_name))
                if password_file:
                    _append_credentials(Path(password_file), username, password)
        except IntegrityError as exc:
            raise CommandError(f"User '{username}' already exists.") from exc

        logger.info("Created volunteer %s in group %s", username, group_name)
        self.stdout.write(f"Created {username} in group '{group_name}'.")
        if password_file:
            self.stdout.write(f"Password saved to {password_file}.")

    def _ask_password(self, user: Any) -> str:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Password (again): "):
            raise CommandError("The passwords do not match.")
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        return password
