"""Build the five site woff2 files (Unbounded wght 500-600, Alegreya Sans x4)."""

import io

from font_range import CP
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer


def sub(font: TTFont, out: str) -> None:
    o = subset.Options()
    o.flavor = "woff2"
    o.layout_features = ["*"]
    o.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    o.notdef_outline = True
    o.glyph_names = False
    o.hinting = False
    o.layout_scripts = ["*"]
    o.name_languages = ["*"]
    s = subset.Subsetter(o)
    s.populate(unicodes=CP)
    s.subset(font)
    font.flavor = "woff2"
    font.save(out)


def main() -> None:
    src, out = "/f", "/o"
    f = TTFont(f"{src}/unbounded_Unboundedwght.ttf", recalcTimestamp=False)
    print("axes", [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in f["fvar"].axes])
    f = instancer.instantiateVariableFont(f, {"wght": (500, 600)})
    buf = io.BytesIO()
    f.save(buf)
    buf.seek(0)
    f = TTFont(buf, recalcTimestamp=False)
    sub(f, f"{out}/unbounded.woff2")
    for n, st in [
        ("regular", "Regular"),
        ("medium", "Medium"),
        ("bold", "Bold"),
        ("italic", "Italic"),
    ]:
        sub(
            TTFont(f"{src}/alegreyasans_AlegreyaSans-{st}.ttf", recalcTimestamp=False),
            f"{out}/alegreya-sans-{n}.woff2",
        )


if __name__ == "__main__":
    main()
