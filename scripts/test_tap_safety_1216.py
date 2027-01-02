"""Offline real clicks, late scripts, and hit tests. No checkout or installer is fetched."""
from pathlib import Path
from urllib.parse import urlsplit
import mimetypes
import os
import re
import shutil
import sys

import pytest

from sealed import launch_sealed      # an exact copy of ops/kit/sealed-buy (M-125): the browser has no route to the internet
from offer_source import STANDARD
from windows_switch import render as render_windows

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = (320, 375, 390, 430)
BUY = '[data-buy="hero"]'
# Since b5430c4fa (2026-12-21) a phone sees Buy first and an email-the-link button; the top Download is hidden there on purpose
# (index.html, "A phone or an iPad cannot install the Mac app"). The first Download a phone shows is the one in the hardware section.
TOP_MAC = '.hero-top-cta a[href*="/dl/"]'
MAC = 'a[href*="/dl/"][href*="src=home-hardware"]'
# MISTAKES.md M-014 and M-043, CEO 2026-12-21. test_first_tap_1221.py
# reproduced a cancelled first tap and zero navigations on 08cd1cccc.
# The CEO extended the fix to the home page the same day: the first tap goes to checkout on
# every page. A Buy link gets its own note on load only where no Download note says the same thing.


def shown(page, path="/"):
    """The Buy notes rendered on load, each counted once."""
    return [["Buy note shown", {"platform": "iPhone", "page": path}]] * page.locator('.mac-buy-note').count()


# Reproduce the hub's capture-time stamp, even if a later handler cancels.
STAMP = """document.addEventListener('click', e => {
  const a = e.target.closest('a[href]');
  if (!a || !e.isTrusted) return;
  const u = new URL(a.href);
  u.searchParams.set('ct', '1');
  a.href = u.href;
}, true);"""


def headless_chrome():
    # The gate isolates HOME but points PLAYWRIGHT_BROWSERS_PATH at the installed
    # cache. On Mac the Python binding can also live under the original Library.
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", Path.home() / "Library/Caches/ms-playwright"))
    if cache.is_absolute() and cache.parts[-3:] == ("Library", "Caches", "ms-playwright"):
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        packages = cache.parents[1] / "Python" / version / "lib/python/site-packages"
        if (packages / "playwright").is_dir() and str(packages) not in sys.path:
            sys.path.append(str(packages))
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if chrome or not cache.is_absolute():
        return chrome
    shells = cache.glob("chromium_headless_shell-*/*/chrome-headless-shell")
    shell = max(shells, key=lambda p: int(p.parents[1].name.rsplit("-", 1)[1]), default=None)
    return str(shell) if shell else None


@pytest.fixture(scope="module")
def browser():
    chrome = headless_chrome()
    pw = pytest.importorskip("playwright.sync_api")
    if not chrome:
        pytest.skip("Chrome Headless Shell unavailable")
    with pw.sync_playwright() as driver:
        # A plain start first. Single-process mode is Chromium's unsupported mode: on this Mac it died with EXC_BREAKPOINT and put a crash
        # box on the screen (chrome-headless-shell, 2026-12-17). It stays only as the fallback for a runner whose restrictions stop a
        # plain start from producing any output at all.
        try:
            b = launch_sealed(driver.chromium, executable_path=chrome)
        except pw.Error:      # the browser didn't start; a seal that isn't proved (RuntimeError) stops here
            b = launch_sealed(driver.chromium, executable_path=chrome, args=[
                "--single-process", "--in-process-gpu", "--disable-gpu", "--mute-audio",
                "--disable-background-networking"])
        context = b.new_context(offline=True, service_workers="block", has_touch=True, is_mobile=True,
                                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)")
        yield context
        b.close()


@pytest.fixture
def load(browser):
    yield from opener(browser)


COMPUTERS = {
    "Mac": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15", "MacIntel"),
    "Windows": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "Win32"),
}


# f5878aa8a (Matthew, 2026-12-27: "every app with Windows must say so beside the Mac button"): the first screen of a computer
# offers both files, each by its name. Until then a PC saw one button, the Mac one with its address changed.
OWN = {"Mac": '.hero-top-cta .hero-download', "Windows": '.hero-top-cta .installer.win'}


def visitor(browser, system, touch=False):
    """Someone at a computer: a mouse, or a finger for a Windows tablet."""
    agent, platform = COMPUTERS[system]
    context = browser.browser.new_context(offline=True, service_workers="block", has_touch=touch, is_mobile=touch, user_agent=agent)
    context.add_init_script("""for (const [k, v] of Object.entries({platform: '%s', userAgentData: undefined, maxTouchPoints: %d}))
        Object.defineProperty(navigator, k, {get: () => v});""" % (platform, 5 if touch else 0))
    return context


