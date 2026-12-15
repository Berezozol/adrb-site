"""Texts of the sky pages (spec stage-6, 6.6.4): the English msgid and its Serbian translation.

The table of 6.6.4 is written out here; the translations are `content-editor`'s work, so these
tests fail until `locale/sr` carries them (the wording of the table is a proposal whose meaning
must not change; where the spec fixes the exact text, it is quoted in AC-26..AC-36).
`%%` is a literal percent sign in the format string, `%(name)s` stays as a placeholder.
"""

from __future__ import annotations

import pytest
from django.utils import translation
from django.utils.translation import gettext, pgettext

pytestmark = pytest.mark.unit

TEXTS = [
    ("Sky", "Небо"),
    ("Sky over Belgrade tonight", "Небо изнад Београда вечерас"),
    ("Sky over Belgrade: %(date)s", "Небо изнад Београда: %(date)s"),
    ("Date", "Датум"),
    ("Show", "Прикажи"),
    ("Previous night", "Претходна ноћ"),
    ("Next night", "Следећа ноћ"),
    ("Tonight", "Вечерас"),
    (
        "The selected date is not available, so tonight's sky is shown. "
        "You can choose a date from %(min)s to %(max)s.",
        "Изабрани датум није доступан, па је приказано вечерашње небо. "
        "Може се изабрати датум од %(min)s до %(max)s.",
    ),
    (
        "Sky data for this date is not available right now.",
        "Подаци о небу за овај датум тренутно нису доступни.",
    ),
    ("Sun and twilight", "Сунце и сумрак"),
    ("The Moon", "Месец"),
    ("Planets", "Планете"),
    ("Not visible this night", "Ове ноћи се не виде"),
    ("Sunset", "Залазак Сунца"),
    ("End of civil twilight", "Крај грађанског сумрака"),
    ("End of nautical twilight", "Крај наутичког сумрака"),
    ("End of astronomical twilight", "Крај астрономског сумрака"),
    ("Start of astronomical twilight", "Почетак астрономског сумрака"),
    ("Start of nautical twilight", "Почетак наутичког сумрака"),
    ("Start of civil twilight", "Почетак грађанског сумрака"),
    ("Sunrise", "Излазак Сунца"),
    ("Moonrise", "Излазак Месеца"),
    ("Moonset", "Залазак Месеца"),
    ("Highest in the sky", "Највиши положај"),
    ("Does not rise tonight", "Ове ноћи не излази"),
    ("Does not set tonight", "Ове ноћи не залази"),
    ("Not at its highest tonight", "Ове ноћи не достиже највиши положај"),
    ("%(time)s (next day)", "%(time)s (сутрадан)"),
    ("New Moon", "Млад Месец"),
    ("Waxing crescent", "Растући срп"),
    ("First quarter", "Прва четврт"),
    ("Waxing gibbous", "Растући Месец"),
    ("Full Moon", "Пун Месец"),
    ("Waning gibbous", "Опадајући Месец"),
    ("Last quarter", "Последња четврт"),
    ("Waning crescent", "Опадајући срп"),
    ("%(phase)s at %(time)s", "%(phase)s у %(time)s"),
    ("Phase", "Фаза"),
    ("Illuminated", "Осветљеност"),
    ("%(percent)s%%", "%(percent)s%%"),
    ("Mercury", "Меркур"),
    ("Venus", "Венера"),
    ("Mars", "Марс"),
    ("Jupiter", "Јупитер"),
    ("Saturn", "Сатурн"),
    ("Planet", "Планета"),
    ("When", "Када"),
    ("Highest", "Највише"),
    ("Direction", "Правац"),
    ("from dusk until %(time)s", "од сумрака до %(time)s"),
    ("from %(time)s until dawn", "од %(time)s до свитања"),
    ("from dusk until dawn", "од сумрака до свитања"),
    ("%(altitude)s° at %(time)s", "%(altitude)s° у %(time)s"),
    ("north", "север"),
    ("north-east", "североисток"),
    ("east", "исток"),
    ("south-east", "југоисток"),
    ("south", "југ"),
    ("south-west", "југозапад"),
    ("west", "запад"),
    ("north-west", "северозапад"),
    (
        "Times are local (Belgrade) for the observatory at Kalemegdan, for a flat horizon. "
        "A planet counts as visible when it is at least 10° above the horizon after the end "
        "of civil twilight.",
        "Времена су локална (Београд), за опсерваторију на Калемегдану и раван хоризонт. "
        "Планета се сматра видљивом када је бар 10° изнад хоризонта после краја грађанског "
        "сумрака.",
    ),
    ("Calculated with", "Прорачун:"),
    ("using the JPL DE440s ephemeris.", "(ефемериде JPL DE440s)."),
    ("Moon", "Месец"),
    ("Visible planets", "Видљиве планете"),
    ("No planets are visible tonight.", "Вечерас се не виде планете."),
    ("More about tonight's sky", "Више о вечерашњем небу"),
    ("%(phase)s, %(percent)s%%", "%(phase)s, %(percent)s%%"),
    (
        "The Moon is up during observing (%(illumination)s%% lit): a fine telescope target, "
        "but faint objects are harder to see.",
        "Месец је на небу у време посматрања (осветљен %(illumination)s%%): леп циљ за "
        "телескоп, али се слабији објекти теже виде.",
    ),
    (
        "The Moon is up during observing (%(illumination)s%% lit).",
        "Месец је на небу у време посматрања (осветљен %(illumination)s%%).",
    ),
    ("The Moon is not up during observing.", "Месец није на небу у време посматрања."),
    ("Full darkness from %(time)s.", "Потпуни мрак од %(time)s."),
    # F10 (2026-12-14): the home sky block calls the end of the twilight by what it means
    ("Full darkness", "Потпуни мрак"),
]
IDS = [msgid[:40] for msgid, _ in TEXTS]


@pytest.mark.parametrize(("msgid", "serbian"), TEXTS, ids=IDS)
def test_sky_text_serbian_translation_is_the_one_of_the_specification(msgid, serbian):
    with translation.override("sr"):
        assert gettext(msgid) == serbian


@pytest.mark.parametrize(("msgid", "serbian"), TEXTS, ids=IDS)
def test_sky_text_english_translation_is_the_msgid_itself(msgid, serbian):
    with translation.override("en"):
        assert gettext(msgid) == msgid


CONTEXTUAL = [
    ("sky section", "Evening", "Вече"),
    ("sky section", "Morning", "Јутро"),
    ("sky period", "Evening", "Увече"),
    ("sky period", "Before dawn", "Пред зору"),
]


@pytest.mark.parametrize(("context", "msgid", "serbian"), CONTEXTUAL)
def test_sky_text_with_context_serbian_translation_differs_by_context(context, msgid, serbian):
    with translation.override("sr"):
        assert pgettext(context, msgid) == serbian


@pytest.mark.parametrize(("context", "msgid", "serbian"), CONTEXTUAL)
def test_sky_text_with_context_english_translation_is_the_msgid(context, msgid, serbian):
    with translation.override("en"):
        assert pgettext(context, msgid) == msgid
