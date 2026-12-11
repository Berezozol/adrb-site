"""Event pages through the Django test client: list, archive, card, navigation
(spec stage-3, 6.3.1, 6.6, 6.7; AC-18, AC-19, AC-20, AC-21, AC-27).

Time is frozen at NOW = Friday 2026-11-20 12:00 Belgrade. Serbian strings that are not given in
the spec are not asserted: those checks use the English msgids on /en/.
"""

import itertools
import re
from datetime import timedelta

import pytest
from django.utils import translation

from apps.core.models import SiteSettings
from apps.events.calendar import google_calendar_url
from apps.events.models import Event
from tests.blog_factories import make_post, make_tag
from tests.events_factories import (
    NOW,
    REFERENCE_SLUG,
    attach_cover,
    bg,
    make_event,
    make_reference_event,
)
from tests.html_helpers import href_of, link_tags, parse

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
WORD = {"sr": "Предавање", "sr-latn": "Predavanje", "en": "Lecture"}
LIST_URL = "/{lang}/dogadjaji/"
ARCHIVE_URL = "/{lang}/dogadjaji/arhiva/"
DETAIL_URL = "/{lang}/dogadjaji/{slug}/"
ORIGIN = "http://testserver"

DIRTY = '<p><strong>x</strong></p><script>alert(1)</script><a href="javascript:alert(1)">y</a>'


def fetch(client, path: str, status: int = 200):
    response = client.get(path)
    assert response.status_code == status, f"{path}: {response.status_code}"
    return response


def page(client, path: str):
    return parse(fetch(client, path).content.decode())


def cards(root):
    return root.find_all("event-card")


def image_of(node):
    """The <img> itself or the single <img> inside the node."""
    if node.tag == "img":
        return node
    images = node.find_all(tag="img")
    assert len(images) == 1, f"expected one <img> inside {node.get('data-testid')}"
    return images[0]


def strip_origin(url: str) -> str:
    return url.removeprefix(ORIGIN)


@pytest.fixture
def table_events():
    """E1..E6 of table 6.3.1 with numbered titles and kinds that differ for filtering."""
    spec = [
        (1, "lecture", "published", bg(2026, 11, 20, 19), bg(2026, 11, 20, 21)),
        (2, "lecture", "published", bg(2026, 11, 20, 10), bg(2026, 11, 20, 12, 0)),
        (3, "observation", "published", bg(2026, 11, 20, 10), bg(2026, 11, 20, 12, 1)),
        (4, "lecture", "published", bg(2026, 11, 19, 19), bg(2026, 11, 19, 21)),
        (5, "lecture", "cancelled", bg(2026, 11, 27, 19), bg(2026, 11, 27, 21)),
        (6, "lecture", "draft", bg(2026, 11, 27, 19), bg(2026, 11, 27, 21)),
    ]
    return {
        n: make_event(
            title_sr=f"Предавање {n}",
            title_en=f"Lecture {n}",
            kind=kind,
            status=status,
            starts_at=start,
            ends_at=end,
        )
        for n, kind, status, start, end in spec
    }


def numbers_in(lang: str, found) -> list[int]:
    """The event numbers (title suffix) of the given cards, in page order."""
    result = []
    for card in found:
        match = re.search(rf"{WORD[lang]} (\d+)", card.text)
        assert match, f"no numbered title in card: {card.text!r}"
        result.append(int(match.group(1)))
    return result


# --- AC-18: upcoming events -------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_list_returns_200_with_root_testid_and_single_h1(client, lang):
    root = page(client, LIST_URL.format(lang=lang))
    assert len(root.find_all("page-events")) == 1
    assert len(root.find_all(tag="h1")) == 1


@pytest.mark.parametrize("lang", LANGS)
def test_list_shows_only_upcoming_published_and_cancelled_in_ascending_start_order(
    client, table_events, lang
):
    root = page(client, LIST_URL.format(lang=lang))
    assert numbers_in(lang, cards(root)) == [3, 1, 5]


def test_list_cards_carry_kind_and_status_attributes(client, table_events):
    found = cards(page(client, LIST_URL.format(lang="sr")))
    assert [(c.get("data-kind"), c.get("data-status")) for c in found] == [
        ("observation", "published"),
        ("lecture", "published"),
        ("lecture", "cancelled"),
    ]