@pytest.fixture(params=["Mac", "Windows"])
def computer(browser, request):
    context = visitor(browser, request.param)
    for open_page in opener(context):
        yield request.param, open_page
    context.close()


def opener(browser, start="2026-12-30T15:20:00Z"):
    page = browser.new_page()
    page.set_default_timeout(4000)
    nav = []
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""Date.now = () => Date.parse('%s');
        window.events = [];
        window.plausible = (name, opts) => events.push([name, opts?.props]);
        window.shares = [];
        Object.defineProperty(navigator, 'share', {value: async data => { shares.push(data) }});""" % start)

    def open_page(path="/", width=375, dismissed=False, delay=False, helper=True, tapjs=True, init="", html=None):
        def route(r):
            u = urlsplit(r.request.url)
            if r.request.is_navigation_request() and u.path.startswith(("/dl/", "/buy/")):
                nav.append(u.path)
                return r.fulfill(status=204, body="")
            if u.hostname == "kerr-affiliate-hub.kerrco.workers.dev" and u.path == "/snippet.js":
                return r.fulfill(content_type="text/javascript", body=STAMP)
            if u.hostname != "outlier.host":
                return r.abort()
            if u.path == path:
                if html is not None:
                    return r.fulfill(content_type="text/html", body=html)
                return r.fulfill(content_type="text/html", body=(ROOT / path.strip("/") / "index.html").read_bytes())
            if not helper and u.path == "/js/mac-only.js":
                return r.abort()
            if not tapjs and u.path == "/js/tap-safety.js":
                return r.abort()
            if delay and u.path == "/sale-bar.js":
                return r.abort()
            asset = ROOT / u.path.lstrip("/")
            if asset.suffix in (".woff2", ".css", ".js") and asset.is_file():
                return r.fulfill(content_type=mimetypes.guess_type(u.path)[0], body=asset.read_bytes())
            return r.abort()

        page.route("**/*", route)
        if init:
            page.add_init_script(init)
        page.set_viewport_size({"width": width, "height": 667})
        page.add_init_script(f"""localStorage.clear(); sessionStorage.clear();
            if ({int(dismissed)}) sessionStorage.setItem('kc-sale-hidden-New Year sale $16.99','1');""")
        page.goto("https://outlier.host" + path + "?utm_source=google")
        page.evaluate("document.fonts.ready")
        return page, nav

    yield open_page
    page.close()
    assert not errors


def result(p):
    p.wait_for_timeout(60)
    return p.evaluate("""[events, localStorage.getItem('outlier_offer'),
        document.querySelectorAll('a[href*="ct=1"]').length, shares.length]""")


@pytest.mark.parametrize("selector", [BUY, MAC, "[data-windows-download]"])
@pytest.mark.parametrize("cancel", ["late", "pointercancel", "touchcancel", "untrusted"])
def test_cancelled(load, selector, cancel):
    p, nav = load()
    link = p.locator(selector).first
    if cancel == "untrusted":
        # Let the offline 204 catch any native navigation independently of the recorder.
        link.evaluate("n => n.click()")
    else:
        if cancel == "late":
            p.evaluate("window.addEventListener('click', e => e.preventDefault())")
        else:
            p.evaluate("""type => document.addEventListener('pointerdown', e =>
                e.target.dispatchEvent(new Event(type, {bubbles:true})), {once:true})""", cancel)
        link.tap()
    # A cancelled tap must record no Buy, store no offer and go nowhere.
    assert result(p) == [shown(p), None, 0, 0]
    if cancel != "untrusted":
        assert nav == []


@pytest.mark.parametrize("selector", [BUY, MAC, "[data-windows-download]"])
def test_completed_once(load, selector):
    p, nav = load()
    link = p.locator(selector).first
    placement = link.evaluate("n => n.dataset.buy || n.closest('[id]').id")
    link.tap()
    events, stored, stamps, shares = result(p)
    want = [["Buy Click" if selector == BUY else "Download", {"placement": placement}]]
    if selector == MAC:
        want.append(["Download non-Mac", {"platform": "iPhone", "page": "/"}])
    assert events == shown(p) + want
    assert bool(stored) == (selector == BUY)
    assert stamps == shares == 0
    assert nav == ["/buy/outlier" if selector == BUY else "/dl/outlier"]


MAC_VISITOR = """for (const [k, v] of Object.entries({userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
    platform: 'MacIntel', userAgentData: undefined, maxTouchPoints: 0})) Object.defineProperty(navigator, k, {get: () => v});"""


def test_a_mac_visitor_never_sees_the_note(load):
    p, nav = load(init=MAC_VISITOR)
    p.locator(BUY).click()
    events = result(p)[0]  # waits for the navigation request too
    assert p.locator(".mac-buy-note").count() == 0
    assert nav == ["/buy/outlier"]
    assert [e[0] for e in events] == ["Buy Click"]


def test_top_download_on_a_computer(computer):
    """The first button a Mac or Windows visitor sees gives them their own file, once, and is counted once."""
    system, load = computer
    p, nav = load(width=1280)
    top = p.locator(OWN[system])
    assert all(p.locator(button).is_visible() for button in OWN.values())
    place, kind = ("home-top", ".dmg") if system == "Mac" else ("home-top-windows", ".exe")
    assert top.evaluate("n => { const q = new URL(n.href).searchParams; return [q.get('src'), q.get('to').slice(-4)]; }") == [place, kind]
    assert top.inner_text().startswith("Download for " + system)
    top.click()
    events, stored, stamps, shares = result(p)
    assert [e for e in events if e[0].startswith("Download")] == [["Download", {"placement": "main"}]]
    assert not any(e[0] == "Buy Click" for e in events)
    assert nav == ["/dl/outlier"]
    assert not stored and stamps == shares == 0


@pytest.mark.parametrize("width", [390, 1280])
def test_funding_goal_is_visible_under_the_price(load, width):
    p, _ = load(width=width)
    purchase = p.locator("#pricing .purchase")
    funding = purchase.get_by_text("Every purchase funds the next update. Our goal: frontier-level AI on your own computer.", exact=True)
    price = purchase.locator(".offer:visible, .price:visible")
    assert funding.is_visible()
    assert funding.evaluate("n => getComputedStyle(n).fontSize") == "15px"
    assert funding.bounding_box()["y"] >= price.bounding_box()["y"] + price.bounding_box()["height"]


@pytest.mark.parametrize("section,source", [("models", "models"), ("compare", "compare"),
                                            ("features", "pricing"), ("benchmarks", "benchmarks")])
def test_windows_section_download_is_visible_and_counted(browser, section, source):
    context = visitor(browser, "Windows")
    for open_page in opener(context):
        p, nav = open_page(width=1280)
        p.evaluate("section => { location.hash = section; }", section)
        download = p.locator("#bottom .installer:visible")
        assert download.count() == 1
        assert download.inner_text() == "Download for Windows"
        assert download.evaluate("n => { const q = new URL(n.href).searchParams; return [q.get('src'), q.get('to').slice(-4)]; }") == [f"home-{source}-windows", ".exe"]
        download.click()
        assert result(p)[0] == [["Download", {"placement": source}]]
        assert nav == ["/dl/outlier"]
    context.close()


@pytest.mark.parametrize("selector", [".hero-top-cta .win", "#bottom .actions .win"])
def test_switched_off_windows_button_opens_the_windows_followup(browser, selector):
    html = render_windows((ROOT / "index.html").read_text(), "index.html", None)
    context = visitor(browser, "Windows")
    for open_page in opener(context):
        p, nav = open_page(width=1280, html=html)
        p.locator(selector).click()
        assert urlsplit(p.url).fragment == "windows-download"
        destination = p.locator("#windows-download")
        destination.get_by_role("link", name="Send me the link").wait_for(state="visible")   # shown on hashchange, which comes a moment after the click
        assert not destination.locator('a[href*=".dmg"]').is_visible()
        assert nav == []
    context.close()


def test_the_version_and_the_price_card_are_the_visitors_own(computer):
    """CEO, 2026-12-23: a PC saw the Mac version, "For Mac" and the Mac needs. The version is the one in the button's own file."""
    system, load = computer
    p, _ = load(width=1440)
    button = p.locator(OWN[system]).evaluate("n => new URL(n.href).searchParams.get('to')")
    version = re.search(r"/download/(v[\d.]+)/", button).group(1)
    p.locator("details:has(.nav-ver) > summary").click()   # Dec 27: on the new page the version stands inside the menu
    assert p.locator(".nav-ver").inner_text() == version
    p.locator("details:has(.nav-ver) > summary").click()
    p.locator(".price-card details:has(.pc-req) > summary").click()   # Dec 27: what each computer needs is a fold-out under the price
    line, needs = p.locator(".trust").inner_text(), p.locator(".price-card .pc-req").inner_text()
    models = p.locator(".price-card .pc-n").first.inner_text()
    assert p.locator("#pc-platform").text_content() == "For " + system
    if system == "Mac":
        assert button.endswith(".dmg") and re.fullmatch(re.escape(version) + r" · Free · M1 or newer · macOS 15\+ · \d+ MB", line), line
        assert models == "Quick, Core, Vision 3.8 and Plus are Pro"
        assert needs.startswith("An M1 or newer Mac on macOS 15+. Memory each model needs: ")
    else:
        assert button.endswith(".exe") and line == version + " · Free · Windows 10 22H2 or 11 · 64-bit with AVX2"
        assert models == "Quick, Core, Vision 3.8 and Plus are Pro on Mac"
        assert f"<strong>Windows</strong> · {needs}</p>" in (ROOT / "download/index.html").read_text(encoding="utf-8")


