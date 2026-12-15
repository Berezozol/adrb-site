"""Photograph and measure design/moon-month/*.html (run inside the web container):

    docker compose -f docker-compose.dev.yml exec -T web \\
        python design/moon-month/shoot_moon_month.py

Writes PNGs to design/moon-month/shots/ and prints overflow and tap-size checks.
"""

import functools
import http.server
import os
import threading
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = "/app"
PORT = 8766
OUT = f"{ROOT}/design/moon-month/shots"

OVERFLOW_JS = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
SMALL_JS = """() => [...document.querySelectorAll('button, a')]
  .filter(e => !e.closest('.mock-banner') && e.offsetParent)
  .map(e => [e, e.getBoundingClientRect()])
  .filter(([e, r]) => r.height < 43.5 && getComputedStyle(e).display !== 'inline')
  .map(([e, r]) => e.className + ' ' + Math.round(r.width) + 'x' + Math.round(r.height))"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return None


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    handler = functools.partial(QuietHandler, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/design/moon-month"
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang, f in (("sr", "index.html"), ("en", "en.html")):
            for w, h in ((360, 800), (1280, 900)):
                for theme in ("light", "dark"):
                    ctx = b.new_context(viewport={"width": w, "height": h})
                    pg = ctx.new_page()
                    pg.goto(f"{base}/{f}")
                    pg.evaluate(f"document.documentElement.setAttribute('data-theme','{theme}')")
                    pg.wait_for_timeout(300)
                    over = pg.evaluate(OVERFLOW_JS)
                    small = pg.evaluate(SMALL_JS)
                    print(lang, w, theme, "overflow:", over, "small targets:", small)
                    pg.screenshot(path=f"{OUT}/{lang}-{w}-{theme}.png", full_page=True)
                    pg.locator("#moon-month").screenshot(path=f"{OUT}/block-{lang}-{w}-{theme}.png")
                    ctx.close()
        # keyboard: arrows move the selection, the caption follows
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        pg.goto(f"{base}/index.html")
        pg.locator('button[data-testid="moon-day"]').first.focus()
        pg.keyboard.press("ArrowRight")
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(500)
        big = pg.locator('[data-testid="moon-month-big"]').first
        print("selected date:", big.get_attribute("data-date"))
        caption = pg.locator('[data-testid="moon-month-caption"]').first
        print("caption:", caption.inner_text().replace("\n", " | "))
        b.close()
    srv.shutdown()


main()
