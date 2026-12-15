"""Design pass after the critique (variant A): the invite strip, the event date badge, the home
bands and the prices plaque icon.

Conditions: H (the observatory on Fridays and Saturdays from 20:00), S (site settings), the moment
T1 (Thursday 2026-12-10 16:00 Belgrade). The next public evening is Friday 2026-12-11.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.society.models import OpeningHours
from tests.blog_factories import make_post
from tests.events_factories import bg, make_event
from tests.html_helpers import (
    Node,
    classes,
    document_order,
    find_by_id,
    href_of,
    parse,
    raw_text,
)
from tests.mars_factories import make_m1
from tests.sky_factories import (
    T1,
    make_cover,
    make_night,
    make_observatory_hours,
    make_site_settings,
)
from tests.society_factories import make_price

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "no_site_url", "forecast_mock", "isolated_media", "mars_public_url_unset"
    ),
]

FRIDAY_AFTERNOON = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)  # Friday 16:00 Belgrade
WHEN = {
    "sr": "Следеће јавно посматрање: петак, 11. децембар, од 20:00",
    "en": "Next public observing: Friday, 11 December, from 20:00",
    "sr-latn": "Sledeće javno posmatranje: petak, 11. decembar, od 20:00",
}
LANGS = list(WHEN)
STRIP_PAGES = ["dogadjaji/", "blog/"]
BLOCK_PAGES = ["prognoza", "nebo", "mars"]


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def get(client, path: str, at: datetime = T1) -> str:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return response.content.decode()


def fetch(client, path: str, at: datetime = T1) -> Node:
    return parse(get(client, path, at))


def path_of(href: str) -> str:
    return href.removeprefix("http://testserver")


def main_of(root: Node) -> Node:
    return find_by_id(root, "main")


# --- 1. the invite strip -------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page", STRIP_PAGES, ids=["events", "blog"])
def test_invite_strip_names_the_next_public_evening_in_every_language(client, lang, page):
    strip = fetch(client, f"/{lang}/{page}").one("invite-strip")
    assert strip.one("invite-strip-when").text == WHEN[lang]


@pytest.mark.parametrize("page", STRIP_PAGES, ids=["events", "blog"])
def test_invite_strip_is_not_a_section_and_has_no_filled_button(client, page):
    strip = fetch(client, f"/sr/{page}").one("invite-strip")
    assert strip.tag != "section"
    assert strip.find_all(tag="section") == []
    filled = [
        n for n in strip.descendants() if "btn" in classes(n) and "secondary" not in classes(n)
    ]
    assert filled == []


@pytest.mark.parametrize("page", STRIP_PAGES, ids=["events", "blog"])
def test_invite_strip_without_directions_links_to_the_contact_page(client, page):
    link = fetch(client, f"/sr/{page}").one("invite-strip").one("invite-strip-link")
    assert link.tag == "a"
    assert link.text == "Адреса и контакт"
    assert path_of(href_of(link)) == "/sr/kontakt/#directions"


@pytest.mark.parametrize(
    ("lang", "text"), [("sr", "Како доћи"), ("en", "How to get there"), ("sr-latn", "Kako doći")]
)
def test_invite_strip_with_directions_links_to_the_directions_anchor(client, lang, text):
    make_site_settings(directions_sr="Аутобус 31.", directions_en="Bus 31.")
    link = fetch(client, f"/{lang}/dogadjaji/").one("invite-strip-link")
    assert link.text == text
    assert path_of(href_of(link)) == f"/{lang}/kontakt/#directions"


def test_invite_strip_on_the_evening_itself_says_we_observe_tonight(client):
    when = fetch(client, "/sr/dogadjaji/", FRIDAY_AFTERNOON).one("invite-strip-when")
    assert when.text == "Вечерас посматрамо од 20:00"


@pytest.mark.parametrize("page", STRIP_PAGES, ids=["events", "blog"])
def test_invite_strip_without_observatory_hours_is_absent(client, page):
    OpeningHours.objects.all().delete()
    assert fetch(client, f"/sr/{page}").find_all("invite-strip") == []


@pytest.mark.parametrize("lang", LANGS)
def test_home_page_has_no_invite_strip(client, lang):
    root = fetch(client, f"/{lang}/")
    assert root.find_all("invite-strip") == []
    assert root.find_all("invite-strip-when") == []
    assert root.find_all("invite-strip-link") == []


FORECAST_TABLES = ("sky_forecastsnapshot", "sky_forecastpoint", "sky_skytonight")


@pytest.mark.parametrize("page", ["dogadjaji/", "blog/"], ids=["events", "blog"])
def test_invite_strip_pages_do_not_read_the_forecast(client, page):
    make_night(datetime(2026, 12, 11).date())
    make_cover([datetime(2026, 12, 10).date(), datetime(2026, 12, 11).date()], now=T1)
    with time_machine.travel(T1, tick=False), CaptureQueriesContext(connection) as captured:
        response = client.get(f"/sr/{page}")
    assert response.status_code == 200
    assert parse(response.content.decode()).one("invite-strip")
    touched = [
        q["sql"] for q in captured.captured_queries if any(t in q["sql"] for t in FORECAST_TABLES)
    ]
    assert touched == []


@pytest.mark.parametrize(
    ("page", "after", "before"),
    [
        ("dogadjaji/", "page-events", "event-filter"),
        ("blog/", "page-blog", "blog-filter"),
    ],
    ids=["events", "blog"],
)
def test_invite_strip_stands_under_the_page_heading_and_before_the_filter(
    client, page, after, before
):
    make_event(starts_at=bg(2026, 12, 18, 19), ends_at=bg(2026, 12, 18, 21))
    root = fetch(client, f"/sr/{page}")
    order = document_order(root)
    h1 = next(n for n in order if n.tag == "h1" and n in root.one(after).descendants())
    strip = root.one("invite-strip")
    filters = root.find_all(before) or [
        n for n in order if n.tag == "nav" and "event-filter" in classes(n)
    ]
    assert filters, "the filter was not found"
    assert order.index(h1) < order.index(strip) < order.index(filters[0])
    assert strip in root.one(after).descendants()


@pytest.mark.parametrize("name", BLOCK_PAGES)
def test_sky_pages_keep_the_block_and_have_no_strip(client, name):
    root = fetch(client, f"/sr/{name}/")
    assert root.find_all("invite-strip") == []
    block = root.one("next-visit")
    assert block.tag == "section"
    assert block.one("next-visit-when").text == WHEN["sr"]
    order = list(main_of(root).descendants())
    sections = [n for n in order if n.tag == "section"]
    if name == "prognoza":  # N10 (AC-86): the sources note goes after the invitation
        assert order.index(block) < order.index(root.one("forecast-sources"))
    else:
        assert sections[-1] is block


# --- 3. the date badge of event cards ------------------------------------------------------------

MONTH = {"sr": "Дец.", "en": "Dec", "sr-latn": "Dec."}


@pytest.mark.parametrize("lang", LANGS)
def test_home_event_card_starts_with_a_hidden_date_badge(client, lang):
    make_event(starts_at=bg(2026, 12, 18, 19), ends_at=bg(2026, 12, 18, 21))
    card = fetch(client, f"/{lang}/").one("home-events").one("event-card")
    first = next(c for c in card.children if isinstance(c, Node))
    assert first.tag == "span"
    assert "event-date" in classes(first)
    assert first.get("aria-hidden") == "true"
    assert first.get("data-testid") == "event-date"
    day = [n for n in first.descendants() if "event-date-day" in classes(n)]
    month = [n for n in first.descendants() if "event-date-month" in classes(n)]
    assert [d.text for d in day] == ["18"]
    assert [m.text for m in month] == [MONTH[lang]]


def test_event_card_day_has_no_leading_zero(client):
    make_event(starts_at=bg(2027, 1, 5, 19), ends_at=bg(2027, 1, 5, 21))
    card = fetch(client, "/sr/").one("home-events").one("event-card")
    (day,) = [n for n in card.descendants() if "event-date-day" in classes(n)]
    assert day.text == "5"


def test_event_card_date_badge_belongs_to_the_belgrade_day_not_utc(client):
    # 00:30 Belgrade on 19 Dec is 23:30 UTC on 18 Dec.
    make_event(starts_at=bg(2026, 12, 19, 0, 30), ends_at=bg(2026, 12, 19, 2))
    card = fetch(client, "/sr/").one("home-events").one("event-card")
    (day,) = [n for n in card.descendants() if "event-date-day" in classes(n)]
    assert day.text == "19"


def test_event_card_keeps_the_full_date_as_text(client):
    make_event(starts_at=bg(2026, 12, 18, 19), ends_at=bg(2026, 12, 18, 21))
    card = fetch(client, "/en/").one("home-events").one("event-card")
    (when,) = [n for n in card.descendants() if "when" in classes(n)]
    assert "18" in when.text
    assert "December" in when.text
    assert [n for n in when.descendants() if n.get("aria-hidden") == "true"] == []


@pytest.mark.parametrize("lang", LANGS)
def test_events_page_card_also_has_the_date_badge(client, lang):
    make_event(starts_at=bg(2026, 12, 18, 19), ends_at=bg(2026, 12, 18, 21))
    card = fetch(client, f"/{lang}/dogadjaji/").one("event-card")
    badge = card.one("event-date")
    assert "event-date" in classes(badge)
    assert badge.get("aria-hidden") == "true"
    assert [n.text for n in badge.descendants() if "event-date-month" in classes(n)] == [
        MONTH[lang]
    ]


# --- 4. the bands of the home page ----------------------------------------------------------------


def test_home_membership_is_a_hero_band_and_sky_mars_wrapper_is_the_one_s2_band(client):
    make_price(category="membership", price_rsd=1400)
    make_m1()
    root = fetch(client, "/sr/")
    assert {"band", "band-hero"} <= set(classes(root.one("home-membership")))
    assert {"band", "band-s2"} <= set(classes(root.one("home-sky-mars")))
    # one band, no doubled background: the strip inside does not repeat it
    assert "band-s2" not in classes(root.one("mars-strip"))


def test_home_sections_keep_their_order_without_the_invite_strip(client):
    from tests.society_factories import make_hours, make_telescope

    make_night(datetime(2026, 12, 10).date())
    make_hours()
    make_price(category="membership", price_rsd=1400)
    make_telescope()
    make_m1()
    wanted = [  # F2: the order of the visitor's path; the invitation is last (AC-6, AC-7)
        "home-hero",
        "home-first-visit",
        "forecast-verdict",
        "home-events",
        "home-sky-mars",
        "sky-tonight",
        "mars-strip",
        "home-posts",
        "home-membership",
    ]  # owner's decision 2026-12-15 (F2): no `next-visit` at the end of the home page
    root = fetch(client, "/sr/")
    order = [n.get("data-testid") for n in root.descendants() if n.get("data-testid") in wanted]
    assert order == wanted


def test_home_posts_are_three_equal_cards_without_a_lead_post(client):
    for n in range(3):
        make_post(title_sr=f"Вест {n}", published_at=T1 - timedelta(hours=n + 1))
    cards = fetch(client, "/sr/").one("home-posts").find_all("post-card")
    assert len(cards) == 3
    assert len({tuple(classes(c)) for c in cards}) == 1
    assert not any({"lead", "featured", "post-lead"} & set(classes(c)) for c in cards)


# --- 5. the plaque of common price notes ---------------------------------------------------------


def two_rows_with_note(note: str) -> None:
    make_price(name_sr="А", note_sr=note)
    make_price(name_sr="Б", note_sr=note, order=1)


def test_prices_plaque_has_a_decorative_icon_and_the_notes_as_paragraphs(client):
    two_rows_with_note("Проверите телефоном")
    notice = fetch(client, "/sr/cene/").one("prices-common-note")
    icons = [n for n in notice.descendants() if n.tag == "svg"]
    assert len(icons) == 1
    assert icons[0].get("aria-hidden") == "true"
    assert [p.text for p in notice.find_all(tag="p")] == ["Проверите телефоном"]
    assert notice.text == "Проверите телефоном"


def test_prices_plaque_with_two_notes_has_two_paragraphs_in_order(client):
    make_price(name_sr="А", note_sr="Друга", order=0)
    make_price(name_sr="Б", note_sr="Прва", order=1)
    make_price(name_sr="В", note_sr="Друга", order=2)
    make_price(name_sr="Г", note_sr="Прва", order=3)
    notice = fetch(client, "/sr/cene/").one("prices-common-note")
    assert [p.text for p in notice.find_all(tag="p")] == ["Друга", "Прва"]
    assert len([n for n in notice.descendants() if n.tag == "svg"]) == 1


def test_prices_plaque_text_is_still_escaped(client):
    two_rows_with_note("<b>важно</b>")
    notice = fetch(client, "/sr/cene/").one("prices-common-note")
    assert notice.find_all(tag="b") == []
    (paragraph,) = notice.find_all(tag="p")
    assert raw_text(paragraph).strip() == "<b>важно</b>"


# --- 6. queries of the home page: no N+1 in the events, posts and Mars blocks ---------------------

# Measured on the first run of the filled home page; the tests catch growth only. +1 query of each
# (total and `sky_skytonight`) is the "next four moon phases" line (demo content spec, AC-22);
# the test below proves the count does not depend on the number of events and posts.
HOME_QUERIES_MAX = 20
SKY_TONIGHT_QUERIES_MAX = 3
SNAPSHOT_QUERIES_MAX = 4


def fill_home(events: int, posts: int) -> None:
    make_night(datetime(2026, 12, 10).date())
    make_m1()
    for n in range(events):
        make_event(
            title_sr=f"Предавање {n}",
            starts_at=bg(2026, 12, 12 + n, 19),
            ends_at=bg(2026, 12, 12 + n, 21),
        )
    for n in range(posts):
        make_post(title_sr=f"Вест {n}", published_at=T1 - timedelta(hours=n + 1))


def count_queries(client, path: str):
    with time_machine.travel(T1, tick=False), CaptureQueriesContext(connection) as captured:
        assert client.get(path).status_code == 200
    sqls = [q["sql"] for q in captured.captured_queries]
    return (
        len(sqls),
        len([s for s in sqls if "sky_skytonight" in s]),
        len([s for s in sqls if "sky_forecastsnapshot" in s or "sky_forecastpoint" in s]),
    )


def test_home_query_counts_with_events_posts_and_mars_do_not_grow(client):
    fill_home(events=3, posts=3)
    root = fetch(client, "/sr/")
    assert len(root.one("home-events").find_all("event-card")) == 3
    assert len(root.one("home-posts").find_all("post-card")) == 3
    assert root.one("mars-strip").find_all("mars-empty") == []
    assert [n for n in root.one("mars-strip").descendants() if n.tag == "li"]
    total, tonight, snapshots = count_queries(client, "/sr/")
    print(f"HOME queries={total} sky_skytonight={tonight} snapshots={snapshots}")
    assert total <= HOME_QUERIES_MAX
    assert tonight <= SKY_TONIGHT_QUERIES_MAX
    assert snapshots <= SNAPSHOT_QUERIES_MAX


def test_home_query_count_does_not_depend_on_the_number_of_events_and_posts(client):
    fill_home(events=3, posts=3)
    few = count_queries(client, "/sr/")[0]
    fill_extra = 3
    for n in range(fill_extra):
        make_event(
            title_sr=f"Ново {n}",
            starts_at=bg(2026, 12, 20 + n, 19),
            ends_at=bg(2026, 12, 20 + n, 21),
        )
        make_post(title_sr=f"Нова вест {n}", published_at=T1 - timedelta(days=2, hours=n))
    many = count_queries(client, "/sr/")[0]
    assert many == few


# --- 7. the visit answer without the forecast ----------------------------------------------------


def test_visit_answer_without_forecast_has_the_opening_but_no_forecast_or_notes():
    from apps.core.visit import build_visit_answer

    with time_machine.travel(T1, tick=False):
        answer = build_visit_answer(T1, full=False, with_forecast=False)
    assert answer is not None
    assert answer.opening is not None
    assert (answer.opening.date, answer.opening.time_label) == (date(2026, 12, 11), "20:00")
    assert answer.forecast is None
    assert answer.forecast_note == ""
    assert answer.forecast_pending == ""


def test_visit_answer_with_forecast_has_a_note_where_without_it_there_is_none():
    from apps.core.visit import build_visit_answer

    with_forecast = build_visit_answer(T1, full=False)
    without = build_visit_answer(T1, full=False, with_forecast=False)
    assert with_forecast is not None and without is not None
    assert with_forecast.forecast_note != ""
    assert without.forecast_note == ""
    assert without.opening == with_forecast.opening