def test_a_phone_shows_the_answer_sheet_on_the_first_screen(load):
    """Dec 27: the sheet replaced the phone screenshot. Keep at least 80 px in
    view at 390x664, with the dated offer below Buy and no duplicate sale bar."""
    p, _ = load(width=390)
    p.set_viewport_size({"width": 390, "height": 664})
    buy = p.locator(BUY).bounding_box()
    sheet = p.locator("#demos").bounding_box()
    offer = p.locator(".hero-top-cta [data-hero-sale]")
    assert 664 - sheet["y"] >= 80, sheet
    assert buy["width"] >= 44 and buy["height"] >= 44 and buy["y"] >= 0
    price = offer.bounding_box()
    assert buy["y"] + buy["height"] <= price["y"] and price["y"] + price["height"] <= sheet["y"]
    assert offer.inner_text() == "Only $16.99 once until January 31. Then $39."
    assert p.locator("body > .kc-sale:visible").count() == 0
    credit = p.locator("#demos .s-one b")
    for width in WIDTHS:
        p.set_viewport_size({"width": width, "height": 664})
        assert credit.is_visible() and credit.evaluate("""n => {
            const r = n.getBoundingClientRect(), sheet = n.closest('#demos').getBoundingClientRect();
            return r.left >= sheet.left && r.right <= sheet.right && n.scrollWidth <= n.clientWidth
                && n.clientHeight <= Math.ceil(parseFloat(getComputedStyle(n).lineHeight) * (innerWidth < 375 ? 2 : 1));
        }"""), width
        # On the narrowest phones "All in one spot. Yours forever." (8a789cb2f) takes two lines: one sentence on each.
        assert credit.evaluate("""n => n.textContent.match(/[^.]+[.]/g).every(part => {
            const at = n.textContent.indexOf(part.trim()), range = document.createRange();
            range.setStart(n.firstChild, at); range.setEnd(n.firstChild, at + part.trim().length);
            return new Set([...range.getClientRects()].map(r => r.top)).size === 1;
        })"""), width


