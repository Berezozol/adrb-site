"""The page "Mars today" and its block on the home page (spec stage-5, 6.6, 6.7; AC-26 .. AC-35).

Time is frozen at MARS_NOW (Sunday 2026-11-22 12:00 Belgrade). The data is the set M1 of spec
6.3.4 built by `tests.mars_factories.make_m1`. Serbian strings come from the table of 6.6.3
(the translation is `content-editor`'s job); the network is closed by a `respx` router without
routes, so any request from a page would fail the test.
"""

from __future__ import annotations

from datetime import UTC, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.core.models import SourceStatus
from apps.mars.models import MarsPhoto
from tests.admin_helpers import visible_strings
from tests.html_helpers import (
    CYRILLIC,
    Node,
    classes,
    href_of,
    icon_refs,
    link_tags,
    meta_content,
    page_title,
    parse,
)
from tests.mars_factories import (
    LANL,
    M1_DISPLAY,
    M1_HOME,
    M1_NO_NASA_LINK,
    M1_NOT_SHOWN,
    MARS_NOW,
    C,
    P,
    make_m1,
    make_photo,
    utc,
)
from tests.nav_helpers import NAV_HREF, NAV_IDS

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "freeze_mars_now", "no_site_url", "mars_public_url_unset", "isolated_media", "forecast_mock"
    ),
]

LANGS = ["sr", "sr-latn", "en"]
PAGE = "/{lang}/mars/"
HOME = "/{lang}/"
NOW_UTC = MARS_NOW.astimezone(UTC)
H = timedelta(hours=1)

H1 = {"sr": "Марс данас", "sr-latn": "Mars danas", "en": "Mars today"}
ROVER = {
    "sr": {P: "Персеверанс", C: "Кјуриосити"},
    "sr-latn": {P: "Perseverans", C: "Kjuriositi"},
    "en": {P: "Perseverance", C: "Curiosity"},
}
SOL_2032 = {"sr": "Сол 2032", "sr-latn": "Sol 2032", "en": "Sol 2032"}
DATE_TIME_101 = {
    "sr": "7. новембар 2026, 12:12",
    "sr-latn": "7. novembar 2026, 12:12",
    "en": "7 November 2026, 12:12",
}
DATE_101 = {"sr": "7. новембар 2026", "sr-latn": "7. novembar 2026", "en": "7 November 2026"}
CAMERA_101 = {  # N11: the label of the camera code SKYCAM, not the API name "MEDA Skycam"
    "sr": "Камера за небо (MEDA)",
    "sr-latn": "Kamera za nebo (MEDA)",
    "en": "Sky camera (MEDA)",
}
# The first photo of the home strip is 104 (MCZ_LEFT, sol 2024, taken 2026-10-30 09:21Z), F11.
DATE_104 = {"sr": "30. октобар 2026", "sr-latn": "30. oktobar 2026", "en": "30 October 2026"}
SOL_2024 = {"sr": "Сол 2024", "sr-latn": "Sol 2024", "en": "Sol 2024"}
ALT_104 = {"en": "Perseverance rover, sol 2024, Mast zoom camera (Mastcam-Z), left"}
ALT_101 = {
    "sr": f"Ровер Персеверанс, сол 2032, {CAMERA_101['sr']}",
    "sr-latn": f"Rover Perseverans, sol 2032, {CAMERA_101['sr-latn']}",
    "en": f"Perseverance rover, sol 2032, {CAMERA_101['en']}",
}
UPDATED_2H = {
    "sr": "Персеверанс: ажурирано пре 2 сата",
    "sr-latn": "Perseverans: ažurirano pre 2 sata",
    "en": "Perseverance: updated 2 hours ago",
}
EMPTY = {
    "sr": "Снимци са Марса тренутно нису доступни.",
    "sr-latn": "Snimci sa Marsa trenutno nisu dostupni.",
    "en": "Mars photos are not available at the moment.",
}
ROVER_EMPTY = {
    "sr": "Још нема снимака овог ровера.",
    "sr-latn": "Još nema snimaka ovog rovera.",
    "en": "No photos from this rover yet.",
}
STALE = {
    "sr": "Снимци се већ неко време нису ажурирали.",
    "sr-latn": "Snimci se već neko vreme nisu ažurirali.",
    "en": "The photos have not been updated for a while.",
}
ABOUT_SR = (
    "Сирови снимци ровера Персеверанс и Кјуриосити онако како их NASA објављује: "
    "најновији кадар сваке камере. Ажурира се свака три сата."
)
META_DESCRIPTION_EN = (
    "Fresh raw photos from the Perseverance and Curiosity rovers on Mars: the latest frame "
    "from each camera, with sol, date and credit."
)
API_LINK = {"sr": "Подаци о снимку у Mars API", "en": "Photo details in Mars API"}
NASA_LINK = {"sr": "На сајту NASA", "en": "On the NASA website"}
CREDIT_PREFIX = {"sr": "Аутор снимка:", "en": "Credit:"}
ALL_LINK = {"sr": "Сви снимци са Марса", "en": "All photos from Mars"}


