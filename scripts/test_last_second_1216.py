"""A sale ends at the same millisecond in the sale bar, in every stored or scripted price and at checkout.

Every SALES entry ends at xx:59:59.000 UTC, when Dodo stops taking the code. Until 21 Dec 2026 the site ran one second
longer (ends + 1000) to cover the gap between two sales, and so named a price checkout no longer gave. The kit master moved
to the exact end on 20 Dec (PORT-2026-12-16-last-second.md, 20 Dec update). The sale bar, the price script and the static
writer must all use `ends` and must agree at every millisecond around a boundary.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

import pytest

import apply_offer
import offer_source
import verify_live_offer

ROOT = Path(__file__).resolve().parents[1]
KIT_MASTER = Path.home() / "ops" / "kit" / "sale-bar" / "sale-bar.js"
SALE_BAR = ROOT / "sale-bar.js"
END_EDGE_LINES = (
    "function endEdge(s) { return s.ends; }",
    "if (now >= SALES[i].starts && now < endEdge(SALES[i])) { return SALES[i]; }",
    "left: leftText(endEdge(s) - now)",
)


def iso_ms(text):
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)


def bar_prices(stamps):
    """What sale-bar.js itself says for Outlier at each millisecond: [name, price] or None."""
    script = ("const kit = require('./sale-bar.js');"
              "const out = JSON.parse(process.argv[1]).map(t => { const s = kit.state(t, 'outlier');"
              " return s ? [s.name, s.price] : null; });"
              "console.log(JSON.stringify(out));")
    reply = subprocess.run(["node", "-e", script, json.dumps(stamps)], cwd=ROOT, capture_output=True,
                           text=True, timeout=60, check=True)
    return json.loads(reply.stdout)


def around_every_edge():
    stamps = []
    for start, end, *_ in offer_source.SALES:
        stamps += [start - 1, start, start + 1, end - 1, end, end + 1, end + 500, end + 999, end + 1000, end + 1001]
    return sorted(set(stamps))


def test_the_sale_bar_ends_with_the_checkout_code_and_new_year_follows():
    end, january, february = (iso_ms(x) for x in ("2026-12-25T04:59:59Z", "2026-12-25T05:00:00Z", "2027-02-01T04:59:59Z"))
    # Matthew via CEO, 21 Dec 2026: the New Year sale starts the moment Holiday ends, 2026-12-25T05:00:00Z (kit 2d50ac92ff).
    holiday, new_year = ["Holiday sale", "$16.99"], ["New Year sale", "$16.99"]
    assert bar_prices([end - 1, end, january - 1, january, february - 1, february]) == [
        holiday, None, None, new_year, new_year, None]


def test_the_sale_bar_the_static_writer_and_the_price_script_agree_at_every_edge():
    stamps = around_every_edge()
    bar = bar_prices(stamps)
    list_price = offer_source.STANDARD.price
    for stamp, said in zip(stamps, bar):
        mine = offer_source.at_ms(stamp)
        assert mine.price == (said[1] if said else list_price), datetime.fromtimestamp(stamp / 1000, timezone.utc)
    # The price script's rows hold [start, edge, ...]: the edge must be the sale bar's end edge.
    rows = re.findall(r"\[(\d+),(\d+),\"(\$[\d.]+)\"", (ROOT / "js/offer-price.js").read_text())
    assert [(int(a), int(b)) for a, b, _ in rows] == [(s, e) for s, e, *_ in offer_source.SALES]


def test_no_check_uses_another_end():
    text = SALE_BAR.read_text()
    assert "<= SALES[i].ends" not in text and "s.ends + 1000" not in text
    assert not re.search(r"end \+ 1(?!\d)", (ROOT / "scripts/offer_source.py").read_text())
    for line in END_EDGE_LINES:
        assert text.count(line) == (2 if line.startswith("left:") else 1), line


END_INSTANT = re.compile(r"Date\.UTC\(\s*20\d\d,\s*\d+,\s*\d+,\s*4,\s*59,\s*59\s*\)")
OLD_EDGE = re.compile(r"<=\s*\(?\s*(?:\w+\.)?ends\b|<=\s*\(?\s*s\[2\]|\bends\b[\]\)'\"]*\s*>=|\bs\[2\]\s*>=|\[['\"]ends['\"]\]\s*>=")


def test_no_page_or_script_keeps_its_own_inclusive_end_check():
    """Every tracked page and script that holds a sale end (Date.UTC(..., 4, 59, 59)) must end the sale at
    end itself: no <= end and no added second. thank-you.html and the tap-space block on 218 pages carried their
    own copies of the table (Opus reviews, 2026-12-16)."""
    tracked = subprocess.run(["git", "ls-files", "*.html", "*.js", "*.py"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout.split()
    holders = {}
    for name in tracked:
        if name.startswith("scripts/test_") or name == "scripts/verify_live_offer.py":
            continue
        text = (ROOT / name).read_text(encoding="utf-8", errors="ignore")
        if END_INSTANT.search(text):
            holders[name] = text
    assert {"sale-bar.js", "thank-you.html", "index.html", "scripts/tap_space.py"} <= set(holders), sorted(holders)[:8]
    assert len(holders) >= 200, len(holders)
    for name, text in holders.items():
        assert not OLD_EDGE.search(text), f"{name}: keeps an inclusive end"
        assert not re.search(r"(?:ends|s\[2\]) \+ 1000", text), f"{name}: runs a second past checkout"


def test_the_tap_space_script_ends_the_sale_with_the_sale_bar():
    """The script copied into 218 pages decides whether to reserve room for the sale bar. If it says no while
    sale-bar.js says yes, the page jumps under a tap (the defect tap safety exists to stop)."""
    import tap_space
    body = re.search(r"<script>(.*)</script>", tap_space.SALE_SPACE_SCRIPT, re.S)[1]
    program = ("const stamps = JSON.parse(process.argv[1]); const out = [];"
               "for (const t of stamps) { const document = { documentElement: { classList: { add() {} } } };"
               " Date.now = () => t; (new Function('document', 'sessionStorage', " + json.dumps(body) + "))"
               "(document, { getItem() { return null; } }); out.push(document.outlierSaleCode()); }"
               "console.log(JSON.stringify(out));")
    stamps = {"2026-12-06T08:16:43.999Z": "", "2026-12-06T08:16:44.000Z": "HOLIDAY",
              "2026-12-25T04:59:58.999Z": "HOLIDAY", "2026-12-25T04:59:59.000Z": "",
              "2026-12-25T04:59:59.999Z": "", "2026-12-25T05:00:00.000Z": "NEWYEAR27",
              "2027-02-01T04:59:58.999Z": "NEWYEAR27", "2027-02-01T04:59:59.000Z": ""}
    reply = subprocess.run(["node", "-e", program, json.dumps([iso_ms(t) for t in stamps])], cwd=ROOT,
                           capture_output=True, text=True, timeout=60, check=True)
    assert dict(zip(stamps, json.loads(reply.stdout))) == stamps


def test_the_sale_ends_where_the_kit_master_ends_it():
    """Asks both files, not their wording. They agree at every edge but one named second: from 04:59:59Z on 1 February the site says
    $39, while the kit and the checkout keep the sale price until 05:00:00Z (scripts/kit_edge.py)."""
    if not KIT_MASTER.is_file():
        pytest.skip("Sale bar kit master is absent")
    stamps = ["2026-12-06T08:16:43.999Z", "2026-12-06T08:16:44.000Z", "2026-12-25T05:00:00.000Z", "2026-12-31T00:00:00.000Z",
              "2027-02-01T04:59:58.999Z", "2027-02-01T04:59:59.000Z", "2027-02-01T04:59:59.999Z", "2027-02-01T05:00:00.000Z"]
    script = ("const kit = require(process.argv[1]); console.log(JSON.stringify(JSON.parse(process.argv[2]).map(t => {"
              " const s = kit.state(t, 'outlier'); return s ? [s.name, s.price] : null; })));")
    site, kit = (json.loads(subprocess.run(["node", "-e", script, str(f), json.dumps([iso_ms(t) for t in stamps])],
                                           capture_output=True, text=True, timeout=60, check=True).stdout) for f in (SALE_BAR, KIT_MASTER))
    assert {t: (a, b) for t, a, b in zip(stamps, site, kit) if a != b} == {
        t: (None, ["New Year sale", "$16.99"]) for t in stamps[5:7]}
    assert site[4] == ["New Year sale", "$16.99"] and site[7] is None


def test_the_live_check_maps_urls_and_reads_the_clock(monkeypatch):
    assert verify_live_offer.file_name("https://outlier.host/") == "index.html"
    assert verify_live_offer.file_name("https://outlier.host/macs/m4-imac/") == "macs/m4-imac/index.html"
    assert verify_live_offer.file_name("https://outlier.host/privacy.html?x=1") == "privacy.html"
    monkeypatch.setenv("OUTLIER_OFFER_NOW", "2026-12-25T05:00:00Z")
    assert verify_live_offer.now_utc() == datetime(2026, 12, 25, 5, tzinfo=timezone.utc)


def test_the_live_check_reads_the_prices_in_llms_txt():
    # 2026-12-22: the sale price gained "until December 24", and the check silently matched nothing.
    offer = offer_source.current()
    llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
    assert verify_live_offer.wrong_llms_prices(llms, offer) == []
    assert verify_live_offer.wrong_llms_prices(llms.replace(offer.price, "$9.99"), offer) == ["$9.99", "$9.99"]
    assert verify_live_offer.wrong_llms_prices("no price here", offer)


def test_the_live_check_fails_when_the_stored_offer_is_one_boundary_behind():
    """Fixed clocks, so this test says the same thing today and after each boundary."""
    name = "pricing/index.html"
    at = lambda *when: offer_source.offer_at(datetime(*when, tzinfo=timezone.utc))
    december, january, list_price = at(2026, 12, 16, 12), at(2026, 12, 25, 5), at(2027, 2, 1, 5)
    stored = apply_offer.render((ROOT / name).read_text(), december, name)
    assert not verify_live_offer.stale_page(name, stored, december)
    assert verify_live_offer.stale_page(name, stored, january)
    assert verify_live_offer.stale_page(name, stored, list_price)
    assert apply_offer.render(stored, january, name) != stored
