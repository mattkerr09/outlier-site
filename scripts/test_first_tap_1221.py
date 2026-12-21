"""Offline native activation model for M-014 and M-043. No checkout requests."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

import windows_switch


ROOT = Path(__file__).resolve().parents[1]
DEVICES = ("iPhone", "iPad", "iPadOS desktop UA", "Android", "Linux", "ChromeOS", "Windows")


@pytest.fixture(scope="module")
def traces():
    result = subprocess.run(["node", "scripts/mac_only_phone_test.mjs", "--first-tap"],
                            cwd=ROOT, text=True, capture_output=True, check=True)
    return json.loads(result.stdout)


@pytest.mark.parametrize("path", ["/", "/phone-test/"])
@pytest.mark.parametrize("device", DEVICES)
def test_first_tap(traces, device, path):
    # MISTAKES.md M-014 and M-043, CEO 2026-12-21. On 08cd1cccc the
    # trusted first click is cancelled and produces no native navigation.
    before, first, second = traces[path][device]
    # One under a Buy row with no Download note; the home price tier stays as it is.
    notes = 1 if path == "/" else 2
    assert first["navigations"] == [before["markup"]]
    assert first["prevented"] == [False]
    assert first["clickHrefs"] == [before["markup"]]
    assert second["navigations"] == [before["markup"]] * 2
    assert second["prevented"] == [False, False]
    assert second["clickHrefs"] == [before["markup"]] * 2
    for state in (before, first, second):
        assert state["scripted"] == []
        assert state["notes"] == notes
        assert state["anyway"] == 0
        assert state["events"] == [{"name": "Buy note shown", "props": {
            "platform": "iPad" if device == "iPadOS desktop UA" else device,
            "page": path}, "interactive": False}] * notes
        assert state["dom"] == before["dom"]


@pytest.mark.parametrize("path", ["/", "/phone-test/"])
def test_mac_unchanged(traces, path):
    before, first, second = traces[path]["Mac"]
    assert first["navigations"] == first["clickHrefs"] == [before["markup"]]
    assert second["prevented"] == [False, False]
    for state in (before, first, second):
        assert not state["notes"] and not state["events"] and not state["scripted"]
        assert state["dom"] == before["dom"]


def test_mac_helper_stamps():
    token = sha256((ROOT / "js/mac-only.js").read_bytes()).hexdigest()[:8]
    for loader in (windows_switch.MAC_NOTE, windows_switch.MAC_LINK_HELPER):
        assert loader.count(f"/js/mac-only.js?v={token}") == 1
    assert (ROOT / "index.html").read_text().count(f"/js/mac-only.js?v={token}") == 1
    # 228 direct tags and 56 inline loaders on 08cd1cccc, plus the home page.
    tagged = 0
    for page in ROOT.rglob("*.html"):
        raw = page.read_bytes()
        if b"mac-only.js" in raw:
            assert raw.count(f"/js/mac-only.js?v={token}".encode()) == 1, page
            tagged += 1
    assert tagged >= 285
    subprocess.run([sys.executable, "-B", "scripts/stamp_mac_only_version.py", "--check"],
                   cwd=ROOT, check=True)


def test_stamp_rejects_stale_and_duplicate_loads(tmp_path):
    def run(flag, expected):
        result = subprocess.run([sys.executable, "-B", ROOT / "scripts/stamp_mac_only_version.py", flag],
                                cwd=tmp_path, capture_output=True, text=True)
        assert result.returncode == expected, result.stdout + result.stderr

    script = tmp_path / "js/mac-only.js"
    script.parent.mkdir()
    script.write_bytes(b"// changed")
    home = tmp_path / "index.html"
    home.write_bytes((ROOT / "index.html").read_bytes())
    page = tmp_path / "pricing/index.html"
    page.parent.mkdir()
    page.write_text(windows_switch.MAC_LINK_HELPER)
    direct = tmp_path / "guide.html"
    direct.write_text(windows_switch.MAC_NOTE)
    run("--check", 1)
    assert page.read_text() == windows_switch.MAC_LINK_HELPER
    assert direct.read_text() == windows_switch.MAC_NOTE
    run("--write", 0)
    run("--check", 0)
    token = sha256(script.read_bytes()).hexdigest()[:8]
    for path in (page, direct, home):
        assert path.read_text().count(f"/js/mac-only.js?v={token}") == 1
    direct.write_text('<script src="/js/mac-only.js" defer></script>')
    run("--check", 1)
    run("--write", 0)
    run("--check", 0)
    assert direct.read_text() == f'<script src="/js/mac-only.js?v={token}" defer></script>'
    page.write_bytes(page.read_bytes() * 2)
    run("--check", 1)
    run("--write", 1)
