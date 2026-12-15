import re
from datetime import UTC, datetime

import pytest
import time_machine
from django.urls import reverse
from django.utils import translation

pytestmark = [pytest.mark.views, pytest.mark.django_db]

LANGS = ["sr", "sr-latn", "en"]
TESTIDS = [
    "site-header",
    "site-footer",
    "language-switcher",
    "lang-sr",
    "lang-sr-latn",
    "lang-en",
    "theme-toggle",
    "home-hero",
]


def _visible_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", html)
    return re.sub(r"(?s)<[^>]+>", " ", html)


@pytest.mark.parametrize(
    ("lang", "expected"),
    [("sr", "/sr/"), ("sr-latn", "/sr-latn/"), ("en", "/en/")],
)
def test_home_reverse_per_language_returns_prefixed_path(lang, expected):
    with translation.override(lang):
        assert reverse("home") == expected


@pytest.mark.parametrize("lang", LANGS)
def test_home_language_page_returns_200(client, lang):
    assert client.get(f"/{lang}/").status_code == 200


def test_home_sr_shows_society_name_in_cyrillic(client):
    assert "Руђер Бошковић" in client.get("/sr/").content.decode()


def test_home_sr_latn_shows_society_name_in_latin(client):
    html = client.get("/sr-latn/").content.decode()
    assert "Ruđer Bošković" in html
    assert "Руђер" not in html


def test_home_en_shows_english_society_name(client):
    html = client.get("/en/").content.decode()
    assert "Ruđer Bošković" in html
    assert "Astronomical Society" in html


def test_home_sr_latn_visible_text_has_no_cyrillic(client):
    text = _visible_text(client.get("/sr-latn/").content.decode())
    assert re.findall(r"[Ѐ-ӿ]+", text) == []


@pytest.mark.parametrize("testid", TESTIDS)
def test_home_sr_testid_present(client, testid):
    assert f'data-testid="{testid}"' in client.get("/sr/").content.decode()


@pytest.mark.parametrize("lang", LANGS)
def test_home_html_lang_attribute_matches_language(client, lang):
    html = client.get(f"/{lang}/").content.decode()
    assert re.search(rf'<html[^>]*\blang="{lang}"', html)


@pytest.mark.parametrize("lang", LANGS)
def test_home_hreflang_alternates_for_all_languages(client, lang):
    html = client.get(f"/{lang}/").content.decode()
    for code in LANGS:
        match = re.search(rf'<link[^>]*rel="alternate"[^>]*hreflang="{code}"[^>]*>', html)
        assert match, f"missing hreflang={code} on /{lang}/"
        assert f"/{code}/" in match.group(0)


def test_context_processor_language_urls_map_same_path(rf):
    from apps.core.context_processors import site

    with translation.override("sr"):
        ctx = site(rf.get("/sr/"))
    urls = {item["code"]: item for item in ctx["language_urls"]}
    assert list(urls) == ["sr", "sr-latn", "en"]
    assert urls["sr"]["url"] == "/sr/"
    assert urls["sr-latn"]["url"] == "/sr-latn/"
    assert urls["en"]["url"] == "/en/"
    assert [c for c, i in urls.items() if i["is_current"]] == ["sr"]
    assert ctx["site_settings"].phone == "011 303-2133"


def test_root_without_accept_language_redirects_to_sr(client):
    r = client.get("/")
    assert r.status_code == 302
    assert r["Location"] == "/sr/"


def test_root_with_english_accept_language_redirects_to_en(client):
    r = client.get("/", headers={"accept-language": "en"})
    assert r.status_code == 302
    assert r["Location"] == "/en/"


def test_health_database_up_returns_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": True}


def test_admin_anonymous_redirects_to_login(client):
    r = client.get("/admin/")
    assert r.status_code == 302
    assert "login" in r["Location"]


def test_root_with_sr_latn_accept_language_redirects_to_sr_latn(client):
    r = client.get("/", headers={"accept-language": "sr-Latn"})
    assert r.status_code == 302
    assert r["Location"] == "/sr-latn/"


