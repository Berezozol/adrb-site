"""Society pages through the Django test client (AC-9 .. AC-15, AC-18, AC-19).

Selectors are data-testid values from spec stage-2, section 6.5. Time is frozen in summer.
"""

import re
from datetime import date, time
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import translation

from apps.core.models import SiteSettings
from tests.html_helpers import CYRILLIC, page_title, parse, visible_text
from tests.society_factories import (
    make_hours,
    make_meeting,
    make_person,
    make_price,
    make_section,
    make_telescope,
)

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_summer"),
]

LANGS = ["sr", "sr-latn", "en"]
PAGES = ["about", "telescopes", "prices", "schedule", "contact"]
SLUGS = {
    "about": "o-drustvu",
    "telescopes": "teleskopi",
    "prices": "cene",
    "schedule": "raspored",
    "contact": "kontakt",
}
TITLES = {
    "about": {"sr": "О друштву", "sr-latn": "O društvu", "en": "About the society"},
    "telescopes": {"sr": "Телескопи", "sr-latn": "Teleskopi", "en": "Telescopes"},
    "prices": {"sr": "Цене", "sr-latn": "Cene", "en": "Prices"},
    "schedule": {"sr": "Распоред", "sr-latn": "Raspored", "en": "Schedule"},
    "contact": {"sr": "Контакт", "sr-latn": "Kontakt", "en": "Contact"},
}
SOCIETY_NAME_IN_TITLE = {
    "sr": "Руђер Бошковић",
    "sr-latn": "Ruđer Bošković",
    "en": "Ruđer Bošković",
}
NAV = {
    "nav-home": None,
    "nav-forecast": "prognoza",
    "nav-sky": "nebo",
    "nav-mars": "mars",
    "nav-events": "dogadjaji",
    "nav-blog": "blog",
    "nav-schedule": "raspored",
    "nav-prices": "cene",
    "nav-telescopes": "teleskopi",
    "nav-about": "o-drustvu",
    "nav-contact": "kontakt",
}
NAV_FOR_PAGE = {
    "home": "nav-home",
    "about": "nav-about",
    "telescopes": "nav-telescopes",
    "prices": "nav-prices",
    "schedule": "nav-schedule",
    "contact": "nav-contact",
}


def url_for(lang: str, page: str) -> str:
    return f"/{lang}/" if page == "home" else f"/{lang}/{SLUGS[page]}/"


def fetch(client, lang: str, page: str) -> str:
    response = client.get(url_for(lang, page))
    assert response.status_code == 200
    return response.content.decode()


def fetch_root(client, lang: str, page: str):
    return parse(fetch(client, lang, page))


# --- URLs -------------------------------------------------------------------------------------


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("lang", LANGS)
def test_society_url_reverse_per_language_returns_shared_slug(lang, page):
    with translation.override(lang):
        assert reverse(f"society:{page}") == url_for(lang, page)


# --- AC-9: basics -----------------------------------------------------------------------------


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("lang", LANGS)
def test_page_returns_200_with_title_single_h1_and_root_testid(client, lang, page):
    html = fetch(client, lang, page)
    title = page_title(html)
    assert title.startswith(TITLES[page][lang])
    assert SOCIETY_NAME_IN_TITLE[lang] in title
    root = parse(html)
    assert len(root.find_all(tag="h1")) == 1
    assert len(root.find_all(f"page-{page}")) == 1


@pytest.mark.parametrize("page", PAGES)
def test_page_html_lang_attribute_matches_language(client, page):
    for lang in LANGS:
        assert f'lang="{lang}"' in fetch(client, lang, page)


@pytest.mark.parametrize("page", PAGES)
def test_page_has_own_meta_description(client, page):
    html = fetch(client, "en", page)
    assert '<meta name="description"' in html or "<meta name='description'" in html
    home_html = fetch(client, "en", "home")

    def description(text: str) -> str:
        match = re.search(r'<meta[^>]*name="description"[^>]*content="([^"]*)"', text)
        assert match, "no meta description"
        return match.group(1)

    assert description(html).strip()
    assert description(html) != description(home_html)


