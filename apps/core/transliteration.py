"""Serbian transliteration: Cyrillic -> Latin, and Latin slugs.

For Serbian the mapping is one-to-one (Vuk's alphabet <-> Gaj's alphabet), so the Latin
version of the site is not stored but generated on the fly.
"""

from __future__ import annotations

from django.utils.text import slugify

_LOWER: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ђ": "đ", "е": "e", "ж": "ž",
    "з": "z", "и": "i", "ј": "j", "к": "k", "л": "l", "љ": "lj", "м": "m", "н": "n",
    "њ": "nj", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "ћ": "ć", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "č", "џ": "dž", "ш": "š",
}  # fmt: skip
_UPPER: dict[str, str] = {k.upper(): v.capitalize() for k, v in _LOWER.items()}
_DIGRAPHS_UPPER = {"Љ", "Њ", "Џ"}


def _is_upper_letter(ch: str) -> bool:
    return ch.isalpha() and ch.isupper()


def cyr_to_lat(text: str) -> str:
    """Convert Serbian Cyrillic to Latin. Other characters are left untouched.

    The digraphs Љ/Њ/Џ become "LJ/NJ/DŽ" inside an all-caps word and "Lj/Nj/Dž" otherwise.
    """
    out: list[str] = []
    n = len(text)
    for i, ch in enumerate(text):
        if ch in _LOWER:
            out.append(_LOWER[ch])
        elif ch in _UPPER:
            lat = _UPPER[ch]
            if ch in _DIGRAPHS_UPPER:
                nxt = text[i + 1] if i + 1 < n else ""
                prv = text[i - 1] if i > 0 else ""
                if _is_upper_letter(nxt) or (not nxt.isalpha() and _is_upper_letter(prv)):
                    lat = lat.upper()
            out.append(lat)
        else:
            out.append(ch)
    return "".join(out)


def slugify_sr(text: str) -> str:
    """Latin ASCII slug from Serbian text: "Ђачка школа" -> "djacka-skola"."""
    lat = cyr_to_lat(text).replace("đ", "dj").replace("Đ", "Dj")
    return slugify(lat)
