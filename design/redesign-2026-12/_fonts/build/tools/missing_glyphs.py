"""List code points of the project range that the built woff2 files lack."""

import glob
import os

from font_range import CP
from fontTools.ttLib import TTFont

NEED = {
    "–": 0x2013,
    "—": 0x2014,
    "‘": 0x2018,
    "’": 0x2019,
    "„": 0x201E,
    "“": 0x201C,
    "…": 0x2026,
    "№": 0x2116,
    "→": 0x2192,
    "−": 0x2212,
    "°": 0xB0,
    "·": 0xB7,
    "×": 0xD7,
    "€": 0x20AC,
    "nbsp": 0xA0,
    "nnbsp": 0x202F,
}


def main() -> None:
    for p in sorted(glob.glob("/o/*.woff2")):
        f = TTFont(p)
        cm = f.getBestCmap()
        m = [c for c in sorted(CP) if c not in cm and c >= 0x20 and not 0x7F <= c <= 0x9F]
        m = [c for c in m if not (0x2000 <= c <= 0x200F)]
        print(os.path.basename(p), "missing:", " ".join(f"U+{c:04X}" for c in m))
        print("   cyr 0400-045F missing:", [hex(c) for c in range(0x400, 0x460) if c not in cm])
        print("   need:", {k: (v in cm) for k, v in NEED.items()})
        # for Unbounded: digits widths equal?
        hm = f["hmtx"]
        print("   digit widths", sorted({hm[cm[ord(d)]][0] for d in "0123456789"}))


if __name__ == "__main__":
    main()
