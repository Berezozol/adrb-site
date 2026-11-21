"""load_content command on small fixtures in a temporary directory (AC-21)."""

import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.society.models import (
    HistorySection,
    Meeting,
    OpeningHours,
    Person,
    PriceItem,
    Telescope,
)
from tests.society_factories import make_telescope

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

ALL_MODELS = [HistorySection, Person, Telescope, PriceItem, OpeningHours, Meeting]


def _obj(model: str, pk: int, **fields):
    return {"model": f"society.{model}", "pk": pk, "fields": fields}


FIXTURES = {
    "founders": [
        _obj(
            "historysection",
            1,
            title="Почеци",
            title_sr="Почеци",
            title_en="Beginnings",
            body="Текст",
            body_sr="Текст",
            body_en="Text",
            order=1,
        ),
        _obj(
            "person",
            1,
            name="Руђер",
            name_sr="Руђер",
            name_en="Ruder",
            role="founder",
            year_from=1934,
            year_to=1946,
            photo="",
            order=1,
        ),
        _obj(
            "person",
            2,
            name="Друга",
            name_sr="Друга",
            name_en="Second",
            role="board",
            photo="",
            order=2,
        ),
    ],
    "telescopes": [
        _obj(
            "telescope",
            1,
            name="Рефрактор",
            name_sr="Рефрактор",
            name_en="Refractor",
            kind="refractor",
            aperture_mm=102,
            focal_length_mm=1000,
            photo="",
            order=1,
        ),
    ],
    "prices": [
        _obj(
            "priceitem",
            1,
            category="observatory",
            name="Одрасли",
            name_sr="Одрасли",
            name_en="Adults",
            price_rsd=100,
            valid_from="2026-01-01",
            order=1,
        ),
        _obj(
            "priceitem",
            2,
            category="membership",
            name="Чланарина",
            name_sr="Чланарина",
            name_en="Membership",
            price_rsd=1400,
            order=2,
        ),
    ],
    "schedule": [
        _obj(
            "openinghours",
            1,
            venue="observatory",
            weekdays=[5, 6],
            opens_at="20:00:00",
            closes_at="22:00:00",
            season="all",
            order=1,
        ),
        _obj(
            "meeting",
            1,
            name="Састанак",
            name_sr="Састанак",
            name_en="Meeting",
            recurrence="сваког понедељка",
            recurrence_sr="сваког понедељка",
            recurrence_en="every Monday",
            starts_at="18:00:00",
            order=1,
        ),
    ],
}


@pytest.fixture
def content_dir(tmp_path):
    directory = tmp_path / "content"
    directory.mkdir()
    for name, objects in FIXTURES.items():
        (directory / f"{name}.json").write_text(json.dumps(objects), encoding="utf-8")
    return directory


def _counts():
    return {m.__name__: m.objects.count() for m in ALL_MODELS}


def _run(directory, *names):
    out = StringIO()
    call_command("load_content", *names, "--path", str(directory), stdout=out)
    return out.getvalue()


def test_load_content_empty_tables_loads_all_objects_with_both_languages(content_dir):
    _run(content_dir)
    assert _counts() == {
        "HistorySection": 1,
        "Person": 2,
        "Telescope": 1,
        "PriceItem": 2,
        "OpeningHours": 1,
        "Meeting": 1,
    }
    person = Person.objects.get(pk=1)
    assert (person.name_sr, person.name_en) == ("Руђер", "Ruder")
    assert (person.year_from, person.year_to) == (1934, 1946)
    hours = OpeningHours.objects.get()
    assert hours.weekdays == [5, 6]
    assert str(hours.opens_at) == "20:00:00"
    meeting = Meeting.objects.get()
    assert (meeting.recurrence_sr, meeting.recurrence_en) == ("сваког понедељка", "every Monday")
    assert PriceItem.objects.get(pk=2).price_rsd == 1400
    assert Telescope.objects.get().name_en == "Refractor"


