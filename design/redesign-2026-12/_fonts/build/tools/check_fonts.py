"""Report size, sha256, name, axes, GSUB features and coverage of the built woff2 files."""

import glob
import hashlib
import os
from pathlib import Path

from font_range import CP
from fontTools.ttLib import TTFont


def main() -> None:
    tot = 0
    for p in sorted(glob.glob("/o/*.woff2")):
        b = Path(p).read_bytes()
        tot += len(b)
        f = TTFont(p)
        cm = f.getBestCmap()
        miss = [
            hex(c)
            for c in sorted(CP)
            if c not in cm and not (0xD800 <= c <= 0xDFFF) and c >= 0x20 and not (0x7F <= c <= 0x9F)
        ]
        nm = f["name"]
        ver = nm.getDebugName(5)
        full = nm.getDebugName(4)
        gs = f["GSUB"].table
        feats = sorted({fr.FeatureTag for fr in gs.FeatureList.FeatureRecord})
        langs = [
            (sr.ScriptTag, [lr.LangSysTag for lr in sr.Script.LangSysRecord])
            for sr in gs.ScriptList.ScriptRecord
        ]
        fv = "fvar" in f and [(a.axisTag, a.minValue, a.maxValue) for a in f["fvar"].axes]
        print(os.path.basename(p), len(b), hashlib.sha256(b).hexdigest())
        print("  full:", full, "| ver:", ver, "| glyphs", len(f.getGlyphOrder()), "| fvar", fv)
        print("  missing in range (>=U+20, excl C1):", len(miss), miss[:20])
        print("  features:", feats)
        print("  scripts/langs:", langs)
        print("  OS/2 wght", f["OS/2"].usWeightClass)
    print("TOTAL", tot)


if __name__ == "__main__":
    main()
