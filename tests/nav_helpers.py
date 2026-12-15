"""The site menu after the grouping of F17 (spec 2026-12-14, 6.6): one place for its order.

`home`, then three groups: "Visit us", "Sky and Mars", "The society". The desktop links carry
`data-testid="nav-<key>"`, the mobile ones `nav-mobile-<key>`; the group `li` carries
`<prefix>group-<name>`.
"""

from __future__ import annotations

# group name -> (labels sr, labels en, link keys in order)
GROUPS: dict[str, tuple[str, str, list[str]]] = {
    "visit": ("Посетите нас", "Visit us", ["schedule", "prices", "events", "contact"]),
    "sky": ("Небо и Марс", "Sky and Mars", ["forecast", "sky", "mars"]),
    "society": ("Друштво", "The society", ["about", "telescopes", "blog"]),
}
NAV_KEYS = ["home"] + [key for _, _, keys in GROUPS.values() for key in keys]
NAV_IDS = [f"nav-{key}" for key in NAV_KEYS]
NAV_HREF = {
    "nav-home": "/{lang}/",
    "nav-schedule": "/{lang}/raspored/",
    "nav-prices": "/{lang}/cene/",
    "nav-events": "/{lang}/dogadjaji/",
    "nav-contact": "/{lang}/kontakt/",
    "nav-forecast": "/{lang}/prognoza/",
    "nav-sky": "/{lang}/nebo/",
    "nav-mars": "/{lang}/mars/",
    "nav-about": "/{lang}/o-drustvu/",
    "nav-telescopes": "/{lang}/teleskopi/",
    "nav-blog": "/{lang}/blog/",
}
