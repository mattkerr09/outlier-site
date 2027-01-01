"""Check the built pricing page in Chromium with all requests kept offline."""
from datetime import datetime, timezone
from functools import lru_cache
from importlib import import_module
import json
import mimetypes
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

import pytest

from apply_offer import render
from offer_source import SALES, at_ms, current
from sealed import launch_sealed
from test_help_pages_1120 import Page


ROOT = Path(__file__).resolve().parents[1]
BASE = "13553dfca05b54d9e7ad956a7729fc10dcb0e73f"
ORIGIN = "https://outlier.host"
PRICING = "pricing/index.html"
HREF = ORIGIN + "/buy/outlier?src=pricing-page"
BUY = f'a[href="{HREF}"]'
SALE_END = SALES[-1][1]
SALE_TIME = (SALES[-1][0] + SALE_END) // 2
DESKTOPS = {
    "Mac": ("MacIntel", "Macintosh; Intel Mac OS X 10_15_7"),
    "Windows": ("Win32", "Windows NT 10.0; Win64; x64"),
}


def test_built_buy_label_has_the_page_offer():
    doc = Page((ROOT / PRICING).read_text(encoding="utf-8")).root
    buy, = [link for link in doc.find("a") if link.attrs.get("href") == HREF]
    offer = current()
    suffix = offer.hero or f", {offer.once}"
    assert buy.text(visible=False).replace(" ,", ",") == "Buy Outlier Pro" + suffix


def test_offer_writer_switches_the_static_label():
    raw = (ROOT / PRICING).read_text(encoding="utf-8")
    for time in (SALE_END - 1, SALE_END):
        offer = at_ms(time)
        doc = Page(render(raw, offer, PRICING)).root
        buy, = [link for link in doc.find("a") if link.attrs.get("href") == HREF]
        suffix = offer.hero or f", {offer.once}"
        assert buy.text(visible=False).replace(" ,", ",") == "Buy Outlier Pro" + suffix


@lru_cache(maxsize=None)
def base_file(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


@pytest.fixture(scope="module")
def chromium():
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ""))
    # The Mac gate starts with a temporary HOME. Its browser cache still points
    # to the installed tools in the original account.
    if cache.is_absolute() and cache.parts[-3:] == ("Library", "Caches", "ms-playwright"):
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        packages = cache.parents[1] / "Python" / version / "lib/python/site-packages"
        if (packages / "playwright").is_dir():
            sys.path.append(str(packages))
    try:
        playwright = import_module("playwright.sync_api")
    except ModuleNotFoundError as error:
        pytest.fail(f"The pricing browser gate needs Python Playwright: {error}")

    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME")
    if chrome is None and cache.is_absolute():
        shells = cache.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")
        shell = max(shells, key=lambda p: int(p.parents[1].name.rsplit("-", 1)[1]), default=None)
        chrome = str(shell) if shell else None
    with playwright.sync_playwright() as driver, launch_sealed(driver.chromium, executable_path=chrome) as browser:
        yield browser


def serve(route, base):
    url = urlsplit(route.request.url)
    if (url.scheme, url.netloc, route.request.method) != ("https", "outlier.host", "GET"):
        return route.abort()
    path = url.path.lstrip("/")
    if path == "pricing/":
        path = PRICING
    elif not (path == "sale-bar.js" or path.startswith(("css/", "fonts/", "js/", "brand/"))
              or path in {"favicon.ico", "icon-192.png", "apple-touch-icon.png"}):
        return route.abort()
    if ".." in Path(path).parts or (not base and not (ROOT / path).is_file()):
        return route.abort()
    body = base_file(path) if base else (ROOT / path).read_bytes()
    return route.fulfill(content_type=mimetypes.guess_type(path)[0], body=body)


@pytest.fixture
def open_pricing(chromium):
    contexts = []

    def open_page(size, system="Mac", *, base=False, phone=False, fixed_time=True):
        width, height = size
        platform, agent = ("iPhone", "iPhone; CPU iPhone OS 17_0 like Mac OS X") if phone else DESKTOPS[system]
        context = chromium.new_context(
            offline=True, service_workers="block", is_mobile=phone, has_touch=phone,
            viewport={"width": width, "height": height}, timezone_id="America/Detroit",
            user_agent=f"Mozilla/5.0 ({agent}) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        )
        contexts.append(context)
        context.route("**/*", lambda route: serve(route, base))
        context.add_init_script(f"""Object.defineProperties(navigator, {{
            platform: {{get: () => {json.dumps(platform)}}},
            userAgentData: {{get: () => undefined}},
        }});""")
        page = context.new_page()
        if fixed_time:
            page.add_init_script(f"Date.now = () => {SALE_TIME};")
        else:
            page.clock.install(time=datetime.fromtimestamp(SALE_END / 1000 - 60, timezone.utc))
        page.goto(ORIGIN + "/pricing/", wait_until="load")
        page.evaluate("document.fonts.ready")
        return page

    yield open_page
    for context in contexts:
        context.close()


def assert_price_label(page, *, sale):
    box = page.locator('[data-pbox="answer"]')
    line = box.locator("[data-hero-sale]")
    once = box.locator(".pbox-price [data-pbox-regular]").inner_text()
    assert once.endswith(" once")
    if sale:
        assert line.is_visible()
        deal = line.inner_text().split(". Then ", 1)[0]
        assert deal.startswith(f"Only {once.removesuffix(' once')} until ")
        expected = "Buy Outlier Pro, " + deal[0].lower() + deal[1:]
    else:
        assert line.is_hidden()
        expected = f"Buy Outlier Pro, {once}"
    assert page.locator(BUY).inner_text() == expected


@pytest.mark.parametrize("system", DESKTOPS)
@pytest.mark.parametrize("size", [(1366, 650), (1366, 768), (1440, 900)])
def test_desktop_buy_is_wholly_in_view(open_pricing, system, size):
    page = open_pricing(size, system)
    buy = page.locator(BUY)
    assert buy.is_visible()
    rect = buy.bounding_box()
    assert rect and rect["y"] >= 0 and rect["y"] + rect["height"] <= 640, rect
    assert rect["x"] >= 0 and rect["x"] + rect["width"] <= size[0], rect
    assert_price_label(page, sale=True)
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    downloads = page.locator('[data-pbox="answer"] .pbox-dl').all_inner_texts()
    assert downloads[0] == f"Download for {system}"
    for item in page.locator('nav, .crumb, h1, [data-pbox="answer"] > p:not(.pbox-btns, .pbox-req)').all():
        before = item.bounding_box()
        assert before and before["y"] + before["height"] <= rect["y"]


def test_buy_label_switches_when_sale_ends_on_an_open_page(open_pricing):
    page = open_pricing((1366, 650), fixed_time=False)
    assert_price_label(page, sale=True)
    page.clock.fast_forward(61_000)
    assert_price_label(page, sale=False)


def test_phone_rectangles_match_base(open_pricing):
    def snapshot(base):
        page = open_pricing((390, 844), base=base, phone=True)
        assert page.locator('[data-pbox="answer"] .mac-only-note').is_visible()
        assert page.locator(BUY).inner_text() == "Buy Outlier Pro"
        assert page.evaluate("document.documentElement.scrollWidth === 390")
        return page.locator("nav, main, footer, .kc-sale").evaluate_all("""roots => roots.flatMap(root =>
            [root, ...root.querySelectorAll('*')].flatMap(node => {
                const { x, y, width, height } = node.getBoundingClientRect();
                return width && height ? [[node.tagName, x, y, width, height]] : [];
            }))""")

    assert snapshot(base=False) == snapshot(base=True)
