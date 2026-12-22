"""CEO, 2026-12-22: the home page's Buy for Windows, phone and tablet visitors (launch/ORG/AUDIT/2026-12-22-buying-path-pass2.md)."""
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

import windows_switch

ROOT = Path(__file__).resolve().parents[1]
HOME = (ROOT / "index.html").read_text(encoding="utf-8")
NODE = shutil.which("node")


def test_the_windows_line_follows_buy_and_goes_away_with_the_windows_switch():
    assert re.search(r'data-buy="hero"(?:(?!</a>).)*</a>\s*<p class="hero-fund" data-win-pro hidden>', HOME, re.S)
    line = re.search(r"data-win-pro hidden>([^<]*)<", HOME)[1]
    assert line == "On Windows, Pro adds web search, projects and memory across chats. The bigger models need a Mac."
    url = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    off = windows_switch.render(HOME, "index.html", None)
    assert "data-win-pro" not in off and windows_switch.render(off, "index.html", url) == HOME


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_only_a_windows_visitor_sees_the_line():
    script = re.search(r"data-win-pro hidden>[^<]*</p>\s*<script>([^<]*)</script>", HOME)[1]

    def hidden(agent):
        code = ("const p = {hidden: true}; global.document = {querySelector: () => p};"
                f"Object.defineProperty(global, 'navigator', {{value: {{userAgent: {json.dumps(agent)}}}}});" + script + "console.log(p.hidden)")
        out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr[-400:]
        return out.stdout.strip() == "true"
    assert not hidden("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130")
    for agent in ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)", "Mozilla/5.0 (X11; Linux x86_64)"):
        assert hidden(agent), agent


def test_buy_leads_on_a_touch_only_device_and_download_stays_everywhere_else():
    block = re.search(r"@media \(hover:none\) and \(pointer:coarse\)\{\s*\.hero-top-cta \.hero-download\{display:none;\}\s*"
                      r'\.hero-top-cta \[data-buy="hero"\]\{([^}]*)\}', HOME)
    assert block and "width:100%" in block[1] and "background:var(--grad-btn)" in block[1]
    assert len(re.findall(r"\.hero-download\{display:none", HOME)) == 1
    # It has to come after the base rules it overrides.
    assert block.start() > HOME.index('.hero-top-cta [data-buy="hero"]{max-width:calc(100% - 17.5rem)')


def test_the_line_under_the_links_has_room_between_phone_and_desktop():
    assert "@media (max-width:1199px){.hero .wrap > .future-line{margin-top:1.25rem;}}" in HOME
