"""GGUF vs MLX: the Download and Buy box under the Quick answer is gone; the strip and the closing links stay.

The box was experiment cd-20261208-outlier-gguf (live 2026-12-08). It got 0 clicks, the Conversion Desk's verdict was UNDO, and the
CEO ordered it off on 2026-12-22. Until then this file checked that the box was there.
"""
from pathlib import Path

import top_download
from windows_switch import RECORD, live_installer_url

ROOT = Path(__file__).resolve().parents[1]
PAGE = "vs/gguf-vs-mlx-model-formats/index.html"


def test_the_box_is_gone_and_the_page_still_offers_download_and_buy():
    text = (ROOT / PAGE).read_text(encoding="utf-8")
    assert 'data-pbox="answer"' not in text and "-box-answer" not in text
    assert text.count(top_download.MARK) == 1, "the Download strip above the Quick answer stays"
    assert "https://outlier.host/buy/outlier?src=vs-gguf-vs-mlx-model-formats-end" in text, "the closing Buy link stays"
    assert "data-phone-send" in text, "phones keep the send button"


def test_the_strip_copies_the_closing_mac_link_and_rewrites_to_the_same_bytes():
    text = (ROOT / PAGE).read_text(encoding="utf-8")
    dmg = top_download.mac_installer(text, PAGE)
    assert text.count(dmg) >= 2 and dmg.endswith("-arm64.dmg")
    url = live_installer_url(ROOT / RECORD)
    assert top_download.add(text, PAGE, url) == text
    assert top_download.add(top_download.add(text, PAGE, None), PAGE, url) == text