# --- helpers -----------------------------------------------------------------------------------


def fetch(client, template: str, lang: str) -> Node:
    response = client.get(template.format(lang=lang))
    assert response.status_code == 200
    return parse(response.content.decode())


def photos(root: Node) -> dict[int, Node]:
    return {int(n.get("data-api-id") or 0): n for n in root.find_all("mars-photo")}


def photo_ids(node: Node) -> list[int]:
    return [int(n.get("data-api-id") or 0) for n in node.find_all("mars-photo")]


def rover_sections(root: Node) -> dict[str | None, Node]:
    return {n.get("data-rover"): n for n in root.find_all("mars-rover")}


def inner(node: Node, tag: str) -> Node:
    """The node itself if it is a `tag`, else the single `tag` inside it."""
    if node.tag == tag:
        return node
    found = node.find_all(tag=tag)
    assert len(found) == 1, f"expected one <{tag}> inside <{node.tag}>, got {len(found)}"
    return found[0]


def updated(root: Node) -> dict[str | None, Node]:
    return {n.get("data-rover"): n for n in root.find_all("mars-updated")}


def local(path: str) -> str:
    return path.removeprefix("http://testserver")


def make_stale(hours: float = 12) -> None:
    MarsPhoto.objects.update(fetched_at=NOW_UTC - timedelta(hours=hours))


# --- AC-26: the page on M1 ---------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_page_m1_has_root_testid_one_h1_and_the_title_of_the_language(client, lang):
    make_m1()
    root = fetch(client, PAGE, lang)
    assert len(root.find_all("page-mars")) == 1
    h1 = root.find_all(tag="h1")
    assert [h.text for h in h1] == [H1[lang]]


@pytest.mark.parametrize("lang", LANGS)
def test_page_m1_shows_two_rovers_in_order_with_their_photos_freshest_first(client, lang):
    make_m1()
    root = fetch(client, PAGE, lang)
    sections = root.find_all("mars-rover")
    assert [s.get("data-rover") for s in sections] == [P, C]
    assert photo_ids(sections[0]) == M1_DISPLAY[P] == [101, 103, 104]
    assert photo_ids(sections[1]) == M1_DISPLAY[C] == [201, 203, 204, 205, 206]
    assert [int(n.get("data-api-id")) for n in root.find_all("mars-photo")] == [
        101,
        103,
        104,
        201,
        203,
        204,
        205,
        206,
    ]


def test_page_m1_has_the_about_text_in_serbian(client):
    make_m1()
    assert fetch(client, PAGE, "sr").one("mars-about").text == ABOUT_SR


SOL_NOTE = {
    "sr": "Сол је дан на Марсу; солови се броје од слетања ровера.",
    "sr-latn": "Sol je dan na Marsu; solovi se broje od sletanja rovera.",
    "en": "A sol is a day on Mars; sols are counted from the rover's landing.",
}


@pytest.mark.parametrize("lang", LANGS)
def test_page_m1_explains_what_a_sol_is_in_a_note_under_the_lead(client, lang):
    make_m1()
    root = fetch(client, PAGE, lang)
    note = root.one("mars-sol-note")
    assert (note.tag, note.text) == ("p", SOL_NOTE[lang])
    assert "note" in classes(note)
    order = list(root.descendants())
    (lead,) = [n for n in order if "lead" in classes(n)]
    assert order.index(lead) < order.index(note) < order.index(root.find_all("mars-rover")[0])


def test_page_m1_in_english_has_the_english_h1_and_no_serbian_headings(client):
    make_m1()
    root = fetch(client, PAGE, "en")
    assert root.find_all(tag="h1")[0].text == "Mars today"
    assert CYRILLIC.search(root.one("page-mars").text) is None