@pytest.mark.parametrize("cancel", ["late", "pointercancel"])
def test_cancelled_top_download_on_a_computer(computer, cancel):
    system, load = computer
    p, nav = load(width=1280)
    if cancel == "late":
        p.evaluate("window.addEventListener('click', e => e.preventDefault())")
    else:
        p.evaluate("""document.addEventListener('pointerdown', e =>
            e.target.dispatchEvent(new Event('pointercancel', {bubbles:true})), {once:true})""")
    p.locator(OWN[system]).click()
    events, stored, stamps, shares = result(p)
    assert not any(e[0].startswith("Download") for e in events) and nav == []
    assert not stored and stamps == shares == 0


def test_a_windows_tablet_keeps_the_top_download(browser):
    context = visitor(browser, "Windows", touch=True)       # d60499a8b: it can install the Windows app
    for load in opener(context):
        p, _ = load(width=1024)
        top = p.locator(OWN["Windows"])
        assert top.is_visible() and ".exe" in top.get_attribute("href")
    context.close()


@pytest.mark.parametrize("path", ["/", "/pricing/", "/download/", "/vs/outlier-vs-ollama/"])
def test_phone_buy_first_tap(load, path):
    # M-014 and M-043, CEO 2026-12-21. The base failed test_first_tap_1221
    # with no first navigation. No second tap or alternative link here.
    p, nav = load(path)
    links = p.locator('a[href*="/buy/outlier"]')
    assert links.count() > 0 and p.locator("a[data-buy-anyway]").count() == 0
    # The guidance is on the page before any tap, once per spot, with a way to send the Mac link.
    guide = p.locator(".mac-only-note").first
    assert guide.is_visible() and "Outlier runs on" in guide.inner_text() and guide.locator("button").count() == 1
    assert p.locator(".mac-only-note + .mac-only-note").count() == 0
    notes_shown = shown(p, path)
    if path == "/":
        assert notes_shown == []  # the home price card and tiers stay as they are
    assert result(p) == [notes_shown, None, 0, 0] and nav == []
    href = links.first.get_attribute("href")
    links.first.tap()
    assert result(p)[0][:len(notes_shown)] == notes_shown
    assert nav == ["/buy/outlier"]
    assert links.first.get_attribute("href") == href


