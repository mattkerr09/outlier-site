"""The real app beside the headline (Matthew, 29 December 2026: "Use the actual app").

The picture is a finished chat before any script or film loads, no second of the film shows an empty app, nothing on the page moves
while it loads, and the words are the recorded run, unchanged.
"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import functools
import json
import os
import re
import shutil
import threading

import pytest

from sealed import launch_sealed
from test_new_home_1227 import CSS, HOME, one

ROOT = Path(__file__).resolve().parents[1]
RUN = json.loads((ROOT / "scripts/home_hero_run.json").read_text(encoding="utf-8"))
PAGE = (ROOT / "index.html").read_text(encoding="utf-8")
SHOTS = ROOT / "shots"
NAMES = ("hero-app", "hero-app-phone")


def test_the_words_are_the_recorded_run():
    scene = one("div", "id", "demos")
    question, answer = scene.find("blockquote")
    assert question.text() == RUN["question"]
    assert [li.text() for li in answer.find("li")] == RUN["answer"]
    small, = scene.find("small")
    assert small.text() == f"A practice lease. The answer is from {RUN['model']} on an {RUN['computer']}, web search {RUN['web_search']}."


def test_the_picture_is_in_the_page_and_its_place_is_kept():
    scene = PAGE.split('id="demos"', 1)[1].split("</picture>", 1)[0]
    for name in NAMES:
        assert f"/shots/{name}.avif" in scene and f"/shots/{name}.webp" in scene
    assert 'width="2080" height="1480"' in scene and scene.count('width="780" height="1200"') == 3
    assert 'loading="lazy"' not in scene and "<video" not in PAGE       # the film comes from the script, after the page
    assert "aspect-ratio: 1040 / 740" in CSS and "aspect-ratio: 390 / 600" in CSS
    alt = re.search(r'class="s-pic"[^>]* alt="([^"]+)"', scene)[1]
    assert "Outlier app" in alt and "data center" in alt


def boxes(data):
    at = 0
    while at < len(data):
        size, kind = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8]
        size = int.from_bytes(data[at + 8:at + 16], "big") if size == 1 else size or len(data) - at
        yield kind.decode("latin-1"), data[at:at + size]
        at += size


@pytest.mark.parametrize("name", NAMES)
def test_small_silent_files_that_start_at_once(name):
    assert (SHOTS / f"{name}.avif").stat().st_size <= 100_000
    assert (SHOTS / f"{name}-first.avif").stat().st_size <= 20_000      # the first moment: it must not come later than the headline
    assert (SHOTS / f"{name}.webp").stat().st_size <= 300_000           # only for browsers without AVIF
    for end, codec in ((".mp4", b"avc1"), ("-av1.mp4", b"av01")):
        data = (SHOTS / f"{name}{end}").read_bytes()
        assert len(data) <= 1_500_000, (name, end, len(data))
        kinds = dict(boxes(data))
        assert list(kinds).index("moov") < list(kinds).index("mdat")
        assert codec in kinds["moov"] and b"vide" in kinds["moov"] and b"soun" not in kinds["moov"]


@pytest.fixture(scope="module")
def site():
    """The page from a test server on this computer; the browser has no route to anything else."""
    pw = pytest.importorskip("playwright.sync_api")
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        pytest.skip("Chrome Headless Shell unavailable")

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):       # films are read in parts, as GitHub Pages serves them
            part = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if not part:
                return super().do_GET()
            data = Path(self.translate_path(self.path)).read_bytes()
            first, last = int(part[1]), int(part[2] or len(data) - 1)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(self.path))
            self.send_header("Content-Range", f"bytes {first}-{last}/{len(data)}")
            self.send_header("Content-Length", str(last - first + 1))
            self.end_headers()
            try:
                self.wfile.write(data[first:last + 1])
            except OSError:     # the browser went on to another part
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = f"127.0.0.1:{server.server_port}"
    with pw.sync_playwright() as driver:
        browser = launch_sealed(driver.chromium, local=[here], executable_path=chrome)
        yield browser, f"http://{here}/"
        browser.close()
    server.shutdown()


SHIFTS = """window.shifts = [];
new PerformanceObserver(list => { for (const e of list.getEntries()) window.shifts.push(
  [e.value, e.sources.map(s => s.node && (s.node.className || s.node.nodeName))]); }).observe({type: 'layout-shift', buffered: true});"""
PLACES = """() => ['h1', '.hero-top-cta .hero-download', '.hero-top-cta .win', '[data-buy="hero"]', '#demos', '#demos .s-pic']
  .map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [s, r.x, r.y, r.width, r.height]; })"""
# How much of the app's text can be read: bright points in the chat part of the laptop's screen, as a share of all points there.
TEXT = """async (t) => {
  const v = document.querySelector('#demos video'); v.pause();
  await new Promise(done => { v.onseeked = done; v.currentTime = t; });
  await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  const c = document.createElement('canvas'), phone = v.videoWidth < 1000; c.width = v.videoWidth; c.height = v.videoHeight;
  const g = c.getContext('2d', {willReadFrequently: true}); g.drawImage(v, 0, 0);
  const [x, y, w, h] = phone ? [50, 395, 720, 390] : [400, 400, 1140, 420];
  const d = g.getImageData(x, y, w, h).data; let n = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i] > 170 && d[i + 1] > 150 && d[i + 2] > 170) n++;
  return n / (w * h);
}"""


def visit(site, width, height, **more):
    browser, url = site
    context = browser.new_context(viewport={"width": width, "height": height}, **more)
    page = context.new_page()
    page.add_init_script(SHIFTS)
    page.goto(url, wait_until="load")
    return page


@pytest.mark.parametrize("width,height", [(1440, 900), (1024, 768), (768, 1024), (390, 844)])
def test_the_film_starts_without_moving_the_page(site, width, height):
    page = visit(site, width, height)
    page.evaluate("document.fonts.ready")
    before = page.evaluate(PLACES)
    page.evaluate("document.querySelector('#demos').scrollIntoView({block: 'end'})")
    page.wait_for_selector("#demos video.on", timeout=15000, state="attached")
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(300)
    assert page.evaluate(PLACES) == before
    moved = [s for s in page.evaluate("window.shifts") if any(n and "s-" in str(n) for n in s[1])]
    assert not moved, moved
    assert page.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd") < page.evaluate(
        "performance.getEntriesByType('resource').find(r => r.name.includes('/shots/hero-app') && r.name.endsWith('.mp4')).startTime")
    names = page.evaluate("[...document.querySelectorAll('#demos source')].map(s => s.src || '').filter(s => s.endsWith('.mp4'))")
    assert all(("-phone" in n) == (width < 600) for n in names) and len(names) == 2
    page.context.close()


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_no_second_of_the_film_shows_an_empty_app(site, width, height):
    page = visit(site, width, height)
    page.evaluate("document.querySelector('#demos').scrollIntoView({block: 'end'})")
    page.wait_for_selector("#demos video.on", timeout=15000, state="attached")
    long = page.evaluate("document.querySelector('#demos video').duration")
    assert 12 <= long <= 24
    text = {t / 2: page.evaluate(TEXT, t / 2) for t in range(int(long * 2))}
    first = text[0]
    assert first > .01 and min(text.values()) > first * .35, text
    page.context.close()


def test_a_browser_that_cannot_play_the_film_gets_the_sharp_picture(site):
    browser, url = site
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.route("**/*.mp4", lambda r: r.abort())
    page.goto(url, wait_until="load")
    page.wait_for_function("document.querySelector('#demos .s-pic').currentSrc.endsWith('/shots/hero-app.avif')")
    assert page.locator("#demos video").count() == 0 and not page.locator("#demos .s-pause").is_visible()
    context.close()


def test_pause_and_rest_off_screen(site):
    page = visit(site, 1440, 900)
    page.wait_for_selector("#demos video.on", timeout=15000)
    playing = "!document.querySelector('#demos video').paused"
    page.wait_for_function(playing)
    page.locator("#demos .s-pause").click()
    page.wait_for_function("document.querySelector('#demos video').paused")
    assert page.locator("#demos .s-pause").get_attribute("aria-pressed") == "true"
    page.locator("#demos .s-pause").click()
    page.wait_for_function(playing)
    page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_function("document.querySelector('#demos video').paused")
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_function(playing)
    page.context.close()


@pytest.mark.parametrize("more", [{"reduced_motion": "reduce"}, {"java_script_enabled": False}], ids=["less motion", "no script"])
@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_the_finished_picture_stands_alone(site, width, height, more):
    browser, url = site
    context = browser.new_context(viewport={"width": width, "height": height}, **more)
    page, asked = context.new_page(), []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(url, wait_until="load")
    page.wait_for_timeout(1200)
    assert not [u for u in asked if u.endswith(".mp4")]
    pictures = {u.rsplit("/", 1)[1] for u in asked if "/shots/hero-app" in u}
    assert pictures == {("hero-app-phone" if width < 600 else "hero-app") + (".avif" if "reduced_motion" in more else "-first.avif")}
    assert page.locator("#demos .s-pic").is_visible() and not page.locator("#demos .s-pause").is_visible()
    assert page.locator("#demos video").count() == 0
    context.close()


def test_data_saver_keeps_the_picture_and_loads_no_film(site):
    browser, url = site
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.add_init_script("Object.defineProperty(Navigator.prototype, 'connection', {get: () => ({saveData: true})})")
    films = []
    page.on("request", lambda r: films.append(r.url) if r.url.endswith(".mp4") else None)
    page.goto(url, wait_until="load")
    page.locator("#demos .s-view").scroll_into_view_if_needed()
    page.wait_for_timeout(1500)
    assert not films and page.locator("#demos video").count() == 0 and not page.locator("#demos .s-pause").is_visible()
    assert page.evaluate("document.querySelector('#demos .s-pic').naturalWidth") > 0
    page.close()


def test_a_short_stop_by_the_browser_does_not_end_the_film(site):
    """30 December 2026, seen live: a page hidden for a moment while the film loads lost it for good."""
    browser, url = site
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.add_init_script("""const play = HTMLMediaElement.prototype.play; let first = true;
        HTMLMediaElement.prototype.play = function () { const p = play.call(this); if (first) { first = false; this.pause(); } return p }""")
    page.goto(url, wait_until="load")
    page.locator("#demos video").wait_for(state="attached")
    page.wait_for_timeout(300)
    assert page.locator("#demos video").count() == 1
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_function("(v => v && !v.paused && v.currentTime > .3)(document.querySelector('#demos video'))")
    page.close()


def test_a_browser_that_forbids_the_film_gets_the_sharp_picture(site):
    browser, url = site
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.add_init_script("HTMLMediaElement.prototype.play = () => Promise.reject(new DOMException('no', 'NotAllowedError'))")
    page.goto(url, wait_until="load")
    page.wait_for_function("document.querySelector('#demos .s-pic').currentSrc.endsWith('/shots/hero-app.avif')")
    assert page.locator("#demos video").count() == 0 and not page.locator("#demos .s-pause").is_visible()
    page.close()