# --- AC-27: the caption of a photo -------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_page_photo_101_shows_rover_sol_date_camera_and_credit(client, lang):
    make_m1()
    photo = photos(fetch(client, PAGE, lang))[101]
    assert photo.get("data-rover") == P
    assert photo.get("data-camera") == "SKYCAM"
    assert photo.one("mars-photo-rover").text == ROVER[lang][P]
    assert photo.one("mars-photo-sol").text == SOL_2032[lang]
    assert photo.one("mars-photo-date").text == DATE_TIME_101[lang]
    assert inner(photo.one("mars-photo-date"), "time").get("datetime") == (
        "2026-11-07T12:12:25+01:00"
    )
    assert photo.one("mars-photo-camera").text == CAMERA_101[lang]
    assert "NASA/JPL-Caltech/CAB" in photo.one("mars-photo-credit").text


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_photo_credit_and_links_have_the_texts_of_the_language(client, lang):
    make_m1()
    photo = photos(fetch(client, PAGE, lang))[101]
    assert photo.one("mars-photo-credit").text == f"{CREDIT_PREFIX[lang]} NASA/JPL-Caltech/CAB"
    assert photo.one("mars-photo-link").text == API_LINK[lang]
    assert photo.one("mars-photo-nasa-link").text == NASA_LINK[lang]


def test_page_photo_links_point_to_the_mars_api_page_and_to_the_source(client):
    make_m1()
    photo = photos(fetch(client, PAGE, "sr"))[101]
    assert href_of(photo.one("mars-photo-link")) == "https://mars-api.test/photos/101"
    raw = MarsPhoto.objects.get(api_id=101).source_link
    assert raw
    assert href_of(photo.one("mars-photo-nasa-link")) == raw


def test_page_photo_without_a_source_link_has_no_nasa_link_but_keeps_the_api_link(client):
    make_m1()
    photo = photos(fetch(client, PAGE, "sr"))[M1_NO_NASA_LINK]
    assert photo.find_all("mars-photo-nasa-link") == []
    assert href_of(photo.one("mars-photo-link")) == "https://mars-api.test/photos/103"


@pytest.mark.parametrize("lang", LANGS)
def test_page_photo_image_has_the_storage_address_sizes_and_alt(client, lang):
    make_m1()
    img = inner(photos(fetch(client, PAGE, lang))[101].one("mars-photo-img"), "img")
    assert (img.get("src") or "").endswith("/mars/perseverance/101.jpg")
    assert (img.get("width"), img.get("height")) == ("800", "600")
    assert img.get("alt") == ALT_101[lang]


def test_page_only_the_first_photo_is_loaded_eagerly(client):
    make_m1()
    root = fetch(client, PAGE, "sr")
    images = [inner(n.one("mars-photo-img"), "img") for n in root.find_all("mars-photo")]
    assert len(images) == 8
    assert images[0].get("loading") != "lazy"
    assert [i.get("loading") for i in images[1:]] == ["lazy"] * 7
    assert images[0].get("fetchpriority") == "high"
    assert all(i.get("decoding") == "async" for i in images)


def test_page_cameras_are_shown_by_label_not_by_code_or_api_name(client):
    make_m1()
    root = fetch(client, PAGE, "en")
    names = {p.one("mars-photo-camera").text for p in root.find_all("mars-photo")}
    assert "Navigation camera, right" in names
    assert "Navigation Camera - Right B" not in names  # N11: the raw API name is gone
    assert not any(n.isupper() for n in names)


# --- N11, AC-90: the caption names the camera in words, the code stays in the data attribute ----

# M1 (English): api_id -> (camera code, label from table 6.1 of the N7-N11 proposal)
M1_CAMERA_EN = {
    101: ("SKYCAM", "Sky camera (MEDA)"),
    103: ("SUPERCAM_RMI", "SuperCam close-up imager"),
    104: ("MCZ_LEFT", "Mast zoom camera (Mastcam-Z), left"),
    201: ("NAV_RIGHT_B", "Navigation camera, right"),
    203: ("FHAZ_RIGHT_B", "Front hazard camera, right"),
    204: ("CHEMCAM_RMI", "ChemCam close-up imager"),
    205: ("MAST_LEFT", "Mast camera, left"),
    206: ("MARDI", "Descent camera (MARDI)"),
}


