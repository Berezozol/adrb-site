"""Photograph and measure design/moon-month/*.html (run inside the web container):

    docker compose -f docker-compose.dev.yml exec -T web python design/moon-month/shoot.py

Writes PNGs to design/moon-month/shots/ and prints horizontal-overflow and tap-size checks.
"""

import functools
import http.server
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = "/app"
PORT = 8766
OUT = f"{ROOT}/design/moon-month/shots"


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None  # type: ignore[method-assign]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang, f in (("sr", "index.html"), ("en", "en.html")):
            for w, h in ((360, 800), (1280, 900)):
                for theme in ("light", "dark"):
                    ctx = b.new_context(viewport={"width": w, "height": h})
                    pg = ctx.new_page()
                    pg.goto(f"http://127.0.0.1:{PORT}/design/moon-month/{f}")
                    pg.evaluate(f"document.documentElement.setAttribute('data-theme','{theme}')")
                    pg.wait_for_timeout(300)
                    over = pg.evaluate(
                        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
                    )
                    small = pg.evaluate(
                        """() => [...document.querySelectorAll('button, a')]
                          .filter(e => !e.closest('.mock-banner') && e.offsetParent)
                          .map(e => [e, e.getBoundingClientRect()])
                          .filter(([e, r]) => r.height < 43.5 && getComputedStyle(e).display !== 'inline')
                          .map(([e, r]) => e.className + ' ' + Math.round(r.width) + 'x' + Math.round(r.height))"""
                    )
                    print(lang, w, theme, "overflow:", over, "small targets:", small)
                    pg.screenshot(path=f"{OUT}/{lang}-{w}-{theme}.png", full_page=True)
                    pg.locator("#moon-month").screenshot(path=f"{OUT}/block-{lang}-{w}-{theme}.png")
                    ctx.close()
        # keyboard: arrows move the selection, caption follows
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        pg.goto(f"http://127.0.0.1:{PORT}/design/moon-month/index.html")
        first = pg.locator('button[data-testid="moon-day"]').first
        first.focus()
        pg.keyboard.press("ArrowRight")
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(500)
        print(
            "selected date:",
            pg.locator('[data-testid="moon-month-big"]').first.get_attribute("data-date"),
        )
        print(
            "caption:",
            pg.locator('[data-testid="moon-month-caption"]')
            .first.inner_text()
            .replace("\n", " | "),
        )
        b.close()
    srv.shutdown()


main()
