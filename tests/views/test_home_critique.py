"""The home page after the critique of 2026-12-14 (F2, F3, F5, F7, F10, F11, F12, F14, F17, F20).

AC-6 .. AC-10, AC-13, AC-15, AC-23, AC-25, AC-26, AC-28, AC-34, AC-37, AC-41 of
docs/proposals/2026-12-14-home-critique-fixes.md. The tests follow the document, not the code.

Time is frozen at Monday 2026-12-14 12:00 Belgrade; the observatory is open on Fridays and
Saturdays from 20:00 without a closing time (the next evening is Friday 2026-12-18).
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time

import pytest
import time_machine

from apps.core.models import SiteSettings
from tests.events_factories import bg, make_event
from tests.html_helpers import (
    CYRILLIC,
    Node,
    by_class,
    classes,
    document_order,
    find_by_id,
    href_of,
    icon_refs,
    parse,
)
from tests.mars_factories import make_m1, make_photo
from tests.nav_helpers import GROUPS, NAV_HREF
from tests.observation_factories import make_observation
from tests.sky_factories import make_cover, make_night, make_observatory_hours
from tests.society_factories import make_hours, make_price, make_telescope

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "no_site_url", "forecast_mock", "isolated_media", "mars_public_url_unset"
    ),
]

MON = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)  # Monday 12:00 Belgrade
LANGS = ["sr", "sr-latn", "en"]
OBSERVATORY_ADDRESS = "Горњи град 16, Калемегдан"
PLANETARIUM_ADDRESS = "Булевар војводе Бојовића 5, Доњи град Београдске тврђаве"


def fetch(client, path: str, at: datetime = MON) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


def home(client, lang: str = "sr", at: datetime = MON) -> Node:
    return fetch(client, f"/{lang}/", at)


def main_of(root: Node) -> Node:
    return find_by_id(root, "main")


def set_site(**fields) -> SiteSettings:
    row = SiteSettings.load()
    for name, value in fields.items():
        setattr(row, name, value)
    row.save()
    return row


@pytest.fixture
def hours():
    return make_observatory_hours()


def headings(node: Node) -> list[Node]:
    return [n for n in node.descendants() if n.tag in {"h1", "h2", "h3", "h4"}]


# --- AC-6, AC-7 (F2): the order of the sections -------------------------------------------


@pytest.fixture
def full_home(hours):
    make_night(date(2026, 12, 14))
    make_m1()
    make_price(category="membership", price_rsd=1400)
    make_telescope(is_public=True)
    make_event(starts_at=bg(2026, 12, 20, 19), ends_at=bg(2026, 12, 20, 21))
    make_cover([date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)], now=MON)


SECTIONS = [
    "home-hero",
    "home-first-visit",
    "forecast-verdict",
    "home-events",
    "home-sky-mars",
    "sky-tonight",
    "mars-strip",
    "home-posts",
    "home-membership",
]  # the owner's decision of 2026-12-15 (F2): the invitation `next-visit` left the home page


@pytest.mark.parametrize("lang", LANGS)
def test_home_sections_follow_the_visitors_path_inside_main(client, full_home, lang):
    main = main_of(home(client, lang))
    found = [n.get("data-testid") for n in main.descendants() if n.get("data-testid") in SECTIONS]
    assert found == SECTIONS
    assert main.find_all("home-telescopes") == []


def test_home_sky_and_mars_share_one_h2_and_keep_h3_headings_of_their_own(client, full_home):
    root = home(client)
    shared = root.one("home-sky-mars")
    assert (shared.find_all(tag="h2")[0].tag, shared.find_all(tag="h2")[0].text) == (
        "h2",
        "Небо и Марс",
    )
    assert len(shared.find_all(tag="h2")) == 1
    order = [n.get("data-testid") for n in shared.descendants() if n.get("data-testid")]
    assert order.index("sky-tonight") < order.index("mars-strip")
    for testid in ("sky-tonight", "mars-strip"):
        block = shared.one(testid)
        assert block.find_all(tag="h2") == []
        assert headings(block)[0].tag == "h3"


def test_home_sky_and_mars_title_in_english_and_latin(client, full_home):
    assert home(client, "en").one("home-sky-mars").find_all(tag="h2")[0].text == "Sky and Mars"
    assert home(client, "sr-latn").one("home-sky-mars").find_all(tag="h2")[0].text == "Nebo i Mars"


def test_home_last_section_is_the_membership_band_without_the_invitation(client, full_home):
    """Owner's decision of 2026-12-15 (F2): the invitation is gone, the band ends the page."""
    root = home(client)
    main = main_of(root)
    sections = [n for n in main.descendants() if n.tag == "section"]
    assert sections[-1].get("data-testid") == "home-membership"
    assert root.find_all("next-visit") == []
    assert root.find_all("next-visit-when") == []
    assert "Дођите на посматрање" not in main.text


