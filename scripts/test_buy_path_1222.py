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


def test_the_windows_line_stands_at_buy_and_goes_away_with_the_windows_switch():
    # Dec 27: on the new home page the line stands in the price block, right above its Buy button, so it is read before the press.
    assert re.search(r'data-lt-price>(?:(?!data-buy=).)*<p class="hero-fund" data-win-pro hidden>(?:(?!<a ).)*<a class="button" data-buy="lifetime"', HOME, re.S)
    line = re.search(r"data-win-pro hidden>([^<]*)<", HOME)[1]
    # 27 Dec (Merge Desk, CEO): a Windows buyer reads which models run there right at this Buy, not only further down.
    assert line == "On Windows, Pro runs Nano and Lite only and adds web search, projects and memory across chats. The bigger models need a Mac."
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
    block = re.search(r'@media \(hover:none\) and \(pointer:coarse\)\{\s*\.hero-top-cta \.hero-download:not\(\[href\*="\.exe"\]\)\{display:none;\}\s*'
                      r'\.hero-top-cta \.hero-download:not\(\[href\*="\.exe"\]\) ~ \[data-buy="hero"\]\{([^}]*)\}', HOME)
    assert block and "width:100%" in block[1] and "background:var(--grad-btn)" in block[1]
    # A Windows tablet's Download points at the .exe by then, so it stays.
    assert len(re.findall(r"\.hero-download[^{}\n]*\{display:none", HOME)) == 1
    # It has to come after the base rules it overrides.
    assert block.start() > HOME.index('.hero-top-cta [data-buy="hero"]{max-width:calc(100% - 17.5rem)')


def test_the_line_under_the_links_has_room_between_phone_and_desktop():
    assert "@media (max-width:1199px){.hero .wrap > .future-line{margin-top:1.25rem;}}" in HOME


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_a_strip_that_sends_the_mac_link_gets_no_second_note_under_its_buy():
    """The note repeats "Send yourself the Mac link", which that strip's own button already does; other Buy links keep it."""
    script = (ROOT / "js/mac-only.js").read_text(encoding="utf-8")
    harness = r"""
const events = [], el = () => ({style: {}, children: [], classList: {add() {}}, setAttribute() {}, addEventListener() {}, appendChild(c) { return c; }});
const row = () => ({matches: (s) => s === '.pbox-btns', nextSibling: null, parentNode: {insertBefore() {}}});
const buy = (strip) => ({href: 'https://outlier.host/buy/outlier?src=x', parentNode: row(), nextElementSibling: null,
  closest: (s) => s === '[data-pbox="top"]' ? strip : null});
const strip = (sends) => ({querySelector: (s) => s === 'a[data-phone-send]' && sends ? {} : null});
const links = [buy(strip(true)), buy(strip(false)), buy(null)];
Object.defineProperty(global, 'navigator', {value: {userAgent: 'iPhone', platform: 'iPhone', maxTouchPoints: 5}, configurable: true});
global.location = {pathname: '/learn/x/'};
global.document = {createElement: el, createTextNode: () => ({}), head: {appendChild() {}}, documentElement: {classList: {add() {}}}, addEventListener() {},
  querySelector: () => null, querySelectorAll: (s) => s.indexOf('.dmg') >= 0 ? [{closest: () => ({})}] : s.indexOf('/buy/outlier') >= 0 ? links : []};
global.window = {plausible(name) { events.push(name); }};
(function () { __SCRIPT__ })();
console.log(JSON.stringify(events));
"""
    out = subprocess.run([NODE, "-e", harness.replace("__SCRIPT__", script)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout) == ["Buy note shown"] * 2
