"""Measure and photograph the mock-up design/critique-2026-12-15/home.html.

Run inside the web container:

    docker compose -f docker-compose.dev.yml exec -T web \\
        python design/critique-2026-12-15/shoot.py measure|shots|full

The mock-up is Serbian only. For sr-latn and en the first-screen strings (h1, answer card,
nearest link) are copied from the running dev site (inside the container:
http://127.0.0.1:8000) so the measurements use the real texts, not guesses.
Nothing is written outside design/critique-2026-12-15/shots/.
"""

import functools
import http.server
import json
import os
import sys
import threading
from typing import Any

from playwright.sync_api import Page, sync_playwright

ROOT = "/app"
PORT = 8765
LIVE = "http://127.0.0.1:8000"
MOCK = f"http://127.0.0.1:{PORT}/design/" + os.environ.get(
    "MOCKFILE", "critique-2026-12-15/home.html"
)
SHOTS = f"{ROOT}/design/critique-2026-12-15/shots"
NOTES = {
    "sr": "Прогноза за петак стиже у среду, 16. децембра.",
    "sr-latn": "Prognoza za petak stiže u sredu, 16. decembra.",
    "en": "The forecast for Friday arrives on Wednesday, 16 December.",
}
LANGS = {"sr": "sr", "sr-latn": "sr-latn", "en": "en"}


ALLOWED = ("/design/", "/static/fonts/")  # nothing else under ROOT is served (no .env)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def translate_path(self, path: str) -> str:
        url = path.split("?", 1)[0]
        if not url.startswith(ALLOWED) or ".." in url:
            return os.path.join(ROOT, "does-not-exist")
        return super().translate_path(path)


def serve() -> http.server.ThreadingHTTPServer:
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# What to copy from the live page into the mock (key, selector -> innerHTML), per language.
COPY = [
    ("h1", "#hero-title"),
    ("lead", ".home-hero .lead"),
    ("today", "[data-testid=visit-today] span"),
    ("facts", ".facts"),
    ("sub", ".answer .sub"),
    ("call", "[data-testid=visit-call]"),
    ("dirs", "[data-testid=visit-directions]"),
    ("nearest", ".nearest-text"),
    ("verdict", "[data-testid=visit-verdict]"),
    ("brand", "[data-testid=brand-name]"),
    ("since", ".brand .since"),
]


def live_strings(page: Page, lang: str) -> dict[str, str]:
    page.goto(f"{LIVE}/{lang}/")
    out: dict[str, str] = {}
    for key, sel in COPY:
        el = page.query_selector(sel)
        out[key] = el.inner_html() if el else ""
    return out


APPLY = """
(t) => {
  const q = (s) => document.querySelector(s);
  q('#hero-title').innerHTML = t.h1;
  q('.home-hero .lead').innerHTML = t.lead;
  q('[data-testid=visit-today] span').innerHTML = t.today;
  q('.facts').innerHTML = t.facts;
  q('.answer .sub').innerHTML = t.sub;
  q('[data-testid=visit-call]').innerHTML = t.call;
  q('[data-testid=visit-directions]').innerHTML = t.dirs;
  q('.nearest-text').innerHTML = t.nearest;
  const e = q('[data-testid=hero-eyebrow]');
  if (e) e.innerHTML = t.brand + ' · ' + t.since;
  const v = q('[data-testid=visit-verdict]');
  if (t.variant === 'old') { v.removeAttribute('data-fs'); v.outerHTML = t.verdict; }
  if (t.variant === 'short') {
    v.removeAttribute('data-fs');
    v.innerHTML = '<span class="when-sub">' + t.note + '</span>';
  }
  document.documentElement.lang = t.lang;
}
"""

MEASURE = """
() => {
  const r = (s) => {
    const els = [...document.querySelectorAll(s)];
    return els.map(e => {
      const b = e.getBoundingClientRect();
      return {
        top: Math.round(b.top + scrollY), bottom: Math.round(b.bottom + scrollY),
        left: Math.round(b.left), right: Math.round(b.right), h: Math.round(b.height),
      };
    });
  };
  const lines = () => {
    const e = document.querySelector('[data-testid=hero-eyebrow]');
    if (!e) return 0;
    const g = document.createRange();
    g.selectNodeContents(e);
    return new Set([...g.getClientRects()].map(x => Math.round(x.top))).size;
  };
  const hdr = document.querySelector('.site-header').getBoundingClientRect();
  return {
    header_bottom: Math.round(hdr.bottom),
    eyebrow: r('[data-testid=hero-eyebrow]')[0],
    eyebrow_lines: lines(),
    h1: r('#hero-title')[0],
    place: r('[data-testid=visit-fact-place]'),
    call: r('[data-testid=visit-call]')[0],
    nearest: r('[data-testid=visit-nearest]')[0],
    motion: r('[data-testid=motion-toggle]')[0],
    doc_h: document.documentElement.scrollHeight,
    overflow_x: document.documentElement.scrollWidth > innerWidth,
  };
}
"""


def measure() -> None:
    results: dict[str, Any] = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 360, "height": 800})
        live = ctx.new_page()
        strings = {lang: live_strings(live, lang) for lang in LANGS}
        for lang in LANGS:
            for theme in ("light", "dark"):
                for variant in ("new", "badge", "short", "old"):
                    page = ctx.new_page()
                    forecast = "pending" if variant == "new" else "ok"
                    page.goto(f"{MOCK}?theme={theme}&bare=1&forecast={forecast}")
                    page.evaluate("document.fonts.ready")
                    t = dict(strings[lang], variant=variant, lang=lang, note=NOTES[lang])
                    page.evaluate(APPLY, t)
                    page.wait_for_timeout(150)
                    results[f"{lang}/{theme}/{variant}"] = page.evaluate(MEASURE)
                    page.close()
        b.close()
    print(json.dumps(results, ensure_ascii=False, indent=1))


def shots() -> None:
    jobs = []
    for lang in ("sr", "en"):
        for theme in ("light", "dark"):
            jobs.append((lang, theme, 360, 800))
            jobs.append((lang, theme, 1280, 800))
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx0 = b.new_context(viewport={"width": 360, "height": 800})
        live = ctx0.new_page()
        strings = {lang: live_strings(live, lang) for lang in LANGS}
        for lang, theme, w, h in jobs:
            ctx = b.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            page.goto(f"{MOCK}?theme={theme}&bare=1&forecast=pending")
            page.evaluate("document.fonts.ready")
            if lang != "sr":
                page.evaluate(APPLY, dict(strings[lang], variant="new", lang=lang))
            page.wait_for_timeout(200)
            page.screenshot(path=f"{SHOTS}/first-{w}-{lang}-{theme}.png")
            ctx.close()
        b.close()


def full() -> None:
    """Full-page shots (pending forecast) and the open menu on 360."""
    with sync_playwright() as p:
        b = p.chromium.launch()
        for theme in ("light", "dark"):
            for w in (360, 1280):
                ctx = b.new_context(viewport={"width": w, "height": 800})
                page = ctx.new_page()
                page.goto(f"{MOCK}?theme={theme}&bare=1&forecast=pending")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(200)
                page.screenshot(path=f"{SHOTS}/full-{w}-{theme}.png", full_page=True)
                ctx.close()
        ctx = b.new_context(viewport={"width": 360, "height": 800})
        page = ctx.new_page()
        page.goto(f"{MOCK}?theme=light&bare=1&menu=open")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(200)
        page.screenshot(path=f"{SHOTS}/menu-360-open.png")
        b.close()


if __name__ == "__main__":
    serve()
    {"measure": measure, "shots": shots, "full": full}[sys.argv[1]]()