# --- AC-10: about -----------------------------------------------------------------------------


def test_about_history_sections_follow_order_field(client):
    make_section(title_sr="Друга глава", body_sr="Тело друге", order=2)
    make_section(title_sr="Прва глава", body_sr="Тело прве", order=1)
    sections = fetch_root(client, "sr", "about").find_all("history-section")
    assert len(sections) == 2
    assert "Прва глава" in sections[0].text
    assert "Тело прве" in sections[0].text
    assert "Друга глава" in sections[1].text


def test_about_people_are_grouped_by_role_with_years(client):
    make_person(name_sr="Основач Један", role="founder", year_from=1934, year_to=1946)
    make_person(name_sr="Председник Један", role="president", year_from=2020)
    make_person(name_sr="Члан Управе", role="board", year_to=1946)
    root = fetch_root(client, "sr", "about")
    founders = root.one("people-founders")
    presidents = root.one("people-presidents")
    board = root.one("people-board")
    (card,) = founders.find_all("person-card")
    assert "Основач Један" in card.text
    assert card.one("person-years").text == "1934–1946"
    (card,) = presidents.find_all("person-card")
    assert "Председник Један" in card.text
    assert card.one("person-years").text == "од 2020."
    (card,) = board.find_all("person-card")
    assert "Члан Управе" in card.text
    assert card.one("person-years").text == "до 1946."
    assert "about-empty" not in {n.get("data-testid") for n in root.descendants()}


def test_about_role_without_people_has_no_section(client):
    make_person(name_sr="Основач Један", role="founder")
    root = fetch_root(client, "sr", "about")
    assert root.find_all("people-founders")
    assert root.find_all("people-presidents") == []
    assert root.find_all("people-board") == []


def test_about_people_of_role_follow_order_field(client):
    make_person(name_sr="Други", role="board", order=2)
    make_person(name_sr="Први", role="board", order=1)
    cards = fetch_root(client, "sr", "about").one("people-board").find_all("person-card")
    assert ["Први" in cards[0].text, "Други" in cards[1].text] == [True, True]


def test_about_without_history_and_people_shows_empty_state(client):
    root = fetch_root(client, "en", "about")
    empty = root.one("about-empty")
    assert "The history of the society is being prepared." in empty.text
    assert root.find_all("history-section") == []
    assert root.find_all("person-card") == []


def test_about_with_only_history_has_no_empty_state(client):
    make_section()
    assert fetch_root(client, "sr", "about").find_all("about-empty") == []


def test_about_person_photo_renders_img_with_alt_and_dimensions(client):
    from django.core.files.base import ContentFile

    from tests.society_factories import image_bytes

    person = make_person(name_sr="Са сликом", role="founder")
    person.photo.save("x.png", ContentFile(image_bytes("PNG", (10, 8))), save=True)
    root = fetch_root(client, "sr", "about")
    (img,) = root.one("person-card").find_all(tag="img")
    assert img.get("alt") == "Са сликом"
    assert (img.get("width"), img.get("height")) == ("10", "8")
    assert (img.get("src") or "").startswith("/media/society/people/")


# --- AC-11: telescopes ------------------------------------------------------------------------


def test_telescope_card_shows_name_aperture_focal_length_and_ratio(client):
    make_telescope(
        name_sr="Рефрактор Цајс",
        name_en="Zeiss refractor",
        aperture_mm=102,
        focal_length_mm=1000,
    )
    (card,) = fetch_root(client, "sr", "telescopes").find_all("telescope-card")
    assert "Рефрактор Цајс" in card.text
    assert "102 mm" in card.text
    assert "1000 mm" in card.text
    assert re.search(r"f/9[.,]8", card.text)
    (card,) = fetch_root(client, "en", "telescopes").find_all("telescope-card")
    assert "Zeiss refractor" in card.text
    assert "Рефрактор Цајс" not in card.text


