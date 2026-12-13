"""Contrast table for AC-28 (design/README.md): text on translucent panels over the sky."""

RGB = tuple[float, ...]


def rgb(h: str) -> RGB:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def L(c: RGB) -> float:
    r, g, b = (lin(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def cr(a: RGB, b: RGB) -> float:
    la, lb = L(a), L(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def over(top: RGB, a: float, bot: RGB) -> RGB:
    return tuple(a * t + (1 - a) * b for t, b in zip(top, bot, strict=True))


def hexrgb(c: RGB) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(round(x) for x in c))


DARK = dict(
    bg="#221A1C",
    surface="#2E2326",
    s2="#3A2D31",
    text="#F7ECDD",
    muted="#D0BFAE",
    pri="#A7D6B4",
    hero="#36232C",
    onhero="#F7ECDD",
    heromuted="#D9C7B6",
    ok="#8FD9A8",
    maybe="#F4BC6A",
    no="#FFA39A",
    act="#F2A65E",
    date="#F2B88C",
)
D = {k: rgb(v) for k, v in DARK.items()}
W: RGB = (255, 255, 255)
SKY = rgb("#0D0A12")
LEAD = rgb("#E6DCC4")
ONLIGHT = rgb("#FBF4E6")
panels = [
    ("header", 0.93, "bg", ["text", "muted", "pri"]),
    ("block (section.block)", 0.90, "bg", ["text", "muted", "pri", "ok", "maybe", "no", "date"]),
    ("band-hero", 0.92, "hero", ["onhero", "heromuted", "pri"]),
    ("band-s2", 0.93, "s2", ["text", "muted", "pri", "date"]),
    ("footer", 0.94, "hero", ["onhero", "heromuted", "pri"]),
]


def main() -> None:
    print("DARK panels: worst = panel alpha over white pixel; typical = over #0D0A12")
    for n, a, p, fgs in panels:
        bw = over(D[p], a, W)
        bt = over(D[p], a, SKY)
        print(f"{n} a={a} bg_worst={hexrgb(bw)}")
        for f in fgs:
            worst, typical, solid = cr(D[f], bw), cr(D[f], bt), cr(D[f], D[p])
            print(f"   {f:10s} worst {worst:5.2f}  typical {typical:5.2f}  solid {solid:5.2f}")
    # needed alpha for 5.8 worst: min over fgs
    print("min alpha for >=5.8 worst-case per panel")
    for n, _a, p, fgs in panels:
        for al in [x / 100 for x in range(50, 101)]:
            bw = over(D[p], al, W)
            if all(cr(D[f], bw) >= 5.8 for f in fgs):
                print("  ", n, al)
                break
        else:
            print("  ", n, "never")
    # hero dark: overlay rgba(10,7,12,.62->.34) over canvas white pixel / base
    ov: RGB = (10, 7, 12)
    print("DARK hero overlay over canvas")
    for a in (0.62, 0.34):
        for nm, base in (
            ("white px", W),
            ("base #171017", rgb("#171017")),
            ("top #06060B", rgb("#06060B")),
        ):
            b = over(ov, a, base)
            print(
                f"  overlay {a} over {nm}: onhero {cr(D['onhero'], b):5.2f} "
                f"lead(#E6DCC4) {cr(LEAD, b):5.2f} muted {cr(D['heromuted'], b):5.2f}"
            )
    for al in [x / 100 for x in range(34, 100)]:
        b = over(ov, al, W)
        if cr(LEAD, b) >= 5.8:
            print("  overlay alpha for lead>=5.8 vs white:", al)
            break
    # light hero
    print("LIGHT hero gradient (on-hero #FBF4E6, lead #E6DCC4, hero-muted #E3D9C0)")
    for nm, g in (
        ("top #070D0B", rgb("#070D0B")),
        ("mid #0D1E17", rgb("#0D1E17")),
        ("bottom #173626", rgb("#173626")),
    ):
        hz = over((205, 210, 220), 0.15, g)
        print(
            f"  {nm}: on-hero {cr(ONLIGHT, g):5.2f} lead {cr(LEAD, g):5.2f} | "
            f"with haze 15%: on-hero {cr(ONLIGHT, hz):5.2f} lead {cr(LEAD, hz):5.2f}"
        )
    print("star px (white) vs light text: ", f"{cr(ONLIGHT, W):.2f}")
    print("overlay .74 over white:")
    b = over(ov, 0.74, W)
    print(
        f" onhero {cr(D['onhero'], b):.2f} lead {cr(LEAD, b):.2f} "
        f"heromuted {cr(D['heromuted'], b):.2f}"
    )
    b = over(ov, 0.74, rgb("#171017"))
    print(f" over base: onhero {cr(D['onhero'], b):.2f}")


if __name__ == "__main__":
    main()
