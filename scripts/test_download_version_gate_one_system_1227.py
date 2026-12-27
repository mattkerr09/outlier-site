"""A release can be for Windows alone (Outlier 1.11.1041). The version gate then holds each link to the newest release of its own system."""
import json

import pytest

import download_version_gate as gate


def release(version, *systems, draft=False):
    names = {"mac": f"Outlier-{version}-arm64.dmg", "windows": f"Outlier_{version}_x64-setup.exe"}
    return {"tag_name": f"v{version}", "draft": draft, "prerelease": False, "assets": [{"name": names[s]} for s in systems]}


def test_each_system_has_its_own_latest_release():
    old, older = release("1.11.1040", "mac", "windows"), release("1.11.999", "mac")
    assert gate.versions(release("1.11.1041", "mac", "windows"), []) == ("1.11.1041", "1.11.1041")
    assert gate.versions(release("1.11.1041", "mac"), []) == ("1.11.1041", "1.11.1041")
    assert gate.versions(release("1.11.1041", "windows"), [older, old]) == ("1.11.1041", "1.11.1040")
    assert gate.versions(release("1.11.1041", "windows"), [release("1.11.1042", "mac", draft=True), old]) == ("1.11.1041", "1.11.1040")


def test_a_release_without_any_app_is_no_excuse():
    with pytest.raises(ValueError):
        gate.versions(release("1.11.1041"), [release("1.11.1040", "mac")])
    with pytest.raises(ValueError):
        gate.versions(release("1.11.1041", "windows"), [release("1.11.1040", "windows")])


def site(tmp_path, mac, feed, platforms):
    page = f'<b class="nav-ver">v{mac}</b><p class="trust">v{mac} &middot; x</p>"softwareVersion": "{mac}"'
    page += f'<a href="https://github.com/x/releases/download/v{mac}/Outlier-{mac}-arm64.dmg">' * gate.MIN_URLS
    (tmp_path / "index.html").write_text(page)
    (tmp_path / "updates").mkdir()
    files = {"darwin-aarch64": f"Outlier-{feed}-arm64.app.tar.gz", "windows-x86_64": f"Outlier_{feed}_x64-setup.exe"}
    (tmp_path / "updates/latest.json").write_text(json.dumps({"version": feed, "platforms": {p: {"url": files[p], "signature": "s"} for p in platforms}}))
    return str(tmp_path)


@pytest.mark.parametrize("mac, feed, platforms, code", [
    ("1.11.1040", "1.11.1041", ["windows-x86_64"], 0),
    ("1.11.1041", "1.11.1041", ["windows-x86_64"], 1),                      # a Mac link to a file that isn't there
    ("1.11.1039", "1.11.1041", ["windows-x86_64"], 1),                      # a stale Mac link
    ("1.11.1040", "1.11.1040", ["windows-x86_64"], 1),                      # a stale update file
    ("1.11.1040", "1.11.1041", ["darwin-aarch64", "windows-x86_64"], 1),    # Macs offered a file that isn't there
])
def test_while_windows_is_out_alone(tmp_path, monkeypatch, mac, feed, platforms, code):
    monkeypatch.setattr(gate, "published", lambda: ("1.11.1041", "1.11.1040"))
    assert gate.main(site(tmp_path, mac, feed, platforms)) == code


def test_when_the_mac_follows_the_old_links_are_stale_again(tmp_path, monkeypatch):
    monkeypatch.setattr(gate, "published", lambda: ("1.11.1041", "1.11.1041"))
    assert gate.main(site(tmp_path, "1.11.1040", "1.11.1041", ["windows-x86_64"])) == 1
