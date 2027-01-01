"""The next price appears once per offer, even after a platform switch or a cached page restore."""
from datetime import datetime
from html import unescape
import re

import pytest

from apply_offer import HERO, LINE, META_COPY, PRODUCT, hero_span, render
from offer_source import ROOT, STANDARD, current, offer_at
import product_box
from sitemap_lastmod_from_content import page_path, sitemap_entries
from test_thank_you_sale_lines import run_node
import typed_url_pages
import windows_switch


SITEMAP = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
BODY = re.compile(r"<body\b[^>]*>(.*?)</body>", re.I | re.S)
NON_TEXT = re.compile(r"<!--.*?-->|<(script|style|template)\b[^>]*>.*?</\1>", re.I | re.S)
HOLIDAY = offer_at(datetime.fromisoformat("2026-12-24T12:00:00+00:00"))
JANUARY = offer_at(datetime.fromisoformat("2026-12-25T05:00:00+00:00"))
EXPIRED = offer_at(datetime.fromisoformat("2027-02-01T05:00:00+00:00"))
SALE = f"Only {JANUARY.price} until January 31"
EXTRA = {"docs/index.html": 1, "learn/what-is-127-0-0-1-8766/index.html": 1,
         "best/local-llm-mac-one-time/index.html": 1, "download/index.html": 2,
         "pricing/index.html": 1, "index.html": 4}


def check_lines(raw, name, offer):
    count = int(name in product_box.TOP_BUY) + EXTRA.get(name, 0)
    body = NON_TEXT.sub("", BODY.search(raw)[1])
    if name == "index.html":
        # The home stylesheet hides the old inline label. Check the four visible paragraphs separately.
        assert 'href="/css/outlier-home.css?' in raw
        css = (ROOT / "css/outlier-home.css").read_text()
        assert re.search(r'\[data-sale-offer\], [^{]+\{ display: none \}', css)
        assert HERO.findall(body) == [hero_span(offer)]
        assert 'Buy Outlier Pro' + hero_span(offer) + '</span></a>' in body
        body = HERO.sub("", body)
    assert not HERO.search(body), name
    lines = list(LINE.finditer(body))
    assert len(lines) == count, name
    assert sum('class="pbox-offer"' in m[1] for m in lines) == int(name in product_box.TOP_BUY), name
    assert sum('class="offer once"' in m[1] for m in lines) == int(name == "index.html"), name
    for m in lines:
        line = offer.once_line if 'class="offer once"' in m[1] else offer.line
        if 'class="pbox-offer"' in m[1] and offer.hero:
            line = line.replace(f"Then {offer.then}.", f'<span class="pbox-next">Then {offer.then}.</span>')
        assert m[0] == m[1] + (f">{line}</p>" if offer.hero else " hidden></p>"), name
    # Catch unmarked, split and repeated sentences outside the renderer too.
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", body)).split())
    january = text.lower().count(SALE.lower()) + text.lower().count(SALE.replace(" until ", " once until ").lower())
    assert january == (count + int(name == "pricing/index.html") if offer == JANUARY else 0), name
    assert len(re.findall(r"\bThen\s+\$[\d.]+", text)) == (count if offer.hero else 0), name
    assert not any(re.search(r"\bThen\s+\$", unescape(meta)) for meta in META_COPY.findall(raw)), name
    if count and offer == STANDARD:
        prices = [m[0] for m in PRODUCT.finditer(body)]
        assert prices and all(price.endswith(STANDARD.price) for price in prices), name


@pytest.mark.parametrize("url", SITEMAP, ids=lambda url: url.removeprefix("https://outlier.host"))
def test_sitemap_sale_lines(url):
    page = page_path(ROOT, url)
    name = page.relative_to(ROOT).as_posix()
    raw = page.read_text(encoding="utf-8")
    check_lines(raw, name, current())
    if name in product_box.TOP_BUY or name in EXTRA:
        for offer in (HOLIDAY, STANDARD, JANUARY, EXPIRED):
            raw = render(raw, offer, name)
            check_lines(raw, name, offer)