@pytest.mark.parametrize("place", ["hero", "hero-card", "hardware", "lifetime", "models", "compare", "bottom"])
def test_every_home_buy_link_buys_on_the_first_tap(load, place):
    p, nav = load()
    # A fragment selects the matching campaign link in the closing row.
    entry = {"hero-card": "features", "hardware": "hardware", "models": "models", "compare": "compare"}
    if place in entry:
        p.evaluate("id => { location.hash = id; }", entry[place])
    p.locator(f'a[data-buy="{place}"]').tap()
    assert result(p)[0] == [["Buy Click", {"placement": place}]]
    assert nav == ["/buy/outlier"]


@pytest.mark.parametrize("path", ["/", "/pricing/", "/download/", "/vs/outlier-vs-ollama/"])
def test_a_price_change_at_the_boundary_never_stops_the_press(load, path):
    p, nav = load(path)
    link = p.locator('a[href*="/buy/outlier?"]:not(.tb a)').first
    p.evaluate("""document.addEventListener('pointerdown', e => {
        Date.now = () => Date.parse('2027-02-01T05:00:00Z');
        document.dispatchEvent(new Event('visibilitychange'));
    }, {once:true})""")
    # RULES 101, Matthew 2026-12-21: "just make it the right price ... they will literally see it". The old expectation here, a
    # second tap, was the lost press itself.
    notes_shown = shown(p, path)
    assert result(p) == [notes_shown, None, 0, 0] and nav == []
    link.tap()
    events, stored, stamps, shares = result(p)
    assert "$39" in p.locator("body").inner_text() and "$16.99" not in link.inner_text()
    assert nav == ["/buy/outlier"]
    if path == "/":
        assert stored and events == notes_shown + [["Buy Click", {"placement": "hero"}]]


@pytest.mark.parametrize("width", WIDTHS)
def test_first_download_hits_all_edges(load, width):
    p, _ = load(width=width)
    assert p.locator(TOP_MAC).first.is_hidden()
    first = p.locator('a[href*="/dl/"]:visible').first
    assert first.evaluate("n => new URL(n.href).searchParams.get('src')") == "home-hardware"
    first.evaluate("n => n.scrollIntoView({block:'center',behavior:'instant'})")
    assert first.evaluate("""n => {
        const r=n.getBoundingClientRect(), x=Math.round(r.left+r.width/2);
        return [Math.ceil(r.top+5), Math.round(r.top+r.height/2), Math.floor(r.bottom-5)]
          .every(y => n.contains(document.elementFromPoint(x,y)));
    }""")
    assert p.locator(".hero-intro .mac-link-btn").is_visible()
    p.locator(".nav-toggle").tap()
    p.wait_for_timeout(380)
    assert p.locator('.nav-links a[href*="/dl/"]').is_visible()


@pytest.mark.parametrize("path", ["/", "/pricing/", "/download/", "/vs/outlier-vs-ollama/"])
@pytest.mark.parametrize("dismissed", [False, True])
def test_late_bar(load, path, dismissed):
    p, _ = load(path, dismissed=dismissed, delay=True)
    measure = """() => ['buy','dl'].map(action => {
        const n = [...document.links].find(a => a.pathname.startsWith('/'+action+'/')
          && getComputedStyle(a).visibility === 'visible' && a.getClientRects().length);
        const r = n.getBoundingClientRect();
        return [r.x,r.y,r.width,r.height,n.innerText];
    })"""
    def positions():
        rows = []
        for w in WIDTHS:
            p.set_viewport_size({"width": w, "height": 667})
            rows.append(p.evaluate(measure))
            banner = p.locator("body > .kc-sale")
            assert banner.count() == int(not dismissed)
            if path == "/":
                assert banner.is_hidden() and p.locator("body").evaluate("b => getComputedStyle(b).paddingTop") == "0px"
                assert "$16.99" in p.locator(".hero-top-cta").inner_text()
            if not dismissed:
                assert "$16.99" in banner.inner_text()
                assert banner.evaluate("n => n.offsetHeight === parseInt(getComputedStyle(document.body).paddingTop)")
        return rows
    before = positions()
    p.evaluate("""code => {
        const s = document.createElement('script');
        s.dataset.app='outlier'; s.textContent=code; document.head.append(s);
    }""", (ROOT / "sale-bar.js").read_text())
    assert positions() == before
    if not dismissed:
        assert p.locator('.kc-sale-left').count() == 1
        if path != "/":
            p.get_by_label("Hide the sale bar").click()
            assert p.locator('.kc-sale').count() == 0


