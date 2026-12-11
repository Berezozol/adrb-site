"""Observation posts on the public pages: author, night, gallery, the card of the night, the
filter of the blog and the link from the sky page (stage R4: AC-15, AC-18 .. AC-20, AC-25 ..
AC-42). Time is frozen at 2026-12-05 21:00Z (Saturday 22:00 in Belgrade) unless a test says so.
"""

import re
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import translation

from apps.sky.formatting import moon_note_text, reason_text, verdict_label
from apps.sky.verdict import Reason
from tests.blog_factories import make_post, make_tag
from tests.events_factories import attach_cover
from tests.html_helpers import Node, href_of, jsonld_of_type, meta_content, parse
from tests.observation_factories import (
    NIGHT,
    OBSERVATION_NOW,
    make_forecast_record,
    make_member,
    make_observation,
    make_photo,
    make_sky_and_forecast,
)
from tests.sky_factories import NO_PLANETS_VISIBLE, make_night

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_observation_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
ORIGIN = "http://testserver"
POST_URL = "/{lang}/blog/{slug}/"
LIST_URL = "/{lang}/blog/"
OBS_URL = "/{lang}/blog/posmatranja/"
SKY_URL = "/{lang}/nebo/"
AUTHOR_LABELS = [
    ("sr", "Петар Петровић (члан друштва)"),
    ("sr-latn", "Petar Petrović (član društva)"),
    ("en", "Petar Petrović (society member)"),
]


def fetch(client, path: str, **params) -> Node:
    response = client.get(path, params) if params else client.get(path)
    assert response.status_code == 200, f"{path}: {response.status_code}"
    return parse(response.content.decode())


def post_page(client, slug: str = "zapis", lang: str = "sr") -> Node:
    return fetch(client, POST_URL.format(lang=lang, slug=slug))


def observation(**kwargs):
    kwargs.setdefault("slug", "zapis")
    return make_observation(**kwargs)


def percent(text: str, value: int) -> bool:
    """The page writes the illumination as "78%" and the spec as "78 %": accept both."""
    return re.search(rf"\b{value}\s?%", text) is not None


# --- AC-15, AC-18: the author on the page and on the card ---------------------------------------


@pytest.mark.parametrize(("lang", "label"), AUTHOR_LABELS)
def test_post_page_shows_the_author_with_the_role_in_every_language(client, lang, label):
    make_post(slug="zapis", author=make_member())
    assert label in post_page(client, lang=lang).one("post-author").text


@pytest.mark.parametrize(("lang", "label"), AUTHOR_LABELS)
def test_list_card_shows_the_author_with_the_role_in_every_language(client, lang, label):
    make_post(slug="zapis", author=make_member())
    card = fetch(client, LIST_URL.format(lang=lang)).find_all("post-card")[0]
    assert label in card.one("post-card-author").text


def test_post_page_without_a_role_shows_the_name_only(client):
    make_post(slug="zapis", author=make_member(role_sr="", role_en=""))
    text = post_page(client).one("post-author").text
    assert "Петар Петровић" in text and "(" not in text


def test_post_page_and_card_of_a_guest_author_show_the_guest_name(client):
    make_post(slug="zapis", author_name_sr="Бранко Миловановић")
    assert "Бранко Миловановић" in post_page(client).one("post-author").text
    card = fetch(client, LIST_URL.format(lang="sr")).find_all("post-card")[0]
    assert "Бранко Миловановић" in card.one("post-card-author").text


@pytest.mark.parametrize("lang", LANGS)
def test_author_without_a_full_name_is_not_shown_and_the_login_never_appears(client, lang):
    make_post(slug="zapis", author=make_member("tajni-login", last_name=""))
    html = client.get(POST_URL.format(lang=lang, slug="zapis")).content.decode()
    assert parse(html).find_all("post-author") == []
    assert "tajni-login" not in html
    listing = client.get(LIST_URL.format(lang=lang)).content.decode()
    assert "tajni-login" not in listing
    assert parse(listing).find_all("post-card-author") == []


def test_post_without_any_author_has_no_author_element(client):
    make_post(slug="zapis")
    assert post_page(client).find_all("post-author") == []


# --- AC-19: JSON-LD -----------------------------------------------------------------------------


def ld(client, slug="zapis", lang="sr") -> dict:
    (data,) = jsonld_of_type(post_page(client, slug, lang), ["NewsArticle", "BlogPosting"])
    return data


