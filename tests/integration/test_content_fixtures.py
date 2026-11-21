"""The real content/*.json files load on an empty database and are complete (AC-22).

If a file is missing the tests fail loudly (content-editor has not delivered it yet).
"""

import json
from io import StringIO

import pytest
from django.conf import settings
from django.core.management import call_command

from apps.society.models import (
    HistorySection,
    Meeting,
    OpeningHours,
    Person,
    PriceItem,
    Telescope,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

CONTENT_DIR = settings.BASE_DIR / "content"
FILES = ["founders", "telescopes", "prices", "schedule"]

# Translatable fields that must be filled in both languages (spec 6.1: required ones).
REQUIRED_TRANSLATED = {
    HistorySection: ["title", "body"],
    Person: ["name"],
    Telescope: ["name"],
    PriceItem: ["name"],
    Meeting: ["name", "recurrence"],
}
PHOTO_MODELS = [Person, Telescope]


@pytest.mark.parametrize("name", FILES)
def test_content_file_exists_and_is_a_json_list(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing: content-editor has not delivered it"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, list)
    for item in data:
        assert item["model"].startswith("society.")
        assert isinstance(item["pk"], int)


@pytest.mark.parametrize("name", FILES)
def test_content_file_has_no_wp_content_links(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing"
    assert "wp-content" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", FILES)
def test_content_file_photo_fields_are_empty(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing"
    for item in json.loads(path.read_text(encoding="utf-8")):
        assert item["fields"].get("photo", "") == "", item


@pytest.fixture
def loaded():
    out = StringIO()
    call_command("load_content", stdout=out)
    return out.getvalue()


def test_load_content_real_files_load_on_empty_database(loaded):
    # Reaching here means no CommandError / IntegrityError / ValidationError on loaddata.
    total = sum(
        m.objects.count()
        for m in (HistorySection, Person, Telescope, PriceItem, OpeningHours, Meeting)
    )
    expected = sum(
        len(json.loads((CONTENT_DIR / f"{n}.json").read_text(encoding="utf-8"))) for n in FILES
    )
    assert total == expected


@pytest.mark.parametrize("model", list(REQUIRED_TRANSLATED), ids=lambda m: m.__name__)
def test_content_required_translated_fields_filled_in_sr_and_en(loaded, model):
    for obj in model.objects.all():
        for field in REQUIRED_TRANSLATED[model]:
            for lang in ("sr", "en"):
                value = getattr(obj, f"{field}_{lang}")
                assert value and value.strip(), f"{model.__name__} pk={obj.pk}: {field}_{lang}"


@pytest.mark.parametrize("model", PHOTO_MODELS, ids=lambda m: m.__name__)
def test_content_loaded_objects_have_no_photo(loaded, model):
    assert not [o.pk for o in model.objects.all() if o.photo]


def test_content_hours_are_valid_after_load(loaded):
    for hours in OpeningHours.objects.all():
        hours.full_clean()
