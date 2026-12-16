"""1.11.1020's site bump (b9bfb63b) left /download/ saying "Current version: v1.11.1019." and CI failed; 96a727ba4 fixed the
page by hand. The bump now moves that line: its shapes, applied to the live download page, leave no old-version mention.
Both tests fail on the bump script before this change."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("bump_site_version", ROOT / "scripts" / "bump_site_version.py")
bump = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bump)


def test_the_download_page_is_one_of_the_bumped_files():
    assert bump.FILES.get("download/index.html") == 0


def test_the_shapes_move_every_version_mention_on_the_download_page():
    page = (ROOT / "download" / "index.html").read_text(encoding="utf-8")
    old = bump.current_version()
    assert old and f"Current version: v{old}." in page
    for a, b in bump.shapes(old, "9.9.9").items():
        page = page.replace(a, b)
    assert bump._pointer_count(page, old) == 0
    assert "Current version: v9.9.9." in page


def test_mac_bump_updates_all_guide_links_and_preserves_history(tmp_path, monkeypatch):
    import json
    import shutil
    import subprocess
    from unittest.mock import patch

    from test_download_links_release_facts_1216 import GUIDES, Downloads, targets

    old = json.loads((ROOT / "seo/_data/release.json").read_bytes())["version"]
    new = "9.9.9"
    guides = [f"will-it-run/{slug}/index.html" for slug in GUIDES]
    for name in [*bump.FILES, *guides]:
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    monkeypatch.setattr(bump, "ROOT", tmp_path)
    home = tmp_path / "index.html"
    history = bump.HISTORY_RE.findall(home.read_text())
    assert bump._pointer_count(f"Unknown reference to {old}", old) == 1
    # One guide like the original source-only pages, the rest already linked.
    first = tmp_path / guides[0]
    first.write_text(first.read_text().replace("&amp;to=" + targets()[0], ""))
    with patch.object(bump.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
            patch.object(bump, "write_size", return_value=0):
        assert bump.main([new]) == 0
    assert bump.current_version() == new
    assert history == bump.HISTORY_RE.findall(home.read_text())
    assert f'class="trust">v{new} ' in home.read_text()
    for name in guides:
        raw = (tmp_path / name).read_text()
        assert f"/v{old}/Outlier-" not in raw
        links = Downloads(raw).links
        assert [query["to"] for _, query, _ in links] == [[targets()[0].replace(old, new)]] * 2