def test_page_en_every_photo_of_m1_shows_the_label_of_its_camera_code(client):
    make_m1()
    shown = photos(fetch(client, PAGE, "en"))
    assert {
        api_id: (shown[api_id].get("data-camera"), shown[api_id].one("mars-photo-camera").text)
        for api_id in M1_CAMERA_EN
    } == M1_CAMERA_EN


@pytest.mark.parametrize(
    ("lang", "label"),
    [
        ("en", "Navigation camera, left"),
        ("sr", "Навигациона камера, лева"),
        ("sr-latn", "Navigaciona kamera, leva"),
    ],
)
def test_page_navigation_left_camera_has_the_label_in_the_language_and_the_code_in_data(
    client, lang, label
):
    make_photo(7, camera_code="NAV_LEFT_B")  # the API name is "Navigation Camera - Left B"
    photo = photos(fetch(client, PAGE, lang))[7]
    assert photo.get("data-camera") == "NAV_LEFT_B"
    assert photo.one("mars-photo-camera").text == label
    img = inner(photo.one("mars-photo-img"), "img")
    assert label in (img.get("alt") or "")
    assert (img.get("alt") or "").endswith(label)


def test_page_unknown_camera_code_shows_the_api_name_in_the_label_and_the_alt(client):
    make_photo(8, camera_code="PANCAM", camera_name="Panoramic Camera")
    photo = photos(fetch(client, PAGE, "en"))[8]
    assert photo.get("data-camera") == "PANCAM"
    assert photo.one("mars-photo-camera").text == "Panoramic Camera"
    assert (inner(photo.one("mars-photo-img"), "img").get("alt") or "").endswith("Panoramic Camera")


def test_home_strip_alt_uses_the_camera_label_too(client):
    make_m1()
    strip = fetch(client, HOME, "en").one("mars-strip")
    img = inner(photos(strip)[104].one("mars-photo-img"), "img")
    assert img.get("alt") == ALT_104["en"]


# --- N11, AC-91: a credit breaks at a slash, never inside a word ---------------------------------


def test_page_credit_has_a_wbr_after_every_slash(client):
    make_m1()
    html = client.get(PAGE.format(lang="en")).content.decode()
    assert "NASA/<wbr>JPL-Caltech/<wbr>CAB" in html  # photo 101
    assert "NASA/<wbr>JPL-Caltech/<wbr>LANL/<wbr>CNES/<wbr>IRAP" in html  # photo 103


def test_page_credit_text_stays_whole_for_the_reader_and_the_screen_reader(client):
    make_m1()
    photo = photos(fetch(client, PAGE, "en"))[103]
    assert photo.one("mars-photo-credit").text == f"{CREDIT_PREFIX['en']} {LANL}"


def test_page_credit_with_markup_is_shown_as_text(client):
    make_photo(9, credit="<script>alert(1)</script>/Lab")
    html = client.get(PAGE.format(lang="en")).content.decode()
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;alert(1)&lt;/" in html
    assert "/<wbr>Lab" in html
    node = photos(parse(html))[9].one("mars-photo-credit")
    assert "<script>alert(1)</script>/Lab" in node.text


def test_home_strip_credit_has_wbr_too(client):
    make_m1()
    html = client.get(HOME.format(lang="en")).content.decode()
    assert "NASA/<wbr>JPL-Caltech/<wbr>ASU" in html  # photo 104, the first of the strip


# --- AC-28: the date is in Belgrade time -------------------------------------------------------


@pytest.mark.parametrize(
    ("taken_at", "sr", "sr_latn", "en", "offset"),
    [
        (
            utc(2026, 11, 7, 23, 30),
            "8. новембар 2026, 00:30",
            "8. novembar 2026, 00:30",
            "8 November 2026, 00:30",
            "+01:00",
        ),
        (
            utc(2026, 7, 1, 22, 30),
            "2. јул 2026, 00:30",
            "2. jul 2026, 00:30",
            "2 July 2026, 00:30",
            "+02:00",
        ),
    ],
    ids=["winter-midnight", "summer-midnight"],
)
def test_page_date_near_midnight_utc_is_the_next_day_in_belgrade(
    client, taken_at, sr, sr_latn, en, offset
):
    make_photo(1, taken_at=taken_at)
    for lang, expected in (("sr", sr), ("sr-latn", sr_latn), ("en", en)):
        node = photos(fetch(client, PAGE, lang))[1].one("mars-photo-date")
        assert node.text == expected
        assert inner(node, "time").get("datetime").endswith(offset)