def test_telescope_card_public_flag_controls_observing_label(client):
    make_telescope(name_sr="Јавни", is_public=True, order=1)
    make_telescope(name_sr="Приватни", is_public=False, order=2)
    public, private = fetch_root(client, "sr", "telescopes").find_all("telescope-card")
    assert "на јавним посматрањима" in public.text.lower()
    assert "на јавним посматрањима" not in private.text.lower()


def test_telescope_card_without_dimensions_omits_ratio(client):
    make_telescope(name_sr="Без мера")
    (card,) = fetch_root(client, "sr", "telescopes").find_all("telescope-card")
    assert "f/" not in card.text
    assert "None" not in card.text


def test_telescopes_follow_order_field(client):
    make_telescope(name_sr="Други", order=2)
    make_telescope(name_sr="Први", order=1)
    cards = fetch_root(client, "sr", "telescopes").find_all("telescope-card")
    assert "Први" in cards[0].text
    assert "Други" in cards[1].text


def test_telescopes_empty_state_shown_without_telescopes(client):
    root = fetch_root(client, "en", "telescopes")
    assert "The list of telescopes is being prepared." in root.one("telescopes-empty").text
    assert root.find_all("telescope-card") == []


def test_telescopes_with_telescope_has_no_empty_state(client):
    make_telescope()
    assert fetch_root(client, "sr", "telescopes").find_all("telescopes-empty") == []


# --- AC-12: prices ----------------------------------------------------------------------------


def test_prices_active_item_shown_expired_hidden_per_language(client):
    make_price(name_sr="Одрасли", name_en="Adults", price_rsd=100)
    make_price(name_sr="Стара", name_en="Old", price_rsd=80, valid_until=date(2026, 6, 30), order=1)
    make_price(name_sr="Нова", name_en="Future", price_rsd=120, valid_from=date(2026, 7, 16))
    for lang, hundred in (("sr", "100 дин."), ("en", "100 RSD")):
        root = fetch_root(client, lang, "prices")
        (table,) = [
            t for t in root.find_all("price-table") if t.get("data-category") == "observatory"
        ]
        assert hundred in table.text
        assert "80" not in table.text
        assert "120" not in table.text
    assert "Old" not in fetch_root(client, "en", "prices").text


def test_prices_zero_amount_shows_free_label(client):
    make_price(name_sr="Деца до 7 година", name_en="Children under 7", price_rsd=0)
    (table,) = fetch_root(client, "sr", "prices").find_all("price-table")
    assert "бесплатно" in table.text
    assert "0 дин." not in table.text
    (table,) = fetch_root(client, "en", "prices").find_all("price-table")
    assert "free" in table.text


def test_prices_tables_are_grouped_by_category_in_fixed_order(client):
    make_price(category="membership", name_sr="Чланарина", price_rsd=1400)
    make_price(category="observatory", name_sr="Одрасли")
    make_price(category="groups", name_sr="Група", price_rsd=200)
    tables = fetch_root(client, "sr", "prices").find_all("price-table")
    assert [t.get("data-category") for t in tables] == ["observatory", "groups", "membership"]
    assert "1400 дин." in tables[2].text


def test_prices_item_shows_unit_and_note(client):
    make_price(unit_sr="по особи", note_sr="Деца до 7 година 50 дин.")
    (table,) = fetch_root(client, "sr", "prices").find_all("price-table")
    assert "по особи" in table.text
    assert "Деца до 7 година 50 дин." in table.text


def test_prices_empty_state_shows_phone_from_site_settings(client):
    make_price(valid_until=date(2026, 6, 30))
    root = fetch_root(client, "en", "prices")
    empty = root.one("prices-empty")
    assert "Prices are not published yet. Please call us." in empty.text
    assert "011 303-2133" in empty.text
    assert root.find_all("price-table") == []


def test_prices_empty_state_follows_changed_phone(client):
    settings_row = SiteSettings.load()
    settings_row.phone = "011 111-2222"
    settings_row.save()
    assert "011 111-2222" in fetch_root(client, "sr", "prices").one("prices-empty").text


