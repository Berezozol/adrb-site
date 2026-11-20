import pytest

from apps.core.transliteration import cyr_to_lat, slugify_sr

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("cyr", "lat"),
    [
        ("Руђер Бошковић", "Ruđer Bošković"),
        ("Астрономско друштво", "Astronomsko društvo"),
        ("Љубав и Њутн", "Ljubav i Njutn"),
        ("ЉУБАВ", "LJUBAV"),
        ("ЊИВА", "NJIVA"),
        ("ЏЕП", "DŽEP"),
        ("Џеп", "Džep"),
        ("Љ", "Lj"),
        ("Њ", "Nj"),
        ("Васиона 2026", "Vasiona 2026"),
        ("већ latinica", "već latinica"),
        ("<p>Опсерваторија</p>", "<p>Opservatorija</p>"),
        ("Ђорђе Чубра, Шума, Жица, Ћуп", "Đorđe Čubra, Šuma, Žica, Ćup"),
        ("", ""),
    ],
    ids=[
        "name",
        "society",
        "lj-title",
        "lj-upper",
        "nj-upper",
        "dz-upper",
        "dz-title",
        "lj-single",
        "nj-single",
        "digits",
        "mixed-latin",
        "html-kept",
        "diacritics",
        "empty",
    ],
)
def test_cyr_to_lat_known_text_returns_latin(cyr: str, lat: str) -> None:
    assert cyr_to_lat(cyr) == lat


@pytest.mark.parametrize(
    ("text", "slug"),
    [
        ("Школа астрономије за почетнике", "skola-astronomije-za-pocetnike"),
        ("Ђачка посматрања", "djacka-posmatranja"),
        ("43. Београдски астрономски викенд", "43-beogradski-astronomski-vikend"),
        ("Џиновске планете", "dzinovske-planete"),
        ("already-latin", "already-latin"),
        ("Ruđer Bošković", "rudjer-boskovic"),
    ],
    ids=["school", "djacka", "numbered", "dz", "latin-passthrough", "latin-diacritics"],
)
def test_slugify_sr_known_text_returns_ascii_slug(text: str, slug: str) -> None:
    assert slugify_sr(text) == slug
