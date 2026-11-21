"""Load the initial site content (content/*.json) into empty tables, all or nothing."""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import translation

logger = logging.getLogger(__name__)

CONTENT_FIXTURES = ("founders", "telescopes", "prices", "schedule", "events", "blog")
# Only these models may be loaded from content files.
ALLOWED_MODELS = frozenset(
    {
        "society.historysection",
        "society.person",
        "society.telescope",
        "society.priceitem",
        "society.openinghours",
        "society.meeting",
        "events.event",
        "blog.post",
        "blog.tag",
    }
)


def _models_in(path: Path) -> list[str]:
    try:
        objects = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CommandError(f"Cannot read {path.name}: {exc}") from exc
    if not isinstance(objects, list):
        raise CommandError(f"{path.name}: expected a JSON list of objects")
    labels: list[str] = []
    for obj in objects:
        label = obj.get("model") if isinstance(obj, dict) else None
        if not isinstance(label, str):
            raise CommandError(f"{path.name}: an object has no 'model' key")
        if label.lower() not in ALLOWED_MODELS:
            raise CommandError(f"{path.name}: model '{label}' is not allowed in content files")
        fields = obj.get("fields")
        if isinstance(fields, dict):
            for image_field in ("photo", "cover"):
                if fields.get(image_field):
                    raise CommandError(
                        f"{path.name}: '{label}' must not set '{image_field}' "
                        "(upload it in the admin)"
                    )
        labels.append(label.lower())
    return labels


class Command(BaseCommand):
    help = (
        "Load content/*.json fixtures. Refuses to run if any of the target tables is not empty, "
        "so edits made in the admin are never overwritten. Loads everything or nothing."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "names", nargs="*", help=f"Fixture names (default: {' '.join(CONTENT_FIXTURES)})."
        )
        parser.add_argument(
            "--path", default=None, help="Directory with the fixtures (default: <project>/content)."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        directory = Path(options["path"]) if options["path"] else settings.BASE_DIR / "content"
        names: Sequence[str] = options["names"] or CONTENT_FIXTURES

        paths: dict[str, Path] = {}
        counts: dict[str, int] = {}
        file_models: dict[str, set[str]] = {}
        for name in names:
            path = directory / f"{name}.json"
            if not path.is_file():
                raise CommandError(f"Fixture file not found: {path}")
            labels = _models_in(path)
            paths[name] = path
            counts[name] = len(labels)
            file_models[name] = set(labels)

        with transaction.atomic(), translation.override("sr"):
            # The check and the load share one transaction.
            for name, labels_set in file_models.items():
                for label in sorted(labels_set):
                    existing = apps.get_model(label)._default_manager.count()
                    if existing:
                        raise CommandError(
                            f"{paths[name].name}: table of {label} is not empty "
                            f"({existing} records); nothing was loaded."
                        )
            for name, path in paths.items():
                call_command("loaddata", str(path), verbosity=0)
                self.stdout.write(f"{name}: {counts[name]} objects loaded")
        logger.info("Loaded content fixtures: %s", ", ".join(paths))
