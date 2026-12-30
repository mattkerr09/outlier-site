"""Check the sale offer in the home hero Buy button."""

from base64 import b64encode
import json
import os
from pathlib import Path
from offer_source import current
import re
import shutil
import subprocess

import pytest

from test_home_first_screen_1207 import hero, home
from test_thank_you_sale_lines import run_node


ROOT = Path(__file__).resolve().parents[1]
BUY_TEXT = "Buy Outlier Pro"
BUY_TAG = ('<a class="btn btn-ghost" data-buy="hero" '
           'href="https://outlier.host/buy/outlier?src=home-hero" '
           'rel="noopener noreferrer nofollow">')
BUY_LABEL = re.compile(r'<span class="btn-label">([^<]*)<span data-sale-offer( hidden)?>([^<]*)</span></span>')
HOLIDAY = ", only $16.99 until December 24"
NEW_YEAR = ", only $16.99 until January 31"
TIMES = (
    ("2026-12-06T08:16:43.999Z", ""),
    ("2026-12-06T08:16:44Z", HOLIDAY),
    ("2026-12-15T12:00:00Z", HOLIDAY),
    ("2026-12-25T04:59:58.999Z", HOLIDAY),
    # Matthew via CEO, 21 Dec 2026: the New Year sale starts the moment Holiday ends, 2026-12-25T05:00:00Z (kit 2d50ac92ff).
    # Each sale ends when Dodo stops taking its code (kit PORT-2026-12-16-last-second.md, 20 Dec update).
    ("2026-12-25T04:59:59Z", ""),
    ("2026-12-25T05:00:00Z", NEW_YEAR),
    ("2027-01-15T12:00:00Z", NEW_YEAR),
    ("2027-02-01T04:59:58.999Z", NEW_YEAR),
    ("2027-02-01T04:59:59Z", ""),
    ("2027-02-01T05:00:00Z", ""),
)

HARNESS = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { script, readyState, steps, labelText = 'Buy Outlier Pro' } = JSON.parse(fs.readFileSync(0, 'utf8'));

let now = Date.parse(steps[0][0]);
class Clock extends Date {
  static now() { return now; }
}

const offer = labelText === null ? null : { hidden: true, textContent: '' };
const label = offer && {
  get textContent() { return labelText + offer.textContent; },
};
let ready, tick;
const document = {
  readyState,
  currentScript: { getAttribute: () => 'outlier' },
  addEventListener(event, callback) {
    assert.equal(event, 'DOMContentLoaded');
    ready = callback;
  },
  querySelectorAll(selector) {
    if (selector === '[data-sale-offer]') return offer ? [offer] : [];
    if (selector === '[data-sale-bar]' || selector === '[data-sale-then]') return [];
    throw Error(`Unexpected selector ${selector}`);
  },
};
const dismissed = new Set(['kc-sale-hidden-Holiday sale $16.99', 'kc-sale-hidden-New Year sale $16.99']);
const window = {
  document,
  sessionStorage: { getItem: key => dismissed.has(key) ? '1' : null },
  setInterval(callback) { tick = callback; return 1; },
  clearInterval() { tick = undefined; },
};
vm.runInNewContext(script, { Date: Clock, window }, { filename: 'sale-bar.js' });