def test_health_degraded_when_database_check_fails(client, monkeypatch):
    monkeypatch.setattr("apps.core.views.database_is_available", lambda: False)
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "database": False}


def test_health_with_sr_latn_accept_language_untouched(client):
    r = client.get("/health", headers={"accept-language": "sr-Latn"})
    assert r.json() == {"status": "ok", "database": True}


CHANGE_URL = "/admin/core/sitesettings/1/change/"


def test_admin_cyrillic_language_shows_project_cyrillic_label(admin_client):
    admin_client.cookies["django_language"] = "sr"
    html = admin_client.get(CHANGE_URL).content.decode()
    assert "Подешавања сајта" in html


def test_admin_sr_cookie_with_sr_latn_accept_language_stays_cyrillic(admin_client):
    # Admin has no /sr-latn/ prefix, so the middleware must not transliterate it:
    # this would fail if the project label were turned into "Podešavanja sajta".
    admin_client.cookies["django_language"] = "sr"
    html = admin_client.get(CHANGE_URL, headers={"accept-language": "sr-Latn"}).content.decode()
    assert "Подешавања сајта" in html
    assert "Podešavanja sajta" not in html


@pytest.mark.parametrize("lang", LANGS)
def test_home_site_jsonld_is_valid_organization_json(client, lang):
    import json

    html = client.get(f"/{lang}/").content.decode()
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m, "no JSON-LD on home page"
    data = json.loads(m.group(1))
    assert data["@type"] == "Organization"
    if lang == "sr-latn":
        assert "Ruđer Bošković" in data["name"]
        assert not re.search(r"[\u0400-\u04FF]", m.group(1))


def test_home_footer_shows_address_phone_email_from_site_settings(client):
    html = client.get("/sr/").content.decode()
    footer = html[html.index('data-testid="site-footer"') :]
    assert "Горњи град 16, Калемегдан, Београд" in footer
    assert "011 303-2133" in footer
    assert "adrb@adrb.org" in footer
    assert 'href="tel:+381113032133"' in footer


def test_home_footer_changed_site_settings_updates_footer(client):
    from apps.core.models import SiteSettings

    s = SiteSettings.load()
    s.phone = "011 111-2222"
    s.email = "new@adrb.org"
    s.address_sr = "Нова адреса 1"
    s.save()
    footer = client.get("/sr/").content.decode()
    assert "011 111-2222" in footer
    assert "new@adrb.org" in footer
    assert "Нова адреса 1" in footer
    assert "011 303-2133" not in footer


def test_site_settings_phone_href_strips_formatting_and_adds_country_code():
    from apps.core.models import SiteSettings

    assert SiteSettings.load().phone_href == "tel:+381113032133"


# --- Stage 3: events and posts on the home page (AC-26) ---------------------------------------


def _stage3_home(client, lang="sr"):
    from tests.html_helpers import parse

    response = client.get(f"/{lang}/")
    assert response.status_code == 200
    return parse(response.content.decode())


def _numbers(cards):
    import re

    pattern = re.compile(r"(?:Предавање|Чланак) (\d+)")
    return [int(pattern.search(c.text).group(1)) for c in cards]  # type: ignore[union-attr]


@pytest.fixture
def four_upcoming(freeze_events_now):
    from tests.events_factories import bg, make_event

    return [
        make_event(
            title_sr=f"Предавање {n}",
            title_en=f"Lecture {n}",
            starts_at=bg(2026, 11, 20 + n, 19),
            ends_at=bg(2026, 11, 20 + n, 21),
        )
        for n in (4, 2, 1, 3)
    ]


def test_home_events_block_shows_three_nearest_events_in_ascending_order(client, four_upcoming):
    root = _stage3_home(client)
    cards = root.one("home-events").find_all("event-card")
    assert _numbers(cards) == [1, 2, 3]
    assert "Предавање 4" not in root.one("home-events").text