@pytest.mark.parametrize("path", ["index.html", "pricing/index.html", "download/index.html"])
def test_static_reservations(path):
    raw = (ROOT / path).read_text()
    head, body = raw.split("</head>")
    assert head.index("kc-sale-space") < head.index("/js/tap-safety.js") < head.index("/snippet.js")
    assert "padding-top: var(--sale-bar-space)" in head
    assert re.search(r'<(?:span data-sale-offer|p data-hero-sale)[^>]*>', body)
    assert re.search(r'<a [^>]*data-windows-download [^>]*>Download for Windows</a>', body)
    assert re.search(r'/v[\d.]+/Outlier-[\d.]+-arm64.dmg', body)
    if path != "pricing/index.html":
        assert re.search(r'(?:class="trust">|Current version: )v[\d.]+', body)


@pytest.mark.parametrize("path", ["/", "/pricing/", "/download/"])
@pytest.mark.parametrize("width", WIDTHS)
def test_sale_expiry_does_not_move_pressed_button(load, path, width):
    p, _ = load(path, width)
    link = p.locator('a[href*="/buy/outlier?"]:not(.tb a)').first
    link.evaluate("""a => {
        const rect = () => { const r=a.getBoundingClientRect(); return [r.x,r.y,r.width,r.height]; };
        window.before = rect();
        a.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true}));
        Date.now = () => Date.parse('2027-02-01T05:00:00Z');
        document.dispatchEvent(new Event('visibilitychange'));
        window.after = rect();
    }""")
    assert p.evaluate("after") == p.evaluate("before")


def test_cancelled_email(load):
    p, nav = load()
    p.evaluate("window.addEventListener('click', e => e.preventDefault())")
    p.locator(".hero-intro .mac-link-btn").tap()
    assert result(p) == [shown(p), None, 0, 0] and nav == []


@pytest.mark.parametrize("path", ["/", "/vs/outlier-vs-ollama/"])
def test_send_without_helper(load, path):
    p, nav = load(path, helper=False)
    button = p.locator("[data-send-mac-link]").first
    p.evaluate("window.addEventListener('click', e => e.preventDefault(), {once:true})")
    button.tap()
    assert result(p) == [[], None, 0, 0]
    button.tap()
    assert result(p) == [[["Send Mac Link", None]], None, 0, 1]
    assert nav == []


def test_a_price_text_change_never_stops_the_press(load):
    p, nav = load()
    link = p.locator(BUY)
    link.evaluate("""a => a.addEventListener('pointerdown', () => {
        a.querySelector('[data-sale-offer]').firstChild.data = ', $99';
    }, {once:true})""")
    link.tap()                       # RULES 101, Matthew 2026-12-21: one press is enough
    assert result(p)[0] == shown(p) + [['Buy Click', {'placement':'hero'}]]
    assert nav == ["/buy/outlier"]
    assert "$99" not in link.text_content() and "$16.99" in p.locator(".hero-top-cta").inner_text()


@pytest.mark.parametrize("path", ["/about/", "/ai-assistants/", "/best/"])
def test_phone_next_price_keeps_the_buy_button_whole(load, path):
    page, _ = load(path, width=375)
    row = page.locator('[data-pbox="topbuy"]')
    button, line = row.locator(".pbox-buy"), row.locator("[data-hero-sale]")
    assert line.inner_text().endswith(f"Then {STANDARD.price}.")
    assert button.evaluate("""a => {
        const label = document.createRange();
        label.selectNodeContents(a);
        const r = a.getBoundingClientRect();
        return label.getClientRects().length === 1 && r.left >= 0 && r.right <= innerWidth &&
               r.height >= 44 && a.scrollWidth <= a.clientWidth;
    }""")
    with_price = button.bounding_box()
    line.evaluate("p => p.textContent = p.textContent.split('. Then ')[0]")
    short = button.bounding_box()
    # Even on a page with a long introduction, wrapping the offer cannot push Buy off screen.
    assert with_price == short