def test_jsonld_author_is_a_person_with_the_name_and_the_job_title(client):
    make_post(slug="zapis", author=make_member())
    assert ld(client)["author"] == {
        "@type": "Person",
        "name": "Петар Петровић",
        "jobTitle": "члан друштва",
    }


def test_jsonld_author_in_english_has_the_latin_name_and_the_english_role(client):
    make_post(slug="zapis", author=make_member())
    assert ld(client, lang="en")["author"] == {
        "@type": "Person",
        "name": "Petar Petrović",
        "jobTitle": "society member",
    }


def test_jsonld_author_without_a_role_has_no_job_title(client):
    make_post(slug="zapis", author=make_member(role_sr="", role_en=""))
    assert ld(client)["author"] == {"@type": "Person", "name": "Петар Петровић"}


def test_jsonld_author_of_a_guest_is_a_person_without_a_job_title(client):
    make_post(slug="zapis", author_name_sr="Бранко Миловановић")
    assert ld(client)["author"] == {"@type": "Person", "name": "Бранко Миловановић"}


def test_jsonld_author_without_a_displayable_author_is_the_organization(client):
    make_post(slug="zapis", author=make_member(first_name=""))
    assert ld(client)["author"]["@type"] == "Organization"


# --- AC-20: RSS ---------------------------------------------------------------------------------


def rss_item_authors(client, lang="sr") -> list[str]:
    response = client.get(f"/{lang}/blog/rss.xml")
    assert response.status_code == 200
    root = ET.fromstring(response.content)  # noqa: S314
    (item,) = root.findall("./channel/item")
    return [
        child.text or "" for child in item if child.tag.rsplit("}", 1)[-1] in {"author", "creator"}
    ]


def test_rss_author_is_the_name_without_the_role(client):
    make_post(slug="zapis", author=make_member())
    assert rss_item_authors(client) == ["Петар Петровић"]


def test_rss_author_in_latin_script_is_transliterated(client):
    make_post(slug="zapis", author=make_member())
    assert rss_item_authors(client, "sr-latn") == ["Petar Petrović"]


def test_rss_item_without_a_displayable_author_has_no_author_element(client):
    make_post(slug="zapis", author=make_member(last_name=""))
    assert rss_item_authors(client) == []


# --- AC-25: the list does not query the author per post -----------------------------------------


def list_queries(client) -> int:
    with CaptureQueriesContext(connection) as context:
        assert client.get(LIST_URL.format(lang="sr")).status_code == 200
    return len(context)


def test_list_number_of_queries_does_not_depend_on_the_number_of_authors(client):
    make_post(slug="a0", author=make_member("a0"))
    few = list_queries(client)
    for n in range(1, 10):
        make_post(slug=f"a{n}", author=make_member(f"a{n}", first_name=f"Име{n}"))
    assert len(fetch(client, LIST_URL.format(lang="sr")).find_all("post-card")) == 10
    assert list_queries(client) == few


# --- AC-26: the observing night -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Ноћ посматрања: 28. новембар 2026."),
        ("sr-latn", "Noć posmatranja: 28. novembar 2026."),
        ("en", "Observing night: 28 November 2026"),
    ],
)
def test_post_page_shows_the_observing_night_with_a_machine_readable_date(client, lang, text):
    observation()
    block = post_page(client, lang=lang).one("post-observed-night")
    assert text in block.text
    assert block.find_all(tag="time")[0].get("datetime") == "2026-11-28"


# --- AC-27, AC-28, AC-29: gallery and layout ----------------------------------------------------


def make_three_photos(post):
    make_photo(post, sort_order=2, alt_sr="Трећа", caption_sr="Подпис треће", credit_sr="Ана")
    make_photo(post, sort_order=0, alt_sr="Прва", caption_sr="", credit_sr="Бора", size=(20, 10))
    make_photo(post, sort_order=1, alt_sr="Друга", caption_sr="Подпис друге", credit_sr="Вера")