def test_home_without_observatory_hours_has_no_invitation_at_all(client):
    make_night(date(2026, 12, 14))
    assert home(client).find_all("next-visit") == []


# --- AC-8 (F3, F13): the place in the facts -------------------------------------------------------


@pytest.fixture
def two_venues(hours):
    set_site(
        address_sr=OBSERVATORY_ADDRESS,
        planetarium_address_sr=PLANETARIUM_ADDRESS,
        planetarium_address_en="Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress",
    )
    make_hours(venue="planetarium", weekdays=[6], opens_at=time(19, 0), closes_at=None)


def venue_row(root: Node, venue: str) -> Node:
    facts = root.one("visit-facts")
    (row,) = [n for n in facts.descendants() if n.get("data-venue") == venue]
    return row


def test_visit_facts_name_the_place_of_each_venue(client, two_venues):
    root = home(client)
    observatory = venue_row(root, "observatory")
    planetarium = venue_row(root, "planetarium")
    (place_o,) = observatory.find_all("visit-fact-place")
    (place_p,) = planetarium.find_all("visit-fact-place")
    assert place_o.tag == place_p.tag == "span"
    assert OBSERVATORY_ADDRESS in place_o.text
    assert PLANETARIUM_ADDRESS in place_p.text
    assert "fact-place" in classes(place_o)


def test_visit_facts_planetarium_without_an_address_has_no_place_but_the_observatory_has(
    client, two_venues
):
    set_site(planetarium_address_sr="", planetarium_address_en="")
    root = home(client)
    assert venue_row(root, "planetarium").find_all("visit-fact-place") == []
    assert len(venue_row(root, "observatory").find_all("visit-fact-place")) == 1


def test_visit_facts_place_follows_the_language(client, two_venues):
    root = home(client, "en")
    place = venue_row(root, "planetarium").one("visit-fact-place")
    assert "Lower Town of the Belgrade Fortress" in place.text
    latin = venue_row(home(client, "sr-latn"), "planetarium").one("visit-fact-place")
    assert "Bulevar vojvode Bojovića 5" in latin.text
    assert CYRILLIC.findall(latin.text) == []


# --- AC-9 (F5): the planetarium line outside the steps ------------------------------------------


def planetarium_hours(**kwargs):
    return make_hours(
        venue="planetarium",
        weekdays=[6],
        opens_at=time(19, 0),
        closes_at=None,
        note_sr="Пројекција траје око сат времена.",
        note_en="The projection lasts about an hour.",
        **kwargs,
    )


def test_first_visit_planetarium_line_is_outside_the_steps_with_hours_note_and_address(
    client, hours
):
    set_site(planetarium_address_sr=PLANETARIUM_ADDRESS)
    planetarium_hours()
    root = home(client)
    line = root.one("home-first-visit").one("first-visit-planetarium")
    assert line.tag == "p"
    steps = by_class(root.one("home-first-visit"), "steps", "ol")
    assert len(steps) == 1
    assert line not in steps[0].descendants()
    text = line.text
    assert "Планетаријум" in text
    assert re.search(r"\bсб\b|[Сс]убот", text), text  # spec says "сб"; the day label is "Субота"
    assert "19:00" in text
    assert PLANETARIUM_ADDRESS in text
    assert "Пројекција траје око сат времена." in text


def test_first_visit_without_planetarium_hours_has_no_planetarium_line(client, hours):
    set_site(planetarium_address_sr=PLANETARIUM_ADDRESS)
    assert home(client).find_all("first-visit-planetarium") == []


def test_first_visit_planetarium_line_english(client, hours):
    set_site(planetarium_address_en="Bulevar vojvode Bojovića 5")
    planetarium_hours()
    text = home(client, "en").one("first-visit-planetarium").text
    assert "Planetarium" in text
    assert "Saturday" in text
    assert "The projection lasts about an hour." in text
    assert "Bulevar vojvode Bojovića 5" in text


# --- AC-10 (F14): "Nearest · date, time" --------------------------------------------------


