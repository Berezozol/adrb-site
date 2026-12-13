"""The project's unicode-range, shared by the build and the check scripts."""

UR = (
    "U+0000-017F,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0300-0301,"
    "U+0400-045F,U+0490-0491,U+2000-206F,U+20AC,U+2116,U+2122,U+2190-2193,U+2212,"
    "U+2215,U+2248,U+2260,U+2264-2265,U+FEFF,U+FFFD"
)


def cps() -> set[int]:
    """Expand the unicode-range string into a set of code points."""
    s: set[int] = set()
    for p in UR.split(","):
        a, _, b = p[2:].partition("-")
        s.update(range(int(a, 16), int(b or a, 16) + 1))
    return s


CP = cps()
