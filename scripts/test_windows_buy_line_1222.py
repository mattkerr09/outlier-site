"""CEO, 2026-12-22: nobody presses Buy without reading that Windows runs Nano and Lite only."""
from pathlib import Path
import sys

import pytest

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
    assert len(boxes) > 440
    assert [str(p) for p, box in boxes if box.count(line.NEEDS) != 1] == []


def test_catalog_change_replaces_only_the_shared_requirements(monkeypatch):
    old = line.NEEDS
    quick = line.MODELS["quick"]
    monkeypatch.setitem(line.MODELS, "quick", quick._replace(memory=quick.memory + 8))
    new = line.mac_requirements()
    assert f"Quick needs {quick.memory + 8} GB" in new
    monkeypatch.setattr(line, "NEEDS", new)

    # Include the phone rows, the other Windows wording on comparison pages,
    # the two pricing layouts and the after-download panel. Never write the site.
    wrong = []
    for page in line.pages(ROOT):
        raw = page.read_text(encoding="utf-8")
        needs = page.relative_to(ROOT).parts[0] != "macs"
        expected = raw.replace(old, new) if needs else raw
        updated = line.add(raw, needs)
        if updated != expected or line.add(updated, needs) != updated:
            wrong.append(str(page.relative_to(ROOT)))
    assert not wrong, f"{len(wrong)} pages differed, including {wrong[:5]}"


@pytest.mark.parametrize("copies", ["stale", "stale current", "current stale", "current current", ""])
def test_check_rejects_bad_requirements_until_written_once(tmp_path, monkeypatch, copies):
    good = line.add(BOX)
    with monkeypatch.context() as change:
        core = line.MODELS["compact"]
        change.setitem(line.MODELS, "compact", core._replace(memory=core.memory + 8, disk=core.disk + 5))
        stale = line.mac_requirements()
    versions = {"current": line.NEEDS, "stale": stale}
    bad = good.replace(line.NEEDS + " ", "".join(versions[key] + " " for key in copies.split()))
    page = tmp_path / "index.html"
    page.write_text(bad, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["windows_buy_line.py", "--check"])
    assert line.main() == 1
    assert page.read_text(encoding="utf-8") == bad
    monkeypatch.setattr(sys, "argv", ["windows_buy_line.py", "--write"])
    assert line.main() == 0
    assert page.read_text(encoding="utf-8") == good
    monkeypatch.setattr(sys, "argv", ["windows_buy_line.py", "--check"])
    assert line.main() == 0


def test_repair_keeps_requirements_out_of_the_pricing_warning():
    raw = (ROOT / "pricing/index.html").read_text(encoding="utf-8")
    # The old writer inserted a second copy in the Windows span above Buy.
    assert line.add(raw.replace(line.LINE, line.BUY_LINES)) == raw
    assert line.add(raw.replace(line.NEEDS + " ", "")) == raw


def test_previous_quick_recommendation_is_replaced_only_at_buy():
    # Before 7581d9de1, the sentence also gave a recommended amount in parentheses.
    quick = line.MODELS["quick"].memory
    core = line.MODELS["compact"].memory
    old = (f"On Mac, Quick needs {quick - 8} GB of memory ({quick} GB is better) and Core {core} GB;"
           + line.NEEDS.split(";")[1])
    good = line.add(BOX)
    stale = good.replace(line.NEEDS, old)
    other = f"<p>{old}</p>" + stale.replace("/buy/outlier", "/download/")
    assert line.add(other + stale) == other + good
    assert line.add(stale, needs=False) == stale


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
