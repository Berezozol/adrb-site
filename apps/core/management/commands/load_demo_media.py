"""Load or remove the photos of the demo set (content/demo/media.json + content/demo/media/)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core.demo_media import DemoMediaError, load_demo_media, read_manifest, remove_demo_media


class Command(BaseCommand):
    help = (
        "Set the demo photos listed in content/demo/media.json (people, telescopes, covers, "
        "observation photos) with their authorship. Needs DEMO_CONTENT_ENABLED=true. "
        "Checks everything before writing; running it again changes nothing."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--path",
            default=None,
            help="Directory with media.json and the media/ folder "
            "(default: <project>/content/demo).",
        )
        parser.add_argument(
            "--remove",
            action="store_true",
            help="Take the photos of the manifest off the records (photos of volunteers stay).",
        )
        parser.add_argument(
            "--check-manifest",
            action="store_true",
            help="Only check the manifest schema and the authorship rules (no files, no flag).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        directory = (
            Path(options["path"]) if options["path"] else settings.BASE_DIR / "content" / "demo"
        )
        try:
            if options["check_manifest"]:
                entries = read_manifest(directory)
                self.stdout.write(f"manifest: {len(entries)} entries are valid")
                return
            if not getattr(settings, "DEMO_CONTENT_ENABLED", False):
                raise CommandError("demo content is disabled (DEMO_CONTENT_ENABLED)")
            if options["remove"]:
                self.stdout.write(f"media: {remove_demo_media(directory)} removed")
                return
            result = load_demo_media(directory)
        except DemoMediaError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"media: {result.set} set, {result.skipped} skipped")
