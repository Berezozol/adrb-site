"""Home page polish (critique fixes, stage E3: AC-62, AC-64 caption).

The sky block no longer carries the decorative Saturn icon; the photo frame caption has no dash.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
import time_machine

from tests.html_helpers import Node, by_class, classes, icon_refs, parse
from tests.sky_factories import make_night
from tests.society_factories import make_hours

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

SKY_NOW = datetime(2026, 12, 4, 15, 0, tzinfo=UTC)


def home(client, lang: str = "sr") -> Node:
    with time_machine.travel(SKY_NOW, tick=False):
        response = client.get(f"/{lang}/")
    assert response.status_code == 200
    return parse(response.content.decode())


# --- AC-62: no Saturn icon in the sky block ------------------------------------------------------


@pytest.mark.parametrize("lang", ["sr", "sr-latn", "en"])
def test_home_sky_block_has_no_decorative_sky_icon_and_no_saturn_symbol(client, lang):
    make_night(date(2026, 12, 4))
    block = home(client, lang).one("sky-tonight")
    assert [n for n in block.descendants() if "sky-icon" in classes(n)] == []
    assert "#i-saturn" not in icon_refs(block)


def test_home_sky_block_still_shows_its_content_after_the_icon_is_gone(client):
    make_night(date(2026, 12, 4))
    block = home(client).one("sky-tonight")
    assert "Небо изнад Београда вечерас" in block.text
    assert block.one("moon-summary").text == "Растући Месец, 78%"


def test_home_page_does_not_draw_the_saturn_symbol_anywhere(client):
    make_night(date(2026, 12, 4))
    make_hours()
    assert "#i-saturn" not in icon_refs(home(client))
    assert by_class(home(client), "sky-icon") == []


# --- AC-14 (F6): no photo exists, so the frame and its caption are gone ---------------------

OLD_CAPTION = {
    "sr": "Фотографија по одобрењу Друштва",
    "sr-latn": "Fotografija po odobrenju Društva",
    "en": "Photo with the society's permission",
}
SCALE_NOTE = {
    "sr": "Илустрација, није у размери.",
    "sr-latn": "Ilustracija, nije u razmeri.",
    "en": "Illustration, not to scale.",
}


@pytest.mark.parametrize("lang", ["sr", "sr-latn", "en"])
def test_first_visit_has_the_art_figure_without_a_photo_slot_or_caption(client, lang):
    make_hours()
    root = home(client, lang)
    assert root.find_all("first-visit-photo-slot") == []
    assert OLD_CAPTION[lang] not in root.text
    figure = root.one("first-visit-art")
    assert figure.tag == "figure"
    assert figure.find_all(tag="figcaption") == []
    assert figure.one("scope-aim") is not None
    assert [n.text for n in by_class(figure, "model-note", "p")] == [SCALE_NOTE[lang]]
