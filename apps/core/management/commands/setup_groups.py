"""Create or repair the volunteer permission groups."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from apps.core.groups import sync_volunteer_groups


class Command(BaseCommand):
    help = "Create the volunteer groups and set exactly the permissions defined in code."

    def handle(self, *args: Any, **options: Any) -> None:
        for name, count in sync_volunteer_groups().items():
            self.stdout.write(f"{name}: {count} permissions")