def test_list_cancelled_card_has_cancelled_label_and_the_others_do_not(client, table_events):
    en = cards(page(client, LIST_URL.format(lang="en")))
    assert [bool(c.find_all("event-cancelled")) for c in en] == [False, False, True]
    assert "Cancelled" in en[2].one("event-cancelled").text


def test_list_cancelled_card_label_in_serbian(client, table_events):
    sr = cards(page(client, LIST_URL.format(lang="sr")))
    assert "Отказано" in sr[2].one("event-cancelled").text


def test_list_card_shows_title_when_label_and_link_to_the_event(client, table_events):
    card = cards(page(client, LIST_URL.format(lang="en")))[1]
    assert "Lecture 1" in card.text
    assert "Friday, 20 November 2026, 19:00–21:00" in card.text
    hrefs = [strip_origin(n.get("href") or "") for n in card.find_all(tag="a")]
    assert f"/en/dogadjaji/{table_events[1].slug}/" in hrefs


def test_list_card_when_label_in_serbian(client, table_events):
    card = cards(page(client, LIST_URL.format(lang="sr")))[1]
    assert "Предавање 1" in card.text
    assert "Петак, 20. новембар 2026, 19:00–21:00" in card.text


def test_list_card_shows_event_location_or_the_site_address(client):
    make_event(
        title_sr="Са местом",
        location_sr="Планетаријум",
        starts_at=bg(2026, 11, 25, 19),
        ends_at=bg(2026, 11, 25, 20),
    )
    make_event(title_sr="Без места", starts_at=bg(2026, 11, 26, 19), ends_at=bg(2026, 11, 26, 20))
    with_place, without_place = cards(page(client, LIST_URL.format(lang="sr")))
    assert "Планетаријум" in with_place.text
    assert SiteSettings.load().address_sr in without_place.text


@pytest.mark.parametrize("lang", LANGS)
def test_list_type_filter_shows_only_that_kind_and_marks_current_filter(client, table_events, lang):
    root = page(client, LIST_URL.format(lang=lang) + "?type=lecture")
    assert numbers_in(lang, cards(root)) == [1, 5]
    assert {c.get("data-kind") for c in cards(root)} == {"lecture"}
    assert root.one("event-filter-lecture").get("aria-current") == "page"
    assert root.one("event-filter-all").get("aria-current") is None
    assert root.one("event-filter-observation").get("aria-current") is None


def test_list_without_filter_marks_only_the_all_link(client, table_events):
    root = page(client, LIST_URL.format(lang="en"))
    assert root.one("event-filter-all").get("aria-current") == "page"
    assert root.one("event-filter-lecture").get("aria-current") is None
    assert "All" in root.one("event-filter-all").text


def test_list_filter_links_point_to_the_type_query_of_the_same_page(client, table_events):
    root = page(client, LIST_URL.format(lang="sr"))
    assert strip_origin(href_of(root.one("event-filter-lecture"))) == "/sr/dogadjaji/?type=lecture"
    all_href = strip_origin(href_of(root.one("event-filter-all")))
    assert all_href in {"/sr/dogadjaji/", "/sr/dogadjaji/?type="}


def test_list_filter_with_kind_without_upcoming_events_is_empty_state(client, table_events):
    root = page(client, LIST_URL.format(lang="en") + "?type=weekend")
    assert cards(root) == []
    assert root.find_all("events-empty")


@pytest.mark.parametrize("query", ["?type=bogus", "?type=Lecture", "?type=lecture%20"])
def test_list_unknown_type_returns_404(client, query):
    fetch(client, LIST_URL.format(lang="sr") + query, status=404)


@pytest.mark.parametrize("lang", LANGS)
def test_list_without_upcoming_events_shows_empty_state_with_link_to_archive(client, lang):
    make_event(starts_at=bg(2026, 11, 1, 19), ends_at=bg(2026, 11, 1, 21))  # past
    make_event(status="draft")
    root = page(client, LIST_URL.format(lang=lang))
    empty = root.one("events-empty")
    assert cards(root) == []
    hrefs = [strip_origin(n.get("href") or "") for n in empty.find_all(tag="a")]
    assert ARCHIVE_URL.format(lang=lang) in hrefs