def test_gallery_lists_the_photos_by_sort_order_with_alt_caption_credit_and_size(client):
    make_three_photos(observation())
    photos = post_page(client).one("observation-gallery").find_all("observation-photo")
    images = [p.find_all(tag="img")[0] for p in photos]
    assert [i.get("alt") for i in images] == ["Прва", "Друга", "Трећа"]
    assert [p.one("observation-photo-credit").text for p in photos] == [
        "Фото: Бора",
        "Фото: Вера",
        "Фото: Ана",
    ]
    assert [bool(p.find_all("observation-photo-caption")) for p in photos] == [False, True, True]
    assert photos[1].one("observation-photo-caption").text == "Подпис друге"
    assert (images[0].get("width"), images[0].get("height")) == ("20", "10")
    assert (images[1].get("width"), images[1].get("height")) == ("10", "8")


def test_gallery_in_english_uses_the_english_texts(client):
    make_photo(observation(), alt_en="The Moon", credit_en="Marko Marković")
    photo = post_page(client, lang="en").one("observation-photo")
    assert photo.find_all(tag="img")[0].get("alt") == "The Moon"
    assert photo.one("observation-photo-credit").text == "Photo by Marko Marković"


def test_gallery_english_credit_falls_back_to_serbian_when_empty(client):
    make_photo(observation(), credit_en="")
    photo = post_page(client, lang="en").one("observation-photo")
    assert photo.one("observation-photo-credit").text == "Photo by Марко Марковић"


def test_gallery_in_serbian_latin_is_transliterated(client):
    make_photo(observation(), alt_sr="Месец", credit_sr="Марко Марковић")
    photo = post_page(client, lang="sr-latn").one("observation-photo")
    assert photo.find_all(tag="img")[0].get("alt") == "Mesec"
    assert photo.one("observation-photo-credit").text == "Foto: Marko Marković"


def test_gallery_images_are_lazy(client):
    make_photo(observation())
    img = post_page(client).one("observation-photo").find_all(tag="img")[0]
    assert img.get("loading") == "lazy"


def test_article_blocks_are_in_the_order_body_gallery_night_tags(client):
    post = observation(tags=[make_tag()])
    make_photo(post)
    make_night(NIGHT)
    (article,) = post_page(client).find_all(tag="article")
    wanted = {"post-body", "observation-gallery", "observation-night", "post-tags"}
    order = [n.get("data-testid") for n in article.descendants() if n.get("data-testid") in wanted]
    assert [t for i, t in enumerate(order) if t not in order[:i]] == [
        "post-body",
        "observation-gallery",
        "observation-night",
        "post-tags",
    ]


def test_post_without_a_night_has_no_observation_blocks(client):
    make_post(slug="zapis", tags=[make_tag()])
    root = post_page(client)
    for testid in ("observation-night", "observation-gallery", "post-observed-night"):
        assert root.find_all(testid) == []
    assert root.one("post-body")


def test_observation_without_photos_has_the_card_but_no_gallery(client):
    observation()
    root = post_page(client)
    assert root.find_all("observation-gallery") == []
    assert root.one("observation-night")


# --- AC-30: the sky of the night ----------------------------------------------------------------


def test_sky_available_shows_four_events_the_moon_and_the_visible_planets(client):
    observation()
    make_night(NIGHT)
    sky = post_page(client).one("observation-sky")
    assert sky.get("data-state") == "available"
    events = sky.find_all("observation-sky-event")
    assert [e.get("data-kind") for e in events] == [
        "sunset",
        "astronomical_dusk",
        "astronomical_dawn",
        "sunrise",
    ]
    for event, clock in zip(events, ["16:58", "18:23", "05:58", "07:38"], strict=True):
        assert clock in event.text
    moon = sky.one("observation-moon")
    assert moon.get("data-phase") == "waxing_gibbous"
    assert "Растући Месец" in moon.text and percent(moon.text, 78)
    planets = sky.find_all("observation-planet")
    assert [p.get("data-body") for p in planets] == ["venus", "saturn", "jupiter"]
    for planet, name in zip(planets, ["Венера", "Сатурн", "Јупитер"], strict=True):
        assert name in planet.text
    assert sky.find_all("observation-planets-none") == []


def test_sky_planets_match_the_sky_page_of_that_night(client):
    observation()
    make_night(NIGHT)
    planets = post_page(client).one("observation-sky").find_all("observation-planet")
    sky_page = fetch(client, SKY_URL.format(lang="sr"), datum="2026-11-28")
    on_page = {p.get("data-body"): p for p in sky_page.find_all("sky-planet")}
    assert planets
    for planet in planets:
        assert on_page[planet.get("data-body")].one("planet-when").text in planet.text