def nearest_parts(root: Node) -> dict[str, str]:
    nearest = root.one("visit-nearest")
    return {
        name: " ".join(n.text for n in by_class(nearest, f"nearest-{name}", "span"))
        for name in ("when", "title", "place")
    }


@pytest.fixture
def planetarium_lecture(hours):
    return make_event(
        title_sr="Предавање у планетаријуму",
        title_en="Lecture in the planetarium",
        starts_at=datetime(2026, 12, 18, 17, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 18, 19, 0, tzinfo=UTC),
        location_sr="Београдски планетаријум, Калемегдан (Доњи град)",
        location_en="Belgrade Planetarium, Kalemegdan (Lower Town)",
    )


def test_nearest_event_names_date_and_time_title_and_place_in_three_spans(
    client, planetarium_lecture
):
    assert nearest_parts(home(client)) == {
        "when": "Најближе · 18. децембар, 18:00",
        "title": "Предавање у планетаријуму",
        "place": "Београдски планетаријум, Калемегдан (Доњи град)",
    }


def test_nearest_event_in_english_uses_the_english_date_and_place(client, planetarium_lecture):
    assert nearest_parts(home(client, "en")) == {
        "when": "Nearest · 18 December, 18:00",
        "title": "Lecture in the planetarium",
        "place": "Belgrade Planetarium, Kalemegdan (Lower Town)",
    }


def test_nearest_event_time_is_belgrade_time_not_utc(client, planetarium_lecture):
    # 17:00 UTC in winter is 18:00 in Belgrade
    assert "18:00" in nearest_parts(home(client))["when"]
    assert "17:00" not in nearest_parts(home(client))["when"]


def test_nearest_event_without_a_location_takes_the_address_of_the_society(client, hours):
    make_event(starts_at=bg(2026, 12, 18, 18), ends_at=bg(2026, 12, 18, 20))
    assert nearest_parts(home(client))["place"] == "Горњи град 16, Калемегдан, Београд"
    assert nearest_parts(home(client, "en"))["place"] == "Gornji Grad 16, Kalemegdan, Belgrade"


def test_nearest_event_is_one_link_to_the_event(client, planetarium_lecture):
    nearest = home(client).one("visit-nearest")
    assert nearest.tag == "a"
    assert href_of(nearest).removeprefix("http://testserver") == (
        planetarium_lecture.get_absolute_url()
    )


# --- AC-15 (F7): the motion toggle ----------------------------------------------------------------


def first_focusable(node: Node) -> Node:
    """First element of `node` that a keyboard reaches (hidden state is not considered)."""
    for n in node.descendants():
        if n.tag in {"button", "input", "select", "textarea"} or (
            n.tag == "a" and n.get("href") is not None
        ):
            return n
    raise AssertionError("no focusable element")


def test_motion_toggle_is_the_last_control_of_the_hero_after_the_answer_and_hidden_in_markup(
    client, hours
):
    """F11/F12 (2026-12-15): the toggle is under the answer card, no aria-pressed."""
    hero = home(client).one("home-hero")
    toggle = hero.one("motion-toggle")
    controls = [
        n
        for n in hero.descendants()
        if n.tag in {"button", "input", "select", "textarea"}
        or (n.tag == "a" and n.get("href") is not None)
    ]
    assert controls[-1] is toggle
    assert first_focusable(hero) is not toggle
    order = document_order(hero)
    assert order.index(hero.one("visit-answer")) < order.index(toggle)
    assert toggle.tag == "button"
    assert toggle.get("hidden") is not None
    assert toggle.get("aria-pressed") is None
    assert toggle.get("type") == "button"


@pytest.mark.parametrize(
    ("lang", "off", "on"),
    [
        ("sr", "Заустави кретање", "Покрени кретање"),
        ("sr-latn", "Zaustavi kretanje", "Pokreni kretanje"),
        ("en", "Stop the motion", "Start the motion"),
    ],
)
def test_motion_toggle_has_both_labels_in_the_markup(client, hours, lang, off, on):
    toggle = home(client, lang).one("motion-toggle")
    (label_off,) = by_class(toggle, "label-off", "span")
    (label_on,) = by_class(toggle, "label-on", "span")
    assert label_off.text == off
    assert label_off.get("hidden") is None
    assert label_on.text == on
    assert label_on.get("hidden") is not None


def scripts_of(root: Node) -> list[str]:
    return [s.get("src") or "" for s in root.find_all(tag="script")]