def test_list_empty_state_text_in_english(client):
    root = page(client, LIST_URL.format(lang="en"))
    assert "No upcoming events are scheduled yet." in root.one("events-empty").text


def test_list_with_events_has_no_empty_state_and_links_to_archive(client, table_events):
    root = page(client, LIST_URL.format(lang="sr"))
    assert root.find_all("events-empty") == []
    links = root.find_all("events-archive-link")
    assert links
    assert strip_origin(href_of(links[0])) == "/sr/dogadjaji/arhiva/"


@pytest.mark.parametrize("with_events", [True, False], ids=["with-events", "empty"])
@pytest.mark.parametrize("lang", LANGS)
def test_list_calendar_subscription_links_use_webcal_and_the_language_of_the_page(
    client, lang, with_events
):
    if with_events:
        make_event()
    root = page(client, LIST_URL.format(lang=lang))
    assert root.one("calendar-subscribe").get("href") == f"webcal://testserver/{lang}/dogadjaji.ics"
    download = root.one("calendar-download").get("href") or ""
    assert download.endswith(f"/{lang}/dogadjaji.ics")
    assert download.startswith("http")


# --- AC-19: archive ---------------------------------------------------------------------------


@pytest.fixture
def archive_events():
    """21 past events: "Прошло 1" ended one day ago ... "Прошло 21" ended 21 days ago."""
    return [
        make_event(
            title_sr=f"Предавање {n}",
            title_en=f"Lecture {n}",
            starts_at=NOW - timedelta(days=n, hours=3),
            ends_at=NOW - timedelta(days=n, hours=1),
        )
        for n in range(1, 22)
    ]


@pytest.mark.parametrize("lang", LANGS)
def test_archive_shows_only_past_events_newest_first(client, table_events, lang):
    root = page(client, ARCHIVE_URL.format(lang=lang))
    assert len(root.find_all("page-events-archive")) == 1
    assert len(root.find_all(tag="h1")) == 1
    assert numbers_in(lang, cards(root)) == [2, 4]


def test_archive_event_ending_exactly_now_is_past_and_running_event_is_not(client, table_events):
    numbers = numbers_in("sr", cards(page(client, ARCHIVE_URL.format(lang="sr"))))
    assert 2 in numbers
    assert 3 not in numbers


def test_archive_first_page_has_20_cards_and_second_page_the_rest(client, archive_events):
    first = page(client, ARCHIVE_URL.format(lang="sr"))
    second = page(client, ARCHIVE_URL.format(lang="sr") + "?page=2")
    assert numbers_in("sr", cards(first)) == list(range(1, 21))
    assert numbers_in("sr", cards(second)) == [21]


def test_archive_pagination_links_point_to_neighbour_pages(client, archive_events):
    first = page(client, ARCHIVE_URL.format(lang="sr"))
    second = page(client, ARCHIVE_URL.format(lang="sr") + "?page=2")
    assert "page=2" in href_of(first.one("page-next"))
    assert first.find_all("page-prev") == []
    assert second.find_all("page-next") == []
    assert second.one("page-prev").get("href") in {
        ARCHIVE_URL.format(lang="sr"),
        ARCHIVE_URL.format(lang="sr") + "?page=1",
    }
    assert first.find_all("pagination")


def test_archive_single_page_has_no_next_link(client, table_events):
    root = page(client, ARCHIVE_URL.format(lang="sr"))
    assert root.find_all("page-next") == []


@pytest.mark.parametrize("query", ["?page=3", "?page=0", "?page=abc", "?page=-1", "?page="])
def test_archive_page_out_of_range_or_not_a_number_returns_404(client, archive_events, query):
    fetch(client, ARCHIVE_URL.format(lang="sr") + query, status=404)


def test_archive_empty_list_still_has_page_one_and_page_two_is_404(client):
    fetch(client, ARCHIVE_URL.format(lang="sr"))
    fetch(client, ARCHIVE_URL.format(lang="sr") + "?page=2", status=404)