def test_sky_without_visible_planets_says_so(client):
    observation()
    make_night(NIGHT, planets=NO_PLANETS_VISIBLE)
    sky = post_page(client).one("observation-sky")
    assert sky.find_all("observation-planet") == []
    assert sky.one("observation-planets-none")


def test_sky_has_the_source_note_and_the_link_to_the_sky_page(client):
    observation()
    make_night(NIGHT)
    root = post_page(client)
    assert href_of(root.one("observation-sky-source")).startswith("https://")
    assert href_of(root.one("observation-sky-link")) == "/sr/nebo/?datum=2026-11-28"


def test_sky_card_in_english_says_it_is_a_calculation_and_links_in_english(client):
    observation()
    make_night(NIGHT)
    root = post_page(client, lang="en")
    note = (
        "This is a calculation for a past night; it does not show whether the sky was "
        "actually clear."
    )
    assert note in root.one("observation-night").text
    assert href_of(root.one("observation-sky-link")) == "/en/nebo/?datum=2026-11-28"


# --- AC-31, AC-32: no sky -----------------------------------------------------------------------


def test_sky_out_of_range_shows_the_range_message_and_no_link_and_no_sky_query(client):
    observation(night=date(2024, 12, 31))
    with CaptureQueriesContext(connection) as context:
        root = post_page(client)
    sky = root.one("observation-sky")
    assert sky.get("data-state") == "out_of_range"
    assert sky.one("observation-sky-message").text == (
        "Небо се рачуна за ноћи у периоду 1. јануар 2025 – 30. децембар 2050."
    )
    assert root.find_all("observation-sky-link") == []
    assert not [q for q in context.captured_queries if "sky_skytonight" in q["sql"]]


def test_sky_out_of_range_message_in_english(client):
    observation(night=date(2024, 12, 31))
    sky = post_page(client, lang="en").one("observation-sky")
    assert sky.one("observation-sky-message").text == (
        "The sky is calculated for nights from 1 January 2025 to 30 December 2050."
    )


def test_sky_missing_shows_the_message_and_still_links_to_the_sky_page(client):
    observation()
    root = post_page(client)
    sky = root.one("observation-sky")
    assert sky.get("data-state") == "missing"
    assert sky.one("observation-sky-message").text == "Небо ове ноћи још није израчунато."
    assert href_of(root.one("observation-sky-link")) == "/sr/nebo/?datum=2026-11-28"
    assert root.find_all("observation-sky-event") == []


# --- AC-33, AC-34, AC-38: the forecast ----------------------------------------------------------


def badge_icon(badge: Node) -> str:
    return badge.find_all(tag="use")[0].get("href") or ""


def test_forecast_final_no_go_shows_badge_reason_window_time_and_sources(client):
    observation()
    make_sky_and_forecast(NIGHT, verdict="no_go")
    forecast = post_page(client).one("observation-forecast")
    assert (forecast.get("data-state"), forecast.get("data-final")) == ("available", "true")
    badge = forecast.one("verdict-badge")
    assert "verdict-no" in badge.get("class").split()
    assert badge_icon(badge) == "#i-no"
    assert badge.text == "Не посматрамо"
    reason = forecast.one("observation-reason")
    assert reason.get("data-code") == "cloudy"
    with translation.override("sr"):
        expected = reason_text(Reason(code="cloudy", cloud=85, wind=None, source="Open-Meteo"))
    assert reason.text == expected
    assert forecast.one("observation-forecast-window").text == "Прогноза за 18:00–21:00"
    assert forecast.one("observation-forecast-computed").text == (
        "Последња прогноза пре посматрања: 28. новембар у 17:40"
    )
    sources = forecast.find_all("observation-forecast-source")
    assert any("7Timer" in s.text for s in sources)
    assert any("Open-Meteo" in s.text for s in sources)
    assert any("creativecommons.org" in (a.get("href") or "") for a in forecast.find_all(tag="a"))


def test_forecast_lists_only_the_sources_that_were_fetched(client):
    observation()
    make_forecast_record(NIGHT, seventimer_fetched_at=None)
    forecast = post_page(client).one("observation-forecast")
    sources = forecast.find_all("observation-forecast-source")
    assert [("7Timer" in s.text, "Open-Meteo" in s.text) for s in sources] == [(False, True)]