def test_page_date_is_not_the_earth_date_of_the_api(client):
    photo = make_photo(1, taken_at=utc(2026, 11, 7, 23, 30))
    assert photo.earth_date.isoformat() == "2026-11-07"
    assert "8. новембар" in photos(fetch(client, PAGE, "sr"))[1].one("mars-photo-date").text


# --- AC-29: the home page ----------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_home_m1_strip_shows_four_photos_in_the_order_of_the_rule(client, lang):
    make_m1()
    strip = fetch(client, HOME, lang).one("mars-strip")
    assert photo_ids(strip) == M1_HOME == [104, 205, 201, 203]


@pytest.mark.parametrize("lang", LANGS)
def test_home_strip_caption_has_the_date_without_time_and_no_nasa_link(client, lang):
    make_m1()
    strip = fetch(client, HOME, lang).one("mars-strip")
    first = photos(strip)[104]
    assert first.one("mars-photo-date").text == DATE_104[lang]
    assert first.one("mars-photo-sol").text == SOL_2024[lang]
    assert strip.find_all("mars-photo-nasa-link") == []
    for photo in strip.find_all("mars-photo"):
        assert photo.find_all("mars-photo-credit")
        assert photo.find_all("mars-photo-link")
        assert ":" not in photo.one("mars-photo-date").text


def test_home_strip_images_are_all_lazy_and_have_alt_and_sizes(client):
    make_m1()
    strip = fetch(client, HOME, "en").one("mars-strip")
    images = [inner(n.one("mars-photo-img"), "img") for n in strip.find_all("mars-photo")]
    assert [i.get("loading") for i in images] == ["lazy"] * 4
    assert images[0].get("alt") == ALT_104["en"]
    assert all(i.get("width") and i.get("height") for i in images)


@pytest.mark.parametrize("lang", LANGS)
def test_home_mars_link_goes_to_the_mars_page_of_the_language(client, lang):
    make_m1()
    link = fetch(client, HOME, lang).one("mars-link")
    assert local(href_of(link)) == f"/{lang}/mars/"


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_home_mars_link_has_the_text_of_the_language(client, lang):
    make_m1()
    assert fetch(client, HOME, lang).one("mars-link").text == ALL_LINK[lang]


def test_home_has_no_coming_soon_list_and_has_the_sky_block(client):
    from tests.html_helpers import parse

    make_m1()
    root = parse(client.get("/sr/").content.decode())
    assert [n for n in root.descendants() if n.get("id") == "soon"] == []
    assert len(root.find_all("sky-tonight")) == 1


# --- AC-30: freshness --------------------------------------------------------------------------


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_freshness_m1_both_rovers_are_fresh_and_the_text_says_how_long_ago(client, template):
    make_m1()
    root = fetch(client, template, "sr")
    marks = updated(root)
    assert set(marks) == {P, C}
    assert {n.get("data-state") for n in marks.values()} == {"fresh"}
    assert marks[P].text == UPDATED_2H["sr"]
    assert marks[C].text == "Кјуриосити: ажурирано пре 2 сата"
    assert root.find_all("mars-stale") == []


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize(
    ("age", "state"),
    [(timedelta(hours=9), "fresh"), (timedelta(hours=9, minutes=1), "stale")],
    ids=["9h-fresh", "9h1m-stale"],
)
def test_freshness_boundary_of_nine_hours_decides_the_state(client, template, age, state):
    make_m1(fetched_at_by_rover={P: NOW_UTC - age, C: NOW_UTC - H})
    root = fetch(client, template, "sr")
    marks = updated(root)
    assert marks[P].get("data-state") == state
    assert marks[C].get("data-state") == "fresh"
    assert bool(root.find_all("mars-stale")) is (state == "stale")


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_freshness_stale_shows_the_notice_and_still_the_same_photos(client, lang):
    make_m1()
    fresh_ids = photo_ids(fetch(client, PAGE, lang).one("page-mars"))
    make_stale(9.02)
    root = fetch(client, PAGE, lang)
    assert photo_ids(root.one("page-mars")) == fresh_ids
    assert STALE[lang] in root.one("mars-stale").text