const results = steps.map(([time, action]) => {
  now = Date.parse(time);
  if (action === 'load') {
    document.readyState = 'interactive';
    ready();
  }
  if (action === 'tick') tick();
  return [offer?.hidden, offer?.textContent, label?.textContent];
});
process.stdout.write(JSON.stringify(results));
"""

LAYOUT_PROBE = """<script>
window.addEventListener('load', async () => {
  await document.fonts.ready;
  const hero = document.querySelector('.hero');
  const content = hero.querySelector('.wrap');
  const buy = hero.querySelector('[data-buy="hero"]');
  const row = buy.parentElement;
  const label = buy.querySelector('.btn-label') || buy;
  const button = buy.getBoundingClientRect();
  const range = document.createRange();
  range.selectNodeContents(label.firstChild);
  const boxes = Array.from(range.getClientRects());
  const card = document.querySelector('[data-price-card]');
  const [free, pro] = card.querySelectorAll('.pc-col');
  const pricing = document.querySelector('#pricing');
  const cardBuy = pricing.querySelector('[data-buy="lifetime"]');
  const refund = pricing.querySelector('.pc-refund');
  const buttons = [...row.querySelectorAll('a,button')].filter(el => el.offsetWidth);
  // The visitor's own file stands on the left: a Mac and a PC see the two in another order.
  const [download, second] = innerWidth > 940 ? buttons.filter(el => el !== buy).sort((a, b) => a.offsetLeft - b.offsetLeft) : buttons;
  // The laptop inside the picture: its edges as shares of the picture (a phone shows a closer crop, cut at the right edge).
  const picture = hero.querySelector('#demos .s-pic');
  const [l, t, r, b] = innerWidth < 600 ? [.026, .243, 1, .96] : [.162, .197, .779, .842];
  const sheet = {getBoundingClientRect: () => {
    const p = picture.getBoundingClientRect();
    return {left: p.left + p.width * l, top: p.top + p.height * t, right: p.left + p.width * r, bottom: p.top + p.height * b};
  }};
  const question = hero.querySelector('.s-u');
  const answer = hero.querySelector('.s-an');
  const credit = hero.querySelector('.s-one small');
  const offer = row.querySelector('[data-hero-sale]');
  const box = n => n.getBoundingClientRect();
  const above = (a, b) => box(a).bottom <= box(b).top;
  const output = document.createElement('script');
  output.type = 'application/json';
  output.id = 'buy-layout';
  output.textContent = JSON.stringify({
    text: label.textContent,
    sale: offer.innerText,
    saleVisible: box(offer).height > 0 && box(offer).bottom <= innerHeight
      && box(offer).left >= 0 && box(offer).right <= innerWidth && above(buy, offer)
      && box(row.querySelector('.hero-price')).height === 0,
    width: innerWidth,
    lines: new Set(boxes.map(box => box.top)).size,
    left: Math.min(...boxes.map(box => box.left)),
    right: Math.max(...boxes.map(box => box.right)),
    buttonLeft: button.left,
    buttonRight: button.right,
    // Computers since f5878aa8a (Matthew, 27 December 2026: Windows beside the Mac button): both files side by side, Buy right below.
    adjacent: innerWidth > 940
      ? box(download).right <= box(second).left && Math.abs(box(download).top - box(second).top) < 6
        && button.left === box(download).left && button.top >= box(download).bottom && button.top - box(download).bottom <= 16
      : box(download).right <= button.left && Math.abs(box(download).top - button.top) < 6,
    bannerGone: !parseFloat(getComputedStyle(document.body).paddingTop)
      && ![...document.querySelectorAll('.kc-sale')].some(el => el.offsetHeight),
    height: document.documentElement.scrollHeight,
    // 8a789cb2f (Matthew's picture): on a phone the unplugged data center comes first and the laptop stands below it.
    ownFileFirst: download.matches(document.documentElement.dataset.device === 'windows' ? '.win' : '.hero-download') || innerWidth <= 940,
    // Since 29 December the racks and the plug stand over the laptop: 146 px of a 390 px phone picture.
    laptopNear: box(sheet).top - box(hero.querySelector('#demos')).top <= (innerWidth < 600 ? innerWidth * .38 : 120),
    sheetVisible: box(innerWidth > 940 ? sheet : hero.querySelector('#demos')).top <= 584 && box(sheet).left >= 0 && box(sheet).right <= innerWidth
      && (innerWidth > 940 ? box(row).right <= box(sheet).left && box(sheet).bottom <= innerHeight
        : above(offer, sheet)),
    // The answer's letters as they stand in the picture: 18 px in the app's own window, which is 860 wide on 617 of the picture's
    // 1,040 px (phones: 800 wide on 504 of 390 px, cut at the edge). Until 29 December the drawing had 14 px letters of its own.
    readable: innerWidth < 600 ? box(picture).width * .0291 >= 10.5 : box(picture).width * .0124 >= 12,
    singleOffer: !label.querySelector('[data-sale-offer]').offsetHeight
      && !pricing.querySelector('[data-lt-price]').offsetHeight,
    visibleWords: document.body.innerText.trim().split(/\\s+/).length,
    // The picture runs past the column on purpose (the page clips it, see pageOverflow); every word and button stays inside.
    heroFits: [...content.querySelectorAll('h1, .lead, .hero-top-cta, .hero-top-cta .btn, .s-cap span, .s-one, .s-one small')]
      .every(n => box(n).left >= 0 && box(n).right <= innerWidth && n.scrollWidth <= n.clientWidth + 1 || !n.offsetWidth),
    rowOverflow: row.scrollWidth - row.clientWidth,
    pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    cardLayout: above(answer, card) && above(pricing.querySelector('[data-hero-sale]'), cardBuy)
      && above(document.querySelector('#app'), pricing) && above(pricing, document.querySelector('#models')),
    planLayout: innerWidth > 600
      ? box(free).top === box(pro).top && box(free).right <= box(pro).left
      : above(free, pro),
    answerLayout: above(question, answer) && above(answer, credit),
    creditVisible: box(credit).height > 0 && credit.checkVisibility({visibilityProperty: true, opacityProperty: true})
      && above(sheet, credit) && box(credit).left >= box(sheet).left && box(credit).right <= box(sheet).right,
    refundBelowBuy: cardBuy.offsetWidth > 0 && refund.offsetHeight > 0 && above(cardBuy, refund),
  });
  document.body.appendChild(output);
});
</script>"""


def check_offer(ready_state, steps):
    script = (ROOT / "sale-bar.js").read_text(encoding="utf-8")
    result = run_node(HARNESS, {
        "script": script,
        "readyState": ready_state,
        "steps": [(time, action) for action, (time, _) in steps],
    })
    assert result == [[not copy, copy, BUY_TEXT + copy] for _, (_, copy) in steps]


def hero_buy(page):
    match = re.search(r'(<a\b[^>]*\bdata-buy="hero"[^>]*>)(.*?)</a>', hero(page), re.S)
    assert match, "missing hero Buy link"
    return match.groups()


def test_home_has_only_one_hero_offer():
    page = home()
    assert page.count("data-sale-offer") == 1
    assert not re.search(r"data-sale-line|mountSaleLines|sale-line|saleLine", page)
    tag, markup = hero_buy(page)
    assert tag == BUY_TAG
    # Platform alternatives come first. Nothing separates the Mac link and Buy.
    assert re.search(
        r'<div class="cta-row hero-top-cta">\s*<a class="button installer win"[^>]*>.*?</a>\s*'
        r'<span class="mac-only-note"><button [^>]*data-send-mac-link[^>]*>.*?</button>.*?</span>\s*'
        r'<noscript><a [^>]*href="mailto:[^>]*>.*?</a></noscript>\s*<a class="btn btn-primary hero-download"[^>]*>.*?</a>\s*'
        + re.escape(tag + markup) + r'</a>\s*<p class="offer once" data-hero-sale(?: hidden)?>',
        hero(page), re.S,
    )
    assert 'class="hero-fits"' in hero(page) and "Download &amp; start" in hero(page)
    assert "No account." in page.split('id="features"', 1)[1].split('</section>', 1)[0]
    assert re.search(r'<p class="trust">[^<]*Free[^<]*M1 or newer[^<]*macOS 15\+', hero(page))


def test_hero_offer_shares_the_buy_label_text_flow():
    _, markup = hero_buy(home())
    label = BUY_LABEL.fullmatch(markup)
    assert label and label[1] == BUY_TEXT
    assert label[3] == current().hero
    assert bool(label[2]) == (not label[3])


def test_hero_buy_allows_wrapping():
    page = home()
    css = (ROOT / "css/outlier-home.css").read_text()
    assert ".outlier .btn-label { min-width: 0 }" in css
    buy = re.search(r'^\s*\.hero-top-cta \[data-buy="hero"\]\s*\{([^{}]+)\}', page, re.M)
    assert buy, "missing wrapping rule for the hero Buy link"
    for declaration in ("white-space:normal;", "text-align:center;", "line-height:1.3;", "max-width:100%;"):
        assert declaration in buy[1]


def test_hero_holiday_offer_joins_the_buy_label():
    _, markup = hero_buy(home())
    label = BUY_LABEL.fullmatch(markup)
    result = run_node(HARNESS, {
        "script": (ROOT / "sale-bar.js").read_text(encoding="utf-8"),
        "readyState": "complete",
        "steps": [(TIMES[2][0], "check")],
        "labelText": label[1] if label else None,
    })
    assert result == [[False, HOLIDAY, "Buy Outlier Pro, only $16.99 until December 24"]]


# The Buy label fits on one line and the dated price occupies its own full row.
@pytest.mark.parametrize("width, lines", [(375, 1), (1280, 1)])
def test_hero_buy_label_fits_in_headless_chrome(tmp_path, width, lines):
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        pytest.skip("Chrome Headless Shell is unavailable")

    # Use the real fonts and both sale scripts during the New Year sale.
    fonts = (ROOT / "css/outlier-home.css").read_text(encoding="utf-8")

    def inline_font(match):
        font = b64encode((ROOT / match[1]).read_bytes()).decode("ascii")
        return f"url('data:font/woff2;base64,{font}')"

    fonts = re.sub(r"url\('/(fonts/[^']+)'\)", inline_font, fonts)
    # Exercise real platform choice even when the runner itself is Linux.
    device = 'iPhone' if width < 600 else 'Macintosh'
    page = home().replace("<head>", '<head><meta http-equiv="Content-Security-Policy" '
                          'content="default-src \'none\'; script-src \'unsafe-inline\'; '
                          'style-src \'unsafe-inline\'; font-src data:; img-src data:">'
                          f'<script>Object.defineProperty(navigator, "userAgent", {{value:"{device}"}});'
                          f'Date.now = () => Date.parse("2027-01-15T12:00:00Z");</script>', 1)
    page = re.sub(r'<link rel="stylesheet" href="/css/outlier-home\.css[^" ]*">',
                  lambda _: f"<style>{fonts}</style>", page)
    sale_script = (ROOT / "sale-bar.js").read_text(encoding="utf-8")
    page = re.sub(r'<script src="/sale-bar\.js[^" ]*" data-app="outlier" defer></script>',
                  lambda _: f'<script data-app="outlier">{sale_script}</script>', page)
    year_script = (ROOT / "js/year-sale.js").read_text(encoding="utf-8")
    page = re.sub(r'<script src="/js/year-sale\.js[^" ]*"></script>', lambda _: f'<script>{year_script}</script>', page)
    # With network loads blocked, also run the actual deferred price writer after parsing the body.
    script = (ROOT / "js/offer-price.js").read_text(encoding="utf-8")
    page = page.replace("</body>", f"<script>{script}</script></body>", 1)
    path = tmp_path / "home.html"
    path.write_text(page.replace("</body>", LAYOUT_PROBE + "</body>", 1), encoding="utf-8")
# A plain start first. Single-process mode is Chromium's unsupported mode: on this Mac it died with EXC_BREAKPOINT and put a crash
# box on the screen (chrome-headless-shell, 2026-12-17). It stays only as the fallback for a runner whose restrictions stop a
# plain start from producing any output at all.
    flags = [
        "--headless", "--no-sandbox",
        "--disable-gpu", "--mute-audio", "--disable-background-networking", "--disable-component-update",
        "--no-first-run", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND", "--hide-scrollbars",
        f"--user-data-dir={tmp_path / 'profile'}", f"--window-size={width},{664 if width < 600 else 900}",
        "--virtual-time-budget=3000", "--dump-dom", path.as_uri(),
    ]
    result = subprocess.run([chrome, *flags], capture_output=True, text=True, timeout=30)
    if result.returncode != 0 and not result.stdout:
        result = subprocess.run([chrome, "--single-process", "--in-process-gpu", *flags],
                                capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    probe = re.search(r'<script type="application/json" id="buy-layout">(.*?)</script>', result.stdout)
    assert probe, result.stderr
    layout = json.loads(probe[1])
    assert layout["width"] == width, layout
    assert layout["text"] == BUY_TEXT + NEW_YEAR, layout
    assert layout["sale"] == "Only $16.99 once until January 31. Then $39." and layout["saleVisible"], layout
    assert layout["lines"] == lines, layout
    assert layout["buttonLeft"] <= layout["left"] <= layout["right"] <= layout["buttonRight"], layout
    assert layout["adjacent"] and layout["sheetVisible"] and layout["readable"], layout
    assert layout["ownFileFirst"] and layout["laptopNear"], layout
    assert layout["creditVisible"], layout
    assert layout["bannerGone"] and layout["singleOffer"], layout
    # 28 December: four short sections of answers came back below the first screen (test_home_answers_1228.py).
    assert layout["visibleWords"] <= 1700, layout
    if width == 1280:
        # 29 December (CEO): the section on what Outlier does adds about 600 pixels.
        assert layout["height"] < 8600, layout
    assert layout["heroFits"], layout
    assert layout["rowOverflow"] == 0, layout
    assert layout["pageOverflow"] == 0, layout
    assert layout["answerLayout"] and layout["cardLayout"] and layout["planLayout"] and layout["refundBelowBuy"], layout


def test_hero_buttons_keep_the_phone_width():
    css = (ROOT / "css/outlier-home.css").read_text()
    phone = css.rsplit("@media (max-width: 600px)", 1)[1]
    assert ".outlier .hero-top-cta { width: 100%;" in phone
    assert ".outlier .hero-top-cta .btn, .outlier .actions a { max-width: 100% }" in phone
    assert "min-height: 48px" in css.split("@media (max-width: 600px)", 1)[1]


@pytest.mark.parametrize("now, expected", TIMES)
def test_hero_offer_on_load(now, expected):
    check_offer("complete", (("check", (now, expected)),))


def test_hero_offer_waits_for_dom_content_loaded():
    check_offer("loading", (
        ("check", (TIMES[1][0], "")),
        ("load", TIMES[1]),
    ))


def test_hero_offer_refreshes_after_a_clock_jump():
    check_offer("complete", (
        ("check", TIMES[2]),
        ("tick", TIMES[5]),
        ("tick", TIMES[9]),
    ))
