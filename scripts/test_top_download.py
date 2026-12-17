"""The top Download strip: every answer page has it above the Quick answer, it follows the Windows switch, and the
Mac-only helper stays out of the way of a Windows visitor who has a Windows button, and of a phone's strip."""
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import quote

import pytest

import top_download
import windows_switch
from windows_switch import WINDOWS_BUTTON

ROOT = Path(__file__).resolve().parents[1]
FIX = "python3 scripts/top_download.py   (then python3 scripts/windows_switch.py --check is not needed: it is one switch)"


def html_files():
    names = subprocess.check_output(["git", "ls-files", "-z", "--", "*.html"], cwd=ROOT).decode().split("\0")
    return [n for n in names if n]


def pages():
    found = top_download.pages(ROOT)
    assert len(found) >= 150, f"only {len(found)} answer pages found"
    return found


def test_every_answer_page_has_exactly_one_strip_above_the_quick_answer():
    missing, wrong = [], []
    for name in html_files():
        text = (ROOT / name).read_text(encoding="utf-8")
        if top_download.wants_strip(text):
            if text.count(top_download.MARK) != 1:
                missing.append(name)
                continue
            strip = text.index(top_download.MARK)
            if not (text.index("</h1>") < strip < text.index(top_download.QUICK) < text.index(top_download.ANSWER)):
                wrong.append(name)
        else:
            assert top_download.MARK not in text, f"{name}: a strip on a page that is not an answer page"
    assert not missing, f"{len(missing)} answer page(s) without the strip, e.g. {missing[:3]}. Fix: {FIX}"
    assert not wrong, f"strip out of place on {wrong[:3]}"


def test_the_strip_reads_the_pages_in_the_google_top_ten():
    # The nine article pages Google sent the most visitors in the 28 days to 2026-12-15 (the home page is not an article).
    for name in (
        "learn/what-is-127-0-0-1-8766", "learn/does-chatgpt-use-a-data-center", "vs/mac-vs-pc-for-local-ai",
        "how-to/run-qwen-locally-mac", "vs/local-ai-vs-claude-code", "vs/4-bit-vs-8-bit-quantization",
        "vs/mlx-vs-llama-cpp", "vs/m1-vs-m4-for-local-ai", "learn/can-you-run-claude-locally",
    ):
        assert top_download.MARK in (ROOT / name / "index.html").read_text(encoding="utf-8"), name


def test_the_strip_buttons_count_under_their_own_tags_and_name_the_right_installers():
    record = json.loads((ROOT / windows_switch.RECORD).read_text(encoding="utf-8"))
    live = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    for name in pages():
        text = (ROOT / name).read_text(encoding="utf-8")
        block = top_download.BLOCK.search(text).group(0)
        mac = re.findall(r'href="([^"]+)" rel="nofollow"(?: aria-label="[^"]*")?>Download for Mac</a>', block)
        win = re.findall(r'data-windows-download href="([^"]+)" rel="nofollow"(?: aria-label="[^"]*")?>Download for Windows</a>', block)
        assert len(mac) == 1, name
        assert re.fullmatch(re.escape(top_download.DL_WORKER) + r"\?src=[a-z0-9-]+-top&amp;to=https://github\.com/"
                            r"Outlier-host/outlier-app-releases/releases/download/v[^/]+/Outlier-[^/]+-arm64\.dmg", mac[0]), name
        assert len(re.search(r"src=([a-z0-9-]+)&", mac[0]).group(1)) <= top_download.SRC_MAX, name
        if live:
            assert len(win) == 1, name
            assert win[0].endswith("&amp;to=" + quote(live, safe=":/")), name
            assert len(re.search(r"src=([a-z0-9-]+)&", win[0]).group(1)) <= top_download.SRC_MAX, name
            assert "Free to start on Mac and Windows" in block and "Windows: 10 22H2 or 11" in block, name
        else:
            assert not win and "Free to start on Mac</p>" in block, name
        assert "$" not in block and "Buy" not in block, f"{name}: the strip names no price and no Buy button"


def test_the_windows_button_in_the_strip_has_the_shape_the_release_tools_look_for():
    # bump_site_version masks every WINDOWS_BUTTON match when it counts Mac version mentions, and windows_switch counts
    # them: the strip's button must be one of them, not a lookalike.
    for name in pages():
        block = top_download.BLOCK.search((ROOT / name).read_text(encoding="utf-8")).group(0)
        button = re.search(r'<a class="pbox-dl" data-windows-download href="[^"]+" rel="nofollow"(?: aria-label="[^"]*")?>Download for Windows</a>', block)
        assert button and WINDOWS_BUTTON.fullmatch(" " + button.group(0)), name