@pytest.mark.parametrize(
    ("verdict", "css", "icon"),
    [("go", "verdict-ok", "#i-ok"), ("maybe", "verdict-maybe", "#i-maybe")],
)
def test_forecast_badge_for_go_and_maybe_has_its_own_class_icon_and_text(
    client, verdict, css, icon
):
    observation()
    make_forecast_record(NIGHT, verdict=verdict, reasons=[])
    badge = post_page(client).one("observation-forecast").one("verdict-badge")
    assert css in badge.get("class").split()
    assert badge_icon(badge) == icon
    with translation.override("sr"):
        assert badge.text == verdict_label(verdict)


def test_forecast_badge_labels_in_serbian_match_the_spec():
    with translation.override("sr"):
        assert (verdict_label("go"), verdict_label("maybe")) == ("Посматрамо", "Под знаком питања")


def test_forecast_moon_note_is_shown_with_the_illumination_of_the_night(client):
    observation()
    make_night(NIGHT, moon_illumination=78)
    make_forecast_record(NIGHT, moon_note="moon_bright")
    note = post_page(client).one("observation-forecast").one("observation-moon-note")
    assert note.get("data-code") == "moon_bright"
    with translation.override("sr"):
        assert note.text == moon_note_text("moon_bright", 78)


def test_forecast_moon_note_without_a_sky_row_is_not_shown_and_the_page_works(client):
    observation()
    make_forecast_record(NIGHT, moon_note="moon_bright")
    assert post_page(client).one("observation-forecast").find_all("observation-moon-note") == []


def test_forecast_with_broken_reasons_skips_them_and_shows_the_rest(client, caplog):
    observation()
    make_forecast_record(
        NIGHT,
        reasons=[
            {"code": "nope", "cloud": None, "wind": None, "source": None},
            "text",
            {"code": "cloudy", "cloud": 85, "wind": None, "source": "Open-Meteo"},
        ],
    )
    with caplog.at_level("WARNING", logger="apps.sky.archive"):
        forecast = post_page(client).one("observation-forecast")
    assert [r.get("data-code") for r in forecast.find_all("observation-reason")] == ["cloudy"]
    assert any(r.name == "apps.sky.archive" for r in caplog.records)


# --- AC-35: the forecast may still change -------------------------------------------------------


def test_forecast_before_the_window_is_not_final_and_says_it_may_change(client):
    observation(night=date(2026, 12, 5))
    make_forecast_record(date(2026, 12, 5))
    with time_machine.travel(datetime(2026, 12, 5, 15, 0, tzinfo=UTC), tick=False):
        forecast = post_page(client).one("observation-forecast")
    assert (forecast.get("data-state"), forecast.get("data-final")) == ("available", "false")
    assert forecast.one("observation-forecast-computed").text == (
        "Прогноза се може променити до почетка посматрања у 18:00."
    )


# --- AC-36, AC-37: no forecast ------------------------------------------------------------------


def test_forecast_for_a_thursday_is_not_an_observing_day(client):
    observation(night=date(2026, 11, 26))
    forecast = post_page(client).one("observation-forecast")
    assert forecast.get("data-state") == "not_observing_day"
    badge = forecast.one("verdict-badge")
    assert "verdict-neutral" in badge.get("class").split()
    assert badge.text == "Нема јавног посматрања"
    assert forecast.one("observation-forecast-message").text == (
        "До 7. децембра 2026. прогноза се чувала само за петак и суботу, "
        "када је опсерваторија отворена."
    )
    assert forecast.find_all("observation-forecast-source") == []


def test_forecast_not_saved_for_a_friday_has_no_badge_and_the_message(client):
    observation(night=date(2026, 11, 21))
    forecast = post_page(client).one("observation-forecast")
    assert forecast.get("data-state") == "missing"
    assert forecast.find_all("verdict-badge") == []
    message = forecast.one("observation-forecast-message").text
    assert message == "Прогноза за ову ноћ није сачувана."
    assert forecast.find_all("observation-forecast-source") == []


def test_forecast_messages_in_english(client):
    observation(night=date(2026, 11, 26), slug="cetvrtak")
    observation(night=date(2026, 11, 21), slug="petak")
    thursday = post_page(client, "cetvrtak", "en").one("observation-forecast")
    friday = post_page(client, "petak", "en").one("observation-forecast")
    assert thursday.one("observation-forecast-message").text == (
        "Until 7 December 2026 the forecast was kept only for Friday and Saturday, "
        "when the observatory is open to the public."
    )
    assert friday.one("observation-forecast-message").text == (
        "No forecast was saved for this night."
    )


