# Fonts

Self-hosted, no CDN. Chosen with design direction 04 "Klub" (owner, 2026-12-01). Subset and renamed in stage R5 (owner, 2026-12-12; `docs/proposals/2026-12-11-r5-weight.md`).

| File | Family | Built from | Axes kept | Size | sha256 |
|---|---|---|---|---|---|
| `adrb-serif-roman.woff2` | ADRB Serif, normal | `SourceSerif4Variable-Roman.ttf.woff2` | `wght` pinned to 700, `opsz` 8–60 | 138,064 B | `e3ed4f892c5cae1d7fb134a767b62deff3db156f177d3a25d1c1101aa778cb7e` |
| `adrb-serif-italic.woff2` | ADRB Serif, italic | `SourceSerif4Variable-Italic.ttf.woff2` | `wght` 400–700, `opsz` 8–60 | 172,132 B | `5747049fa1813691faf0c24ca2a1d5dedb751c879b5451d8767815ea34a96e10` |
| `adrb-sans-upright.woff2` | ADRB Sans, normal | `SourceSans3VF-Upright.ttf.woff2` | `wght` 200–900 | 80,444 B | `d4700c177043e325c1f92fba463a620bb2a964c962da8dc3416830f6bc380e9d` |
| `adrb-sans-italic.woff2` | ADRB Sans, italic | `SourceSans3VF-Italic.ttf.woff2` | `wght` 200–900 | 63,464 B | `65125e5f7f54b0aeb62033609fc6707f70b75c6bfad5abdb4796d64d505fe8c2` |

## Upstream sources

| Upstream file | Version | Source | sha256 |
|---|---|---|---|
| `SourceSerif4Variable-Roman.ttf.woff2` | 4.005 | github.com/adobe-fonts/source-serif release `4.005R`, `source-serif-4.005_WOFF2.zip`, `VAR/` | `940a76eda1388de39d38c8e7a79bf6ea058a387faee0a9f33c8d25c6ba05e1be` |
| `SourceSerif4Variable-Italic.ttf.woff2` | 4.005 | same | `9d28b5749a1ad096a295cb607c521bd1af4cd9979b6f37332daf70143149fb44` |
| `SourceSans3VF-Upright.ttf.woff2` | 3.052 | github.com/adobe-fonts/source-sans release `3.052R`, `WOFF2-source-sans-3.052R.zip`, `WOFF2/VF/` | `5f16566f7a40d39b339ad26be151fa5a1ab1f0c2574c7a2e619765584a1acbd8` |
| `SourceSans3VF-Italic.ttf.woff2` | 3.052 | same | `b4959abc0569392f87c6c6ac612f90e3fe0104d283724189b7d8b6f61af347d3` |

The upstream files were committed here until stage R5 and remain in git history (commit `df4addc`).

## License

SIL Open Font License 1.1 (`LICENSE-SourceSerif4.md`, `LICENSE-SourceSans3.md`). Both fonts use the Reserved Font Name "Source". A subset is a Modified Version, so it may not use that name: every `name` record except copyright (ID 0), trademark (ID 7) and license (IDs 13, 14) was renamed to "ADRB Serif" / "ADRB Sans". Adobe's copyright and the license text are kept. The subsets remain under the OFL.

## What is in a subset

Unicode range (the same string is the `unicode-range` of every `@font-face` in `static/css/main.css`):

```
U+0000-017F, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0300-0301,
U+0400-045F, U+0490-0491, U+2000-206F, U+20AC, U+2116, U+2122, U+2190-2193, U+2212,
U+2215, U+2248, U+2260, U+2264-2265, U+FEFF, U+FFFD
```

That is Basic Latin, Latin-1, Latin Extended-A (Serbian Latin č ć đ š ž), Cyrillic U+0400–045F (Serbian ђ ј љ њ ћ џ), general punctuation (– — „ “ ” …), the arrows, minus sign, euro, numero and some math signs. Text outside this range falls back to the next font in the CSS stack. All OpenType features and language systems are kept, including `locl` for `cyrl/SRB` (Serbian italic б г д п т with `lang="sr"`).

## Rebuilding

fontTools is not a project dependency. Install it for the session only, into the web container:

```
docker compose -f docker-compose.dev.yml exec -T web pip install --target /tmp/ft fonttools==4.69.1 brotli==1.2.1
```