@pytest.mark.parametrize("path", ["/", "/about/"])
@pytest.mark.parametrize("instant", ["2026-12-25T04:59:59.200Z", "2026-12-25T05:00:30Z", "2027-02-01T05:00:30Z"])
def test_nothing_changes_under_the_finger_and_the_price_follows(browser, path, instant):
    """23 Dec 2026, measured: the /about/ button shrank from 460 to 155 px when the sale ended, so the release landed beside it, and
    Safari sends no click when the pressed text is replaced. The page waits until the press is over."""
    context = visitor(browser, "Mac")
    start = "2026-12-16T15:20:00Z" if instant.startswith("2026-") else "2027-02-01T04:59:58Z"
    for load in opener(context, start):
        p, nav = load(path, 1440)
        link = p.locator('a[href*="/buy/outlier?"]:not(.tb a):visible').first
        link.scroll_into_view_if_needed()
        box = link.bounding_box()
        p.mouse.move(box["x"] + box["width"] - 6, box["y"] + box["height"] / 2)
        # Pointing at a button lifts it 2 px over about 150 ms (.btn:hover, on live since before this test). Measure once that has
        # ended, so any movement below comes from the press or the price.
        p.wait_for_timeout(100)
        p.wait_for_function("e => !e.getAnimations().length", arg=link.element_handle())
        # Both pages keep the label fixed. Watch the price beside that same button through release.
        offer = p.locator(".hero-top-cta") if path == "/" else p.locator('[data-pbox="topbuy"] [data-hero-sale]')
        box, before, label = link.bounding_box(), offer.inner_text(), link.inner_text()
        assert "$16.99" in before
        if path == "/about/":
            assert label == "Buy Outlier Pro" and before.endswith(f"Then {STANDARD.price}.")
        p.mouse.down()
        p.evaluate("""t => { Date.now = () => Date.parse(t); document.dispatchEvent(new Event('visibilitychange')); }""", instant)
        assert link.bounding_box() == box and link.inner_text() == label and offer.inner_text() == before
        p.mouse.up()
        p.wait_for_timeout(60)
        assert nav == ["/buy/outlier"]
        assert offer.inner_text() != before
        if path == "/about/":
            assert link.inner_text() == label
        else:
            # 1 Jan 2027: the home Buy label carries the offer, so after the release it must name the new one, exactly.
            assert link.inner_text() == {"2026-12-25T04:59:59.200Z": "Buy Outlier Pro", "2026-12-25T05:00:30Z": "Buy Outlier Pro, only $16.99 until January 31",
                                         "2027-02-01T05:00:30Z": "Buy Outlier Pro"}[instant]
        if instant == "2026-12-25T05:00:30Z":
            assert "$16.99" in offer.inner_text() and "until January 31" in offer.inner_text()
            if path == "/about/":
                assert offer.inner_text().endswith(f"Then {STANDARD.price}.")
        else:
            assert "$16.99" not in p.locator("body").inner_text()
            assert "$39" in p.locator("body").inner_text()
            if path == "/about/":
                assert offer.is_hidden() and not offer.text_content()
    context.close()


