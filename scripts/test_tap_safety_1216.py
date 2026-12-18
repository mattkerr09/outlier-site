"""Offline real clicks, late scripts, and hit tests. No checkout or installer is fetched."""
from pathlib import Path
from urllib.parse import urlsplit
import mimetypes
import os
import re
import shutil

import pytest

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = (320, 375, 390, 430)
BUY = '[data-buy="hero"]'
MAC = '.hero-top-cta a[href*="/dl/"]'
# Reproduce the hub's capture-time stamp, even if a later handler cancels.
# 2026-12-18 (CEO order): on a device that cannot run the app, the FIRST real tap on a Buy link shows a note (send yourself the Mac
# link, or "Buy now anyway") and goes nowhere; the next tap on the same link, or the note's own link, buys. Every test below runs as
# an iPhone, so a Buy that completes has this extra first tap.
NOTE = ["Buy note shown", {"platform": "iPhone", "page": "/"}]
STAMP = """document.addEventListener('click', e => {
  const a = e.target.closest('a[href]');
  if (!a || !e.isTrusted) return;
  const u = new URL(a.href);
  u.searchParams.set('ct', '1');
  a.href = u.href;
}, true);"""


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        chrome = next((Path.home() / "Library/Caches/ms-playwright").glob(
            "chromium_headless_shell-*/*/chrome-headless-shell"), None)
    if not chrome:
        pytest.skip("Chrome Headless Shell unavailable")
    with pw.sync_playwright() as driver:
        # A plain start first. Single-process mode is Chromium's unsupported mode: on this Mac it died with EXC_BREAKPOINT and put a crash
        # box on the screen (chrome-headless-shell, 2026-12-17). It stays only as the fallback for a runner whose restrictions stop a
        # plain start from producing any output at all.
        try:
            b = driver.chromium.launch(executable_path=chrome)
        except Exception:
            b = driver.chromium.launch(executable_path=chrome, args=[
                "--single-process", "--in-process-gpu", "--disable-gpu", "--mute-audio",
                "--disable-background-networking"])
        context = b.new_context(offline=True, service_workers="block", has_touch=True, is_mobile=True,
                                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)")
        yield context
        b.close()


@pytest.fixture
def load(browser):
    page = browser.new_page()
    page.set_default_timeout(4000)
    nav = []
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""Date.now = () => Date.parse('2026-12-16T15:20:00Z');
        window.events = [];
        window.plausible = (name, opts) => events.push([name, opts?.props]);
        window.shares = [];
        Object.defineProperty(navigator, 'share', {value: async data => { shares.push(data) }});""")

    def open_page(path="/", width=375, dismissed=False, delay=False, helper=True, tapjs=True, init=""):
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
            if ({int(dismissed)}) sessionStorage.setItem('kc-sale-hidden-HOLIDAY','1');""")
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
    # The note's own page handler runs before a handler on window, so a late cancel of the phone's Buy tap still shows the note. It
    # must record no Buy, store no offer and go nowhere.
    note = [NOTE] if selector == BUY and cancel == "late" else []
    assert result(p) == [note, None, 0, 0]
    if cancel != "untrusted":
        assert nav == []


@pytest.mark.parametrize("selector", [BUY, MAC, "[data-windows-download]"])
def test_completed_once(load, selector):
    p, nav = load()
    link = p.locator(selector).first
    placement = link.evaluate("n => n.dataset.buy || n.closest('[id]').id")
    link.tap()
    if selector == BUY:
        assert result(p) == [[NOTE], None, 0, 0] and nav == []
        link.tap()
    events, stored, stamps, shares = result(p)
    want = [["Buy Click" if selector == BUY else "Download", {"placement": placement}]]
    if selector == MAC:
        want.append(["Download non-Mac", {"platform": "iPhone", "page": "/"}])
    if selector == BUY:
        want.insert(0, NOTE)
    assert events == want
    assert bool(stored) == (selector == BUY)
    assert stamps == shares == 0
    assert nav == ["/buy/outlier" if selector == BUY else "/dl/outlier"]


def test_phone_buy_note_sits_under_the_button_and_never_blocks_a_purchase(load):
    """The CEO's condition: a phone visitor may be buying for a Mac, so the note carries a plain Buy now anyway link."""
    p, nav = load()
    link = p.locator(BUY)
    link.tap()
    note = p.locator(".mac-buy-note")
    assert note.count() == 1 and note.is_visible()
    assert link.evaluate("n => n.nextElementSibling === document.querySelector('.mac-buy-note')")
    assert "Not at your Mac?" in note.inner_text()
    assert note.locator("button", has_text="Send yourself the Mac link.").count() == 1
    anyway = note.locator("a[data-buy-anyway]")
    assert anyway.inner_text() == "Buy now anyway"
    assert anyway.evaluate("n => new URL(n.href).pathname + new URL(n.href).searchParams.get('src')") == "/buy/outlierhome-hero"
    assert anyway.evaluate("n => new URL(n.href).searchParams.has('ct')") is False
    assert result(p) == [[NOTE], None, 0, 0] and nav == []
    anyway.tap()
    events, stored, stamps, shares = result(p)
    # The way through is recorded as a Buy (the thank-you page reads the stored offer), under its own placement.
    assert ["Buy Click", {"placement": "hero-anyway"}] in events
    assert ["Buy now anyway", {"platform": "iPhone", "page": "/"}] in events
    assert stored and nav == ["/buy/outlier"]