# --- AC-39: queries and network -----------------------------------------------------------------


def post_queries(client, slug: str) -> int:
    with CaptureQueriesContext(connection) as context:
        assert client.get(POST_URL.format(lang="sr", slug=slug)).status_code == 200
    return len(context)


def test_observation_page_costs_at_most_six_more_queries_than_a_plain_post_and_no_network(
    client, no_network, forecast_mock
):
    make_post(slug="obicna", tags=[make_tag()])
    post = observation(tags=[make_tag(name_sr="Месец", name_en="Moon", slug="mesec")])
    for n in range(3):
        make_photo(post, sort_order=n)
    make_sky_and_forecast(NIGHT)
    plain = post_queries(client, "obicna")
    assert post_queries(client, "zapis") <= plain + 6
    assert len(forecast_mock.calls) == 0


# --- AC-40: the filter of the blog --------------------------------------------------------------


def titles_of(root: Node) -> list[str]:
    return [c.find_all(tag="h3")[0].text.strip() for c in root.find_all("post-card")]


def link_of(node: Node) -> Node:
    return node if node.tag == "a" else node.find_all(tag="a")[0]


def is_current(node: Node) -> bool:
    return "page" in (link_of(node).get("aria-current"), node.get("aria-current"))


def test_observation_list_has_only_visible_observations_by_night_then_publication(client):
    base = OBSERVATION_NOW - timedelta(days=2)
    make_observation(date(2026, 11, 28), title_sr="А", published_at=base)
    make_observation(date(2026, 11, 28), title_sr="Б", published_at=base + timedelta(hours=1))
    make_observation(date(2026, 11, 30), title_sr="В", published_at=base - timedelta(days=1))
    make_observation(date(2026, 11, 20), title_sr="Г", published_at=base)
    make_observation(date(2026, 12, 1), title_sr="Нацрт", status="draft")
    future = OBSERVATION_NOW + timedelta(days=1)
    make_observation(date(2026, 12, 2), title_sr="Будућа", published_at=future)
    make_post(title_sr="Обична")
    root = fetch(client, OBS_URL.format(lang="sr"))
    assert titles_of(root) == ["В", "Б", "А", "Г"]


def test_observation_list_wins_over_a_post_with_the_same_slug(client):
    make_post(slug="posmatranja", title_sr="Стара")
    response = client.get(OBS_URL.format(lang="sr"))
    assert response.resolver_match.view_name == "blog:observations"


def test_observation_list_has_ten_per_page(client):
    for n in range(12):
        make_observation(date(2026, 11, 1) + timedelta(days=n), title_sr=f"Н{n}")
    first = fetch(client, OBS_URL.format(lang="sr"))
    second = fetch(client, OBS_URL.format(lang="sr"), page=2)
    assert (len(first.find_all("post-card")), len(second.find_all("post-card"))) == (10, 2)
    assert titles_of(first)[0] == "Н11" and titles_of(second) == ["Н1", "Н0"]


def test_observation_card_shows_the_night(client):
    make_observation(NIGHT)
    card = fetch(client, OBS_URL.format(lang="sr")).find_all("post-card")[0]
    assert "28. новембар 2026." in card.one("post-card-observed-night").text


def test_plain_post_card_has_no_night_in_the_all_posts_list(client):
    make_post(title_sr="Обична")
    make_observation(NIGHT)
    cards = fetch(client, LIST_URL.format(lang="sr")).find_all("post-card")
    assert sorted(bool(c.find_all("post-card-observed-night")) for c in cards) == [False, True]


@pytest.mark.parametrize(
    ("lang", "title"), [("sr", "Записи о посматрању"), ("en", "Observing records")]
)
def test_observation_list_title_and_empty_state(client, lang, title):
    root = fetch(client, OBS_URL.format(lang=lang))
    assert [h.text for h in root.find_all(tag="h1")] == [title]
    assert root.one("blog-observations-empty")
    assert root.find_all("post-card") == []


def test_observation_list_with_posts_has_no_empty_state(client):
    make_observation(NIGHT)
    assert fetch(client, OBS_URL.format(lang="sr")).find_all("blog-observations-empty") == []


