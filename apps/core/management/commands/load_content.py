"""Load the initial site content (content/*.json) into empty tables, all or nothing."""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core import serializers
from django.core.exceptions import ValidationError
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


def _is_photo_key(key: str) -> bool:
    """Image fields and their authorship/size fields; the cover description is text."""
    if key in {"photo", "cover", "image"}:
        return True
    return key.startswith(("photo_", "cover_")) and not key.startswith("cover_alt")


def _update_objects(objects: list[dict[str, Any]], file_name: str) -> int:
    """Overwrite the fields named in the file on records that already exist (all or nothing).

    Fields that are not in the file (photos, authorship, anything edited elsewhere) stay as they
    are. Values are converted by the Django deserializer, like in ``loaddata``.
    """
    for obj in objects:
        for key in obj.get("fields") or {}:
            if _is_photo_key(key):
                raise CommandError(
                    f"{file_name}: '{key}' must not be in a file used with --update "
                    "(photos and their authorship are managed in the admin or by load_demo_media)"
                )
    models_by_label = {
        obj["model"].lower(): apps.get_model(obj["model"].lower()) for obj in objects
    }
    missing = [
        f"{obj['model'].lower()} pk={obj.get('pk')}"
        for obj in objects
        if obj.get("pk") is None
        or not models_by_label[obj["model"].lower()]._default_manager.filter(pk=obj["pk"]).exists()
    ]
    if missing:
        raise CommandError(
            f"{file_name}: records that do not exist in the database ({', '.join(missing[:5])}"
            f"{', ...' if len(missing) > 5 else ''}); nothing was updated."
        )
    for obj in objects:
        model = models_by_label[obj["model"].lower()]
        fields = obj.get("fields") or {}
        loaded = next(iter(serializers.deserialize("json", json.dumps([obj]))))
        instance = model._default_manager.get(pk=obj["pk"])
        many_to_many: dict[str, Any] = {}
        for key in fields:
            field = model._meta.get_field(key)
            if field.many_to_many:
                many_to_many[key] = (loaded.m2m_data or {}).get(key, [])
            else:
                attname = getattr(field, "attname", key)
                setattr(instance, attname, getattr(loaded.object, attname))
        try:
            instance.full_clean()
        except ValidationError as exc:
            problems = "; ".join(exc.messages)
            raise CommandError(
                f"{file_name}: {obj['model']} pk={obj['pk']} is not valid: {problems}"
            ) from exc
        instance.save()
        for key, values in many_to_many.items():
            getattr(instance, key).set(values)
    return len(objects)


class Command(BaseCommand):
    help = (
        "Load content/*.json fixtures. Refuses to run if any of the target tables is not empty, "
        "so edits made in the admin are never overwritten. Loads everything or nothing. "
        "With --update: overwrite the fields named in the files on records that already exist."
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
        parser.add_argument(
            "--update",
            action="store_true",
            help="Overwrite the fields named in the files on records that already exist (every pk "
            "must exist). Photos and fields that are not in the files are not touched.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        demo: bool = options["demo"]
        update: bool = options["update"]
        if update and demo:
            raise CommandError("--update cannot be combined with --demo")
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
            if update:
                for name, objects in contents.items():
                    count = _update_objects(objects, paths[name].name)
                    self.stdout.write(f"{name}: {count} objects updated")
                logger.info("Updated content records: %s", ", ".join(paths))
                return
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