def test_archive_type_filter_works_as_on_the_list_page(client, table_events):
    make_event(
        title_sr="Предавање 7",
        kind="observation",
        starts_at=bg(2026, 11, 10, 19),
        ends_at=bg(2026, 11, 10, 21),
    )
    root = page(client, ARCHIVE_URL.format(lang="sr") + "?type=observation")
    assert numbers_in("sr", cards(root)) == [7]
    assert root.one("event-filter-observation").get("aria-current") == "page"
    assert root.one("event-filter-all").get("aria-current") is None
    fetch(client, ARCHIVE_URL.format(lang="sr") + "?type=bogus", status=404)


def test_archive_without_past_events_shows_empty_state(client):
    make_event()  # upcoming only
    root = page(client, ARCHIVE_URL.format(lang="en"))
    assert "There are no past events yet." in root.one("events-archive-empty").text
    assert cards(root) == []


def test_archive_with_events_has_no_empty_state(client, table_events):
    assert page(client, ARCHIVE_URL.format(lang="sr")).find_all("events-archive-empty") == []


# --- AC-20: event card ------------------------------------------------------------------------


def detail(client, lang="sr", slug=REFERENCE_SLUG):
    return page(client, DETAIL_URL.format(lang=lang, slug=slug))


def test_detail_shows_title_in_the_only_h1(client):
    make_reference_event()
    root = detail(client)
    (h1,) = root.find_all(tag="h1")
    assert h1.text == "Предавање: Марс"
    assert len(root.find_all("page-event")) == 1


def test_detail_when_has_time_element_with_belgrade_offset(client):
    make_reference_event()
    when = detail(client, "en").one("event-when")
    stamps = [t.get("datetime") for t in when.find_all(tag="time")]
    assert "2027-03-28T19:00:00+02:00" in stamps


def test_detail_when_in_serbian(client):
    make_reference_event()
    assert detail(client).one("event-when").text == "Недеља, 28. март 2027, 19:00–21:00"


def test_detail_when_in_english(client):
    make_reference_event()
    assert detail(client, "en").one("event-when").text == "Sunday, 28 March 2027, 19:00–21:00"


def test_detail_location_is_the_event_location(client):
    make_reference_event()
    assert detail(client).one("event-location").text == "Опсерваторија, Калемегдан"
    assert detail(client, "en").one("event-location").text == "Observatory, Kalemegdan"


def test_detail_event_without_location_shows_the_site_address(client):
    make_reference_event(location_sr="", location_en="")
    address = SiteSettings.load().address_sr
    assert address
    assert address in detail(client).one("event-location").text


@pytest.mark.parametrize(
    ("price", "lang", "expected"),
    [(200, "sr", "200 дин."), (200, "en", "200 RSD"), (0, "sr", "бесплатно"), (0, "en", "free")],
    ids=["paid-sr", "paid-en", "free-sr", "free-en"],
)
def test_detail_price_is_formatted_like_the_price_list(client, price, lang, expected):
    make_reference_event(price_rsd=price)
    text = detail(client, lang).one("event-price").text
    assert expected in text
    if price == 0:
        assert "0 дин." not in text
        assert "0 RSD" not in text


def test_detail_price_is_shown_exactly_for_the_reference_event(client):
    make_reference_event()
    assert detail(client).one("event-price").text == "200 дин."


def test_detail_price_note_is_shown_next_to_the_price(client):
    make_reference_event(price_note_sr="чланови бесплатно")
    assert "чланови бесплатно" in detail(client).one("event-price").text


def test_detail_unknown_price_has_no_price_element(client):
    make_reference_event(price_rsd=None)
    assert detail(client).find_all("event-price") == []


def test_detail_registration_link_points_to_registration_url(client):
    make_reference_event(registration_url="https://example.org/prijava?x=1&y=2")
    assert (
        href_of(detail(client).one("event-registration")) == "https://example.org/prijava?x=1&y=2"
    )


def test_detail_without_registration_url_has_no_registration_element(client):
    make_reference_event()
    assert detail(client).find_all("event-registration") == []


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_detail_google_link_equals_the_service_url_for_the_page_language(client, lang):
    event = make_reference_event()
    href = href_of(detail(client, lang).one("event-google-link"))
    with translation.override(lang):
        expected = google_calendar_url(
            Event.objects.get(pk=event.pk),
            language=lang,
            event_url=f"http://testserver/{lang}/dogadjaji/{REFERENCE_SLUG}/",
        )
    assert href == expected
    assert href.startswith("https://calendar.google.com/calendar/render?action=TEMPLATE")


