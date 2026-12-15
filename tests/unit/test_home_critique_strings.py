"""New texts of the home critique fixes (spec 2026-12-14, section 7, the table of texts; AC-41).

The English msgid is the English text; the Serbian translation is the one of the specification
(it is `content-editor`'s work, so these tests fail until `locale/sr` carries it). `%(name)s`
stays a placeholder. The last test runs `msgfmt` over the Serbian catalogue: no string of the
project may be left untranslated (what `compilemessages` + `msgfmt --statistics` would show).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from django.utils import translation
from django.utils.translation import gettext

pytestmark = pytest.mark.unit

TEXTS = [
    ("Stop the motion", "Заустави кретање"),
    ("Start the motion", "Покрени кретање"),
    ("Sky and Mars", "Небо и Марс"),
    ("Visit us", "Посетите нас"),
    ("The society", "Друштво"),
    ("Look through the telescope", "Погледајте кроз телескоп"),
    ("Planetarium", "Планетаријум"),
    (
        "Forecast for the evenings when the observatory is closed",
        "Прогноза за вечери када је опсерваторија затворена",
    ),
    (
        "Out of date: %(sources)s; the latest received data is shown.",
        "Застарели подаци: %(sources)s; приказани су последњи примљени подаци.",
    ),
    ("Add to calendar", "Додајте у календар"),
    ("Public observing at the observatory", "Јавно посматрање у опсерваторији"),
    ("Ask us about membership", "Питајте нас о чланарини"),
    ("Full darkness", "Потпуни мрак"),
    ("Nearest · %(date)s, %(time)s", "Најближе · %(date)s, %(time)s"),
    ("Nearest · ongoing, ends %(date)s", "Најближе · у току, крај: %(date)s"),
    ("Planetarium address", "Адреса планетаријума"),
]
IDS = [msgid[:40] for msgid, _ in TEXTS]


@pytest.mark.parametrize(("msgid", "serbian"), TEXTS, ids=IDS)
def test_home_critique_text_serbian_translation_is_the_one_of_the_specification(msgid, serbian):
    with translation.override("sr"):
        assert gettext(msgid) == serbian


@pytest.mark.parametrize(("msgid", "serbian"), TEXTS, ids=IDS)
def test_home_critique_text_english_translation_is_the_msgid_itself(msgid, serbian):
    with translation.override("en"):
        assert gettext(msgid) == msgid


def test_serbian_catalogue_has_no_untranslated_and_no_fuzzy_strings():
    po = Path(__file__).resolve().parents[2] / "locale" / "sr" / "LC_MESSAGES" / "django.po"
    result = subprocess.run(  # noqa: S603 - a fixed command over a repository file
        ["msgfmt", "--check-format", "--statistics", "-o", "/dev/null", str(po)],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "untranslated" not in result.stderr, result.stderr
    assert "fuzzy" not in result.stderr, result.stderr
