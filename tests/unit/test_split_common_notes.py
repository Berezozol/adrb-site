"""`split_common_notes` (critique fixes, stage E3, AC-48): one repeated note, shown once.

A note that appears on two or more price rows (after `strip`) moves to a common list, in the
order of its first appearance, and leaves the rows; a note that appears once stays in its row.
"""

from __future__ import annotations

import pytest

from apps.society.services import PriceGroup, PriceRow, split_common_notes

pytestmark = pytest.mark.unit

UNCONFIRMED = "Цена није потврђена — проверите телефоном."
RESERVATION = "Резервације нису потребне."


def row(name: str, note: str = "") -> PriceRow:
    return PriceRow(name=name, unit="", note=note, amount_label="100 дин.")


def group(category: str, *rows: PriceRow) -> PriceGroup:
    return PriceGroup(category=category, label=category.title(), rows=tuple(rows))


def notes_of(groups: list[PriceGroup]) -> list[list[str]]:
    return [[r.note for r in g.rows] for g in groups]


def test_split_common_notes_without_groups_returns_empty_list_and_empty_tuple():
    assert split_common_notes([]) == ([], ())


def test_split_common_notes_repeated_note_moves_out_of_every_row():
    groups = [
        group("observatory", row("A", UNCONFIRMED), row("B", UNCONFIRMED)),
        group("groups", row("C", UNCONFIRMED)),
    ]
    rest, common = split_common_notes(groups)
    assert common == (UNCONFIRMED,)
    assert notes_of(rest) == [["", ""], [""]]


def test_split_common_notes_counts_across_groups_not_per_group():
    groups = [
        group("observatory", row("A", UNCONFIRMED)),
        group("groups", row("B", UNCONFIRMED)),
    ]
    rest, common = split_common_notes(groups)
    assert common == (UNCONFIRMED,)
    assert notes_of(rest) == [[""], [""]]


def test_split_common_notes_single_note_stays_in_its_row():
    groups = [group("observatory", row("A", UNCONFIRMED), row("B", RESERVATION))]
    rest, common = split_common_notes(groups)
    assert common == ()
    assert notes_of(rest) == [[UNCONFIRMED, RESERVATION]]


def test_split_common_notes_keeps_single_notes_next_to_a_moved_one():
    groups = [
        group(
            "observatory",
            row("A", UNCONFIRMED),
            row("B", RESERVATION),
            row("C", UNCONFIRMED),
        )
    ]
    rest, common = split_common_notes(groups)
    assert common == (UNCONFIRMED,)
    assert notes_of(rest) == [["", RESERVATION, ""]]


def test_split_common_notes_orders_common_notes_by_first_appearance():
    groups = [
        group(
            "observatory",
            row("A", RESERVATION),
            row("B", UNCONFIRMED),
            row("C", UNCONFIRMED),
            row("D", RESERVATION),
        )
    ]
    _rest, common = split_common_notes(groups)
    assert common == (RESERVATION, UNCONFIRMED)


def test_split_common_notes_compares_notes_after_strip():
    groups = [group("observatory", row("A", f"  {UNCONFIRMED}\n"), row("B", UNCONFIRMED))]
    rest, common = split_common_notes(groups)
    assert common == (UNCONFIRMED,)
    assert notes_of(rest) == [["", ""]]


def test_split_common_notes_empty_notes_are_never_common():
    groups = [group("observatory", row("A"), row("B", ""), row("C", "   "))]
    rest, common = split_common_notes(groups)
    assert common == ()
    assert [r.name for r in rest[0].rows] == ["A", "B", "C"]


def test_split_common_notes_keeps_groups_names_rows_and_amounts():
    groups = [
        group("observatory", row("A", UNCONFIRMED), row("B", UNCONFIRMED)),
        group("membership", row("M")),
    ]
    rest, _common = split_common_notes(groups)
    assert [g.category for g in rest] == ["observatory", "membership"]
    assert [g.label for g in rest] == ["Observatory", "Membership"]
    assert [[r.name for r in g.rows] for g in rest] == [["A", "B"], ["M"]]
    assert [[r.amount_label for r in g.rows] for g in rest] == [["100 дин."] * 2, ["100 дин."]]


def test_split_common_notes_does_not_change_its_input():
    groups = [group("observatory", row("A", UNCONFIRMED), row("B", UNCONFIRMED))]
    split_common_notes(groups)
    assert notes_of(groups) == [[UNCONFIRMED, UNCONFIRMED]]