def test_detail_ics_link_points_to_the_event_ics_of_the_same_language(client):
    make_reference_event()
    for lang in LANGS:
        href = href_of(detail(client, lang).one("event-ics-link"))
        assert strip_origin(href) == f"/{lang}/dogadjaji/{REFERENCE_SLUG}.ics"


def test_detail_buttons_have_documented_labels_in_english(client):
    make_reference_event()
    root = detail(client, "en")
    assert "Add to Google Calendar" in root.one("event-google-link").text
    assert "Download for Apple and Outlook (.ics)" in root.one("event-ics-link").text


def test_detail_draft_returns_404(client):
    make_reference_event(status="draft")
    fetch(client, DETAIL_URL.format(lang="sr", slug=REFERENCE_SLUG), status=404)


def test_detail_unknown_slug_returns_404(client):
    make_reference_event()
    fetch(client, DETAIL_URL.format(lang="sr", slug="nema-takvog"), status=404)


def test_detail_english_uses_english_text_and_falls_back_to_serbian(client):
    make_reference_event(summary_en="", description_sr="<p>Опис на српском</p>")
    en = detail(client, "en")
    assert en.find_all(tag="h1")[0].text == "Lecture: Mars"
    assert "Опис на српском" in en.one("event-description").text
    make_reference_event(
        slug="bez-prevoda", title_en="", uid="7f1c2d3e-0000-4000-8000-000000000009"
    )
    assert detail(client, "en", "bez-prevoda").find_all(tag="h1")[0].text == "Предавање: Марс"


def test_detail_cover_is_an_image_with_alt_size_and_lazy_loading(client):
    event = make_reference_event(cover_alt_sr="Плакат предавања")
    attach_cover(event, (10, 8))
    img = image_of(detail(client).one("event-cover"))
    assert img.get("alt") == "Плакат предавања"
    assert (img.get("width"), img.get("height")) == ("10", "8")
    assert (img.get("src") or "").startswith("/media/events/")
    assert img.get("loading") == "lazy"


def test_detail_cover_without_alt_is_decorative_with_empty_alt(client):
    event = make_reference_event()
    attach_cover(event)
    assert image_of(detail(client).one("event-cover")).get("alt") == ""


def test_detail_event_without_cover_has_no_cover_element(client):
    make_reference_event()
    assert detail(client).find_all("event-cover") == []


def test_language_switcher_on_event_card_keeps_the_slug(client):
    make_reference_event()
    switcher = detail(client).one("language-switcher")
    hrefs = {n.get("data-testid"): n.get("href") for n in switcher.descendants() if n.get("href")}
    assert hrefs["lang-sr-latn"] == f"/sr-latn/dogadjaji/{REFERENCE_SLUG}/"
    assert hrefs["lang-en"] == f"/en/dogadjaji/{REFERENCE_SLUG}/"


# --- critique fixes E2, AC-40: a heading in front of the list of events ---------------------------


def heading_before_list(root, text: str):
    """The `h2` with `text` that comes before the `ul.event-list` in the document."""
    nodes = list(root.descendants())
    (listing,) = [n for n in nodes if n.tag == "ul" and "event-list" in (n.get("class") or "")]
    found = [n for n in nodes[: nodes.index(listing)] if n.tag == "h2" and n.text == text]
    assert len(found) == 1, f"expected one h2 {text!r} before the list, got {len(found)}"
    return found[0]


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Предстојећи догађаји"),
        ("sr-latn", "Predstojeći događaji"),
        ("en", "Upcoming events"),
    ],
)
def test_list_has_a_visible_h2_before_the_event_list(client, table_events, lang, text):
    heading = heading_before_list(page(client, LIST_URL.format(lang=lang)), text)
    assert "visually-hidden" not in (heading.get("class") or "").split()


@pytest.mark.parametrize(
    ("lang", "text"),
    [("sr", "Списак догађаја"), ("sr-latn", "Spisak događaja"), ("en", "List of events")],
)
def test_archive_has_a_visually_hidden_h2_before_the_event_list(client, table_events, lang, text):
    heading = heading_before_list(page(client, ARCHIVE_URL.format(lang=lang)), text)
    assert "visually-hidden" in (heading.get("class") or "").split()