def test_prices_with_active_item_has_no_empty_state(client):
    make_price()
    assert fetch_root(client, "sr", "prices").find_all("prices-empty") == []


# --- AC-13: schedule --------------------------------------------------------------------------


def _current_rows(root):
    rows = [n for n in root.one("opening-hours").descendants() if n.get("data-current")]
    return {n.get("data-current"): n for n in rows}


def test_schedule_marks_current_season_row_in_summer(client):
    make_hours(season="winter", opens_at=time(20, 0), closes_at=time(22, 0))
    make_hours(season="summer", opens_at=time(21, 0), closes_at=time(23, 0))
    rows = _current_rows(fetch_root(client, "sr", "schedule"))
    assert "21:00–23:00" in rows["true"].text
    assert "20:00–22:00" in rows["false"].text
    assert "Петак и субота" in rows["true"].text


def test_schedule_marks_current_season_row_in_winter(client, freeze_winter):
    make_hours(season="winter", opens_at=time(20, 0), closes_at=time(22, 0))
    make_hours(season="summer", opens_at=time(21, 0), closes_at=time(23, 0))
    rows = _current_rows(fetch_root(client, "sr", "schedule"))
    assert "20:00–22:00" in rows["true"].text
    assert "21:00–23:00" in rows["false"].text


def test_schedule_all_year_row_is_current_and_note_is_shown(client):
    make_hours(season="all", note_sr="Проверите телефоном", note_en="Check by phone")
    root = fetch_root(client, "en", "schedule")
    row = _current_rows(root)["true"]
    assert "Friday and Saturday" in row.text
    assert "Check by phone" in root.one("opening-hours").text


def test_schedule_lists_both_venues(client):
    make_hours(venue="observatory", opens_at=time(20, 0))
    make_hours(venue="planetarium", weekdays=[6], opens_at=time(19, 0), closes_at=None)
    text = fetch_root(client, "sr", "schedule").one("opening-hours").text
    assert "од 19:00" in text
    assert "20:00–22:00" in text
    assert "Субота" in text


def test_schedule_meeting_item_shows_recurrence_time_and_location(client):
    make_meeting(
        name_sr="Састанак секције",
        recurrence_sr="сваког првог понедељка у месецу",
        starts_at=time(18, 30),
        location_sr="Библиотека",
    )
    root = fetch_root(client, "sr", "schedule")
    root.one("meeting-list")
    (item,) = root.find_all("meeting-item")
    for expected in ("Састанак секције", "сваког првог понедељка у месецу", "18:30", "Библиотека"):
        assert expected in item.text
    assert root.find_all("meetings-empty") == []


def test_schedule_without_hours_shows_empty_hours_with_phone(client):
    root = fetch_root(client, "en", "schedule")
    # The empty state is rendered in the main block and in the footer summary.
    (empty,) = [n for n in root.find_all("hours-empty") if _inside(n, "page-schedule")]
    assert "Opening hours are not published yet. Please call us." in empty.text
    assert "011 303-2133" in empty.text
    assert len(root.find_all("hours-empty")) == 2
    assert root.find_all("opening-hours") == [] or not _current_rows(root)


def test_schedule_without_meetings_shows_empty_meetings(client):
    make_hours()
    root = fetch_root(client, "en", "schedule")
    assert (
        "The society has no regular meetings at the moment. "
        "When they are scheduled, they will appear here."
    ) in root.one("meetings-empty").text
    assert root.find_all("meeting-item") == []


def test_schedule_without_meetings_shows_empty_meetings_in_serbian(client):
    make_hours()
    root = fetch_root(client, "sr", "schedule")
    assert (
        "Друштво тренутно нема редовних састанака. Када буду заказани, појавиће се овде."
    ) in root.one("meetings-empty").text


# --- AC-14: contact ---------------------------------------------------------------------------


def _set_contacts(**fields):
    row = SiteSettings.load()
    for name, value in fields.items():
        setattr(row, name, value)
    row.save()


