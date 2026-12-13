"""The prices page shows a repeated note once (critique fixes, stage E3: AC-49).

`content/prices.json` repeats "Цена није потврђена. Проверите телефоном." on four rows. The page
shows it once above the tables; a note that is not repeated stays in its row; the first column
header is "Услуга" (en "Item"). Time is frozen in summer.
"""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from apps.society.models import PriceItem
from tests.html_helpers import Node, by_class, classes, document_order, parse, raw_text
from tests.society_factories import make_price

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_summer"),
]

UNCONFIRMED = {
    "sr": "Цена није потврђена. Проверите телефоном.",
    "en": "Price not confirmed. Please check by phone.",
}
RESERVATION_SR = "Резервације нису потребне; дођите 15 минута раније да купите карте."
GROUP_BOOKING_START_SR = "Заказивање унапред"


def prices(client, lang: str = "sr") -> Node:
    response = client.get(f"/{lang}/cene/")
    assert response.status_code == 200
    return parse(response.content.decode())


def table_text(root: Node) -> str:
    return " ".join(t.text for t in root.find_all("price-table"))


@pytest.fixture
def real_prices():
    call_command("load_content", stdout=StringIO())


# --- the real content ---------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_real_prices_show_the_unconfirmed_note_once_above_the_tables(client, real_prices, lang):
    root = prices(client, lang)
    (notice,) = root.find_all("prices-common-note")
    assert notice.tag == "div"
    assert notice.text == UNCONFIRMED[lang]
    first_table = root.find_all("price-table")[0]
    order = document_order(root)
    assert order.index(notice) < order.index(first_table)


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_real_prices_no_table_row_repeats_the_unconfirmed_note(client, real_prices, lang):
    root = prices(client, lang)
    assert UNCONFIRMED[lang] not in table_text(root)
    assert root.text.count(UNCONFIRMED[lang]) == 1


def test_real_prices_planetarium_reservation_note_stays_in_its_row(client, real_prices):
    root = prices(client)
    (planetarium,) = [
        t for t in root.find_all("price-table") if t.get("data-category") == "planetarium"
    ]
    assert RESERVATION_SR in planetarium.text
    assert RESERVATION_SR not in root.one("prices-common-note").text


def test_real_prices_group_booking_note_stays_in_its_row(client, real_prices):
    root = prices(client)
    (groups,) = [t for t in root.find_all("price-table") if t.get("data-category") == "groups"]
    assert GROUP_BOOKING_START_SR in groups.text


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_real_prices_main_text_has_no_em_dash(client, real_prices, lang):
    """Finding P3: no long dash in the price names and notes (the <title> separator is exempt)."""
    (main,) = prices(client, lang).find_all(tag="main")
    assert main.text  # guard: the main part is not empty
    assert "—" not in main.text
    assert main.find_all("price-table")  # the rows really come from content/prices.json


def test_real_prices_keep_every_price_and_row_after_the_note_is_moved(client, real_prices):
    root = prices(client)
    rows = [r for t in root.find_all("price-table") for r in t.find_all(tag="tr")[1:]]
    assert len(rows) == PriceItem.objects.count() == 9


@pytest.mark.parametrize(("lang", "head"), [("sr", "Услуга"), ("en", "Item")])
def test_real_prices_first_column_header_is_service(client, real_prices, lang, head):
    for table in prices(client, lang).find_all("price-table"):
        headers = [th.text for th in table.find_all(tag="th") if th.get("scope") == "col"]
        assert headers[0] == head


def test_real_prices_after_volunteers_leave_the_note_on_one_row_the_plaque_is_gone(
    client, real_prices
):
    same = PriceItem.objects.filter(note_sr=UNCONFIRMED["sr"]).order_by("order", "pk")
    assert same.count() == 4
    keep = same.first()
    same.exclude(pk=keep.pk).update(note_sr="", note_en="", note="")
    root = prices(client)
    assert root.find_all("prices-common-note") == []
    assert root.text.count(UNCONFIRMED["sr"]) == 1
    (observatory,) = [
        t for t in root.find_all("price-table") if t.get("data-category") == "observatory"
    ]
    assert UNCONFIRMED["sr"] in observatory.text


# --- synthetic rows -----------------------------------------------------------------------------


def test_two_rows_with_the_same_note_in_different_categories_give_one_plaque(client):
    make_price(category="observatory", name_sr="А", note_sr="Проверите телефоном")
    make_price(category="groups", name_sr="Б", note_sr="Проверите телефоном")
    root = prices(client)
    assert [n.text for n in root.find_all("prices-common-note")] == ["Проверите телефоном"]
    assert "Проверите телефоном" not in table_text(root)


def test_two_different_repeated_notes_give_two_paragraphs_in_order_of_first_appearance(client):
    make_price(name_sr="А", note_sr="Друга белешка", order=0)
    make_price(name_sr="Б", note_sr="Прва белешка", order=1)
    make_price(name_sr="В", note_sr="Друга белешка", order=2)
    make_price(name_sr="Г", note_sr="Прва белешка", order=3)
    (notice,) = prices(client).find_all("prices-common-note")
    assert [p.text for p in notice.find_all(tag="p")] == ["Друга белешка", "Прва белешка"]


def test_a_note_used_by_one_row_only_is_not_a_plaque(client):
    make_price(name_sr="А", note_sr="Само овде")
    make_price(name_sr="Б", note_sr="")
    root = prices(client)
    assert root.find_all("prices-common-note") == []
    assert "Само овде" in table_text(root)


def test_expired_rows_do_not_make_a_note_common(client):
    from datetime import date

    make_price(name_sr="А", note_sr="Проверите телефоном")
    make_price(name_sr="Б", note_sr="Проверите телефоном", valid_until=date(2026, 6, 30), order=1)
    root = prices(client)
    assert root.find_all("prices-common-note") == []
    assert "Проверите телефоном" in table_text(root)


def test_the_plaque_follows_a_change_of_the_note_immediately(client):
    first = make_price(name_sr="А", note_sr="Стара белешка")
    second = make_price(name_sr="Б", note_sr="Стара белешка", order=1)
    assert prices(client).one("prices-common-note").text == "Стара белешка"
    PriceItem.objects.filter(pk__in=[first.pk, second.pk]).update(note_sr="Нова белешка")
    assert prices(client).one("prices-common-note").text == "Нова белешка"


def test_the_plaque_has_one_decorative_icon_and_the_price_notice_class(client):
    make_price(name_sr="А", note_sr="Проверите телефоном")
    make_price(name_sr="Б", note_sr="Проверите телефоном", order=1)
    notice = prices(client).one("prices-common-note")
    (icon,) = [n for n in notice.descendants() if n.tag == "svg"]
    assert icon.get("aria-hidden") == "true"
    assert "price-notice" in classes(notice)


def test_the_plaque_is_escaped_text(client):
    make_price(name_sr="А", note_sr="<b>важно</b>")
    make_price(name_sr="Б", note_sr="<b>важно</b>", order=1)
    notice = prices(client).one("prices-common-note")
    assert notice.find_all(tag="b") == []
    assert raw_text(notice).strip() == "<b>важно</b>"


def test_prices_without_notes_have_no_plaque(client):
    make_price(name_sr="А")
    assert prices(client).find_all("prices-common-note") == []


def test_plaque_is_not_inside_a_table(client):
    make_price(name_sr="А", note_sr="Проверите телефоном")
    make_price(name_sr="Б", note_sr="Проверите телефоном", order=1)
    root = prices(client)
    notice = root.one("prices-common-note")
    assert by_class(root, "table-wrap")
    assert all(notice not in t.descendants() for t in root.find_all("price-table"))
