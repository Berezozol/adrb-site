"""Show the locl SRB substitutions and tnum/lnum digit behaviour of the built woff2 files."""

import glob
import os
from typing import Any

from fontTools.ttLib import TTFont


def subs(g: Any, tag: str, script: str, lang: str | None) -> dict[str, str]:
    """Collect single substitutions of one feature for a script/language system."""
    sr = next(s for s in g.ScriptList.ScriptRecord if s.ScriptTag == script).Script
    found = [r.LangSys for r in sr.LangSysRecord if r.LangSysTag == lang]
    ls = found[0] if found else sr.DefaultLangSys
    out: dict[str, str] = {}
    for i in ls.FeatureIndex:
        fr = g.FeatureList.FeatureRecord[i]
        if fr.FeatureTag != tag:
            continue
        for li in fr.Feature.LookupListIndex:
            for st in g.LookupList.Lookup[li].SubTable:
                st = getattr(st, "ExtSubTable", st)
                if hasattr(st, "mapping"):
                    out.update(st.mapping)
    return out


def main() -> None:
    for p in sorted(glob.glob("/o/*.woff2")):
        f = TTFont(p)
        cm = f.getBestCmap()
        g = f["GSUB"].table
        hm = f["hmtx"]
        loc = subs(g, "locl", "cyrl", "SRB ")
        rev = {v: k for k, v in cm.items()}
        print(
            os.path.basename(p),
            "locl SRB:",
            {chr(rev[k]) if k in rev else k: v for k, v in loc.items()},
        )
        tags = [r.FeatureTag for r in g.FeatureList.FeatureRecord]
        if "tnum" in tags:
            tn = subs(g, "tnum", "DFLT", None) or subs(g, "tnum", "latn", None)
            w = {hm[tn.get(cm[ord(d)], cm[ord(d)])][0] for d in "0123456789"}
            print("   tnum digit widths", sorted(w))
        if "lnum" in tags:
            ln = subs(g, "lnum", "latn", None)
            print("   lnum maps digits:", all(cm[ord(d)] in ln for d in "0123456789"))


if __name__ == "__main__":
    main()
