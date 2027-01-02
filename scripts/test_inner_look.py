"""Offline checks for the inner pages. No browser or external requests."""
from pathlib import Path
import hashlib
import re
import subprocess

import pytest

from compare_inner_pages import PRELOAD, content
from nav_cta_contrast_gate import contrast
from tap_space import BLOCK, RESERVE_ONLY
from test_help_pages_1120 import Page

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "css/outlier-inner.css"
PAGES = sorted(ROOT.glob("*/index.html")) + sorted(ROOT.glob("*/*/index.html"))


def test_every_inner_page_uses_one_shared_theme():
    # The two chip articles checked by test_question_pages_1202 forbid query strings.
    assert len(PAGES) >= 317
    # Both sheets carry the first 8 (inner) or 12 (bar) of their own sha256, so a returning visitor never keeps old colours.
    stamp = lambda name, size: f"/{name}?v={hashlib.sha256((ROOT / name).read_bytes()).hexdigest()[:size]}"
    barred = 0
    for page in PAGES:
        raw = page.read_text()
        head = raw.split("</head>")[0]
        bar = [stamp("css/topbar.css", 12)] if "data-topbar" in head else []  # the top bar's own sheet, second
        barred += bool(bar)
        assert re.findall(r'<link rel="stylesheet" href="([^"]+)"', head) == [stamp("css/outlier-inner.css", 8), *bar], page
        assert not re.search(r":root\s*\{|scroll-behavior:\s*smooth|#07060b", head), page
        if "location.replace(" in head:
            assert head.index("location.replace(") < head.index('rel="stylesheet"')
            assert '<noscript><link rel="stylesheet"' in head and PRELOAD not in head
            assert 'referrerpolicy="no-referrer"></noscript>' in head
            continue
        assert head.count(PRELOAD) == 1, page
        assert BLOCK in head or RESERVE_ONLY in head, page
        if 'class="pbox"' in raw:
            assert head.count("<style data-pbox-style>") == 1, page
        assert 'class="nav-logo"' not in raw or 'src="/brand/outlier-mark-white.svg"' in raw, page
        assert head.count('classList.add("kc-sale-space")') == 1, page
        assert head.index('classList.add("kc-sale-space")') < head.index('/sale-bar.js'), page
        assert "/js/scene.js" not in raw and "/css/outlier-home.css" not in raw, page


def test_shared_theme_and_mobile_overflow():
    css = CSS.read_text()
    for token in ("#4b1aa6", "#1c0748", "#cdb4ff", "#d9c8ff", "#f6f4fc", "Hanken Grotesk",
                  ".kc-sale", ".nav-inner", ".crumbs", ".pbox-btns", ".foot", ":focus-visible"):
        assert token in css
    assert not re.search(r"@import|@keyframes|(?:animation|transition|transform|scroll-behavior)\s*:", css)
    for path in re.findall(r'''url\(['"]?([^'")]+)''', css):
        assert path.startswith("/") and (ROOT / path.lstrip("/")).is_file()
    assert re.search(r"\bpre\b[^{}]*\{[^}]*overflow-x: auto", css)
    assert re.search(r"\.table-scroll\b[^{}]*\{[^}]*overflow-x: auto", css)
    assert re.search(r"\bcode\b[^{}]*\{[^}]*overflow-wrap: anywhere", css)
    assert "overflow-x: hidden" not in css and "overflow-x: clip" not in css
    assert "font-display: optional" in css


def test_every_table_has_a_local_scroll_region():
    css = CSS.read_text()
    bare = ":is(.wrap, article, .quick-answer) > table"
    assert bare + " { display: block }" in css
    scroll = re.search(r"([^{}]+)\{\s*overflow-x: auto; max-width: 100%", css)[1]
    for selector in (bare, ".table-scroll", ".chk-wrap", 'div[style*="overflow-x:auto"]', "pre"):
        assert selector in scroll
    for page in PAGES:
        tree = Page(page.read_text()).root
        for table in tree.find("table"):
            parent = table.parent
            classes = parent.attrs.get("class", "").split()
            assert (parent.tag == "article" or set(classes) & {"wrap", "quick-answer", "table-scroll", "chk-wrap"}
                    or parent.tag == "div" and "overflow-x:auto" in parent.attrs.get("style", "")
                    # Two short columns in the pricing card: measured at 320 px, nothing sticks out.
                    or table.attrs.get("class") == "pro-memory" and "pbox" in classes), page