def test_regenerated_boxes_and_download():
    for name in product_box.TOP_BUY.keys() | product_box.ANSWER_BUY:
        raw = (ROOT / name).read_text()
        new = product_box.top_buy(raw, name)
        check_lines(new, name, current())
        assert new == raw, name
        if name in product_box.TOP_BUY:
            row = product_box._TOP_BUY_BLOCK.search(new)[0]
            assert len(LINE.findall(row)) == 1 and '</a></p>\n<p class="pbox-offer" data-hero-sale' in row, name
    download = typed_url_pages.build("download")
    check_lines(download, "download/index.html", current())
    assert download == (ROOT / "download/index.html").read_text()
    # The platform switch hides the parent, so it cannot unhide an expired offer.
    panel = re.search(r'<section data-after="mac" style="--amber:var\(--text\)">(.*?)</section>', download, re.S)
    assert panel and len(LINE.findall(panel[1])) == 1


def test_windows_round_trip_keeps_the_pages_offer():
    url = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    assert url
    for name in sorted((windows_switch.EDITS.keys() & product_box.TOP_BUY.keys()) | {"download/index.html"}):
        raw = (ROOT / name).read_text()
        for offer in (JANUARY, HOLIDAY, EXPIRED):
            page = render(raw, offer, name)
            off = windows_switch.render(page, name, None)
            check_lines(off, name, offer)
            assert windows_switch.render(off, name, None) == off, name
            assert windows_switch.render(off, name, url) == page, name


def test_next_prices_follow_checkout():
    assert HOLIDAY.line == f"Only {HOLIDAY.price} until December 24. Then {STANDARD.price}."
    assert JANUARY.line == f"{SALE}. Then {EXPIRED.price}."
    assert EXPIRED == STANDARD and not EXPIRED.line


@pytest.mark.parametrize("replacement", [SALE, SALE + ". Then $38.", JANUARY.line + f" Then {STANDARD.price}."])
def test_reject_incomplete_wrong_and_repeated_prices(replacement):
    name = "about/index.html"
    raw = render((ROOT / name).read_text(), JANUARY, name)

    def marked(text):
        return re.sub(r'Then \$\d+\.', r'<span class="pbox-next">\g<0></span>', text)

    assert raw.count(marked(JANUARY.line)) == 1
    with pytest.raises(AssertionError):
        check_lines(raw.replace(marked(JANUARY.line), marked(replacement)), name, JANUARY)


def test_late_script_on_cached_pages_and_expiry_during_a_press():
    # Start with actual cached paragraphs. Restore twice, hold Buy across expiry, then release.
    lines = []
    for name in sorted((product_box.TOP_BUY.keys() | EXTRA.keys()) - {"index.html"}):
        cached = render((ROOT / name).read_text(), HOLIDAY, name)
        lines.extend(m[0] for m in LINE.finditer(cached))
    assert len(lines) == len(product_box.TOP_BUY) + sum(EXTRA.values()) - EXTRA["index.html"]
    states = run_node(r"""
const {lines, script} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const nodes = lines.map(s => ({tagName:'P', hidden:false, textContent:s.replace(/<[^>]+>/g, '')}));
const events = {}, document = {
  querySelectorAll: s => s.includes('[data-hero-sale]') ? nodes : [],
  querySelector: () => null, addEventListener: (event, fn) => events[event] = fn
};
const state = () => [...new Set(nodes.map(n => n.hidden + ':' + n.textContent))];
const end = Date.parse('2027-02-01T04:59:59Z');
let now = end - 1;
const before = state();
require('vm').runInNewContext(script, {document, Date:{now:()=>now}, clearTimeout(){}, setTimeout(){},
  addEventListener: (event, fn) => events[event] = fn});
events.pageshow();
events.pageshow();
const after = state();
document.hold = true;
now = end;
events.visibilitychange();
const held = state();
document.hold = false;
document.refreshOffer();
const released = state();
now = Date.parse('2027-02-01T05:00:00Z');
events.pageshow();
process.stdout.write(JSON.stringify([before,after,held,released,state()]));
""", {"lines": lines, "script": (ROOT / "js/offer-price.js").read_text()})
    assert states == [["false:" + HOLIDAY.line], ["false:" + JANUARY.line],
                      ["false:" + JANUARY.line], ["true:"], ["true:"]]
