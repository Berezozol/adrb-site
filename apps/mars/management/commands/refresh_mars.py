from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.mars.services import refresh_mars


class Command(BaseCommand):
    help = (
        "Fetch the newest Mars rover photos and download their previews "
        "(makes live requests to the Mars API and to the preview hosts)."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        report = refresh_mars(timezone.now())
        for line in report.lines:
            self.stdout.write(line)
        if report.errors:
            raise CommandError("; ".join(report.errors))