def test_motion_script_is_loaded_on_the_home_page_only_once_and_deferred(client, hours):
    scripts = [
        s for s in home(client).find_all(tag="script") if "/js/motion.js" in (s.get("src") or "")
    ]
    assert len(scripts) == 1
    assert (scripts[0].get("src") or "").startswith("/static/")
    assert "defer" in scripts[0].attrs


@pytest.mark.parametrize("path", ["/sr/nebo/", "/sr/prognoza/", "/sr/mars/", "/sr/dogadjaji/"])
def test_other_pages_have_no_motion_toggle_and_no_motion_script(client, hours, path):
    root = fetch(client, path)
    assert root.find_all("motion-toggle") == []
    assert not [s for s in scripts_of(root) if "motion.js" in s]


# --- AC-13 (F5, F10): the titles of the steps ---------------------------------------------


def test_first_visit_steps_have_the_titles_of_the_path_in_order(client, hours):
    set_site(address_sr=OBSERVATORY_ADDRESS)
    make_telescope(name_sr="Цајс 110/2030", kind="refractor", is_public=True)
    steps = home(client).one("home-first-visit").find_all("first-visit-step")
    assert [s.find_all(tag="b")[0].text for s in steps] == [
        "Проверите вече",
        "Дођите у Горњи град 16, Калемегдан",
        "Погледајте кроз телескоп",
    ]
    assert steps[2].one("first-visit-telescope").text == "Цајс 110/2030 (рефрактор)"


# --- AC-23 (F10): terms ---------------------------------------------------------------------------


SOL_NOTE = "Сол је дан на Марсу; солови се броје од слетања ровера."


def test_mars_strip_explains_the_sol_in_serbian(client, full_home):
    strip = home(client).one("mars-strip")
    note = strip.one("mars-sol-note")
    assert note.tag == "p"
    assert note.text == SOL_NOTE


@pytest.mark.parametrize("lang", ["en", "sr-latn"])
def test_mars_sol_note_is_translated(client, full_home, lang):
    note = home(client, lang).one("mars-strip").one("mars-sol-note").text
    assert note
    assert CYRILLIC.findall(note) == []
    assert note != SOL_NOTE
    if lang == "en":
        assert "sol" in note.lower()


def test_sky_block_calls_the_end_of_the_twilight_full_darkness(client, hours):
    make_night(date(2026, 12, 14))
    for lang, label in (
        ("sr", "Потпуни мрак"),
        ("en", "Full darkness"),
        ("sr-latn", "Potpuni mrak"),
    ):
        root = home(client, lang)
        value = root.one("sky-tonight-darkness")
        row = value.parent
        terms = [n.text for n in row.children if isinstance(n, Node) and n.tag == "dt"]
        assert terms == [label]
        assert "Крај астрономског сумрака" not in root.text
        assert "End of astronomical twilight" not in root.text


# --- AC-25 (F11): the Mars frames of the home page -----------------------------------------


@pytest.fixture
def frames():
    """Freshest frames per camera; 7 in all, every preview 800x600."""
    codes = [
        (1, "perseverance", "SKYCAM"),
        (2, "perseverance", "CACHECAM"),
        (3, "perseverance", "MCZ_LEFT"),
        (4, "perseverance", "NAVCAM_LEFT"),
        (5, "curiosity", "CHEMCAM_RMI"),
        (6, "curiosity", "MAST_LEFT"),
        (7, "curiosity", "FHAZ_LEFT_B"),
    ]
    return [make_photo(i, rover, camera_code=code) for i, rover, code in codes]


def photo_ids(node: Node) -> list[int]:
    return [int(n.get("data-api-id") or 0) for n in node.find_all("mars-photo")]


def test_home_strip_shows_the_four_fit_frames_in_the_order_of_the_rule(client, frames):
    strip = home(client).one("mars-strip")
    assert photo_ids(strip) == [3, 4, 6, 7]  # MCZ, NAVCAM (Perseverance); MAST, FHAZ (Curiosity)
    assert [n.get("data-camera") for n in strip.find_all("mars-photo")] == [
        "MCZ_LEFT",
        "NAVCAM_LEFT",
        "MAST_LEFT",
        "FHAZ_LEFT_B",
    ]
    assert len(strip.find_all("mars-photo-credit")) == 4
    for credit in strip.find_all("mars-photo-credit"):
        assert credit.text.strip()


def test_mars_page_still_shows_every_camera_with_its_credit(client, frames):
    root = fetch(client, "/sr/mars/")
    assert sorted(photo_ids(root.one("page-mars"))) == [1, 2, 3, 4, 5, 6, 7]
    assert len(root.find_all("mars-photo-credit")) == 7