def test_list_headings_go_h1_then_h2_without_skipping_a_level(client, table_events):
    root = page(client, LIST_URL.format(lang="en"))
    levels = [int(n.tag[1]) for n in root.descendants() if n.tag in {"h1", "h2", "h3"}]
    assert levels[0] == 1
    assert all(b - a <= 1 for a, b in itertools.pairwise(levels))


# --- AC-21: states of the card ----------------------------------------------------------------


def test_detail_upcoming_published_event_has_both_calendar_links_and_no_cancelled_label(client):
    make_reference_event()
    root = detail(client)
    assert root.find_all("event-google-link")
    assert root.find_all("event-ics-link")
    assert root.find_all("event-cancelled") == []


def test_detail_cancelled_event_has_label_and_no_calendar_links(client):
    make_reference_event(status="cancelled")
    root = detail(client, "en")
    assert "Cancelled" in root.one("event-cancelled").text
    assert root.find_all("event-google-link") == []
    assert root.find_all("event-ics-link") == []


def test_detail_cancelled_event_label_in_serbian(client):
    make_reference_event(status="cancelled")
    assert "Отказано" in detail(client).one("event-cancelled").text


@pytest.mark.parametrize(
    ("starts_at", "ends_at"),
    [
        (bg(2026, 11, 20, 10), bg(2026, 11, 20, 12, 0)),
        (bg(2026, 11, 1, 19), bg(2026, 11, 1, 21)),
    ],
    ids=["ended-exactly-now", "long-past"],
)
def test_detail_past_event_has_no_calendar_links(client, starts_at, ends_at):
    make_reference_event(starts_at=starts_at, ends_at=ends_at)
    root = detail(client)
    assert root.find_all("event-google-link") == []
    assert root.find_all("event-ics-link") == []
    assert root.find_all("event-cancelled") == []


def test_detail_running_event_still_has_calendar_links(client):
    make_reference_event(starts_at=bg(2026, 11, 20, 10), ends_at=bg(2026, 11, 20, 12, 1))
    root = detail(client)
    assert root.find_all("event-google-link")
    assert root.find_all("event-ics-link")


def test_detail_description_written_around_save_is_sanitized_on_output(client):
    event = make_reference_event()
    Event.objects.filter(pk=event.pk).update(description_sr=DIRTY)  # bypasses save()
    description = detail(client).one("event-description")
    assert [s.text for s in description.find_all(tag="strong")] == ["x"]
    assert description.find_all(tag="script") == []
    links = description.find_all(tag="a")
    assert [n.text for n in links] == ["y"]
    assert all("javascript:" not in (n.get("href") or "") for n in links)
    assert links[0].get("rel") == "noopener noreferrer"


def test_detail_description_in_the_response_has_no_raw_script_or_javascript_url(client):
    event = make_reference_event()
    Event.objects.filter(pk=event.pk).update(description_sr=DIRTY)
    body = fetch(client, DETAIL_URL.format(lang="sr", slug=REFERENCE_SLUG)).content.decode()
    assert "alert(1)" not in body
    assert "javascript:" not in body


def test_detail_title_with_markup_is_escaped(client):
    make_reference_event(title_sr="<b>Нагласак</b> & <script>1</script>")
    root = detail(client)
    (h1,) = root.find_all(tag="h1")
    assert h1.text == "<b>Нагласак</b> & <script>1</script>"
    assert h1.find_all(tag="b") == []
    assert h1.find_all(tag="script") == []


# --- AC-27: navigation on the new pages -------------------------------------------------------

