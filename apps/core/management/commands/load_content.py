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
# Demo examples: loaded next to the real content with --demo (default directory content/demo).
DEMO_FIXTURES = ("events", "blog", "observations")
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


def _read_objects(path: Path) -> list[dict[str, Any]]:
    """Read and validate a fixture file: allowed models only, no image fields."""
    try:
        objects = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CommandError(f"Cannot read {path.name}: {exc}") from exc
    if not isinstance(objects, list):
        raise CommandError(f"{path.name}: expected a JSON list of objects")
    result: list[dict[str, Any]] = []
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
        result.append(obj)
    return result


def _demo_conflicts(objects: list[dict[str, Any]]) -> list[str]:
    """Describe the pks and slugs from the objects that are already taken in the database."""
    conflicts: list[str] = []
    for obj in objects:
        label = obj["model"].lower()
        model = apps.get_model(label)
        manager = model._default_manager
        pk = obj.get("pk")
        if pk is not None and manager.filter(pk=pk).exists():
            conflicts.append(f"{label} pk={pk}")
        fields = obj.get("fields")
        if not isinstance(fields, dict):
            continue
        field_names = {f.name for f in model._meta.get_fields()}
        for key, value in fields.items():
            is_slug = key == "slug" or key.startswith("slug_")
            if is_slug and key in field_names and value and manager.filter(**{key: value}).exists():
                conflicts.append(f"{label} {key}={value!r}")
    return conflicts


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
            "--path",
            default=None,
            help="Directory with the fixtures (default: <project>/content, or content/demo "
            "with --demo).",
        )
        parser.add_argument(
            "--demo",
            action="store_true",
            help=f"Load the demo examples ({' '.join(DEMO_FIXTURES)}) next to existing content: "
            "instead of 'table is empty', checks that no pk or slug from the files is taken.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        demo: bool = options["demo"]
        default_dir = settings.BASE_DIR / "content"
        if demo:
            default_dir = default_dir / "demo"
        directory = Path(options["path"]) if options["path"] else default_dir
        names: Sequence[str] = options["names"] or (DEMO_FIXTURES if demo else CONTENT_FIXTURES)

        paths: dict[str, Path] = {}
        contents: dict[str, list[dict[str, Any]]] = {}
        counts: dict[str, int] = {}
        file_models: dict[str, set[str]] = {}
        for name in names:
            path = directory / f"{name}.json"
            if not path.is_file():
                raise CommandError(f"Fixture file not found: {path}")
            objects = _read_objects(path)
            labels = [obj["model"].lower() for obj in objects]
            paths[name] = path
            contents[name] = objects
            counts[name] = len(labels)
            file_models[name] = set(labels)

        with transaction.atomic(), translation.override("sr"):
            # The check and the load share one transaction.
            if demo:
                for name, objects in contents.items():
                    conflicts = _demo_conflicts(objects)
                    if conflicts:
                        raise CommandError(
                            f"{paths[name].name}: demo content conflicts with existing records "
                            f"({', '.join(conflicts[:5])}"
                            f"{', ...' if len(conflicts) > 5 else ''}); nothing was loaded."
                        )
            for name, labels_set in ({} if demo else file_models).items():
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