def test_home_events_block_links_to_the_events_page_and_hides_the_empty_state(
    client, four_upcoming
):
    root = _stage3_home(client, "en")
    block = root.one("home-events")
    hrefs = [
        (a.get("href") or "").removeprefix("http://testserver") for a in block.find_all(tag="a")
    ]
    assert "/en/dogadjaji/" in hrefs
    assert root.find_all("home-events-empty") == []


def test_home_events_block_skips_past_and_draft_events_and_keeps_cancelled(
    client, freeze_events_now
):
    from tests.events_factories import bg, make_event

    make_event(title_sr="Прошло 1", starts_at=bg(2026, 11, 1, 19), ends_at=bg(2026, 11, 1, 21))
    make_event(title_sr="Нацрт 2", status="draft")
    make_event(title_sr="Отказано 3", status="cancelled")
    cards = _stage3_home(client).one("home-events").find_all("event-card")
    assert [c.get("data-status") for c in cards] == ["cancelled"]
    assert "Отказано 3" in cards[0].text


def test_home_without_upcoming_events_shows_empty_state_and_no_cards(client, freeze_events_now):
    root = _stage3_home(client, "en")
    assert "No upcoming events are scheduled yet." in root.one("home-events-empty").text
    assert root.find_all("event-card") == []


@pytest.fixture
def four_posts(freeze_events_now):
    from datetime import timedelta

    from tests.blog_factories import make_post
    from tests.events_factories import NOW

    return [
        make_post(
            title_sr=f"Чланак {n}", title_en=f"Article {n}", published_at=NOW - timedelta(days=n)
        )
        for n in (4, 2, 1, 3)
    ]


def test_home_posts_block_shows_three_latest_visible_posts_newest_first(client, four_posts):
    from datetime import timedelta

    from tests.blog_factories import make_post
    from tests.events_factories import NOW

    make_post(title_sr="Чланак 8", status="draft")
    make_post(title_sr="Чланак 9", published_at=NOW + timedelta(hours=1))
    root = _stage3_home(client)
    assert _numbers(root.one("home-posts").find_all("post-card")) == [1, 2, 3]
    assert root.find_all("home-posts-empty") == []


def test_home_posts_block_links_to_the_blog(client, four_posts):
    block = _stage3_home(client, "en").one("home-posts")
    hrefs = [
        (a.get("href") or "").removeprefix("http://testserver") for a in block.find_all(tag="a")
    ]
    assert "/en/blog/" in hrefs


def test_home_without_visible_posts_shows_empty_state_and_no_cards(client, freeze_events_now):
    from tests.blog_factories import make_post

    make_post(status="draft")
    root = _stage3_home(client, "en")
    assert "There are no posts yet." in root.one("home-posts-empty").text
    assert root.find_all("post-card") == []


# Stage 6: the "coming soon" list is gone; its tests (events, blog, forecast, Mars, sky) are
# replaced by `test_home_has_no_coming_soon_block` below.


def test_home_without_forecast_data_shows_the_empty_notice_and_links_to_sources(client):
    from tests.html_helpers import href_of

    root = _stage3_home(client, "en")
    empty = root.one("forecast-empty")
    assert empty.find_all(tag="p")[0].text == "The forecast is not available right now."
    assert href_of(root.one("source-link-open-meteo")) == "https://open-meteo.com/"


def test_home_without_mars_photos_shows_the_empty_notice_and_no_photo_cards(client):
    root = _stage3_home(client, "en")
    empty = root.one("mars-empty")
    assert empty.find_all(tag="p")[0].text == "Mars photos are not available at the moment."
    assert root.find_all("mars-photo") == []


# --- Stage 6: the sky block replaces "coming soon" (AC-33, AC-29) ------------------------------
# Time: 2026-12-04 15:00Z; the data is the set N1.


def _sky_home(client, lang="sr"):
    from datetime import UTC, datetime

    import time_machine

    with time_machine.travel(datetime(2026, 12, 4, 15, 0, tzinfo=UTC), tick=False):
        return _stage3_home(client, lang)


def _make_n1():
    from datetime import date

    from tests.sky_factories import make_night

    return make_night(date(2026, 12, 4))


