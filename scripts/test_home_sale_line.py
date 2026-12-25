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
HOLIDAY = ", 50% off, only $19.50 until December 24"
# Matthew, 2026-12-25T00:33Z: the New Year sale is 27% off, not 33% (ops launch/ORG/NEW-YEAR-27.md).
NEW_YEAR = ", 27% off, only $28.47 until January 31"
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
    if (selector === '[data-sale-bar]') return [];
    throw Error(`Unexpected selector ${selector}`);
  },
};
const dismissed = new Set(['kc-sale-hidden-HOLIDAY', 'kc-sale-hidden-NEWYEAR27']);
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
  const contentLeft = content.getBoundingClientRect().left;
  const buy = hero.querySelector('[data-buy="hero"]');
  const row = buy.parentElement;
  const label = buy.querySelector('.btn-label') || buy;
  const button = buy.getBoundingClientRect();
  const range = document.createRange();
  range.selectNodeContents(label);
  const boxes = Array.from(range.getClientRects());
  // Layout offsets ignore the reveal animation on cards outside the viewport.
  const card = hero.querySelector('[data-price-card]');
  const why = hero.querySelector('.whypay');
  const proof = hero.querySelector('.hero-proof');
  const [free, pro] = card.querySelectorAll('.pc-col');
  const cardBuy = pro.querySelector('[data-buy="hero-card"]');
  const refund = pro.querySelector('.pc-refund');
  const beside = (a, b) => a.offsetTop === b.offsetTop && a.offsetLeft + a.offsetWidth <= b.offsetLeft;
  const above = (a, b) => a.offsetTop + a.offsetHeight <= b.offsetTop;
  const output = document.createElement('script');
  output.type = 'application/json';
  output.id = 'buy-layout';
  output.textContent = JSON.stringify({
    text: label.innerText,
    width: innerWidth,
    lines: new Set(boxes.map(box => box.top)).size,
    left: Math.min(...boxes.map(box => box.left)),
    right: Math.max(...boxes.map(box => box.right)),
    buttonLeft: button.left,
    buttonRight: button.right,
    // Measure the hero content against the viewport, outside the decorative glow.
    heroFits: contentLeft >= 0 && contentLeft + content.scrollWidth <= innerWidth,
    rowOverflow: row.scrollWidth - row.clientWidth,
    pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    // 23 Dec 2026 (CEO): on a computer the scores and the card stand side by side in the first screen, as on 28 November.
    cardLayout: above(card, why) && (innerWidth >= 1200
      ? proof.offsetLeft + proof.offsetWidth <= card.offsetLeft && proof.offsetTop + 130 <= 900 && card.offsetTop <= 720
        && Math.abs(proof.offsetTop - card.offsetTop) < 60
      : above(why, proof)),
    planLayout: innerWidth > 560 ? beside(free, pro) : above(free, pro),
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
    # 16 Dec (CEO lever L13): Download is the first button, so the offer sits in the second one, then the funding line.
    # 21 Dec 2026 (CEO, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md): Buy follows Download with nothing between them, as on
    # 2 December. The 18 Dec plain-words line (free, no account, which Macs) opens the block below the price card; the version
    # line above the card still says free, M1 or newer and macOS 15+.
    assert re.search(
        r'<div class="cta-row hero-top-cta">\s*<a class="btn btn-primary hero-download"[^>]*>.*?</a>\s*'
        # 22 Dec 2026 (CEO): one line that only Windows visitors see may sit between Buy and the funding line.
        + re.escape(tag + markup) + r'</a>\s*'
        + r'(?:<p class="hero-fund" data-win-pro hidden>[^<]*</p>\s*<script>[^<]*</script>\s*)?' + r'<p class="hero-fund">',
        hero(page), re.S,
    )
    assert re.search(r'<div class="hero-more">\s*<p class="hero-fits">[^<]*no account[^<]*</p>', hero(page))
    assert re.search(r'<p class="trust">[^<]*Free[^<]*M1 or newer[^<]*macOS 15\+', hero(page))


def test_hero_offer_shares_the_buy_label_text_flow():
    _, markup = hero_buy(home())
    label = BUY_LABEL.fullmatch(markup)
    assert label and label[1] == BUY_TEXT
    assert label[3] == current().hero
    assert bool(label[2]) == (not label[3])


def test_hero_buy_allows_wrapping():
    page = home()
    generic = re.search(r"^\s*\.btn\s*\{([^{}]+)\}", page, re.M)
    assert generic and "white-space:nowrap;" in generic[1]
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
    assert result == [[False, HOLIDAY, "Buy Outlier Pro, 50% off, only $19.50 until December 24"]]


# 21 Dec 2026 (CEO, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md): Buy is beside Download again, as on 2 December, so its label takes
# two lines on a computer instead of a row of its own.
@pytest.mark.parametrize("width, lines", [(375, 2), (1280, 2)])
def test_hero_buy_label_fits_in_headless_chrome(tmp_path, width, lines):
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        pytest.skip("Chrome Headless Shell is unavailable")

    # The temporary page uses the real fonts and sale script with a fixed holiday clock.
    fonts = (ROOT / "fonts/fonts.css").read_text(encoding="utf-8")

    def inline_font(match):
        font = b64encode((ROOT / match[1]).read_bytes()).decode("ascii")
        return f"url('data:font/woff2;base64,{font}')"

    fonts = re.sub(r"url\('/(fonts/[^']+)'\)", inline_font, fonts)
    page = home().replace("<head>", '<head><meta http-equiv="Content-Security-Policy" '
                          'content="default-src \'none\'; script-src \'unsafe-inline\'; '
                          'style-src \'unsafe-inline\'; font-src data:; img-src data:">'
                          f'<script>Date.now = () => Date.parse("{TIMES[2][0]}");</script>', 1)
    page = re.sub(r'<link rel="stylesheet" href="/fonts/fonts\.css[^" ]*">',
                  lambda _: f"<style>{fonts}</style>", page)
    sale_script = (ROOT / "sale-bar.js").read_text(encoding="utf-8")
    page = re.sub(r'<script src="/sale-bar\.js[^" ]*" data-app="outlier" defer></script>',
                  lambda _: f'<script data-app="outlier">{sale_script}</script>', page)
    path = tmp_path / "home.html"
    path.write_text(page.replace("</body>", LAYOUT_PROBE + "</body>", 1), encoding="utf-8")
# A plain start first. Single-process mode is Chromium's unsupported mode: on this Mac it died with EXC_BREAKPOINT and put a crash
# box on the screen (chrome-headless-shell, 2026-12-17). It stays only as the fallback for a runner whose restrictions stop a
# plain start from producing any output at all.
    flags = [
        "--headless", "--no-sandbox",
        "--disable-gpu", "--mute-audio", "--disable-background-networking", "--disable-component-update",
        "--no-first-run", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND", "--hide-scrollbars",
        f"--user-data-dir={tmp_path / 'profile'}", f"--window-size={width},900",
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
    assert layout["text"] == BUY_TEXT + HOLIDAY, layout
    assert layout["lines"] == lines, layout
    assert layout["buttonLeft"] <= layout["left"] <= layout["right"] <= layout["buttonRight"], layout
    assert layout["heroFits"], layout
    assert layout["rowOverflow"] == 0, layout
    assert layout["pageOverflow"] == 0, layout
    assert layout["cardLayout"] and layout["planLayout"] and layout["refundBelowBuy"], layout


def test_hero_buttons_keep_the_phone_width():
    phone_rules = re.search(r"@media\s*\(max-width:440px\)\s*{((?:[^{}]+|\{[^{}]*\})*)}", home())
    assert phone_rules
    assert ".btn{width:100%;}" in phone_rules[1]
    assert ".cta-row{width:100%;}" in phone_rules[1]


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