def test_windows_off_takes_the_windows_button_and_wording_out_of_every_strip_and_on_puts_them_back():
    url = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    assert url, "the record must be live for this test"
    for name in pages():
        raw = (ROOT / name).read_text(encoding="utf-8")
        off = top_download.add(raw, name, None)
        assert "data-windows-download" not in top_download.BLOCK.search(off).group(0), name
        assert "Windows" not in top_download.BLOCK.search(off).group(0), name
        assert top_download.add(off, name, url) == raw, name
        # The same through the switch every other Windows button goes through.
        if name in windows_switch.EDITS:
            assert windows_switch.render(windows_switch.render(raw, name, None), name, url) == raw, name


def test_a_page_with_a_windows_button_names_the_platform_on_every_mac_button_and_off_restores_the_old_labels():
    # test_download_links_release_facts_1216 refuses a page where a "Download free" sits next to a Windows installer button.
    url = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    checked = 0
    for name in pages():
        if name in windows_switch.BUTTONS:
            continue                      # those pages name Mac and Windows themselves
        raw = (ROOT / name).read_text(encoding="utf-8")
        assert not top_download.UNNAMED.search(top_download.BLOCK.sub("", raw)), f"{name}: a Mac button that names no platform"
        off = top_download.add(raw, name, None)
        assert not top_download.NAMED.search(top_download.BLOCK.sub("", off)), name
        assert re.search(r">Download (?:free|Outlier)(?: \([^)<]*\))?</a>", off), f"{name}: the old labels come back"
        assert top_download.add(off, name, url) == raw, name
        checked += 1
    assert checked >= 100, checked


def test_remove_takes_exactly_the_strip_and_nothing_else():
    name = "vs/mlx-vs-llama-cpp/index.html"
    raw = (ROOT / name).read_text(encoding="utf-8")
    bare = top_download.remove(raw)
    assert top_download.MARK not in bare
    assert top_download.add(bare, name, windows_switch.live_installer_url(ROOT / windows_switch.RECORD)) == raw
    assert bare.count(top_download.ANSWER) == 1 and bare.count(top_download.QUICK) == 1


NODE = shutil.which("node")


def run_mac_only(platform_ua, with_windows_button, with_phone_strip=True):
    """Run js/mac-only.js against a minimal DOM. Returns what it created, removed and wrote."""
    script = (ROOT / "js/mac-only.js").read_text(encoding="utf-8")
    harness = r"""
const created = [], removed = [], texts = [], listeners = [];
function el(tag) {
  const e = {tag, style: {}, children: [], classList: {add() {}}, setAttribute() {}, addEventListener() {},
    appendChild(c) { this.children.push(c); return c; }, set textContent(v) { texts.push(v); }, get textContent() { return ''; }};
  created.push(tag);
  return e;
}
const parent = {insertBefore() {}};
const row = {matches: (s) => s === '.pbox-btns', parentNode: parent, nextSibling: null};
const link = {parentNode: row, closest: () => null, href: 'https://outlier.host/dl/outlier?src=x-top&to=a.dmg', nextElementSibling: null};
const body = {removeChild(c) { removed.push(c.name); }};
const strip = [{name: 'strip-1', parentNode: body}, {name: 'strip-2', parentNode: body}];
Object.defineProperty(global, 'navigator', {value: {userAgent: __UA__, platform: __PLATFORM__, maxTouchPoints: __TOUCH__}, configurable: true});
global.location = {pathname: '/x/'};
global.document = {
  createElement: el, createTextNode: (t) => { texts.push(t); return {}; }, head: {appendChild() {}}, documentElement: {classList: {add() {}}}, addEventListener(n) { listeners.push(n); },
  querySelector: (s) => (s === 'a[data-windows-download]' && __WINBTN__) ? {} : null,
  querySelectorAll: (s) => s.indexOf('.dmg') >= 0 ? [link] : (s.indexOf('data-pbox="top"') >= 0 ? strip : []),
};
global.window = {};
(function () { __SCRIPT__ })();
console.log(JSON.stringify({created, removed, texts, listeners}));
"""
    harness = (harness.replace("__UA__", json.dumps(platform_ua[0])).replace("__PLATFORM__", json.dumps(platform_ua[1]))
               .replace("__TOUCH__", str(platform_ua[2])).replace("__WINBTN__", "true" if with_windows_button else "false")
               .replace("__SCRIPT__", script))
    out = subprocess.run([NODE, "-e", harness], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout.strip().splitlines()[-1])