@pytest.mark.parametrize("lang", LANGS)
def test_home_has_no_coming_soon_block(client, lang):
    _make_n1()
    html = client.get(f"/{lang}/").content.decode()
    root = _sky_home(client, lang)
    assert [n for n in root.descendants() if n.get("id") in {"soon", "soon-title"}] == []
    assert "Coming soon" not in html
    assert "Небо над Београдом вечерас" not in html  # the old line of the list


def test_home_sections_follow_the_visitor_path_order(client):
    """F2 (AC-6): hero, first visit, forecast, events, sky and Mars, news, membership, invitation.

    The telescopes section is gone (its names moved into the third step of "First visit").
    """
    from tests.society_factories import make_hours, make_price, make_telescope

    _make_n1()
    make_hours()
    make_price(category="membership", price_rsd=1400)
    make_telescope()
    wanted = [
        "home-hero",
        "home-first-visit",
        "forecast-verdict",
        "home-events",
        "home-sky-mars",
        "sky-tonight",
        "mars-strip",
        "home-posts",
        "home-membership",
    ]  # the owner's decision of 2026-12-15 (F2): `next-visit` left the home page
    root = _sky_home(client)
    order = [n.get("data-testid") for n in root.descendants() if n.get("data-testid") in wanted]
    assert order == wanted
    assert root.find_all("home-telescopes") == []
    assert root.find_all("home-telescope") == []


def test_home_sky_block_n1_shows_moon_planets_and_darkness_in_serbian(client):
    from tests.html_helpers import href_of

    _make_n1()
    root = _sky_home(client)
    block = root.one("sky-tonight")
    assert "Небо изнад Београда вечерас" in block.text
    assert root.one("moon-summary").text == "Растући Месец, 78%"
    assert "Венера, Сатурн, Јупитер" in root.one("sky-tonight-planets").text
    assert "18:23" in root.one("sky-tonight-darkness").text
    assert root.find_all("sky-tonight-empty") == []
    assert href_of(root.one("sky-link")).removeprefix("http://testserver") == "/sr/nebo/"


def test_home_sky_block_n1_in_english_and_latin(client):
    _make_n1()
    en = _sky_home(client, "en")
    assert en.one("moon-summary").text == "Waxing gibbous, 78%"
    assert "Venus, Saturn, Jupiter" in en.one("sky-tonight-planets").text
    assert "Sky over Belgrade tonight" in en.one("sky-tonight").text
    latn = _sky_home(client, "sr-latn")
    assert latn.one("moon-summary").text == "Rastući Mesec, 78%"
    assert "Venera, Saturn, Jupiter" in latn.one("sky-tonight-planets").text


def test_home_sky_block_without_visible_planets_says_so(client):
    from datetime import date

    from tests.sky_factories import NO_PLANETS_VISIBLE, make_night

    make_night(date(2026, 12, 4), planets=NO_PLANETS_VISIBLE)
    root = _sky_home(client)
    assert "Вечерас се не виде планете." in root.one("sky-tonight-planets").text


def test_home_sky_block_without_a_row_shows_the_empty_notice_and_the_link(client):
    from tests.html_helpers import href_of

    root = _sky_home(client)
    assert root.one("sky-tonight-empty") is not None
    assert href_of(root.one("sky-link")).removeprefix("http://testserver") == "/sr/nebo/"
    assert root.find_all("sky-tonight-moon") == []
    assert root.find_all("moon-model") == []


def test_home_sky_block_follows_the_night_rollover_at_six_in_the_morning(client):
    from datetime import UTC, date, datetime

    import time_machine

    from tests.sky_factories import make_night

    make_night(date(2026, 12, 4))
    make_night(date(2026, 12, 5), moon_illumination=66, moon_phase="full_moon")
    with time_machine.travel(datetime(2026, 12, 5, 4, 59, tzinfo=UTC), tick=False):
        before = _stage3_home(client)
    with time_machine.travel(datetime(2026, 12, 5, 5, 0, tzinfo=UTC), tick=False):
        after = _stage3_home(client)
    assert before.one("moon-summary").text == "Растући Месец, 78%"
    assert after.one("moon-summary").text == "Пун Месец, 66%"
    assert after.one("moon-model").get("data-moon-illumination") == "66"