def test_load_content_reports_object_count_per_file(content_dir):
    lines = _run(content_dir).splitlines()
    assert lines == [
        "founders: 3 objects loaded",
        "telescopes: 1 objects loaded",
        "prices: 2 objects loaded",
        "schedule: 2 objects loaded",
    ]


def test_load_content_named_file_loads_only_that_file(content_dir):
    _run(content_dir, "telescopes")
    assert _counts()["Telescope"] == 1
    assert sum(_counts().values()) == 1


def test_load_content_nonempty_table_raises_and_changes_nothing(content_dir):
    make_telescope(name_sr="Волонтерски унос")
    with pytest.raises(CommandError) as exc_info:
        _run(content_dir)
    message = str(exc_info.value).lower()
    assert "telescope" in message
    assert "1" in message
    assert _counts() == {
        "HistorySection": 0,
        "Person": 0,
        "Telescope": 1,
        "PriceItem": 0,
        "OpeningHours": 0,
        "Meeting": 0,
    }
    assert Telescope.objects.get().name_sr == "Волонтерски унос"


def test_load_content_nonempty_table_of_later_file_blocks_earlier_files(content_dir):
    PriceItem.objects.create(category="observatory", name_sr="Ручно", price_rsd=1)
    with pytest.raises(CommandError):
        _run(content_dir)
    assert HistorySection.objects.count() == 0
    assert Person.objects.count() == 0


def test_load_content_second_run_refuses_and_keeps_first_load(content_dir):
    _run(content_dir)
    Person.objects.filter(pk=1).update(name_sr="Исправљено у админци")
    with pytest.raises(CommandError):
        _run(content_dir)
    assert Person.objects.get(pk=1).name_sr == "Исправљено у админци"
    assert Person.objects.count() == 2


def test_load_content_missing_file_raises_and_loads_nothing(content_dir):
    (content_dir / "prices.json").unlink()
    with pytest.raises(CommandError, match="prices"):
        _run(content_dir)
    assert sum(_counts().values()) == 0


def test_load_content_missing_directory_raises_command_error(tmp_path):
    with pytest.raises(CommandError):
        _run(tmp_path / "does-not-exist")


def test_load_content_empty_list_file_is_valid_and_loads_zero_objects(content_dir):
    (content_dir / "telescopes.json").write_text("[]", encoding="utf-8")
    _run(content_dir)
    assert Telescope.objects.count() == 0
    assert Person.objects.count() == 2


def test_load_content_malformed_json_aborts_without_partial_load(content_dir):
    (content_dir / "schedule.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(CommandError):
        _run(content_dir)
    assert sum(_counts().values()) == 0


@pytest.mark.parametrize(
    ("label", "fields"),
    [
        ("auth.user", {"username": "intruder", "password": "x", "is_superuser": True}),
        ("core.sitesettings", {"society_name": "Hijacked", "society_name_sr": "Hijacked"}),
    ],
    ids=["auth-user", "site-settings"],
)
def test_load_content_model_outside_whitelist_raises_and_loads_nothing(content_dir, label, fields):
    from django.contrib.auth import get_user_model

    from apps.core.models import SiteSettings

    path = content_dir / "founders.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    objects.append({"model": label, "pk": 99, "fields": fields})
    path.write_text(json.dumps(objects), encoding="utf-8")
    name_before = SiteSettings.load().society_name_sr
    with pytest.raises(CommandError) as exc_info:
        _run(content_dir)
    assert label in str(exc_info.value).lower()
    assert get_user_model().objects.count() == 0
    assert SiteSettings.load().society_name_sr == name_before
    assert sum(_counts().values()) == 0


@pytest.mark.parametrize("model", ["person", "telescope"])
def test_load_content_nonempty_photo_raises_and_loads_nothing(content_dir, model):
    name = "founders" if model == "person" else "telescopes"
    path = content_dir / f"{name}.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    target = next(o for o in objects if o["model"] == f"society.{model}")
    target["fields"]["photo"] = "society/people/someone.png"
    path.write_text(json.dumps(objects), encoding="utf-8")
    with pytest.raises(CommandError, match="photo"):
        _run(content_dir)
    assert sum(_counts().values()) == 0