def test_freshness_stale_home_keeps_the_four_photos(client):
    make_m1()
    make_stale(12)
    root = fetch(client, HOME, "sr")
    assert photo_ids(root.one("mars-strip")) == M1_HOME
    assert {n.get("data-state") for n in updated(root).values()} == {"stale"}
    assert updated(root)[P].text == "Персеверанс: ажурирано пре 12 сати (застарело)"


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_freshness_stale_notice_is_a_stale_note_with_the_clock_icon(client, template, lang):
    """Critique fixes F13/F31: a line with the clock icon, no frame, no warning sign from CSS."""
    make_m1()
    make_stale(12)
    note = fetch(client, template, lang).one("mars-stale")
    assert "stale-note" in classes(note)
    assert icon_refs(note) == ["#i-clock"]
    assert note.text == STALE[lang]


STATE_WORD = {"sr": "(застарело)", "en": "(out of date)"}


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_freshness_stale_rover_says_so_in_words_and_the_fresh_one_does_not(client, template, lang):
    make_m1(fetched_at_by_rover={P: NOW_UTC - timedelta(hours=10), C: NOW_UTC - H})
    marks = updated(fetch(client, template, lang))
    assert marks[P].get("data-state") == "stale"
    assert STATE_WORD[lang] in marks[P].text
    assert marks[C].get("data-state") == "fresh"
    assert STATE_WORD[lang] not in marks[C].text
    assert "#i-maybe" not in icon_refs(marks[P])


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_failing_source_does_not_leak_its_error_to_the_visitor(client, template):
    make_m1()
    SourceStatus.objects.create(
        source="mars",
        expected_interval=timedelta(hours=3),
        last_error="MarsApiRateLimited: perseverance: Mars API returned HTTP 429",
        last_error_at=NOW_UTC - timedelta(minutes=5),
        consecutive_failures=5,
    )
    response = client.get(template.format(lang="sr"))
    assert response.status_code == 200
    html = response.content.decode()
    assert "429" not in html
    assert "MarsApi" not in html
    assert photo_ids(parse(html).one("mars-strip" if template == HOME else "page-mars"))


# --- AC-31: nothing to show --------------------------------------------------------------------


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", LANGS)
def test_empty_no_rows_shows_the_notice_and_the_missing_state(client, template, lang):
    root = fetch(client, template, lang)
    assert root.one("mars-empty").find_all(tag="p")[0].text == EMPTY[lang]
    assert root.find_all("mars-photo") == []
    marks = updated(root)
    assert {n.get("data-rover"): n.get("data-state") for n in marks.values()} == {
        P: "missing",
        C: "missing",
    }


EMPTY_NEXT = {
    "sr": "Погледајте небо над Београдом вечерас",
    "en": "See tonight's sky over Belgrade",
}


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_empty_notice_offers_the_sky_tonight_as_the_next_step(client, template, lang):
    """Critique fix F25: an empty Mars page leads somewhere (AC-21)."""
    root = fetch(client, template, lang)
    link = root.one("mars-empty-next")
    assert link.tag == "a"
    assert link.text == EMPTY_NEXT[lang]
    assert local(link.get("href") or "") == f"/{lang}/nebo/"
    assert root.one("mars-empty").find_all(tag="p")[0].text == EMPTY[lang]


def test_with_photos_there_is_no_empty_next_step(client):
    make_m1()
    assert fetch(client, PAGE, "sr").find_all("mars-empty-next") == []


def test_empty_updated_line_says_there_are_no_photos_yet(client):
    root = fetch(client, PAGE, "sr")
    assert updated(root)[P].text == "Персеверанс: још нема снимака"
    assert fetch(client, PAGE, "en").find_all("mars-updated")[1].text == (
        "Curiosity: no photos yet"
    )


def test_rover_without_photos_has_its_own_empty_notice(client):
    make_m1(only=[C])
    root = fetch(client, PAGE, "sr")
    sections = rover_sections(root)
    assert sections[P].one("mars-rover-empty").text == ROVER_EMPTY["sr"]
    assert sections[P].find_all("mars-photo") == []
    assert sections[C].find_all("mars-rover-empty") == []
    assert photo_ids(sections[C]) == M1_DISPLAY[C]
    assert root.find_all("mars-empty") == []
    assert updated(root)[P].get("data-state") == "missing"
    assert updated(root)[C].get("data-state") == "fresh"