# --- Stage D3: the answer card of the hero (AC-6, AC-7, AC-8, AC-9) ----------------------------
# The card is rendered by `components/visit_answer.html` (frontend-dev). The texts follow the
# spec; the formats are fixed: `date_label` "4. децембар" / "4 December" (no year), the sr weekday
# in lower case ("петак"), the en weekday capitalised ("Friday").

# Friday 2026-11-27 12:00 Belgrade: the session of the day (20:00) has not started yet.
D3_FRIDAY_NOON = datetime(2026, 11, 27, 11, 0, tzinfo=UTC)
# Saturday 2026-11-28 12:00 Belgrade: the next session is on Friday 2026-12-04.
D3_SATURDAY_NOON = datetime(2026, 11, 28, 11, 0, tzinfo=UTC)
# Thursday 2026-11-26 12:00 Belgrade: the next session is tomorrow.
D3_THURSDAY_NOON = datetime(2026, 11, 26, 11, 0, tzinfo=UTC)


def _d3_home(client, moment, lang="sr"):
    with time_machine.travel(moment, tick=False):
        return _stage3_home(client, lang)


def _d3_hours(**kwargs):
    from datetime import time

    from tests.society_factories import make_hours

    defaults = {"weekdays": [5], "opens_at": time(20, 0), "closes_at": time(22, 0)}
    return make_hours(**{**defaults, **kwargs})


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("sr", "Вечерас посматрамо од 20:00"),
        ("sr-latn", "Večeras posmatramo od 20:00"),
        ("en", "Tonight: from 20:00"),
    ],
)
def test_home_answer_card_when_the_observatory_works_today_says_tonight(client, lang, expected):
    _d3_hours()
    root = _d3_home(client, D3_FRIDAY_NOON, lang)
    assert root.one("visit-today").text == expected
    assert "Данас нема посматрања" not in root.one("visit-answer").text


@pytest.mark.parametrize(
    ("lang", "pattern"),
    [
        ("sr", r"Данас нема посматрања\. Следеће: петак, 4\. децембар, од 20:00"),
        ("sr-latn", r"Danas nema posmatranja\. Sledeće: petak, 4\. decembar, od 20:00"),
        ("en", r"No observing today\. Next: Friday, 4 December, from 20:00"),
    ],
)
def test_home_answer_card_without_a_session_today_names_the_next_one(client, lang, pattern):
    _d3_hours()
    root = _d3_home(client, D3_SATURDAY_NOON, lang)
    assert re.fullmatch(pattern, root.one("visit-today").text)
    assert "Вечерас посматрамо" not in root.one("visit-answer").text


def test_home_answer_card_after_closing_time_switches_to_the_next_session(client):
    _d3_hours()
    root = _d3_home(client, datetime(2026, 11, 27, 21, 30, tzinfo=UTC), "en")  # 22:30 local
    assert re.fullmatch(
        r"No observing today\. Next: Friday, 4 December, from 20:00",
        root.one("visit-today").text,
    )


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 11, 27, 21, 59, tzinfo=UTC), "Tonight: from 20:00"),  # 22:59 local
        (
            datetime(2026, 11, 27, 22, 0, tzinfo=UTC),  # 23:00 local, opening + 3 hours
            "No observing today. Next: Friday, 4 December, from 20:00",
        ),
    ],
    ids=["one-minute-before-the-window-ends", "window-ended"],
)
def test_home_answer_card_without_closing_time_keeps_tonight_for_three_hours(
    client, moment, expected
):
    _d3_hours(closes_at=None)
    assert _d3_home(client, moment, "en").one("visit-today").text == expected


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("sr", "Прогноза за суботу тренутно није доступна."),
        ("en", "The forecast for Saturday is not available right now."),
    ],
)
def test_home_answer_card_forecast_line_names_the_day_in_the_accusative(client, lang, expected):
    # Saturday 2026-11-28 is two days after Thursday: within the sources' reach, so "not available"
    _d3_hours(weekdays=[6])  # no forecast data
    root = _d3_home(client, D3_THURSDAY_NOON, lang)
    assert root.one("visit-verdict").text == expected


