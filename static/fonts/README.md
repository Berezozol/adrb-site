# Fonts

Self-hosted, no CDN. Pair "A" of the "Klub uzivo" refinement (owner, 2026-12-13; `docs/proposals/2026-12-13-klub-ziv.md`): Unbounded for headings and big numbers, Alegreya Sans for text, labels and buttons. They replaced ADRB Serif and ADRB Sans (subsets of Source Serif 4 and Source Sans 3, stage R5); the old files are in git history.

| File | Family | Style, weight | Axes kept | Size | sha256 |
|---|---|---|---|---|---|
| `unbounded.woff2` | Unbounded | normal, 500-600 | variable `wght` 500-600 (upstream 200-900) | 75,716 B | `6a88cb953a881ccbe816fbdbce4a39168c22c07f49bbec0028c7bf7a0917661f` |
| `alegreya-sans-regular.woff2` | Alegreya Sans | normal, 400 | static, no axes | 31,976 B | `c495e308c0e630300a45d3781ffdf62481257169a34bc2df87cb77ca03a13b77` |
| `alegreya-sans-medium.woff2` | Alegreya Sans | normal, 500 | static, no axes | 32,048 B | `22265853fc15ed431250188aa09c17d29b2cd49e8b2ec0023b6eb2db093ce2ee` |
| `alegreya-sans-bold.woff2` | Alegreya Sans | normal, 700 | static, no axes | 32,032 B | `2b49b503d56c1f8c8ed05ee90fae20bd3d4190499bea71751798de4a24efb36a` |
| `alegreya-sans-italic.woff2` | Alegreya Sans | italic, 400 | static, no axes | 33,480 B | `561ca41b124b389a92358ac65d70840c3e609e303d07b1db9a4c8407ee9ce1b1` |

Total 205,252 B. A normal page loads two files (the preloaded `unbounded.woff2` and `alegreya-sans-regular.woff2`); medium, bold and italic load on demand. Unbounded has no weight below 500 or above 600 and no italic: headings are never lighter than 500, and italic text (blog quotes) is Alegreya Sans italic.

## Upstream sources

Downloaded 2026-12-13 from github.com/google/fonts, branch `main`, folders `ofl/unbounded` and `ofl/alegreyasans` (the owner's answer to question 9 of the proposal).

| Upstream file | Version (`name` ID 5) | sha256 |
|---|---|---|
| `unbounded_Unboundedwght.ttf` (`wght` 200-900) | 1.701;gftools[0.9.28.dev5+ged2979d] | `323b511be380c8d474ef030686b71aedde501f8d9cd46da558b7c40454372c3f` |
| `alegreyasans_AlegreyaSans-Regular.ttf` | 2.004; ttfautohint (v1.6) | `8fab634196007afca839f1e5a6fb300976daff55d8528b590ef032f01b14ea10` |
| `alegreyasans_AlegreyaSans-Medium.ttf` | 2.004; ttfautohint (v1.6) | `4b89fe7804fd1485ec2757795a53ffdb66e1206dd56f844c2d72b3c944815b43` |
| `alegreyasans_AlegreyaSans-Bold.ttf` | 2.004; ttfautohint (v1.6) | `a3055a1893759bdbd7504bb22abc583769e7974c49353176eac0b03792c9fb8e` |
| `alegreyasans_AlegreyaSans-Italic.ttf` | 2.004; ttfautohint (v1.6) | `f49f6f2bdd84df850b25b0f8185d8a051e1d1eb2dd08e2f91b8c7b86d9a9e1a6` |

## License

SIL Open Font License 1.1: `OFL-Unbounded.txt` and `OFL-AlegreyaSans.txt` are byte-for-byte the upstream license files. Neither declares a Reserved Font Name (the first line is only the copyright), so the subsets keep the family names "Unbounded" and "Alegreya Sans" and no renaming is needed. The files remain under the OFL.

## What is in the files

Every `@font-face` in `static/css/main.css` carries the same `unicode-range` (the files were subset to it):

```
U+0000-017F, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0300-0301,
U+0400-045F, U+0490-0491, U+2000-206F, U+20AC, U+2116, U+2122, U+2190-2193, U+2212,
U+2215, U+2248, U+2260, U+2264-2265, U+FEFF, U+FFFD
```

That is Basic Latin, Latin-1, Latin Extended-A (Serbian Latin), Cyrillic U+0400-045F (Serbian ђ ј љ њ ћ џ), general punctuation, arrows, minus, euro and numero. Characters outside the range fall back to the next font of the stack. All OpenType features are kept; the checks of the build (coverage, `locl` for `cyrl/SRB`, `lnum`, `tnum`) are in `design/redesign-2026-12/_fonts/build/BUILD.md`.

Things to know:

- Alegreya Sans draws old-style proportional digits by default. `body` sets `font-variant-numeric: lining-nums tabular-nums`; `main.css` repeats it for elements whose `font` shorthand would reset it. Unbounded has lining digits already.
- `locl` for `cyrl/SRB` substitutes only the Serbian `б` (in Alegreya Italic the forms of г д п т have no separate substitution).
- Do not use weight 700 with Unbounded: the file stops at 600.
- The admin (Unfold) does not use these fonts (its own Inter and Material Symbols).

## Rebuilding

The build tools live in `design/redesign-2026-12/_fonts/build/tools/` (`build_fonts.py`: `varLib.instancer` `wght=500:600` for Unbounded, then `fontTools.subset` by the range above for all five; `check_fonts.py`: size, sha256, `name`, axes, GSUB features, coverage). fontTools is not a project dependency; install it for the session only, in the container:


```
MSYS_NO_PATHCONV=1 docker run --rm -e SOURCE_DATE_EPOCH=1765584000 -v "$T:/t:ro" -v "$F:/f:ro" -v "$O:/o" adrb-dev-web sh -c \
  "pip install -q --target /tmp/ft fonttools==4.69.1 brotli==1.2.1; PYTHONPATH=/tmp/ft python /t/build_fonts.py"
```

Pinned: `fonttools==4.69.1`, `brotli==1.2.1`; `recalcTimestamp=False` in every `TTFont(...)` and `SOURCE_DATE_EPOCH=1765584000` make the build byte-for-byte reproducible (the five sha256 above). `$T` is the `tools/` folder, `$F` the folder of upstream TTFs, `$O` the output folder.

When the fonts change, recompute the metrics of the fallback faces in `static/css/fonts-fallback.css`.
Details and the exact `docker run` line: `design/redesign-2026-12/_fonts/build/BUILD.md`.