def test_rover_whose_photos_all_lack_a_preview_has_the_rover_empty_notice(client):
    make_photo(1, P, preview=False)
    make_photo(2, C, camera_code="MARDI", sol=5000)
    root = fetch(client, PAGE, "en")
    sections = rover_sections(root)
    assert sections[P].one("mars-rover-empty").text == ROVER_EMPTY["en"]
    assert photo_ids(sections[C]) == [2]
    assert updated(root)[P].get("data-state") == "fresh"  # it did arrive, just without previews


# --- AC-32: what is left out -------------------------------------------------------------------


def test_page_m1_leaves_out_hidden_unprepared_and_losing_photos(client):
    make_m1()
    shown = set(photos(fetch(client, PAGE, "sr")))
    assert shown.isdisjoint(M1_NOT_SHOWN)
    assert shown == {101, 103, 104, 201, 203, 204, 205, 206}
    assert not MarsPhoto.objects.filter(api_id=106).exists()  # no credit: cannot even be stored


def test_page_shows_at_most_twelve_photos_per_rover(client):
    for n in range(1, 16):
        make_photo(n, P, sol=3000 - n, camera_code=f"CAM{n:02d}")
    root = fetch(client, PAGE, "sr")
    assert photo_ids(rover_sections(root)[P]) == list(range(1, 13))


# --- AC-33: no network and no leaks ------------------------------------------------------------


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_pages_make_no_external_requests_and_load_images_from_media_only(
    client, forecast_mock, template
):
    for photo in make_m1():
        if photo.preview:
            MarsPhoto.objects.filter(pk=photo.pk).update(
                preview_small=f"mars/{photo.rover}/{photo.api_id}-400.webp"
            )
    html = client.get(template.format(lang="sr")).content.decode()
    assert forecast_mock.calls.call_count == 0
    root = parse(html)
    images = root.find_all(tag="img")
    sources = [n.get("src") or "" for n in images]
    mars_images = [s for s in sources if "/mars/" in s]
    assert mars_images
    assert all(s.startswith("/media/") for s in mars_images)
    assert "mars.nasa.gov" not in " ".join(sources)
    srcsets = [n.get("srcset") for n in images if n.get("srcset")]
    assert srcsets  # the small copies are in use, and they are local too
    for srcset in srcsets:
        urls = [candidate.split()[0] for candidate in (srcset or "").split(",")]
        assert urls
        assert all(url.startswith("/media/") for url in urls)


def _queries(client, path: str) -> int:
    with CaptureQueriesContext(connection) as queries:
        assert client.get(path).status_code == 200
    return len(queries)


@pytest.mark.parametrize("path", [PAGE, HOME], ids=["page", "home"])
def test_number_of_queries_does_not_grow_with_the_number_of_photos(client, path):
    make_photo(1, P)
    make_photo(2, C, camera_code="MARDI", sol=5000)
    few = _queries(client, path.format(lang="sr"))
    for n in range(10, 48):
        make_photo(n, P if n % 2 else C, sol=3000 - n, camera_code=f"CAM{n:02d}")
    assert MarsPhoto.objects.count() == 40
    assert _queries(client, path.format(lang="sr")) == few


def test_unsafe_source_link_written_around_the_checks_is_not_rendered(client):
    make_photo(1, source_link="javascript:x")
    html = client.get("/sr/mars/").content.decode()
    root = parse(html)
    assert photos(root)[1].find_all("mars-photo-nasa-link") == []
    assert "javascript:" not in html


# --- AC-34: the public address of the Mars API -------------------------------------------------


def test_public_url_replaces_the_base_url_in_the_api_link(client, settings):
    make_m1()
    settings.MARS_API_PUBLIC_URL = "https://mars.example"
    photo = photos(fetch(client, PAGE, "sr"))[101]
    assert href_of(photo.one("mars-photo-link")) == "https://mars.example/photos/101"


def test_no_address_at_all_shows_the_photo_without_the_api_link(client, settings):
    make_m1()
    settings.MARS_API_PUBLIC_URL = ""
    settings.MARS_API_BASE_URL = ""
    for template in (PAGE, HOME):
        root = fetch(client, template, "sr")
        assert (101 if template == PAGE else 104) in photos(root)  # the home strip starts at 104
        assert root.find_all("mars-photo-link") == []


