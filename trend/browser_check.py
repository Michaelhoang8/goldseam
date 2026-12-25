"""Plays the page like a person would, on a computer and on a phone.

python -m http.server 8000 -d site &
python trend/browser_check.py http://localhost:8000/trend.html
FILM=docs/media/trend.webp python trend/browser_check.py http://localhost:8000/trend.html
"""

import io
import os
import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1]


def look(page, width):
    wrong = []
    page.on("pageerror", lambda e: wrong.append(str(e)))
    page.goto(url)
    for i in range(12):
        assert page.locator("#cal .cell").count() == 35 and page.locator("#cal .ask").count() == 7
        page.click("#more" if i % 2 else "#less")
        assert page.locator("#cal .new").count() == 7 and page.locator("#says li").count() == 5
        page.click("#next")
    assert page.inner_text("#score").startswith("Out of 12")
    page.click("#sample")
    assert "Up 38%" in page.inner_text("#mineSays")
    page.fill("#mine", "\n".join(f"2026-01-{d:02d}\t{40 if d % 7 in (3, 4) else 100}" for d in range(5, 32)))
    assert "level" in page.inner_text("#mineSays") and "Saturdays and Sundays usually run quiet" in page.inner_text("#mineSays")
    page.fill("#mine", "hello")
    assert "can't find" in page.inner_text("#mineSays")
    for land in page.eval_on_selector_all("#land option", "o => o.map(x => x.value)"):
        page.select_option("#land", land)
        assert land.split()[-1] in page.inner_text("#weekSays")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert not wrong, wrong


def film(browser, path):
    from PIL import Image

    frames, page = [], browser.new_page(viewport={"width": 1240, "height": 820})

    def shoot(n, wait=60):
        for _ in range(n):
            frames.append(Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=92))).convert("RGB").resize((940, 622)))
            page.wait_for_timeout(wait)

    def slide(to, n=8):
        start = page.evaluate("scrollY")
        for k in range(1, n + 1):
            page.evaluate(f"scrollTo(0, {start + (to - start) * k / n})")
            shoot(1)

    page.goto(url)
    shoot(16, 20)
    slide(page.evaluate("document.querySelector('.game').getBoundingClientRect().top + scrollY - 60"))
    for b in ("#more", "#less", "#more"):
        shoot(5)
        page.click(b)
        shoot(10)
        page.click("#next")
    slide(page.evaluate("document.querySelector('section').offsetTop + document.querySelector('main').offsetTop - 30"))
    shoot(1)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[130] * (len(frames) - 1) + [2600], loop=0, quality=60, method=5)
    print(path, os.path.getsize(path) // 1024, "KB", len(frames), "frames")


with sync_playwright() as p:
    browser = p.chromium.launch()
    for width, height in ((1280, 900), (390, 844)):
        look(browser.new_page(viewport={"width": width, "height": height}), width)
        print(f"{width} wide: fine")
    if os.environ.get("FILM"):
        film(browser, os.environ["FILM"])
    browser.close()