def test_a_press_that_never_ends_does_not_keep_an_old_price(load):
    p, _ = load()
    p.evaluate("""() => {
        document.querySelector('[data-buy="hero"]').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true}));
        Date.now = () => Date.parse('2027-02-01T05:00:30Z');
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    assert "$16.99" in p.locator("body").inner_text()
    p.wait_for_timeout(5200)
    assert "$16.99" not in p.locator("body").inner_text()


def test_a_press_that_began_on_another_link_is_still_dropped(load):
    p, nav = load()
    p.evaluate("""() => {
        const [one, two] = document.querySelectorAll('a[data-buy]');
        one.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true}));
        window.addEventListener('click', e => { window.dropped = e.defaultPrevented; });
        two.click();
    }""")
    assert result(p) == [shown(p), None, 0, 0] and nav == []


@pytest.mark.parametrize("selector", [BUY, MAC])
def test_tap_safety_script_blocked_still_records(load, selector):
    """A blocked /js/tap-safety.js (or an old browser) must not break the page's own helpers:
    a normal tap still navigates once and is recorded once, with no script error."""
    p, nav = load("/", tapjs=False)
    assert p.evaluate("typeof document.onOutlierSend + typeof document.afterOutlierClick") == "functionfunction"
    link = p.locator(selector).first
    placement = link.evaluate("n => n.dataset.buy || n.closest('[id]').id")
    link.tap()
    events, stored, stamps, shares = result(p)
    notes_shown = shown(p)
    assert events[:len(notes_shown)] == notes_shown
    assert events[len(notes_shown)] == ["Buy Click" if selector == BUY else "Download", {"placement": placement}]
    assert nav == ["/buy/outlier" if selector == BUY else "/dl/outlier"]


@pytest.mark.parametrize("path", ["/vs/outlier-vs-ollama/", "/how-to/upgrade-to-the-pro-tier/"])
def test_send_button_wired_without_tap_safety_script(load, path):
    p, nav = load(path, helper=False, tapjs=False)
    p.locator("[data-send-mac-link]").first.tap()
    assert result(p)[0] == [["Send Mac Link", None]]


def test_every_page_head_carries_the_fallbacks_and_the_measured_reservations():
    """The sale bar is 150 px tall at 286-310 px and 63 px tall up to 1219 px (last day, hours countdown),
    measured on the real bar; the reserved space must be at least that tall at those widths."""
    marked = 0
    for page in ROOT.rglob("index.html"):
        raw = page.read_text(encoding="utf-8")
        if "<!-- Outlier tap space -->" not in raw:
            continue
        marked += 1
        head = raw.split("</head>")[0]
        assert "document.onOutlierSend = function" in head, page
        assert "document.afterOutlierClick = function" in head, page
        assert head.index("document.onOutlierSend = function") < head.index('<script src="/js/tap-safety.js">'), page
        assert "@media (max-width: 1220px) { html.kc-sale-space body { --sale-bar-space: 64px; } }" in head, page
        assert "@media (max-width: 310px) { html.kc-sale-space body { --sale-bar-space: 152px; } }" in head, page
    assert marked >= 200


@pytest.mark.parametrize("width", [320, 341, 360, 375, 960, 979, 1009, 1010, 1024, 1100, 1152, 1240, 1279, 1280, 1440])
def test_the_laptop_shows_its_whole_answer(load, width):
    # 28 December: at 1024 the third answer ran below the laptop's screen. Since 29 December the laptop is a picture of the real app:
    # at every width its four lines must stand inside the window, below the page's top bar and above the caption, at a readable size.
    p, _ = load(width=width)
    p.emulate_media(reduced_motion="reduce")
    p.evaluate("document.fonts.ready")
    if width >= 960:                               # a PC's scrollbar takes 17 px
        p.add_style_tag(content="html { padding-right: 17px }")
    seen = p.evaluate("""() => {
      const pic = document.querySelector('#demos .s-pic').getBoundingClientRect(), phone = innerWidth < 600;
      const [l, t, r, b, letters] = phone ? [.09, .50, .935, .655, .0291] : [.25, .42, .565, .57, .0124];     // where the four lines stand in the picture
      const right = document.documentElement.clientWidth - (innerWidth >= 960 ? 17 : 0);
      return {
        inside: pic.left + pic.width * l >= 0 && pic.left + pic.width * r <= right,
        free: pic.top + pic.height * b < document.querySelector('#demos .s-one').getBoundingClientRect().top
          && pic.top + pic.height * t > document.querySelector('.masthead').getBoundingClientRect().bottom,
        letters: pic.width * letters,
      };
    }""")
    assert seen["inside"] and seen["free"], seen
    assert seen["letters"] >= (9.3 if width < 360 else 10.4 if width < 600 else 11.6), seen


@pytest.mark.parametrize("path", ["/", "/pricing/", "/download/", "/vs/outlier-vs-ollama/"])
def test_the_top_bar_buy_opens_checkout_once_and_counts_once(load, path):
    p, nav = load(path)
    link = p.locator(".tb a.tb-buy")
    assert link.evaluate("n => new URL(n.href).pathname") == "/buy/outlier"
    link.tap()
    events, stored, stamps, shares = result(p)
    place = link.evaluate("n => n.dataset.buy || new URL(n.href).searchParams.get('src')")
    assert place.endswith("topbar") and [e for e in events if e[0] == "Buy Click"] == [["Buy Click", {"placement": place}]]
    assert nav == ["/buy/outlier"] and stamps == shares == 0


@pytest.mark.parametrize("system", ["Mac", "Windows"])
def test_the_top_bar_download_is_counted_once(computer_of, system):
    p, nav = computer_of(system)
    p.locator(".tb a.tb-dl").click()
    events = result(p)[0]
    assert [e for e in events if e[0] == "Download"] == [["Download", {"placement": "topbar"}]]
    assert nav == ["/dl/outlier"]


def test_the_top_bar_download_sends_the_link_from_a_phone(load):
    p, nav = load()
    p.locator(".tb a.tb-dl").tap()
    events, _, _, shares = result(p)
    assert [e for e in events if e[0] == "Send Mac Link"] == [["Send Mac Link", {"from": "topbar"}]]
    assert shares == 1 and nav == []


@pytest.fixture
def computer_of(browser):
    contexts = []

    def make(system):
        context = visitor(browser, system)
        contexts.append(context)
        gen = opener(context)
        return next(gen)("/", 1366)

    yield make
    for context in contexts:
        context.close()