def test_plain_http_base_url_gives_no_api_link_but_https_does(client, settings):
    make_m1()
    settings.MARS_API_PUBLIC_URL = ""
    settings.MARS_API_BASE_URL = "http://host.docker.internal:8000"
    for template in (PAGE, HOME):
        root = fetch(client, template, "sr")
        # the photo itself is shown (the home strip starts at 104)
        assert (101 if template == PAGE else 104) in photos(root)
        assert root.find_all("mars-photo-link") == []
    settings.MARS_API_BASE_URL = "https://mars-api.example"
    photo = photos(fetch(client, PAGE, "sr"))[101]
    assert href_of(photo.one("mars-photo-link")) == "https://mars-api.example/photos/101"


# --- AC-35: Latin script, SEO, navigation ------------------------------------------------------


def _build(state: str) -> None:
    if state == "m1":
        make_m1()
    elif state == "stale":
        make_m1()
        make_stale(12)


@pytest.mark.parametrize("state", ["m1", "stale", "empty"])
@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_latin_script_pages_have_no_cyrillic_in_text_or_attributes(client, template, state):
    _build(state)
    root = fetch(client, template, "sr-latn")
    assert [s for s in visible_strings(root) if CYRILLIC.search(s)] == []


def test_latin_script_page_shows_the_transliterated_strings(client):
    make_m1()
    root = fetch(client, PAGE, "sr-latn")
    photo = photos(root)[101]
    assert photo.one("mars-photo-rover").text == "Perseverans"
    assert photo.one("mars-photo-date").text == "7. novembar 2026, 12:12"
    assert updated(root)[P].text == UPDATED_2H["sr-latn"]


@pytest.mark.parametrize(
    ("lang", "title", "society"),
    [
        ("sr", "Марс данас", "Руђер Бошковић"),
        ("sr-latn", "Mars danas", "Ruđer Bošković"),
        ("en", "Mars today", "Ruđer Bošković"),
    ],
)
def test_page_title_is_the_page_name_followed_by_the_society_name(client, lang, title, society):
    full = page_title(client.get(PAGE.format(lang=lang)).content.decode())
    assert full.startswith(f"{title} — ")
    assert society in full


def test_page_description_in_english_is_the_specified_text(client):
    root = fetch(client, PAGE, "en")
    assert meta_content(root, "description") == [META_DESCRIPTION_EN]


@pytest.mark.parametrize("lang", LANGS)
def test_page_description_is_not_empty_in_every_language(client, lang):
    (description,) = meta_content(fetch(client, PAGE, lang), "description")
    assert description.strip()
    if lang == "sr-latn":
        assert CYRILLIC.search(description) is None


@pytest.mark.parametrize("lang", LANGS)
def test_page_head_has_canonical_and_alternates_for_three_languages(client, lang):
    root = fetch(client, PAGE, lang)
    assert [n.get("href") for n in link_tags(root, "canonical")] == [
        f"http://testserver/{lang}/mars/"
    ]
    alternates = {
        n.get("hreflang"): n.get("href") for n in link_tags(root, "alternate") if n.get("hreflang")
    }
    assert alternates == {
        "sr": "http://testserver/sr/mars/",
        "sr-latn": "http://testserver/sr-latn/mars/",
        "en": "http://testserver/en/mars/",
        "x-default": "http://testserver/sr/mars/",
    }


NAV = NAV_IDS  # the grouped menu of F17, see tests/nav_helpers.py


@pytest.mark.parametrize("lang", LANGS)
def test_navigation_on_the_mars_page_has_eleven_links_and_marks_only_mars(client, lang):
    header = fetch(client, PAGE, lang).one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV]
    assert ids == NAV
    for testid in NAV:
        link = header.one(testid)
        assert link.get("href") == NAV_HREF[testid].format(lang=lang)
        assert link.get("aria-current") == ("page" if testid == "nav-mars" else None)


def test_navigation_mars_label_in_serbian_and_english(client):
    assert fetch(client, PAGE, "sr").one("nav-mars").text == "Марс"
    assert fetch(client, PAGE, "sr-latn").one("nav-mars").text == "Mars"
    assert fetch(client, PAGE, "en").one("nav-mars").text == "Mars"


def test_navigation_on_home_has_mars_in_the_sky_group_without_a_current_marker(client):
    header = fetch(client, HOME, "sr").one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV]
    assert ids == NAV
    assert header.one("nav-mars").get("aria-current") is None


def test_language_switcher_on_the_mars_page_keeps_the_page(client):
    root = fetch(client, PAGE, "sr")
    assert local(href_of(root.one("lang-en"))) == "/en/mars/"
    assert local(href_of(root.one("lang-sr-latn"))) == "/sr-latn/mars/"
