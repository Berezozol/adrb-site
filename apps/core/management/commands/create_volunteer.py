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
from apps.core.models import ROLE_MAX_LENGTH, UserProfile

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
        "Create a staff account (not a superuser) in a volunteer group. For an existing account "
        "with --first-name/--last-name/--role-*, only names and roles are updated (--group and "
        "--email are ignored). With --password-file "
        "a random password is generated and appended to that file; otherwise it is asked twice."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("username")
        parser.add_argument("--group", required=True, choices=sorted(VOLUNTEER_GROUPS))
        parser.add_argument("--email", default="")
        parser.add_argument("--first-name", default=None, help="Name shown as post author.")
        parser.add_argument("--last-name", default=None, help="Surname shown as post author.")
        parser.add_argument("--role-sr", default=None, help="Role after the name (Serbian).")
        parser.add_argument("--role-en", default=None, help="Role after the name (English).")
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
        profile_fields = {
            key: options[key] for key in ("role_sr", "role_en") if options[key] is not None
        }
        for key, max_length in (("first_name", 150), ("last_name", 150)):
            if options[key] is not None and len(options[key]) > max_length:
                raise CommandError(f"--{key.replace('_', '-')} is too long.")
        for key, value in profile_fields.items():
            if len(value) > ROLE_MAX_LENGTH:
                raise CommandError(f"--{key.replace('_', '-')} is too long.")
        has_profile_flags = bool(profile_fields) or any(
            options[key] is not None for key in ("first_name", "last_name")
        )
        existing = user_model._default_manager.filter(
            **{user_model.USERNAME_FIELD: username}
        ).first()
        if existing is not None and has_profile_flags:
            # A repeated run with name/role flags updates the author details only.
            self.stderr.write(
                "Warning: the account exists; --group and --email are not applied "
                "(only names and roles are updated)."
            )
            self._update_author_details(existing, options, profile_fields)
            return
        if not password_file and not sys.stdin.isatty():
            raise CommandError("No terminal to ask the password; use --password-file.")

        user = user_model(**{user_model.USERNAME_FIELD: username})
        user.email = options["email"]
        user.is_staff = True
        user.is_superuser = False
        if options["first_name"] is not None:
            user.first_name = options["first_name"].strip()
        if options["last_name"] is not None:
            user.last_name = options["last_name"].strip()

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
                if profile_fields:
                    UserProfile.objects.update_or_create(user=user, defaults=profile_fields)
                if password_file:
                    _append_credentials(Path(password_file), username, password)
        except IntegrityError as exc:
            raise CommandError(f"User '{username}' already exists.") from exc

        logger.info("Created volunteer %s in group %s", username, group_name)
        self.stdout.write(f"Created {username} in group '{group_name}'.")
        if password_file:
            self.stdout.write(f"Password saved to {password_file}.")

    def _update_author_details(
        self, user: Any, options: dict[str, Any], profile_fields: dict[str, str]
    ) -> None:
        """Set name and role of an existing account (password and groups stay as they are)."""
        with transaction.atomic():
            for key in ("first_name", "last_name"):
                if options[key] is not None:
                    setattr(user, key, options[key].strip())
            user.save(update_fields=["first_name", "last_name"])
            if profile_fields:
                UserProfile.objects.update_or_create(user=user, defaults=profile_fields)
        logger.info("Updated author details of %s", user.get_username())
        self.stdout.write(f"Updated {user.get_username()}.")

    def _ask_password(self, user: Any) -> str:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Password (again): "):
            raise CommandError("The passwords do not match.")
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        return password