def test_home_strip_with_only_unfit_frames_falls_back_to_the_old_choice(client):
    make_photo(1, "perseverance", camera_code="SKYCAM")
    make_photo(2, "curiosity", camera_code="MARDI")
    assert photo_ids(home(client).one("mars-strip")) == [1, 2]


# --- AC-26 (F12): one badge for an observation ---------------------------------------------


@pytest.mark.usefixtures("freeze_events_now")
def test_observation_event_and_observation_post_have_the_same_badge_in_english(client):
    make_event(title_en="Night observing", kind="observation")
    make_event(
        title_en="A lecture",
        kind="lecture",
        starts_at=bg(2026, 11, 29, 19),
        ends_at=bg(2026, 11, 29, 21),
    )
    make_observation(date(2026, 11, 14), title_en="Observing the Moon")
    with time_machine.travel(datetime(2026, 11, 20, 11, 0, tzinfo=UTC), tick=False):
        root = parse(client.get("/en/").content.decode())
    event_cards = {
        c.find_all(tag="h3")[0].text: c for c in root.one("home-events").find_all("event-card")
    }
    post_card = root.one("home-posts").one("post-card")

    for card in (event_cards["Night observing"], post_card):
        badges = [n for n in card.find_all(tag="li") if "badge-observation" in classes(n)]
        assert len(badges) == 1
        assert "badge" in classes(badges[0])
        assert badges[0].text == "Observation"
        assert icon_refs(badges[0]) == ["#i-moon"]
    assert [
        n for n in event_cards["Night observing"].find_all(tag="li") if "badge-kind" in classes(n)
    ] == []

    lecture = event_cards["A lecture"]
    assert [n.text for n in lecture.find_all(tag="li") if "badge-kind" in classes(n)] == ["Lecture"]
    assert [n for n in lecture.find_all(tag="li") if "badge-observation" in classes(n)] == []


@pytest.mark.usefixtures("freeze_events_now")
def test_observation_badge_in_serbian_is_the_word_observing(client):
    make_event(kind="observation")
    with time_machine.travel(datetime(2026, 11, 20, 11, 0, tzinfo=UTC), tick=False):
        root = parse(client.get("/sr/").content.decode())
    badge = [
        n for n in root.one("home-events").find_all(tag="li") if "badge-observation" in classes(n)
    ]
    assert [b.text for b in badge] == ["Посматрање"]


@pytest.mark.usefixtures("freeze_events_now")
def test_observation_badge_is_the_same_on_the_events_page(client):
    make_event(title_en="Night observing", kind="observation")
    with time_machine.travel(datetime(2026, 11, 20, 11, 0, tzinfo=UTC), tick=False):
        root = parse(client.get("/en/dogadjaji/").content.decode())
    card = root.one("event-card")
    assert [n.text for n in card.find_all(tag="li") if "badge-observation" in classes(n)] == [
        "Observation"
    ]


# --- AC-28 (F14, F20): the membership block ------------------------------------------------


def test_membership_price_reads_name_amount_unit_without_a_double_year(client, hours):
    make_price(
        category="membership",
        name_sr="Чланарина",
        name_en="Membership",
        price_rsd=1400,
        unit_sr="годишње",
        unit_en="per year",
    )
    assert home(client).one("membership-price").text == "Чланарина: 1400 дин. годишње"
    assert home(client, "en").one("membership-price").text.startswith("Membership: 1400")


def test_membership_ask_leads_to_the_contact_page_without_the_number(client, hours):
    """Owner's decision of 2026-12-15 (F4): the button is not a `tel:` link any more."""
    make_price(category="membership", price_rsd=1400)
    ask = home(client).one("membership-ask")
    assert (ask.tag, ask.get("href"), ask.text) == ("a", "/sr/kontakt/", "Питајте нас о чланарини")
    assert "tel:" not in (ask.get("href") or "")
    assert home(client, "en").one("membership-ask").text == "Ask us about membership"
    assert "303-2133" not in ask.text


# --- AC-34 (F17): the menu in three groups -------------------------------------------------------