NAV_IDS = [
    "nav-home",
    "nav-events",
    "nav-blog",
    "nav-schedule",
    "nav-prices",
    "nav-telescopes",
    "nav-about",
    "nav-contact",
]
NAV_PATHS = {
    "nav-home": "/{lang}/",
    "nav-events": "/{lang}/dogadjaji/",
    "nav-blog": "/{lang}/blog/",
    "nav-schedule": "/{lang}/raspored/",
    "nav-prices": "/{lang}/cene/",
    "nav-telescopes": "/{lang}/teleskopi/",
    "nav-about": "/{lang}/o-drustvu/",
    "nav-contact": "/{lang}/kontakt/",
}
PAGES_AND_CURRENT = [
    ("/{lang}/dogadjaji/", "nav-events"),
    ("/{lang}/dogadjaji/arhiva/", None),
    ("/{lang}/dogadjaji/dogadjaj-1/", None),
    ("/{lang}/blog/", "nav-blog"),
    ("/{lang}/blog/tag/mars/", None),
    ("/{lang}/blog/vest-1/", None),
]


@pytest.mark.parametrize(
    ("template", "current"),
    PAGES_AND_CURRENT,
    ids=["events", "archive", "event", "blog", "tag", "post"],
)
@pytest.mark.parametrize("lang", LANGS)
def test_navigation_on_new_pages_has_eight_links_in_order_with_exact_current_marker(
    client, lang, template, current
):
    make_event(slug="dogadjaj-1")
    make_post(slug="vest-1", tags=[make_tag(slug="mars")])
    header = page(client, template.format(lang=lang)).one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV_IDS]
    assert ids == NAV_IDS
    for testid in NAV_IDS:
        link = header.one(testid)
        assert link.get("href") == NAV_PATHS[testid].format(lang=lang)
        expected = "page" if testid == current else None
        assert link.get("aria-current") == expected, testid


def test_navigation_labels_of_new_items_in_serbian_and_english(client):
    sr = page(client, "/sr/dogadjaji/").one("site-header")
    en = page(client, "/en/dogadjaji/").one("site-header")
    assert sr.one("nav-events").text == "Догађаји"
    assert sr.one("nav-blog").text == "Блог"
    assert en.one("nav-events").text == "Events"
    assert en.one("nav-blog").text == "Blog"


# --- Review fixes: unsafe registration URL, states, huge ?page= --------------------------------

UNSAFE = "javascript:alert(document.domain)"


def test_detail_registration_url_written_around_save_with_unsafe_scheme_is_not_rendered(client):
    event = make_reference_event(registration_url="https://example.org/prijava")
    Event.objects.filter(pk=event.pk).update(registration_url=UNSAFE)
    response = fetch(client, DETAIL_URL.format(lang="sr", slug=REFERENCE_SLUG))
    body = response.content.decode()
    assert parse(body).find_all("event-registration") == []
    assert "javascript:" not in body


@pytest.mark.parametrize(
    ("status", "starts_at", "ends_at"),
    [
        ("cancelled", bg(2026, 12, 2, 19), bg(2026, 12, 2, 21)),
        ("published", bg(2026, 11, 1, 19), bg(2026, 11, 1, 21)),
    ],
    ids=["cancelled", "past"],
)
def test_detail_cancelled_or_past_event_has_no_registration_link(
    client, status, starts_at, ends_at
):
    make_reference_event(
        status=status,
        starts_at=starts_at,
        ends_at=ends_at,
        registration_url="https://example.org/prijava",
    )
    assert detail(client).find_all("event-registration") == []


def test_list_filter_is_present_in_the_empty_state(client):
    root = page(client, LIST_URL.format(lang="en"))
    assert root.find_all("events-empty")
    assert root.find_all("event-filter")


def test_archive_filter_is_present_in_the_empty_state(client):
    root = page(client, ARCHIVE_URL.format(lang="en"))
    assert root.find_all("events-archive-empty")
    assert root.find_all("event-filter")


HUGE_PAGE = "9" * 4400


def test_archive_with_huge_page_number_is_404_not_500(client):
    fetch(client, ARCHIVE_URL.format(lang="sr") + f"?page={HUGE_PAGE}", status=404)


def test_blog_with_huge_page_number_is_404_not_500(client):
    fetch(client, f"/sr/blog/?page={HUGE_PAGE}", status=404)


def test_home_with_huge_page_number_is_200_and_canonical_has_no_query(client):
    root = page(client, f"/sr/?page={HUGE_PAGE}")
    (canonical,) = link_tags(root, "canonical")
    assert canonical.get("href") == "http://testserver/sr/"


def test_admin_login_with_huge_page_number_is_200(client):
    fetch(client, f"/admin/login/?page={HUGE_PAGE}")