def test_home_answer_card_nearest_event_title_with_markup_is_escaped(client):
    from tests.events_factories import bg, make_event

    _d3_hours()
    make_event(
        title_sr="<b>Важно</b> <script>alert(1)</script>",
        starts_at=bg(2026, 12, 3, 19),
        ends_at=bg(2026, 12, 3, 21),
    )
    nearest = _d3_home(client, D3_FRIDAY_NOON).one("visit-nearest")
    assert "<b>Важно</b> <script>alert(1)</script>" in nearest.text
    assert nearest.find_all(tag="b") == []
    assert nearest.find_all(tag="script") == []


def test_home_answer_card_phone_is_a_call_button_and_not_a_link_inside_the_sub_line(client):
    from apps.core.models import SiteSettings
    from tests.html_helpers import by_class

    _d3_hours()
    settings = SiteSettings.load()
    card = _d3_home(client, D3_FRIDAY_NOON).one("visit-answer")
    tel_links = [a for a in card.find_all(tag="a") if (a.get("href") or "").startswith("tel:")]
    assert tel_links == [card.one("visit-call")]
    assert settings.phone in tel_links[0].text
    assert tel_links[0].get("href") == settings.phone_href
    (sub,) = by_class(card, "sub", "p")
    assert sub.find_all(tag="a") == []


def test_home_answer_card_without_opening_hours_has_no_today_line_and_no_facts(client):
    root = _d3_home(client, D3_FRIDAY_NOON)
    assert root.find_all("visit-today") == []
    assert root.find_all("visit-facts") == []


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_home_answer_card_while_the_forecast_is_pending_below_has_no_next_line(client, lang):
    """F3: "arrives ..." is said once, in the forecast block, not in the card.

    Only with a cache that has no verdicts yet; an empty cache keeps the line in the card
    (AC-7 of docs/proposals/2026-12-15-home-polish-3.md, tests/views/test_home_polish_3.py).
    """
    from datetime import date

    from tests.sky_factories import make_cover

    _d3_hours()
    make_cover([date(2026, 11, n) for n in (28, 29, 30)], now=D3_SATURDAY_NOON)
    root = _d3_home(client, D3_SATURDAY_NOON, lang)
    card = root.one("visit-answer")
    assert root.one("forecast-pending")
    assert root.find_all("visit-verdict") == []
    assert "стиже два дана раније" not in card.text
    assert "arrives two days earlier" not in card.text


@pytest.mark.parametrize(
    ("lang", "label"),
    [("sr", "Посматрамо"), ("sr-latn", "Posmatramo"), ("en", "Observing")],
)
def test_home_answer_card_with_a_forecast_shows_the_verdict_label_and_the_day(client, lang, label):
    from tests.sky_factories import make_s1

    make_s1()  # hours Fri+Sat 20:00; Friday 2026-11-27 -> "go"
    root = _d3_home(client, D3_THURSDAY_NOON, lang)
    text = root.one("visit-verdict").text
    assert label in text
    assert "not available" not in text
    assert "arrives two days earlier" not in text
    assert "тренутно није доступна" not in text
    assert "стиже два дана раније" not in text
    assert root.one("visit-answer").get("data-testid") == "visit-answer"


def test_home_answer_card_facts_list_a_row_per_venue_with_days_time_and_price(client):
    from datetime import time

    from tests.society_factories import make_hours, make_price

    _d3_hours(weekdays=[5, 6], closes_at=time(22, 0))
    make_hours(venue="planetarium", weekdays=[1, 2, 3, 4, 5], opens_at=time(11, 0), closes_at=None)
    make_price(category="observatory", price_rsd=200)
    make_price(category="planetarium", price_rsd=0)
    text = _d3_home(client, D3_THURSDAY_NOON, "en").one("visit-facts").text
    assert text.index("Observatory") < text.index("Planetarium")
    assert "Friday and Saturday" in text
    assert "20:00–22:00" in text
    assert "200 RSD" in text
    assert "Monday–Friday" in text
    assert "from 11:00" in text