@pytest.mark.parametrize(
    ("path", "current", "other"),
    [
        (LIST_URL, "blog-filter-all", "blog-filter-observations"),
        (OBS_URL, "blog-filter-observations", "blog-filter-all"),
    ],
    ids=["all", "observations"],
)
def test_filter_nav_links_both_lists_and_marks_the_current_one(client, path, current, other):
    nav = fetch(client, path.format(lang="sr")).one("blog-filter")
    assert href_of(nav.one("blog-filter-all")) == "/sr/blog/"
    assert href_of(nav.one("blog-filter-observations")) == "/sr/blog/posmatranja/"
    assert is_current(nav.one(current))
    assert not is_current(nav.one(other))


# --- AC-41: the link from the sky page ----------------------------------------------------------


def test_sky_page_lists_the_visible_observations_of_the_night_newest_first(client):
    make_night(NIGHT)
    old = make_observation(NIGHT, slug="stari", published_at=OBSERVATION_NOW - timedelta(days=3))
    new = make_observation(NIGHT, slug="novi", published_at=OBSERVATION_NOW - timedelta(days=1))
    make_observation(NIGHT, slug="nacrt", status="draft")
    make_observation(date(2026, 11, 29), slug="druga-noc")
    root = fetch(client, SKY_URL.format(lang="sr"), datum="2026-11-28")
    links = root.one("sky-observations").find_all("sky-observation-link")
    assert [href_of(link) for link in links] == [new.get_absolute_url(), old.get_absolute_url()]
    assert [link.text for link in links] == ["Посматрање Месеца"] * 2


def test_sky_page_of_a_night_without_observations_has_no_block(client):
    make_night(NIGHT)
    make_observation(date(2026, 11, 29))
    root = fetch(client, SKY_URL.format(lang="sr"), datum="2026-11-28")
    assert root.find_all("sky-observations") == []


def test_sky_page_of_a_night_without_a_sky_row_still_lists_its_observations(client):
    make_observation(NIGHT, slug="bez-neba")  # no SkyTonight row for this night
    root = fetch(client, SKY_URL.format(lang="sr"), datum="2026-11-28")
    assert root.one("sky-empty")
    (link,) = root.one("sky-observations").find_all("sky-observation-link")
    assert href_of(link) == "/sr/blog/bez-neba/"


def test_sky_page_with_an_invalid_date_shows_the_observations_of_the_default_night(client):
    make_night(date(2026, 12, 5))
    make_observation(date(2026, 12, 5), slug="danas")
    root = fetch(client, SKY_URL.format(lang="sr"), datum="not-a-date")
    (link,) = root.one("sky-observations").find_all("sky-observation-link")
    assert href_of(link) == "/sr/blog/danas/"


# --- AC-42: images for sharing, sitemap ---------------------------------------------------------


def jsonld_image(data: dict) -> str | None:
    image = data.get("image")
    return image[0] if isinstance(image, list) else image


def test_og_image_and_jsonld_image_prefer_the_cover(client):
    post = observation()
    cover = attach_cover(post)
    make_photo(post)
    assert meta_content(post_page(client), "og:image") == [f"{ORIGIN}/media/{cover}"]
    assert jsonld_image(ld(client)) == f"{ORIGIN}/media/{cover}"


def test_og_image_without_a_cover_is_the_first_photo_by_sort_order_with_its_size(client):
    post = observation()
    make_photo(post, sort_order=3, size=(30, 20))
    first = make_photo(post, sort_order=1, size=(40, 25))
    root = post_page(client)
    assert meta_content(root, "og:image") == [f"{ORIGIN}{first.image.url}"]
    assert meta_content(root, "og:image:width") == ["40"]
    assert meta_content(root, "og:image:height") == ["25"]
    assert jsonld_image(ld(client)) == f"{ORIGIN}{first.image.url}"


def test_no_cover_and_no_photo_means_no_image_tags(client):
    observation()
    assert meta_content(post_page(client), "og:image") == []
    assert jsonld_image(ld(client)) is None


def test_sitemap_lists_the_observation_filter_in_every_language(client):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    locs = set(re.findall(r"<loc>([^<]+)</loc>", response.content.decode()))
    for lang in LANGS:
        assert f"{ORIGIN}/{lang}/blog/posmatranja/" in locs


def test_sitemap_lists_an_observation_post_once_like_any_post(client):
    observation()
    locs = re.findall(r"<loc>([^<]+)</loc>", client.get("/sitemap.xml").content.decode())
    assert locs.count(f"{ORIGIN}/sr/blog/zapis/") == 1
