"""CEO, 2026-12-22: nobody presses Buy without reading that Windows runs Nano and Lite only."""
from pathlib import Path

import windows_buy_line as line

ROOT = Path(__file__).resolve().parents[1]
BOX = '<div class="cta"><p>macOS 15+. Refund window: 30 days.</p><a class="btn" href="https://outlier.host/buy/outlier?src=x">Buy Pro</a></div>'


def test_every_buy_button_on_the_site_says_it():
    buying = [p for p in line.pages(ROOT) if line.BUY.search(p.read_text(encoding="utf-8"))]
    assert len(buying) > 290
    assert [str(p) for p in buying if line.silent(p.read_text(encoding="utf-8"))] == []


def test_a_silent_box_is_found_and_filled_once():
    assert line.silent(BOX) == 1
    fixed = line.add(BOX)
    assert line.silent(fixed) == 0 and line.add(fixed) == fixed
    assert fixed.replace(line.LINE + " ", "") == BOX


def test_a_line_elsewhere_on_the_page_does_not_count():
    assert line.silent(f"<p>{line.LINE}</p>" + BOX) == 1
