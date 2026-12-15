"""Home page "Klub uzivo": canvas sky, moving models, strict-CSP markup
(docs/proposals/2026-12-13-klub-ziv.md: AC-9, AC-10, AC-16, AC-19, AC-21, AC-22, AC-23, AC-24).

The motion itself is checked in e2e; here only the server-rendered markup and its texts.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine

from tests.html_helpers import CYRILLIC, Node, by_class, classes, icon_refs, parse
from tests.mars_factories import make_m1
from tests.sky_factories import make_night
from tests.society_factories import make_hours

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_site_url", "isolated_media", "forecast_mock"),
]

NOW = datetime(2026, 12, 4, 15, 0, tzinfo=UTC)
LANGS = ["sr", "sr-latn", "en"]


def fetch(client, path: str) -> tuple[Node, str]:
    with time_machine.travel(NOW, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    html = response.content.decode()
    return parse(html), html


def home(client, lang: str = "sr") -> Node:
    return fetch(client, f"/{lang}/")[0]


@pytest.fixture
def full_home():
    """A night, the observatory hours (first visit block) and Mars photos."""
    make_night(date(2026, 12, 4))
    make_hours()
    make_m1(fetched_at=NOW - timedelta(hours=2))


def one_class(node: Node, name: str, tag: str | None = None) -> Node:
    found = by_class(node, name, tag)
    assert len(found) == 1, f"expected one .{name}, got {len(found)}"
    return found[0]


def label_texts(button: Node) -> tuple[str, str]:
    off = one_class(button, "label-off")
    on = one_class(button, "label-on")
    assert on.get("hidden") is not None, "label-on starts hidden"
    assert off.get("hidden") is None
    return off.text, on.text


# --- AC-9: canvases and scripts only on the home page -------------------------------------------


def test_home_has_one_page_canvas_and_one_hero_canvas_inside_the_hero(client, full_home):
    root = home(client)
    canvases = root.find_all(tag="canvas")
    assert len(canvases) == 2
    page = root.one("sky-canvas-page")
    hero = root.one("sky-canvas-hero")
    assert classes(page) == ["sky", "sky--page"]
    assert classes(hero) == ["sky", "sky--hero"]
    for canvas in (page, hero):
        assert canvas.tag == "canvas"
        assert canvas.get("aria-hidden") == "true"
    hero_block = root.one("home-hero")
    assert hero_block.find_all("sky-canvas-hero") == [hero]
    assert hero_block.find_all("sky-canvas-page") == []


def test_home_loads_sky_and_models_scripts_once_each_deferred(client, full_home):
    scripts = home(client).find_all(tag="script")
    for name in ("sky.js", "models.js"):
        found = [s for s in scripts if (s.get("src") or "").endswith(f"/js/{name}")]
        assert len(found) == 1, name
        assert (found[0].get("src") or "").startswith("/static/")
        assert "defer" in found[0].attrs


@pytest.mark.parametrize("path", ["/sr/prognoza/", "/sr/nebo/", "/sr/mars/"])
def test_other_pages_have_no_canvas_and_no_sky_scripts(client, path):
    make_night(date(2026, 12, 4))
    make_m1(fetched_at=NOW - timedelta(hours=2))
    root, html = fetch(client, path)
    assert root.find_all(tag="canvas") == []
    assert "/js/sky.js" not in html
    assert "/js/models.js" not in html


# --- AC-10: strict CSP markup -------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_home_has_no_style_attributes_event_handlers_or_inline_scripts(client, full_home, lang):
    root = home(client, lang)
    nodes = list(root.descendants())
    assert [n.tag for n in nodes if "style" in n.attrs] == []
    assert [(n.tag, a) for n in nodes for a in n.attrs if a.startswith("on")] == []
    inline = [
        n
        for n in nodes
        if n.tag == "script" and not n.get("src") and n.get("type") != "application/ld+json"
    ]
    assert inline == []


# --- AC-16: the Moon ----------------------------------------------------------------------------

SUMMARY = {
    "sr": "Растући Месец, 78%",
    "en": "Waxing gibbous, 78%",
    "sr-latn": "Rastući Mesec, 78%",
}
HINT_OFF = {
    "sr": "Кликните или додирните да видите цео месечев циклус",
    "sr-latn": "Kliknite ili dodirnite da vidite ceo mesečev ciklus",
    "en": "Click or tap to see the whole lunar cycle",
}
HINT_ON = {
    "sr": "Један лунарни месец за неколико секунди…",
    "sr-latn": "Jedan lunarni mesec za nekoliko sekundi…",
    "en": "One lunar month in a few seconds…",
}


@pytest.mark.parametrize("lang", LANGS)
def test_moon_model_carries_phase_illumination_and_the_unchanged_summary(client, lang):
    make_night(date(2026, 12, 4))
    root = home(client, lang)
    button = root.one("sky-tonight-moon").one("moon-model")
    assert button.tag == "button"
    assert "moon-btn" in classes(button)
    assert button.get("type") == "button"
    assert button.get("data-model") == "moon"
    assert button.get("aria-pressed") == "false"
    assert button.get("data-moon-phase") == "waxing_gibbous"
    assert button.get("data-moon-illumination") == "78"
    assert button.one("moon-summary").text == SUMMARY[lang]
    assert "#moon-waxing_gibbous" in icon_refs(button)  # the sprite stays as the no-JS fallback
    assert "moon-glyph" in {c for n in button.descendants() for c in classes(n)}
    hint = button.one("moon-hint")
    assert label_texts(hint) == (HINT_OFF[lang], HINT_ON[lang])


@pytest.mark.parametrize(
    ("phase", "illumination", "summary"),
    [
        ("full_moon", 100, "Пун Месец, 100%"),
        ("waning_crescent", 20, "Опадајући срп, 20%"),
        ("new_moon", 0, "Млад Месец, 0%"),
    ],
    ids=["full", "waning-crescent", "new"],
)
def test_moon_model_attributes_follow_the_night(client, phase, illumination, summary):
    make_night(date(2026, 12, 4), moon_phase=phase, moon_illumination=illumination)
    button = home(client).one("moon-model")
    assert button.get("data-moon-phase") == phase
    assert button.get("data-moon-illumination") == str(illumination)
    assert f"#moon-{phase}" in icon_refs(button)
    assert button.one("moon-summary").text.endswith(f", {illumination}%")


def test_without_a_night_there_are_no_models_and_the_empty_notice_shows(client):
    root = home(client)
    assert root.find_all("moon-model") == []
    assert root.find_all("orbit-model") == []
    assert root.one("sky-tonight-empty") is not None


# --- AC-19: orbits ------------------------------------------------------------------------------

PLANETS = ["venus", "earth", "mars", "jupiter", "saturn"]
PLANET_LABELS = {
    "sr": ["Венера", "Земља", "Марс", "Јупитер", "Сатурн"],
    "sr-latn": ["Venera", "Zemlja", "Mars", "Jupiter", "Saturn"],
    "en": ["Venus", "Earth", "Mars", "Jupiter", "Saturn"],
}
ORBIT_ARIA = {
    "sr": "Шема: Венера, Земља, Марс, Јупитер и Сатурн круже око Сунца "
    "(илустрација, не прави положаји)",
    "sr-latn": "Šema: Venera, Zemlja, Mars, Jupiter i Saturn kruže oko Sunca "
    "(ilustracija, ne pravi položaji)",
    "en": "Diagram: Venus, Earth, Mars, Jupiter and Saturn orbit the Sun "
    "(an illustration, not the real positions)",
}
ORBIT_NOTE = {
    "sr": "Шема је илустрација, не прави положаји планета.",
    "sr-latn": "Šema je ilustracija, ne pravi položaji planeta.",
    "en": "The diagram is an illustration, not the real positions of the planets.",
}
SPEED = {
    "sr": ("Убрзај време", "Нормалан ход"),
    "sr-latn": ("Ubrzaj vreme", "Normalan hod"),
    "en": ("Speed up time", "Normal speed"),
}


@pytest.mark.parametrize("lang", LANGS)
def test_orbit_figure_has_five_planets_in_order_with_labels_and_the_honest_note(client, lang):
    make_night(date(2026, 12, 4))
    figure = home(client, lang).one("orbit-model")
    assert figure.tag == "figure"
    assert "orbit" in classes(figure)
    assert figure.get("data-model") == "orbits"

    planets = [n for n in figure.find_all(tag="g") if "p" in classes(n) and n.get("data-planet")]
    assert [g.get("data-planet") for g in planets] == PLANETS
    for g in planets:  # the animation inputs come from the markup
        for attr in ("data-r", "data-per", "data-a"):
            assert float(g.get(attr) or "x") >= 0, attr

    text = figure.text
    positions = [text.index(label) for label in PLANET_LABELS[lang]]
    assert positions == sorted(positions), "labels in the order of the planets"

    (svg,) = [n for n in figure.find_all(tag="svg") if n.get("role") == "img"]
    assert svg.get("aria-label") == ORBIT_ARIA[lang]

    note = one_class(figure, "model-note")
    assert note.text == ORBIT_NOTE[lang]
    assert note.get("hidden") is None


@pytest.mark.parametrize("lang", LANGS)
def test_orbit_speed_button_is_hidden_in_the_server_html_with_both_labels(client, lang):
    make_night(date(2026, 12, 4))
    button = home(client, lang).one("orbit-speed")
    assert button.tag == "button"
    assert button.get("type") == "button"
    assert "model-btn" in classes(button)
    assert button.get("hidden") is not None
    assert button.get("aria-pressed") == "false"
    assert label_texts(button) == SPEED[lang]


# --- AC-21: the telescope -----------------------------------------------------------------------

SCENE_ARIA = {
    "sr": "Купола опсерваторије и телескоп који се окреће ка Сатурну",
    "sr-latn": "Kupola opservatorije i teleskop koji se okreće ka Saturnu",
    "en": "Observatory dome and a telescope turning towards Saturn",
}
SCOPE = {
    "sr": ("Усмери телескоп на Сатурн", "Врати телескоп"),
    "sr-latn": ("Usmeri teleskop na Saturn", "Vrati teleskop"),
    "en": ("Point the telescope at Saturn", "Turn the telescope back"),
}


@pytest.mark.parametrize("lang", LANGS)
def test_first_visit_art_has_a_described_scene_and_a_hidden_aim_button(client, full_home, lang):
    """F6: no photo exists, so the dashed "photo slot" frame is gone; the illustration stays."""
    root = home(client, lang)
    assert root.find_all("first-visit-photo-slot") == []
    slot = root.one("first-visit-art")
    assert slot.tag == "figure"
    assert "slot" not in classes(slot)
    (scene,) = [n for n in slot.find_all(tag="svg") if "scene" in classes(n)]
    assert scene.get("role") == "img"
    assert scene.get("aria-label") == SCENE_ARIA[lang]
    button = slot.one("scope-aim")
    assert button.tag == "button"
    assert button.get("data-model") == "scope"
    assert "model-btn" in classes(button)
    assert button.get("hidden") is not None
    assert button.get("aria-pressed") == "false"
    assert label_texts(button) == SCOPE[lang]
    assert "is-aimed" not in classes(slot)


def test_scene_saturn_label_is_translated(client, full_home):
    slot = home(client).one("first-visit-art")
    assert "Сатурн" in one_class(slot, "saturn-label").text


# --- AC-22: the rover ---------------------------------------------------------------------------

# F6 of the second round (owner decision 2026-12-15): "Ровер" and a third, parked, state.
ROVER_ARIA = {
    "sr": "Ровер вози по површини Марса. Кликните или додирните да стане и сними фотографије.",
    "sr-latn": (
        "Rover vozi po površini Marsa. Kliknite ili dodirnite da stane i snimi fotografije."
    ),
    "en": (
        "The rover drives across the surface of Mars. "
        "Click or tap to make it stop and take pictures."
    ),
}
ROVER_DEFAULT = {
    "sr": "Ровер вози по површини; кликните или додирните и он ће стати да сними фотографије.",
    "sr-latn": (
        "Rover vozi po površini; kliknite ili dodirnite i on će stati da snimi fotografije."
    ),
    "en": "The rover drives across the surface; click or tap and it stops to take pictures.",
}
ROVER_PARKED = {
    "sr": "Ровер стоји. Кликните или додирните да сними фотографију.",
    "sr-latn": "Rover stoji. Kliknite ili dodirnite da snimi fotografiju.",
    "en": "The rover is parked. Click or tap to make it take a picture.",
}
ROVER_STOPPED = {
    "sr": "Ровер снима фотографије. Фотографије су испод, са именом аутора.",
    "sr-latn": "Rover snima fotografije. Fotografije su ispod, sa imenom autora.",
    "en": "The rover is taking pictures. The photos are below, with the author’s name.",
}
ROVER_SCALE = {
    "sr": "Илустрација, није у размери.",
    "sr-latn": "Ilustracija, nije u razmeri.",
    "en": "Illustration, not to scale.",
}


@pytest.mark.parametrize("lang", LANGS)
def test_rover_model_has_a_track_button_hints_and_credits_stay_visible(client, full_home, lang):
    strip = home(client, lang).one("mars-strip")
    wrap = strip.one("rover-model")
    assert wrap.tag == "div"
    assert "rover-wrap" in classes(wrap)
    assert wrap.get("data-model") == "rover"
    track = wrap.one("rover-track")
    assert track.tag == "button"
    assert "rover-track" in classes(track)
    assert track.get("aria-pressed") == "false"
    assert track.get("aria-label") == ROVER_ARIA[lang]
    hint = one_class(wrap, "rover-hint")
    assert one_class(hint, "def").text == ROVER_DEFAULT[lang]
    assert one_class(hint, "still").text == ROVER_PARKED[lang]
    assert one_class(hint, "alt").text == ROVER_STOPPED[lang]
    assert ROVER_SCALE[lang] in hint.text

    photos = strip.find_all("mars-photo")
    assert photos, "M1 has photos for the home block"
    assert len(strip.find_all("mars-photo-credit")) == len(photos)
    for credit in strip.find_all("mars-photo-credit"):
        assert credit.text.strip()


def test_rover_model_comes_before_the_photos(client, full_home):
    strip = home(client).one("mars-strip")
    order = [n for n in strip.descendants()]
    rover = order.index(strip.one("rover-model"))
    first_photo = order.index(strip.find_all("mars-photo")[0])
    assert rover < first_photo


def test_rover_model_is_absent_when_the_block_has_no_photos(client):
    make_night(date(2026, 12, 4))
    root = home(client, "en")
    assert root.find_all("rover-model") == []
    assert root.one("mars-empty") is not None


# --- AC-23: the ISS -----------------------------------------------------------------------------


@pytest.mark.parametrize(("lang", "label"), [("sr", "МКС"), ("en", "ISS"), ("sr-latn", "MKS")])
def test_iss_is_a_decorative_hidden_model_inside_the_hero(client, full_home, lang, label):
    hero = home(client, lang).one("home-hero")
    iss = hero.one("iss-model")
    assert iss.tag == "div"
    assert "iss" in classes(iss)
    assert iss.get("aria-hidden") == "true"
    assert label in iss.text


# --- AC-24: no Cyrillic on sr-latn --------------------------------------------------------------


@pytest.mark.parametrize("testid", ["home-hero", "sky-tonight", "home-first-visit", "mars-strip"])
def test_sr_latn_blocks_have_no_cyrillic_in_text_or_attributes(client, full_home, testid):
    block = home(client, "sr-latn").one(testid)
    assert CYRILLIC.findall(block.text) == []
    leaks = [
        (n.tag, name, value)
        for n in [block, *block.descendants()]
        for name, value in n.attrs.items()
        if value and CYRILLIC.search(value)
    ]
    assert leaks == []