@pytest.mark.parametrize("path", ["/{lang}/", "/{lang}/nebo/", "/{lang}/kontakt/"])
@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize(("prefix", "list_of"), [("nav-", "desktop"), ("nav-mobile-", "mobile")])
def test_menu_is_home_then_three_labelled_groups(client, hours, path, lang, prefix, list_of):
    header = fetch(client, path.format(lang=lang)).one("site-header")
    home_link = header.one(f"{prefix}home")
    top = home_link.parent.parent  # <ul>
    assert top.tag == "ul"
    items = [c for c in top.children if isinstance(c, Node) and c.tag == "li"]
    assert items[0] is home_link.parent
    assert len(items) == 4
    for item, (name, (sr_label, en_label, keys)) in zip(items[1:], GROUPS.items(), strict=True):
        assert item.get("data-testid") == f"{prefix}group-{name}"
        assert "nav-group" in classes(item)
        (label,) = by_class(item, "nav-group-label", "span")
        assert label.text == (sr_label if lang == "sr" else en_label)
        assert label.find_all(tag="a") == []
        (inner,) = item.find_all(tag="ul")
        assert inner.get("aria-labelledby") == label.get("id")
        links = [n for n in inner.descendants() if n.tag == "a"]
        assert [a.get("data-testid") for a in links] == [f"{prefix}{key}" for key in keys]
        for link in links:
            testid = (link.get("data-testid") or "").replace(prefix, "nav-", 1)
            assert link.get("href") == NAV_HREF[testid].format(lang=lang)


def test_menu_current_page_marker_is_only_on_its_own_link(client, hours):
    header = fetch(client, "/sr/nebo/").one("site-header")
    current = [
        n.get("data-testid") for n in header.descendants() if n.get("aria-current") == "page"
    ]
    assert sorted(current) == ["nav-mobile-sky", "nav-sky"]


def test_menu_group_labels_are_not_repeated_between_the_two_lists_ids(client, hours):
    header = fetch(client, "/sr/").one("site-header")
    ids = [n.get("id") for n in header.descendants() if "nav-group-label" in classes(n)]
    assert len(ids) == 6
    assert len(set(ids)) == 6  # aria-labelledby needs unique ids


# --- AC-37 (F20): the phone number once ----------------------------------------------------


def count(text: str, needle: str) -> int:
    return text.count(needle)


def test_home_with_a_forecast_has_the_phone_number_once_in_main(client, hours):
    make_price(category="membership", price_rsd=1400)
    make_hours(venue="planetarium", weekdays=[6], opens_at=time(19, 0), closes_at=None)
    make_cover([date(2026, 12, d) for d in range(14, 21)], now=MON)  # verdicts for both evenings
    root = home(client)
    main = main_of(root)
    assert count(main.text, "303-2133") == 1
    assert "303-2133" in root.one("visit-call").text
    assert count(main.text, "Време и цене проверите телефоном пре доласка") == 1
    assert root.find_all("phone-check") == []


def test_home_without_a_forecast_adds_the_phone_check_as_before(client, hours):
    make_price(category="membership", price_rsd=1400)
    root = home(client)
    assert len(root.find_all("phone-check")) == 1
    assert count(main_of(root).text, "303-2133") == 2  # visit-call and phone-check


# --- AC-41: Latin script and the new strings -----------------------------------------------


def test_latin_home_shows_the_new_strings_transliterated(client, hours, planetarium_lecture):
    root = home(client, "sr-latn")
    text = root.text
    for needle in ("Zaustavi kretanje", "Nebo i Mars", "Posetite nas", "Dodajte u kalendar"):
        assert needle in text, needle
    assert CYRILLIC.findall(text) == []
    assert root.one("visit-ics").text == "Dodajte u kalendar"
    assert nearest_parts(root)["when"] == "Najbliže · 18. decembar, 18:00"


# --- AC-31 (F16): the calendar link in the answer card -------------------------------------


@pytest.mark.parametrize(
    ("lang", "text"),
    [("sr", "Додајте у календар"), ("en", "Add to calendar"), ("sr-latn", "Dodajte u kalendar")],
)
def test_answer_card_links_the_calendar_file_after_the_buttons(client, hours, lang, text):
    card = home(client, lang).one("visit-answer")
    link = card.one("visit-ics")
    assert link.tag == "a"
    assert link.text == text
    assert href_of(link).removeprefix("http://testserver") == f"/{lang}/posmatranje.ics"
    assert "btn" not in classes(link)
    order = document_order(card)
    (row,) = by_class(card, "btn-row", "div")
    assert order.index(row) < order.index(link)
    assert link not in row.descendants()


def test_answer_card_without_an_opening_has_no_calendar_link(client):
    assert home(client).find_all("visit-ics") == []
