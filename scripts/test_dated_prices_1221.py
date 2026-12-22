"""A sale price says when it ends where a search engine or an assistant reads it (CEO, 21 Dec 2026)."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

import pytest

import apply_offer
from offer_source import SALES, STANDARD, at_ms, end_edge

ROOT = Path(__file__).resolve().parents[1]
DESCRIPTIONS = {"vs/outlier-vs-tabnine/index.html": "Outlier is a Mac app for ",
                "how-to/upgrade-to-the-pro-tier/index.html": "Plus tiers for "}
MOMENTS = [t for start, end, *_ in SALES for t in (start - 1, start, end, end_edge(end))]


def paid(text):
    found = []
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        found += [o for o in json.loads(raw).get("offers", []) if o.get("name") == "Outlier Lifetime Licence"]
    assert len(found) == 1
    return found[0]


@pytest.mark.parametrize("ms", MOMENTS)
def test_python_and_the_browser_write_the_same_dated_price(ms):
    offer = at_ms(ms)
    pages = {}
    for name in ("index.html", *DESCRIPTIONS):
        # Twice, starting from another moment: a second pass must neither keep an old date nor add one.
        text = apply_offer.render((ROOT / name).read_text(), SALES and at_ms(SALES[0][0]), name)
        pages[name] = apply_offer.render(text, offer, name)
        assert apply_offer.render(pages[name], offer, name) == pages[name]
    home = paid(pages["index.html"])
    assert home["price"] == offer.price[1:]
    assert home.get("priceValidUntil", "") == offer.valid
    for name, lead in DESCRIPTIONS.items():
        found = re.findall(re.escape(lead) + r"\$[^,.]*(?:\.\d\d)?[^,.]*", pages[name])
        assert len(found) >= 4 and set(found) == {lead + offer.once + (offer.until and " " + offer.until)}
    if offer.name:
        shown = datetime.strptime(offer.valid, "%Y-%m-%d")
        assert offer.until == f"until {shown:%B} {shown.day}"
    else:
        assert offer == STANDARD and not offer.valid

    script = """
const [src, ms, metas, json] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const nodes = [...metas.map(content => ({tagName: 'META', content})), ...json.map(textContent => ({tagName: 'SCRIPT', textContent}))];
global.document = {body: {}, querySelector: () => null, addEventListener() {},
  querySelectorAll: s => s.startsWith('meta') ? nodes : []};
global.addEventListener = () => {}; global.MutationObserver = class { observe() {} };
global.setTimeout = () => 0; global.clearTimeout = () => {};
Date.now = () => ms; eval(src);
process.stdout.write(JSON.stringify(nodes.map(n => n.content ?? n.textContent)));
"""
    for name, text in pages.items():
        old = apply_offer.render(text, at_ms(SALES[-1][0]), name)
        carriers = [(re.findall(r'<meta [^>]*content="([^"]*\$[^"]*)"', t),
                     re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)) for t in (old, text)]
        got = json.loads(subprocess.run(
            ["node", "-e", script], input=json.dumps([(ROOT / "js/offer-price.js").read_text(), ms, *carriers[0]]),
            capture_output=True, text=True, check=True).stdout)
        assert got == carriers[1][0] + carriers[1][1], name


def test_llms_txt_dates_both_prices():
    # CEO, 22 Dec 2026: both sales, each with its last day and year, so a copy read in January is still right.
    text = (ROOT / "llms.txt").read_text()
    assert re.findall(apply_offer.LLMS_PRICES, text) == [apply_offer.dated_prices(datetime.now(timezone.utc))] * 2
    # An Outlier price anywhere else in the file would not follow the sale.
    assert not re.search(r"\$(19\.50|26\.13|39)(?!\d|\.\d)", re.sub(apply_offer.LLMS_PRICES, "", text))


@pytest.mark.parametrize("when,want", [
    ("2026-12-22T12:00:00+00:00", "50% off, only $19.50 until December 24, 2026. Then 33% off, only $26.13 until January 31, 2027."),
    ("2026-12-25T05:00:00+00:00", "33% off, only $26.13 until January 31, 2027."),
    ("2027-02-01T05:00:00+00:00", "It costs $39."),
])
def test_the_price_statement_on_each_side_of_each_change(when, want):
    got = apply_offer.dated_prices(datetime.fromisoformat(when))
    assert got == want and re.fullmatch(apply_offer.LLMS_PRICES, got)