The build is byte-for-byte reproducible (fontTools 4.69.1, brotli 1.2.1; `head.modified` is kept from upstream): two runs give the sha256 above. Put the four upstream files (`git show df4addc:static/fonts/<file>`) in a folder inside the container (for example `/tmp/src`), save the script below as `/tmp/build_subset.py` and run `PYTHONPATH=/tmp/ft python /tmp/build_subset.py /tmp/src /app/static/fonts`.

```python
"""Build ADRB subsets of Source Serif 4 / Source Sans 3 (OFL 1.1, RFN "Source" -> renamed).

Run in the web container: PYTHONPATH=/tmp/ft python build_subset.py SRC_DIR OUT_DIR
"""

import io
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

# The same string is the unicode-range of every @font-face in static/css/main.css.
UNICODES = (
    "U+0000-017F,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0300-0301,"
    "U+0400-045F,U+0490-0491,U+2000-206F,U+20AC,U+2116,U+2122,U+2190-2193,U+2212,"
    "U+2215,U+2248,U+2260,U+2264-2265,U+FEFF,U+FFFD"
)
# (upstream file, output file, family, style name, axis limits)
JOBS = [
    (
        "SourceSerif4Variable-Roman.ttf.woff2",
        "adrb-serif-roman.woff2",
        "ADRB Serif",
        "Bold",
        {"wght": 700},
    ),
    (
        "SourceSerif4Variable-Italic.ttf.woff2",
        "adrb-serif-italic.woff2",
        "ADRB Serif",
        "Italic",
        {"wght": (400, 700)},
    ),
    ("SourceSans3VF-Upright.ttf.woff2", "adrb-sans-upright.woff2", "ADRB Sans", "Regular", {}),
    ("SourceSans3VF-Italic.ttf.woff2", "adrb-sans-italic.woff2", "ADRB Sans", "Italic", {}),
]
# Longest first. IDs 0 (copyright), 7 (trademark), 13-14 (license) keep Adobe's text (OFL).
REPLACE = [
    ("Source Serif 4 Variable", "ADRB Serif"),
    ("SourceSerif4Variable", "ADRBSerif"),
    ("Source Serif 4", "ADRB Serif"),
    ("SourceSerif4", "ADRBSerif"),
    ("Source Sans 3 VF", "ADRB Sans"),
    ("SourceSans3VF", "ADRBSans"),
    ("Source Sans 3", "ADRB Sans"),
    ("SourceSans3", "ADRBSans"),
]
KEEP_IDS = {0, 7, 13, 14}


def rename(font: TTFont, family: str, style: str) -> None:
    full = family if style == "Regular" else f"{family} {style}"
    fixed = {1: family, 2: style, 4: full, 16: family, 17: style}
    for rec in font["name"].names:
        if rec.nameID in KEEP_IDS:
            continue
        text = rec.toUnicode()
        for old, new in REPLACE:
            text = text.replace(old, new)
        if rec.nameID == 5:
            text = text.split(";")[0] + "; ADRB subset (renamed under OFL 1.1)"
        rec.string = fixed.get(rec.nameID, text)
    for rec in font["name"].names:
        if rec.nameID not in KEEP_IDS and "Source" in rec.toUnicode():
            raise SystemExit(f"name ID {rec.nameID} still says Source: {rec.toUnicode()}")
    if style == "Bold":
        font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~0x40) | 0x20
        font["head"].macStyle |= 0x1


def build(src: Path, dst: Path, family: str, style: str, limits: dict[str, object]) -> int:
    font = TTFont(src, recalcTimestamp=False)  # keep head.modified: reproducible bytes
    if limits:
        font = instancer.instantiateVariableFont(font, limits)
        buf = io.BytesIO()
        font.flavor = None
        font.save(buf)
        buf.seek(0)
        font = TTFont(buf, recalcTimestamp=False)
    opt = subset.Options()
    opt.flavor = "woff2"
    opt.layout_features = ["*"]
    opt.layout_scripts = ["*"]
    opt.name_IDs = ["*"]
    opt.name_languages = ["*"]
    opt.notdef_outline = True
    sub = subset.Subsetter(opt)
    sub.populate(unicodes=subset.parse_unicodes(UNICODES))
    sub.subset(font)
    rename(font, family, style)
    font.flavor = "woff2"
    font.save(dst)
    return dst.stat().st_size


if __name__ == "__main__":
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    for src, dst, family, style, limits in JOBS:
        print(dst, build(src_dir / src, out_dir / dst, family, style, limits))
```