def test_contact_shows_address_phone_and_email_links(client):
    _set_contacts(address_sr="Горњи град 16, Калемегдан, Београд")
    root = fetch_root(client, "sr", "contact")
    where = root.one("contact-where")
    assert where.find_all(tag="address")[0].text == "Горњи град 16, Калемегдан, Београд"
    details = root.one("contact-details")
    assert "Горњи град 16, Калемегдан, Београд" not in details.text
    assert "011 303-2133" in details.text
    assert "adrb@adrb.org" in details.text
    hrefs = {n.get("href") for n in details.find_all(tag="a")}
    assert "tel:+381113032133" in hrefs
    assert "mailto:adrb@adrb.org" in hrefs


def test_contact_map_link_points_to_openstreetmap_with_coordinates(client):
    _set_contacts(observatory_lat=Decimal("44.823300"), observatory_lon=Decimal("20.450300"))
    link = fetch_root(client, "sr", "contact").one("map-link")
    assert link.get("href") == (
        "https://www.openstreetmap.org/?mlat=44.823300&mlon=20.450300#map=17/44.823300/20.450300"
    )


def test_contact_zero_coordinates_have_no_map_link(client):
    _set_contacts(observatory_lat=Decimal("0"), observatory_lon=Decimal("0"))
    assert fetch_root(client, "sr", "contact").find_all("map-link") == []


def test_contact_filled_registration_details_are_shown(client):
    _set_contacts(bank_account="160-123456-78", pib="100000001", registration_number="07033256")
    text = fetch_root(client, "sr", "contact").one("contact-legal").text
    assert "160-123456-78" in text
    assert "100000001" in text
    assert "07033256" in text


def test_contact_empty_registration_details_are_not_shown(client):
    _set_contacts(bank_account="", pib="", registration_number="")
    text = fetch_root(client, "en", "contact").one("page-contact").text
    assert "Bank account" not in text
    assert "Tax ID" not in text
    assert "Registration number" not in text


def test_contact_page_has_opening_hours_summary(client):
    make_hours()
    root = fetch_root(client, "sr", "contact")
    summary = [n for n in root.find_all("opening-hours-summary") if _inside(n, "page-contact")]
    assert summary
    assert "20:00–22:00" in summary[0].text


def _inside(node, testid: str) -> bool:
    current = node.parent
    while current is not None:
        if current.get("data-testid") == testid:
            return True
        current = current.parent
    return False


# --- AC-15: navigation ------------------------------------------------------------------------


@pytest.mark.parametrize("current", list(NAV_FOR_PAGE))
@pytest.mark.parametrize("lang", LANGS)
def test_navigation_has_eleven_links_with_language_prefix_and_current_marker(client, lang, current):
    root = fetch_root(client, lang, current)
    header = root.one("site-header")
    for testid, slug in NAV.items():
        links = [n for n in header.find_all(testid)]
        assert len(links) == 1, testid
        expected = f"/{lang}/" if slug is None else f"/{lang}/{slug}/"
        assert links[0].get("href") == expected
        if testid == NAV_FOR_PAGE[current]:
            assert links[0].get("aria-current") == "page"
        else:
            assert links[0].get("aria-current") is None


def test_navigation_link_order_in_header(client):
    header = fetch_root(client, "sr", "home").one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV]
    assert ids == [  # F17: home, "Visit us", "Sky and Mars", "The society"
        "nav-home",
        "nav-schedule",
        "nav-prices",
        "nav-events",
        "nav-contact",
        "nav-forecast",
        "nav-sky",
        "nav-mars",
        "nav-about",
        "nav-telescopes",
        "nav-blog",
    ]


