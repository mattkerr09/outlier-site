"""Check the pricing page order and the two generated pages offline."""
from html import escape
import json
from pathlib import Path
from offer_source import current, offer_date
import re

from sitemap_test_helpers import assert_sitemap_lastmod

import pytest

import typed_url_pages

ROOT = Path(__file__).resolve().parents[1]
OFFER = f'<p class="pbox-price">Outlier Pro is only <span data-pbox-regular>{current().once}</span> for a lifetime licence. No subscription.</p>'
REASONS = '<p>Runs on your own chip. Chat privately with Wi-Fi off. On Mac, Pro adds bigger models and the coding agent.</p>'
BUY_LINK = re.compile(r'<a class="pbox-buy" href="([^"]+)"')
# "50% off" is allowed: Matthew Kerr, 2026-12-06, "it needs to say 50% off, not the price."
SALE_COPY = re.compile(
    r"Black Friday|December 2\b|\bsave\s+|\bwas\s+\$|"
    r"</?(?:s|del)(?=[\s/>])|line-through",
    re.I,
)


def page_path(slug):
    return ROOT / slug / "index.html"


@pytest.fixture
def pricing():
    return page_path("pricing").read_text(encoding="utf-8")


def schema(raw, kind):
    entries = [
        json.loads(block)
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)
    ]
    (entry,) = [entry for entry in entries if entry.get("@type") == kind]
    return entry


def test_first_buy_before_first_section(pricing):
    buy = BUY_LINK.search(pricing)
    assert buy and buy[1] == "https://outlier.host/buy/outlier?src=pricing-page"
    assert buy.start() < pricing.index("<h2>")


@pytest.mark.parametrize("slug", ["pricing", "download"])
def test_offer_before_first_buy(slug):
    raw = page_path(slug).read_text(encoding="utf-8")
    box = re.search(r'</h1>\s*<div class="pbox" data-pbox="answer">(.*?)</div>', raw, re.S)
    assert box
    line = f'<p data-hero-sale>{current().line}</p>' if current().hero else '<p data-hero-sale hidden></p>'
    offer = f'<p>Outlier is AI without the data center.</p>\n{OFFER}\n{line}\n{REASONS}\n'
    assert box[1].lstrip().startswith(offer)
    buttons = re.search(r'<p class="pbox-btns">(.*?)</p>', box[1], re.S)
    assert buttons
    label = "Buy Outlier Pro"
    if slug == "pricing":
        suffix = current().hero or f", {current().once}"
        label += f"<span data-pricing-buy-offer>{suffix}</span>"
    expected = [("pbox-buy", label), ("pbox-dl", "Download for Mac")]
    # 14 Dec (CEO): once data/windows_release.json is live, windows_switch.py adds the Windows button after Mac.
    from windows_switch import RECORD, live_installer_url
    if live_installer_url(ROOT / RECORD):
        expected.append(("pbox-dl", "Download for Windows"))
    assert re.findall(r'<a class="(pbox-buy|pbox-dl)"[^>]+>(.*?)</a>', buttons[1]) == expected


def test_refund_inside_first_buy_box(pricing):
    buy = BUY_LINK.search(pricing)
    assert buy
    boxes = re.finditer(r'<div class="pbox"[^>]*>.*?</div>', pricing, re.S)
    (box,) = [box for box in boxes if box.start() < buy.start() < box.end()]
    assert "30 days, no questions asked" in box[0]


def test_end_box_after_faq(pricing):
    faq_start = pricing.index("<h2>Pricing FAQ</h2>")
    back_link = pricing.index("← Back to outlier.host")
    faq = pricing[faq_start:back_link]
    answers = list(re.finditer(r"<h3>[^<]+</h3>\s*<p>.*?</p>", faq, re.S))
    end_box = re.search(r'<div class="pbox" data-pbox="end">.*?</div>', faq, re.S)
    assert end_box and end_box.start() >= answers[-1].end()
    buy = BUY_LINK.search(end_box[0])
    assert buy and buy[1] == "https://outlier.host/buy/outlier?src=pricing-box-end"


# 2026-12-28 (CEO): the page says how to turn memory on.
@pytest.mark.parametrize("slug,expected", [("pricing", max(offer_date(), "2026-12-28")), ("download", max(offer_date(), "2026-12-28"))])
def test_page_dates_agree(slug, expected):
    raw = page_path(slug).read_text(encoding="utf-8")
    assert_sitemap_lastmod(ROOT, f"https://outlier.host/{slug}/")
    dates = {
        "visible": re.findall(r'<p class="updated-pill">Last updated ([^<]+)</p>', raw),
        "json-ld": schema(raw, "WebPage")["dateModified"],
    }
    assert dates == {"visible": [expected], "json-ld": expected}


@pytest.mark.parametrize("slug", ["pricing", "download"])
def test_no_sale_copy(slug):
    assert not SALE_COPY.search(page_path(slug).read_text(encoding="utf-8"))


@pytest.mark.parametrize("slug", ["pricing", "download"])
def test_build_matches_file(slug):
    assert typed_url_pages.build(slug).encode("utf-8") == page_path(slug).read_bytes()


def test_faq_has_current_price(pricing):
    question = "What do Outlier and the bundle cost?"
    answer = f"Outlier is {current().once} and the bundle is {current().bundle}. Nano and Lite stay free."
    assert "What happens after December 2?" not in pricing
    entry = schema(pricing, "FAQPage")["mainEntity"][1]
    assert entry["name"] == question
    assert entry["acceptedAnswer"]["text"] == answer
    marked_answer = escape(answer).replace(current().price, f'<span data-pro>{current().price}</span>')
    marked_answer = marked_answer.replace(current().bundle, f'<span data-bundle-price>{current().bundle}</span>')
    assert f"<h3>{escape(question)}</h3>\n    <p>{marked_answer}</p>" in pricing


@pytest.mark.parametrize("slug", ["pricing", "download"])
def test_rival_gate_knows_only_our_exact_sale_line(tmp_path, slug):
    """The next price stands in our own sale line. The same figure said of a rival, or a changed line, still needs a date."""
    import claim_freshness_gate as gate
    raw = page_path(slug).read_text(encoding="utf-8")
    line = f"<p data-hero-sale>{current().line}</p>"
    if not current().line:
        pytest.skip("no sale is running")
    page = tmp_path / slug / "index.html"
    page.parent.mkdir()

    def prose(text):
        page.write_text(text, encoding="utf-8")
        return "".join(gate.read_page(page).prose)
    # Download has a second offer in the Mac instructions shown after a click.
    box = re.search(r'<div class="pbox" data-pbox="answer">(.*?)</div>', raw, re.S)
    assert box and box[1].count(line) == 1
    if slug == "download":
        panel = re.search(r'<section data-after="mac"[^>]*>(.*?)</section>', raw, re.S)
        assert panel and panel[1].count(line) == 1 and panel.start() > box.end()
    assert raw.count(line) == (2 if slug == "download" else 1)
    assert current().line not in prose(raw)
    rival = f"LM Studio Pro costs {current().then} a month."
    changed = current().line.replace("Then ", "LM Studio is ")
    for match in re.finditer(re.escape(line), raw):
        before, after = raw[:match.start()], raw[match.end():]
        assert rival in prose(before + f"{line}<p>{rival}</p>" + after)
        assert changed in prose(before + line.replace(current().line, changed) + after)
