"""CEO, 2026-12-22: nobody presses Buy without reading that Windows runs Nano and Lite only."""
from pathlib import Path

import windows_buy_line as line
import windows_switch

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
    assert line.BUY_LINES in fixed and fixed.replace(line.BUY_LINES + " ", "") == BOX


def test_every_buy_box_names_memory_and_download_size():
    """A buyer whose laptop was too small paid and asked for a refund (Customer Success, 2026-12-22)."""
    boxes = [(p, m[0]) for p in line.pages(ROOT) for m in line.BOX.finditer(p.read_text(encoding="utf-8")) if line.BUY.search(m[0]) and p.relative_to(ROOT).parts[0] != "macs"]
    assert len(boxes) > 420
    assert [str(p) for p, box in boxes if box.count(line.NEEDS) != 1] == []


def test_a_line_elsewhere_on_the_page_does_not_count():
    assert line.silent(f"<p>{line.LINE}</p>" + BOX) == 1


def test_a_release_moves_every_windows_installer_link():
    url = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    old = url.split("/download/v")[1].split("/")[0]
    for page in windows_switch.EDITS:
        raw = (ROOT / page).read_text(encoding="utf-8")
        after = windows_switch.render(raw, page, url.replace(old, "9.9.9"))
        assert f"{old}_x64-setup.exe" not in after and f"{old}-x64-setup.exe" not in after, page
        assert windows_switch.render(raw, page, url) == raw, page
