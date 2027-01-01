"""Offline pricing checks. Set PHONE_BASE for the phone comparison and
optionally BUY_SHOTS for matching Mac viewport images of both revisions.
"""
from dataclasses import replace
from datetime import datetime, timezone
from functools import lru_cache
from importlib import import_module
import json
import mimetypes
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

import pytest

from apply_offer import render
from offer_source import SALES, at_ms, current
from sealed import launch_sealed
from test_help_pages_1120 import Page
from test_tap_safety_1216 import headless_chrome


ROOT = Path(__file__).resolve().parents[1]
PHONE_BASE = os.environ.get("PHONE_BASE")
BUY_SHOTS = os.environ.get("BUY_SHOTS")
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


def test_offer_writer_updates_home_terms_and_pricing_together():
    # Change both amounts and cross a month boundary so stale built text cannot pass.
    offer = replace(at_ms(SALE_TIME), price="$12.34", until="until April 30",
                    valid="2027-04-30", then="$45")
    home = render((ROOT / "index.html").read_text(), offer, "index.html")
    pricing = render((ROOT / PRICING).read_text(), offer, PRICING)
    assert '.hero-terms::before{content:"Free to download. Pro: pay once, $45 from May 1. "}' in home
    assert '<p data-hero-sale>Only $12.34 until April 30. Then $45.</p>' in pricing
    assert 'Buy Outlier Pro<span data-pricing-buy-offer>, only $12.34 until April 30</span></a>' in pricing


@lru_cache(maxsize=1)
def base_commit():
    if not PHONE_BASE:
        pytest.fail("Set PHONE_BASE to a readable commit for before/after comparisons")
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{PHONE_BASE}^{{commit}}"],
        cwd=ROOT, text=True,
    ).strip()


@lru_cache(maxsize=None)
def base_file(path):
    return subprocess.check_output(["git", "cat-file", "blob", f"{base_commit()}:{path}"], cwd=ROOT)


@pytest.fixture(scope="module")
def chromium():
    # CI runs the page tests without installing browsers. The local gate requires both.
    missing = pytest.skip if os.environ.get("CI") else pytest.fail
    chrome = headless_chrome()
    try:
        playwright = import_module("playwright.sync_api")
    except ModuleNotFoundError as error:
        if error.name not in {"playwright", "playwright.sync_api"}:
            raise
        missing(f"The pricing browser gate needs Python Playwright: {error}")
    if not chrome:
        missing("The pricing browser gate needs Chrome Headless Shell")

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
        if base:
            base_file(PRICING)  # Fail here on a missing revision or page, outside the route handler.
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
    if system == "Mac" and BUY_SHOTS:
        folder = Path(BUY_SHOTS)
        folder.mkdir(parents=True, exist_ok=True)
        before = open_pricing(size, system, base=True)
        for stage, view in (("before", before), ("after", page)):
            view.screenshot(path=folder / f"{stage}-{size[0]}x{size[1]}.png", full_page=False)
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


def phone_rectangles(page):
    assert page.locator('[data-pbox="answer"] .mac-only-note').is_visible()
    assert page.locator(BUY).inner_text() == "Buy Outlier Pro"
    assert page.evaluate("document.documentElement.scrollWidth === 390")
    return page.locator("nav, main, footer, .kc-sale").evaluate_all("""roots => roots.flatMap(root =>
        [root, ...root.querySelectorAll('*')].flatMap(node => {
            const { x, y, width, height } = node.getBoundingClientRect();
            return width && height ? [[node.tagName, x, y, width, height]] : [];
        }))""")


if PHONE_BASE is not None:
    def test_phone_rectangles_match_base(open_pricing):
        before = phone_rectangles(open_pricing((390, 844), base=True, phone=True))
        assert phone_rectangles(open_pricing((390, 844), phone=True)) == before