WINDOWS_PC = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130", "Win32", 0)
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/605", "iPhone", 5)
MAC = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/130", "MacIntel", 0)


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_a_windows_visitor_with_a_windows_button_gets_no_mac_only_note():
    with_button = run_mac_only(WINDOWS_PC, True)
    without = run_mac_only(WINDOWS_PC, False)
    assert with_button["created"] == [], "no style or note is created"
    assert with_button["listeners"] == ["click"], "a Windows click on a Mac installer is still counted (Download non-Mac)"
    assert "p" in without["created"] and "style" in without["created"], "a Windows visitor on a page with no Windows button still gets the note"


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_a_phone_gets_no_strip_and_keeps_its_email_button():
    phone = run_mac_only(IPHONE, True)
    assert phone["removed"] == ["strip-1", "strip-2"], "the strip is taken out of the page"
    assert "button" in phone["created"], "the email button is still built, under the answer box's own Download"
    assert run_mac_only(MAC, True) == {"created": [], "removed": [], "texts": [], "listeners": []}, "a Mac visitor is left alone"
    assert run_mac_only(WINDOWS_PC, False)["removed"] == [], "a PC keeps the strip"
    assert run_mac_only(WINDOWS_PC, True)["removed"] == []


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_the_phone_requirement_line_names_windows_wherever_the_page_offers_it():
    on = [t for t in run_mac_only(IPHONE, True)["texts"] if t.startswith("Outlier runs on")]
    off = [t for t in run_mac_only(IPHONE, False)["texts"] if t.startswith("Outlier runs on")]
    assert on == ["Outlier runs on Apple Silicon Macs (macOS 15+) and Windows PCs (10 22H2 or 11, 64-bit with AVX2)."]
    assert off == ["Outlier runs on Apple Silicon Macs (macOS 15+)."]
    linux = [t for t in run_mac_only(("Mozilla/5.0 (X11; Linux x86_64) Chrome/130", "Linux x86_64", 0), True)["texts"]
             if t.startswith("Outlier runs on")]
    assert len(linux) == 1 and "Windows PCs" in linux[0]


def test_the_strip_removes_itself_on_a_touch_device_before_it_paints():
    pages = top_download.pages()
    assert len(pages) >= 150
    for rel in pages:
        text = (ROOT / rel).read_text(encoding="utf-8")
        block = top_download.BLOCK.search(text).group(0)
        assert block.count("<script>") == 1 and top_download.PHONE_OFF in block, rel
        assert block.rstrip().endswith("</script>\n</div>"), rel


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_the_inline_removal_script_fires_for_phones_and_tablets_only():
    def removed(ua, platform, touch):
        harness = ("let gone = 0; const div = {parentNode: {removeChild() { gone++; }}};"
                   "global.document = {currentScript: {parentNode: div}};"
                   f"Object.defineProperty(global, 'navigator', {{value: {{userAgent: {json.dumps(ua)}, maxTouchPoints: {touch}}}}});"
                   + top_download.PHONE_OFF + "console.log(gone);")
        out = subprocess.run([NODE, "-e", harness], capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr[-400:]
        return int(out.stdout.strip())
    assert removed(IPHONE[0], IPHONE[1], 5) == 1
    assert removed("Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) Safari/605", "iPad", 5) == 1
    assert removed("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605", "MacIntel", 5) == 1, "an iPad asking for the desktop site"
    assert removed("Mozilla/5.0 (Linux; Android 14; Pixel 8) Chrome/130 Mobile", "Linux armv8l", 5) == 1
    assert removed(MAC[0], MAC[1], 0) == 0
    assert removed(WINDOWS_PC[0], WINDOWS_PC[1], 0) == 0
    assert removed(WINDOWS_PC[0], WINDOWS_PC[1], 10) == 0, "a touch-screen Windows laptop keeps the strip"


def test_the_size_sweep_follows_a_button_that_names_its_platform(tmp_path):
    """The strip work relabels 'Download free (277 MB)' to 'Download for Mac (277 MB)' on pages that also offer Windows;
    the next release's size bump must move those figures too (Opus check, 2026-12-16: it had skipped 101 of them)."""
    import download_size
    page = tmp_path / "x" / "index.html"
    page.parent.mkdir()
    page.write_text('<a>Download free (277 MB)</a> <a>Download for Mac (277 MB)</a> <a>Download Outlier for Mac (277 MB)</a>',
                    encoding="utf-8")
    assert [figure for _, figure in download_size.claims(tmp_path)] == [277, 277, 277]
    (path, text), = download_size.sweep(300, tmp_path)
    assert path == page and text.count("(300 MB)") == 3