def test_text_contrast_on_paper_and_the_sale_strip():
    colors = dict(re.findall(r"--([\w-]+):\s*#([\da-f]{6});", CSS.read_text()))

    def rgb(name):
        return dict(zip("rgb", bytes.fromhex(colors.get(name, name))))

    for text, surface in (("text", "paper"), ("text-mid", "paper"), ("purple", "paper"),
                          ("text", "amber"), ("ffffff", "43169a"), ("ffffff", "purple"),
                          ("2a0b5f", "ffbf5e"), ("ede6fc", "purple")):
        assert contrast(rgb(text), rgb(surface)) >= 4.5, (text, surface)


def test_reservation_follows_the_real_strip():
    # Check both sides of every boundary using the bar's own schedule.
    script = RESERVE_ONLY.split("<script>")[1].split("</script>")[0]
    subprocess.run(["node", "-e", r"""
const assert = require('node:assert/strict');
const kit = require('./sale-bar.js');
const run = new Function('document', 'sessionStorage', process.argv[1]);
for (const {starts, ends, name} of kit.SALES) {
  for (const time of [starts-1, starts, ends-1, ends]) {
    Date.now = () => time;
    const offer = kit.state(time, 'outlier');
    for (const mode of ['fresh', 'closed', 'otherPrice', 'blocked']) {
      const classes = new Set();
      let click;
      const document = {
        documentElement: {classList: {add: k => classes.add(k), remove: k => classes.delete(k)}},
        addEventListener(name, fn) { assert.equal(name, 'click'); click = fn; }
      };
      const key = 'kc-sale-hidden-' + name + ' $';
      const storage = {['unrelated-' + key + '16.99']: '1', 'kc-sale-hidden-Other sale $16.99': '1'};
      if (mode === 'closed') storage[key + '16.99'] = '1';
      if (mode === 'otherPrice') storage[key + '28.47'] = '1';
      run(document, mode === 'blocked' ? new Proxy({}, {
        ownKeys() { throw Error('session storage unavailable'); }
      }) : storage);
      const visible = !!offer && mode !== 'closed' && mode !== 'otherPrice';
      assert.equal(classes.has('kc-sale-space'), visible);
      if (visible) {
        click({target: {closest: () => null}});
        assert.ok(classes.has('kc-sale-space'));
        click({target: {closest: s => s === '.kc-sale [aria-label="Hide the sale bar"]'}});
        assert.equal(classes.size, 0);
      }
    }
  }
}
""", script], check=True, cwd=ROOT)


@pytest.mark.parametrize("old,new", [
    ("<title>Title", "<title>Other"), ('content="Description"', 'content="Other"'),
    ('"price":"1"', '"price":"2"'), ("<h2>B", "<h3>B"), ("Hi there", "Hi  there"),
    ("Buy", "Try"), ("?src=x", "?src=y"), ("file.dmg", "file.exe"),
    ("#section", "#other"), ("let x=0", "let x=1"),
])
def test_comparison_detects_changes(old, new):
    page = ('<head><title>Title</title><meta name="description" content="Description">'
            '<script type="application/ld+json">{"price":"1"}</script><script>let x=0</script></head>'
            '<body><h1>A</h1><h2>B</h2><p>Hi there</p><a href="/buy/?src=x">Buy</a>'
            '<a href="/file.dmg">Free</a><a href="#section">More</a></body>')
    assert content(page) != content(page.replace(old, new))


def test_amber_words_stay_on_the_dark_box_and_the_hero_date_is_readable():
    """2026-12-29: amber on the white closing box (1.5:1) and a date in its own pill's colour (1.0:1) were both invisible."""
    price = (ROOT / "pricing/index.html").read_text()
    assert "h1 + .pbox .pro-fit strong { color: var(--amber); }" in price
    assert not re.search(r"(?m)^\s*\.pro-fit strong\s*\{[^}]*amber", price)
    assert ".hero .updated-pill { color: #43169a }" in CSS.read_text()
