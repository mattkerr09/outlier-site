"""RULES 101: a sale stays on through its last second, in the sale bar and in every stored or scripted price.

Every SALES entry ends at xx:59:59.000 UTC. The old checks (`now <= ends`, a row edge of ends + 1) showed the list price
for up to 999 ms before 2027-01-01T05:00Z and 2027-02-01T05:00Z. The sale bar, the price script and the static writer must
all use the same edge, ends + 1000, and must agree at every millisecond around a boundary.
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
    "function endEdge(s) { return s.ends + 1000; }",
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


def test_the_sale_bar_runs_through_its_last_second():
    january, february = iso_ms("2027-01-01T05:00:00Z"), iso_ms("2027-02-01T05:00:00Z")
    got = dict(zip(["dec", "jan0", "jan1", "feb"], bar_prices(
        [january - 1, january, january + 1, february - 1])))
    assert got["dec"] == ["Holiday sale", "$19.50"]  # 04:59:59.999Z is still December
    assert got["jan0"] == ["New Year sale", "$26.13"]  # 05:00:00.000Z is January
    assert got["jan1"] == ["New Year sale", "$26.13"]
    assert got["feb"] == ["New Year sale", "$26.13"]  # 2027-02-01T04:59:59.999Z is still January's sale
    assert bar_prices([february]) == [None]  # 05:00:00.000Z: list price


def test_the_sale_bar_the_static_writer_and_the_price_script_agree_at_every_edge():
    stamps = around_every_edge()
    bar = bar_prices(stamps)
    list_price = offer_source.STANDARD.price
    for stamp, said in zip(stamps, bar):
        mine = offer_source.at_ms(stamp)
        assert mine.price == (said[1] if said else list_price), datetime.fromtimestamp(stamp / 1000, timezone.utc)
    # The price script's rows hold [start, edge, ...]: the edge must be the sale bar's end edge, not ends + 1.
    rows = re.findall(r"\[(\d+),(\d+),\"(\$[\d.]+)\"", (ROOT / "js/offer-price.js").read_text())
    assert [(int(a), int(b)) for a, b, _ in rows] == [(s, e + 1000) for s, e, *_ in offer_source.SALES]


def test_no_check_still_ends_a_sale_early():
    text = SALE_BAR.read_text()
    assert "<= SALES[i].ends" not in text and "s.ends + 1000 - now" not in text
    assert not re.search(r"end \+ 1(?!\d)", (ROOT / "scripts/offer_source.py").read_text())
    for line in END_EDGE_LINES:
        assert text.count(line) == 1, line


def test_the_end_edge_lines_match_the_kit_master():
    """Replaces the byte-for-byte compare with the kit master. The site copy is the 12 Dec file plus the three
    end-edge lines; the kit master also holds the 14 Dec reserved-space code, which needs its own touch test."""
    if not KIT_MASTER.is_file():
        pytest.skip("Sale bar kit master is absent")
    master = KIT_MASTER.read_text()
    for line in END_EDGE_LINES:
        assert master.count(line) == 1, line


def test_the_live_check_maps_urls_and_reads_the_clock(monkeypatch):
    assert verify_live_offer.file_name("https://outlier.host/") == "index.html"
    assert verify_live_offer.file_name("https://outlier.host/macs/m4-imac/") == "macs/m4-imac/index.html"
    assert verify_live_offer.file_name("https://outlier.host/privacy.html?x=1") == "privacy.html"
    monkeypatch.setenv("OUTLIER_OFFER_NOW", "2027-01-01T05:00:00Z")
    assert verify_live_offer.now_utc() == datetime(2027, 1, 1, 5, tzinfo=timezone.utc)


def test_the_live_check_fails_when_the_stored_offer_is_one_boundary_behind():
    raw = (ROOT / "pricing/index.html").read_text()
    now = offer_source.offer_at(datetime.now(timezone.utc))
    others = [offer_source.offer_at(datetime(*when, tzinfo=timezone.utc))
              for when in ((2026, 12, 16), (2027, 1, 1, 5), (2027, 2, 1, 5))]
    behind = next(o for o in others if o.price != now.price)
    assert not verify_live_offer.stale_page("pricing/index.html", raw, now)
    assert verify_live_offer.stale_page("pricing/index.html", raw, behind)
    assert apply_offer.render(raw, behind, "pricing/index.html") != raw