def test_a_second_tap_on_the_original_button_buys_and_the_note_comes_once(load):
    p, nav = load()
    link = p.locator(BUY)
    link.tap()
    p.wait_for_timeout(60)
    link.tap()
    events = result(p)[0]  # waits for the navigation request too
    assert nav == ["/buy/outlier"]
    assert p.locator(".mac-buy-note").count() == 1
    assert [e[0] for e in events] == ["Buy note shown", "Buy Click"]


MAC_VISITOR = """for (const [k, v] of Object.entries({userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
    platform: 'MacIntel', userAgentData: undefined, maxTouchPoints: 0})) Object.defineProperty(navigator, k, {get: () => v});"""


def test_a_mac_visitor_never_sees_the_note(load):
    p, nav = load(init=MAC_VISITOR)
    p.locator(BUY).click()
    events = result(p)[0]  # waits for the navigation request too
    assert p.locator(".mac-buy-note").count() == 0
    assert nav == ["/buy/outlier"]
    assert [e[0] for e in events] == ["Buy Click"]


@pytest.mark.parametrize("path", ["/", "/pricing/", "/download/", "/vs/outlier-vs-ollama/"])
def test_boundary_requires_second_tap(load, path):
    p, nav = load(path)
    link = p.locator('a[href*="/buy/outlier?"]').first
    p.evaluate("""document.addEventListener('pointerdown', e => {
        Date.now = () => Date.parse('2027-02-01T05:00:00Z');
        document.dispatchEvent(new Event('visibilitychange'));
    }, {once:true})""")
    link.tap()
    assert result(p) == [[], None, 0, 0] and nav == []
    # The second tap is the phone's first real one: the note, not the purchase.
    link.tap()
    assert nav == [] and p.locator(".mac-buy-note").count() == 1
    link.tap()
    events, stored, stamps, shares = result(p)
    assert nav == ["/buy/outlier"]
    if path == "/":
        assert stored and events == [NOTE, ["Buy Click", {"placement": "hero"}]]


@pytest.mark.parametrize("width", WIDTHS)
def test_first_download_hits_all_edges(load, width):
    p, _ = load(width=width)
    first = p.locator('a[href*="/dl/"]:visible').first
    assert first.evaluate("n => new URL(n.href).searchParams.get('src')") == "home-top"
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
            if not dismissed:
                assert "$19.50" in banner.inner_text()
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
    link = p.locator('a[href*="/buy/outlier?"]').first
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
    assert result(p) == [[], None, 0, 0] and nav == []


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


def test_price_text_change_without_clock_jump(load):
    p, nav = load()
    link = p.locator(BUY)
    link.evaluate("""a => a.addEventListener('pointerdown', () => {
        a.querySelector('[data-sale-offer]').firstChild.data = ', $99';
    }, {once:true})""")
    link.tap()
    assert result(p) == [[], None, 0, 0] and nav == []
    link.tap()  # the phone's note
    assert result(p)[0] == [NOTE] and nav == []
    link.tap()
    assert result(p)[0] == [NOTE, ['Buy Click', {'placement':'hero'}]]
    assert nav == ["/buy/outlier"]


@pytest.mark.parametrize("selector", [BUY, MAC])
def test_tap_safety_script_blocked_still_records(load, selector):
    """A blocked /js/tap-safety.js (or an old browser) must not break the page's own helpers:
    a normal tap still navigates once and is recorded once, with no script error."""
    p, nav = load("/", tapjs=False)
    assert p.evaluate("typeof document.onOutlierSend + typeof document.afterOutlierClick") == "functionfunction"
    link = p.locator(selector).first
    placement = link.evaluate("n => n.dataset.buy || n.closest('[id]').id")
    link.tap()
    if selector == BUY:
        # The phone's note comes first. Without the script, the page's own fallback records a Buy at once, and again on the tap that buys.
        assert nav == [] and p.locator(".mac-buy-note").count() == 1
        link.tap()
    events, stored, stamps, shares = result(p)
    assert events[0] == ["Buy Click" if selector == BUY else "Download", {"placement": placement}]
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