def _nearest_parts(nearest) -> dict[str, str]:
    """Texts of the three spans of the nearest-event line (F14: date and title are separate)."""
    from tests.html_helpers import by_class

    return {
        name: " ".join(n.text for n in by_class(nearest, f"nearest-{name}", "span"))
        for name in ("when", "title", "place")
    }


@pytest.mark.parametrize(
    ("lang", "when", "title"),
    [
        ("sr", "Најближе · 3. децембар, 19:00", "Предавање о Марсу"),
        ("sr-latn", "Najbliže · 3. decembar, 19:00", "Predavanje o Marsu"),
        ("en", "Nearest · 3 December, 19:00", "Mars lecture"),
    ],
)
def test_home_answer_card_nearest_event_future_shows_date_and_time_then_the_title(
    client, lang, when, title
):
    """AC-10: "Nearest · date, time" in its own span, then the title; no colon before the title."""
    from tests.events_factories import bg, make_event

    _d3_hours()
    make_event(
        title_sr="Предавање о Марсу",
        title_en="Mars lecture",
        starts_at=bg(2026, 12, 3, 19),
        ends_at=bg(2026, 12, 3, 21),
    )
    nearest = _d3_home(client, D3_FRIDAY_NOON, lang).one("visit-nearest")
    parts = _nearest_parts(nearest)
    assert parts["when"] == when
    assert parts["title"] == title
    assert ":" not in parts["when"].replace("19:00", "")  # F14: no colon after "Nearest"
    assert " — " not in nearest.text


@pytest.mark.parametrize(
    ("lang", "when", "title"),
    [
        ("sr", "Најближе · у току, крај: 6. децембар", "Изложба"),
        ("sr-latn", "Najbliže · u toku, kraj: 6. decembar", "Izložba"),
        ("en", "Nearest · ongoing, ends 6 December", "Exhibition"),
    ],
)
def test_home_answer_card_nearest_event_running_says_in_progress_until_the_end_date(
    client, lang, when, title
):
    from tests.events_factories import bg, make_event

    _d3_hours()
    make_event(
        title_sr="Изложба",
        title_en="Exhibition",
        kind="weekend",
        starts_at=bg(2026, 11, 25, 10),
        ends_at=bg(2026, 12, 6, 18),
    )
    parts = _nearest_parts(_d3_home(client, D3_FRIDAY_NOON, lang).one("visit-nearest"))
    assert parts["when"] == when
    assert parts["title"] == title


def test_home_answer_card_without_events_has_no_nearest_line(client):
    _d3_hours()
    assert _d3_home(client, D3_FRIDAY_NOON).find_all("visit-nearest") == []


def test_home_answer_card_keeps_no_break_spaces_in_times_and_prices_in_the_raw_html(client):
    """`parse().text` folds U+00A0 into a plain space, so the raw markup is checked here."""
    from html import unescape

    from tests.society_factories import make_price

    _d3_hours()
    make_price(category="observatory", price_rsd=200)
    with time_machine.travel(D3_FRIDAY_NOON, tick=False):
        sr = client.get("/sr/").content.decode()
        en = client.get("/en/").content.decode()
    assert "Вечерас посматрамо од\xa020:00" in sr
    # The price is one no-break span after the hours: "·" never starts a line (AC-37).
    assert re.search(
        r'20:00–22:00<span class="fact-price"[^>]*>\xa0· 200\xa0дин\.</span>', unescape(sr)
    )
    assert "Tonight: from 20:00" in en  # the en msgid has no no-break space
    assert re.search(r'<span class="fact-price"[^>]*>\xa0· 200\xa0RSD</span>', unescape(en))