def test_navigation_labels_sr_and_en(client):
    sr = fetch_root(client, "sr", "home").one("site-header")
    assert sr.one("nav-schedule").text == "Распоред"
    assert sr.one("nav-prices").text == "Цене"
    assert sr.one("nav-telescopes").text == "Телескопи"
    assert sr.one("nav-about").text == "О друштву"
    assert sr.one("nav-contact").text == "Контакт"
    assert sr.one("nav-events").text == "Догађаји"
    assert sr.one("nav-blog").text == "Блог"
    assert sr.one("nav-forecast").text == "Прогноза"
    assert sr.one("nav-mars").text == "Марс"
    assert sr.one("nav-sky").text == "Небо"
    en = fetch_root(client, "en", "home").one("site-header")
    assert en.one("nav-schedule").text == "Schedule"
    assert en.one("nav-about").text == "About the society"
    assert (en.one("nav-events").text, en.one("nav-blog").text) == ("Events", "Blog")
    assert en.one("nav-forecast").text == "Forecast"
    assert en.one("nav-mars").text == "Mars"
    assert en.one("nav-sky").text == "Sky"


def test_language_switcher_on_society_page_keeps_the_page(client):
    switcher = fetch_root(client, "sr", "telescopes").one("language-switcher")
    hrefs = {n.get("data-testid"): n.get("href") for n in switcher.descendants() if n.get("href")}
    assert hrefs["lang-sr-latn"] == "/sr-latn/teleskopi/"
    assert hrefs["lang-en"] == "/en/teleskopi/"


# --- AC-18: Latin script ----------------------------------------------------------------------


def _populate_everything():
    make_section(title_sr="Историја", body_sr="Основано је 1934. године.")
    make_person(name_sr="Руђер Бошковић", role="founder", year_from=1934, year_to=1946)
    make_person(name_sr="Председник", role="president", year_from=2020)
    make_person(name_sr="Члан управе", role="board")
    make_telescope(name_sr="Рефрактор", aperture_mm=102, focal_length_mm=1000)
    make_price(unit_sr="по особи", note_sr="Деца до 7 година")
    make_hours(note_sr="Проверите телефоном")
    make_meeting()


@pytest.mark.parametrize("page", PAGES)
def test_sr_latn_page_visible_text_has_no_cyrillic(client, page):
    _populate_everything()
    text = visible_text(fetch(client, "sr-latn", page))
    assert CYRILLIC.findall(text) == []


def test_sr_latn_about_transliterates_person_name(client):
    _populate_everything()
    text = fetch_root(client, "sr-latn", "about").one("people-founders").text
    assert "Ruđer Bošković" in text
    assert "1934–1946" in text


def test_sr_latn_prices_use_latin_currency_and_units(client):
    _populate_everything()
    text = fetch_root(client, "sr-latn", "prices").one("price-table").text
    assert "100 din." in text
    assert "po osobi" in text


# --- AC-19: English and fallback --------------------------------------------------------------


def test_en_pages_show_english_values(client):
    _populate_everything()
    assert "Beginnings" in fetch_root(client, "en", "about").text
    assert "Founder" in fetch_root(client, "en", "about").one("people-founders").text
    assert "Refractor" in fetch_root(client, "en", "telescopes").one("telescope-card").text
    assert "Adults" in fetch_root(client, "en", "prices").one("price-table").text
    assert "Regular meeting" in fetch_root(client, "en", "schedule").one("meeting-item").text


def test_en_empty_translation_falls_back_to_serbian(client):
    make_section(title_sr="Само на српском", title_en="", body_sr="Тело", body_en="")
    make_person(name_sr="Само ћирилица", name_en="", role="board")
    make_telescope(name_sr="Рефрактор без превода", name_en="")
    make_price(name_sr="Цена без превода", name_en="")
    make_meeting(name_sr="Састанак без превода", name_en="")
    about = fetch_root(client, "en", "about")
    assert "Само на српском" in about.one("history-section").text
    assert "Само ћирилица" in about.one("people-board").text
    assert "Рефрактор без превода" in fetch_root(client, "en", "telescopes").text
    assert "Цена без превода" in fetch_root(client, "en", "prices").one("price-table").text
    assert "Састанак без превода" in fetch_root(client, "en", "schedule").one("meeting-item").text
