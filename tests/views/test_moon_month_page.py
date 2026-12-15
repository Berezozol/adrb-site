"""The lunar month on `/nebo/` and the next four phases on the home page (demo content spec 6.4;
AC-19 .. AC-22). Time is frozen at 2026-12-15 15:00Z (16:00 Belgrade); the rows are the set M1
of `tests/moon_factories.py` (principal phases on the nights 12-17, 12-23, 12-31, 01-07).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import translation

from apps.core.transliteration import cyr_to_lat
from apps.sky.models import MoonPhase
from apps.sky.moon_month import moon_lit_path
from tests.html_helpers import CYRILLIC, Node, href_of, parse
from tests.moon_factories import PRINCIPAL, START, make_moon_nights

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_moon_now", "no_site_url"),
]

SKY = "/{lang}/nebo/"
HOME = "/{lang}/"
PHASES = ["new_moon", "first_quarter", "full_moon", "last_quarter"]
PHASE_NIGHTS = [date(2026, 12, 17), date(2026, 12, 23), date(2026, 12, 31), date(2027, 1, 7)]
# Belgrade local time of the four moments (winter, UTC+1)
LOCAL_MOMENTS = [
    "2026-12-17T20:40:00+01:00",
    "2026-12-24T02:14:00+01:00",
    "2026-12-31T23:30:00+01:00",
    "2027-01-07T13:05:00+01:00",
]


def fetch(client, path: str, **params) -> Node:
    response = client.get(path, params) if params else client.get(path)
    assert response.status_code == 200, f"{path}: {response.status_code}"
    return parse(response.content.decode())


def label(phase: str, lang: str) -> str:
    """The name of a phase as the site writes it in the language."""
    with translation.override("sr" if lang == "sr-latn" else lang):
        text = str(MoonPhase(phase).label)
    return cyr_to_lat(text) if lang == "sr-latn" else text


@pytest.fixture
def month():
    make_moon_nights()


# --- AC-19: the scale ---------------------------------------------------------------------------


def test_sky_page_scale_has_30_days_in_date_order_with_data_attributes(client, month):
    block = fetch(client, SKY.format(lang="sr")).one("moon-month")
    days = block.find_all("moon-day")
    assert [d.get("data-date") for d in days] == [
        (START + timedelta(days=n)).isoformat() for n in range(30)
    ]
    assert all(d.get("data-phase") and d.get("data-illumination") is not None for d in days)
    assert all(d.get("data-waxing") in ("1", "0") for d in days)


def test_sky_page_scale_day_values_come_from_the_rows(client, month):
    days = {
        d.get("data-date"): d
        for d in fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-day")
    }
    quarter = days["2026-12-23"]
    assert (quarter.get("data-phase"), quarter.get("data-illumination")) == ("first_quarter", "50")
    assert quarter.get("data-waxing") == "1"
    assert days["2026-12-31"].get("data-phase") == "full_moon"
    assert days["2026-12-31"].get("data-waxing") == "0"  # full moon at 23:30, before midnight
    assert days["2026-12-17"].get("data-waxing") == "1"
    assert days["2026-12-19"].get("data-illumination") == "10"
    assert days["2027-01-03"].get("data-waxing") == "0"


def test_sky_page_scale_marks_the_principal_days(client, month):
    days = fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-day")
    assert [d.get("data-date") for d in days if d.get("data-principal") == "1"] == [
        n.isoformat() for n in PHASE_NIGHTS
    ]


def test_sky_page_each_day_draws_the_path_of_its_lit_part(client, month):
    days = fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-day")
    for day in days:
        waxing = day.get("data-waxing") == "1"
        expected = moon_lit_path(int(day.get("data-illumination")), waxing)
        path = day.one("moon-day-path")
        assert (path.get("d") or "") == expected, day.get("data-date")
    assert (days[8].one("moon-day-path").get("d")) == "M50 6A44 44 0 0 1 50 94Z"  # 12-23, 50 %


def test_sky_page_lists_the_four_principal_phases_with_name_and_local_time(client, month):
    items = fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-phase-item")
    assert [i.get("data-phase") for i in items] == PHASES
    for item, phase, moment in zip(items, PHASES, LOCAL_MOMENTS, strict=True):
        assert label(phase, "sr") in item.text
        time_tag = item.find_all(tag="time")[0]
        assert time_tag.get("datetime") == moment


def test_sky_page_phase_after_midnight_shows_the_next_date_and_time(client, month):
    item = fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-phase-item")[1]
    assert "02:14" in item.text
    assert "24. дец" in item.text and "23. дец" not in item.text


def test_sky_page_big_moon_shows_the_first_day(client, month):
    big = fetch(client, SKY.format(lang="sr")).one("moon-month").one("moon-month-big")
    assert big.get("data-date") == "2026-12-15"
    caption = fetch(client, SKY.format(lang="sr")).one("moon-month-caption")
    assert "9" in caption.text and label("waning_crescent", "sr") in caption.text


def test_sky_page_with_a_date_starts_the_scale_on_that_date(client):
    make_moon_nights(START, 50)
    root = fetch(client, SKY.format(lang="sr"), datum="2027-01-01")
    days = root.one("moon-month").find_all("moon-day")
    assert days[0].get("data-date") == "2027-01-01"
    assert days[-1].get("data-date") == "2027-01-30"
    assert root.one("moon-month").one("moon-month-big").get("data-date") == "2027-01-01"


def test_sky_page_the_block_has_the_anchor_for_the_home_link(client, month):
    from tests.html_helpers import find_by_id

    assert find_by_id(fetch(client, SKY.format(lang="sr")), "moon-month") is not None


def test_sky_page_without_rows_beyond_tonight_shows_only_the_existing_days(client):
    make_moon_nights(count=3)
    days = fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-day")
    assert [d.get("data-date") for d in days] == ["2026-12-15", "2026-12-16", "2026-12-17"]


# --- AC-20: languages ---------------------------------------------------------------------------


def test_sky_page_in_english_uses_english_phase_names(client, month):
    block = fetch(client, SKY.format(lang="en")).one("moon-month")
    items = block.find_all("moon-phase-item")
    assert "Full Moon" in items[2].text
    assert "First quarter" in items[1].text
    assert "New Moon" in items[0].text and "Last quarter" in items[3].text
    assert not CYRILLIC.search(block.text)
    assert "24 Dec" in items[1].text and "02:14" in items[1].text


def test_sky_page_in_serbian_latin_has_no_cyrillic_in_the_block(client, month):
    block = fetch(client, SKY.format(lang="sr-latn")).one("moon-month")
    assert CYRILLIC.findall(block.text) == []
    items = block.find_all("moon-phase-item")
    assert label("full_moon", "sr-latn") in items[2].text
    assert all(CYRILLIC.search(i.text) is None for i in items)
    bad = [
        (d.tag, k, v)
        for d in block.descendants()
        for k, v in d.attrs.items()
        if CYRILLIC.search(v or "")
    ]
    assert bad == []


def test_sky_page_in_serbian_uses_cyrillic_names(client, month):
    block = fetch(client, SKY.format(lang="sr")).one("moon-month")
    assert CYRILLIC.search(block.find_all("moon-phase-item")[2].text)


# --- AC-21: the home page -----------------------------------------------------------------------


def test_home_shows_the_next_four_phases_with_date_and_time(client, month):
    block = fetch(client, HOME.format(lang="sr")).one("moon-next-phases")
    items = block.find_all("moon-next-phase")
    assert [i.get("data-phase") for i in items] == PHASES
    assert label("new_moon", "sr") in items[0].text and "20:40" in items[0].text
    assert "17" in items[0].text
    assert "24. дец" in items[1].text and "02:14" in items[1].text
    assert "31" in items[2].text and "23:30" in items[2].text
    assert "13:05" in items[3].text


def test_home_next_phases_in_english(client, month):
    items = (
        fetch(client, HOME.format(lang="en")).one("moon-next-phases").find_all("moon-next-phase")
    )
    assert "New Moon" in items[0].text and "17 Dec" in items[0].text
    assert "First quarter" in items[1].text and "24 Dec" in items[1].text


def test_home_next_phases_link_goes_to_the_scale_on_the_sky_page(client, month):
    link = fetch(client, HOME.format(lang="sr")).one("moon-month-link")
    assert href_of(link) == "/sr/nebo/#moon-month"
    assert (
        fetch(client, HOME.format(lang="en")).one("moon-month-link").get("href")
        == "/en/nebo/#moon-month"
    )


def test_home_next_phases_skip_the_phase_of_a_past_night(client):
    principal = {
        date(2026, 12, 12): ("full_moon", datetime(2026, 12, 12, 10, 0, tzinfo=UTC)),
        **{k: v for k, v in PRINCIPAL.items()},
    }
    make_moon_nights(START - timedelta(days=6), 40, principal=principal)
    items = (
        fetch(client, HOME.format(lang="sr")).one("moon-next-phases").find_all("moon-next-phase")
    )
    assert [i.get("data-phase") for i in items] == PHASES


def test_home_without_moon_rows_has_no_block_and_the_page_works(client):
    response = client.get(HOME.format(lang="sr"))
    assert response.status_code == 200
    root = parse(response.content.decode())
    assert root.find_all("moon-next-phases") == []
    assert root.find_all("moon-month-link") == []


def test_sky_page_without_moon_rows_has_no_scale_and_the_page_works(client):
    response = client.get(SKY.format(lang="sr"))
    assert response.status_code == 200
    assert parse(response.content.decode()).find_all("moon-month") == []


# --- AC-22: queries -----------------------------------------------------------------------------


def count_queries(client, path: str) -> int:
    client.get(path)  # warm up caches (content types, site settings)
    with CaptureQueriesContext(connection) as queries:
        assert client.get(path).status_code == 200
    return len(queries)


@pytest.mark.parametrize(
    ("page", "target"),
    [(SKY, "apps.sky.views.moon_month"), (HOME, "apps.sky.templatetags.sky_tags.next_phases")],
    ids=["sky", "home"],
)
def test_moon_block_costs_at_most_one_query_more_than_the_page_without_it(
    client, monkeypatch, page, target
):
    make_moon_nights()
    path = page.format(lang="sr")
    with_block = count_queries(client, path)
    monkeypatch.setattr(target, lambda *args, **kwargs: () if target.endswith("phases") else None)
    without_block = count_queries(client, path)
    assert with_block - without_block <= 1
    assert with_block > 0


@pytest.mark.parametrize("page", [SKY, HOME], ids=["sky", "home"])
def test_moon_block_queries_do_not_grow_with_the_number_of_days(client, page):
    make_moon_nights(count=3)
    few = count_queries(client, page.format(lang="sr"))
    make_moon_nights(START + timedelta(days=3), 27)
    many = count_queries(client, page.format(lang="sr"))
    assert many == few


def test_the_moments_in_the_page_are_aware_datetimes_in_belgrade(client, month):
    items = fetch(client, SKY.format(lang="sr")).one("moon-month").find_all("moon-phase-item")
    for item in items:
        moment = datetime.fromisoformat(item.find_all(tag="time")[0].get("datetime"))
        assert moment.utcoffset() == timedelta(hours=1)
