"""Offline checks for the staged and enabled Windows site."""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pytest

import windows_switch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/windows_switch.py"
PAGES = ("index.html", "download/index.html", "pricing/index.html", "llms.txt")
INSTALLER = b"synthetic Windows installer"
RELEASE = {
    "live": True,
    "version": "9.8.7",
    "installer_url": "https://example.invalid/releases/v9.8.7/Outlier-9.8.7-x64-setup.exe",
    "sha256": sha256(INSTALLER).hexdigest(),
    "bytes": len(INSTALLER),
}

# The site gate's offline content checks. The GitHub-backed Mac version check
# runs separately with its only network input replaced by the local record.
CONTENT_GATES = """
liveness_claim_gate offline_proof_gate word_floor_gate no_internal_docs_gate
styled_class_gate font_license_gate internal_link_gate sister_link_gate near_dup_gate
figure_provenance_gate meta_figure_gate pixel_disclosure_gate retired_monthly_gate
seat_claim_gate serp_length_gate sitemap_coverage_gate faq_schema_visible_gate
tier_catalog_sync_gate tier_figure_gate macos_floor_gate rival_price_source_gate
claim_freshness_gate honesty_claim_gate founding_offer_gate download_size_gate
stale_seo_fact_gate no_release_narration_gate derived_price_gate rival_price_gate
tier_count_gate tier_lineup_gate orphan_page_gate
""".split()


def run(*args, cwd=ROOT, stdin=None, expected=0):
    result = subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, text=True)
    assert result.returncode == expected, result.stdout + result.stderr
    return result


def switch(root, expected=0):
    return run(sys.executable, str(SCRIPT), str(root), expected=expected)


def write_release(root, record):
    (root / windows_switch.RECORD).write_text(json.dumps(record), encoding="utf-8")


def hashes(root):
    pages = set(root.rglob("*.html")) | {root / "llms.txt"}
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in pages}


@pytest.fixture
def small_site(tmp_path):
    for rel in (*PAGES, windows_switch.RECORD):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, path)
    write_release(tmp_path, {"live": False})
    switch(tmp_path)
    return tmp_path


@pytest.fixture(scope="module")
def live_site():
    # orphan_page_gate ignores paths with a dot-prefixed ancestor. The worktree's
    # default temporary directory can sit under such an ancestor.
    with TemporaryDirectory(prefix="outlier-windows-", dir="/tmp") as tmp:
        yield build_live_site(Path(tmp) / "site")


def build_live_site(site):
    # A local checkout supplies tracked assets and Git metadata to the site gates.
    run("git", "-c", "core.hooksPath=/dev/null", "clone", "--quiet", "--shared", "--local", ".", str(site))
    for rel in PAGES:
        shutil.copyfile(ROOT / rel, site / rel)
    staged = not json.loads((ROOT / windows_switch.RECORD).read_bytes())["live"]
    original = hashes(site)
    write_release(site, {"live": False})
    switch(site)
    before = hashes(site)
    if staged:
        assert before == original
    switch(site)
    assert hashes(site) == before
    feed_path = site / "updates/latest.json"
    feed = json.loads(feed_path.read_bytes())
    version = feed["version"]
    url = f"https://example.invalid/releases/latest/download/Outlier-{version}-x64-setup.exe"
    write_release(site, dict(RELEASE, version=version, installer_url=url))
    feed["platforms"]["windows-x86_64"] = {"signature": "synthetic updater signature", "url": url}
    feed_path.write_text(json.dumps(feed), encoding="utf-8")
    switch(site)
    after = hashes(site)
    assert after.keys() == before.keys()
    assert {name for name in before if before[name] != after[name]} == set(PAGES)
    return site


def test_staged_site_keeps_every_page_byte_identical(tmp_path):
    # Use the working pages too, so the hash proof includes any edits since HEAD.
    for rel in (*PAGES, windows_switch.RECORD):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, path)
    record = json.loads((tmp_path / windows_switch.RECORD).read_bytes())
    if record["live"]:
        write_release(tmp_path, {"live": False})
        switch(tmp_path)
    before = hashes(tmp_path)
    assert "no pages changed" in switch(tmp_path).stdout
    assert hashes(tmp_path) == before


class Links(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.links = []
        self.current = None
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current = (dict(attrs), [])

    def handle_data(self, data):
        if self.current is not None:
            self.current[1].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            attrs, label = self.current
            self.links.append((attrs, "".join(label).strip()))
            self.current = None


def test_live_site_has_windows_downloads_and_claims(live_site):
    release = json.loads((live_site / windows_switch.RECORD).read_bytes())
    for page in PAGES[:3]:
        raw = (live_site / page).read_text(encoding="utf-8")
        links = Links(raw).links
        windows = [i for i, (attrs, _) in enumerate(links) if "data-windows-download" in attrs]
        assert len(windows) == 1
        index = windows[0]
        attrs, label = links[index]
        mac_attrs, mac_label = links[index - 1]
        assert label == "Download for Windows"
        assert attrs["href"] == release["installer_url"]
        assert mac_label == "Download for Mac" and mac_attrs["href"].endswith(".dmg")
        assert "Mac and Windows" in re.search(r"<title>.*?</title>", raw)[0]
        assert "Mac and Windows" in re.search(r'<meta name="description" content="[^"]+">', raw)[0]
        assert "Windows 10 22H2 or Windows 11, 64-bit, with an AVX2 processor." in raw
        assert "16 GB RAM recommended. NVIDIA or AMD GPU optional." in raw
        assert "Windows version is in testing" not in raw

    homepage = (live_site / "index.html").read_text(encoding="utf-8")
    assert re.search(r'"operatingSystem": "[^"]*macOS[^"]*Windows 10', homepage)
    assert "data-win-notify" not in homepage
    llms = (live_site / "llms.txt").read_text(encoding="utf-8")
    assert "- Windows: Windows 10 22H2 or Windows 11" in llms
    assert "Windows version is in testing" not in llms
    assert "runs only on Apple Silicon" not in llms


def test_switch_can_be_retried_updated_and_reversed(small_site):
    before = hashes(small_site)
    write_release(small_site, RELEASE)
    switch(small_site)
    live = hashes(small_site)
    assert live != before
    assert "no pages changed" in switch(small_site).stdout
    assert hashes(small_site) == live

    url = "https://example.invalid/releases/latest/download/Outlier_9.8.8-rc.1%2Bbuild.2_x64-setup.exe"
    write_release(small_site, dict(RELEASE, version="9.8.8-rc.1+build.2", installer_url=url))
    switch(small_site)
    for page in PAGES[:3]:
        assert url in (small_site / page).read_text(encoding="utf-8")

    write_release(small_site, {"live": False})
    switch(small_site)
    assert hashes(small_site) == before


@pytest.mark.parametrize("field,value", [
    ("live", "true"), ("version", ""), ("version", "9.8"),
    ("installer_url", ""), ("installer_url", RELEASE["installer_url"].replace("https:", "http:")),
    ("installer_url", RELEASE["installer_url"].replace("9.8.7-x64", "9.8.8-x64")),
    ("installer_url", RELEASE["installer_url"].replace("example.invalid", "..")),
    ("sha256", ""), ("sha256", "z" * 64), ("bytes", 0), ("bytes", True),
])
def test_bad_release_leaves_pages_alone(small_site, field, value):
    before = hashes(small_site)
    write_release(small_site, dict(RELEASE, **{field: value}))
    assert field in switch(small_site, expected=1).stderr
    assert hashes(small_site) == before


def test_missing_anchor_leaves_all_pages_alone(small_site):
    page = small_site / "pricing/index.html"
    page.write_text(page.read_text(encoding="utf-8").replace("Mac requirements and refunds", "Requirements"),
                    encoding="utf-8")
    before = hashes(small_site)
    write_release(small_site, RELEASE)
    assert "pricing/index.html" in switch(small_site, expected=1).stderr
    assert hashes(small_site) == before


@pytest.mark.parametrize("gate", CONTENT_GATES)
def test_live_site_passes_content_gate(live_site, gate):
    run(sys.executable, f"scripts/{gate}.py", ".", cwd=live_site)


def test_live_site_passes_mac_version_check_offline(live_site):
    run(sys.executable, "-c", """
import sys
sys.path.insert(0, 'scripts')
import download_size
import download_version_gate
from pathlib import Path
download_version_gate.latest_tag = lambda: download_size.load(Path('.'))['version']
sys.exit(download_version_gate.main('.'))
""", cwd=live_site)


@pytest.mark.parametrize("page", PAGES[:3])
def test_windows_button_fires_the_plausible_download_event(live_site, page):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is needed to run the inline click listener")
    raw = (live_site / page).read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", raw, re.S)
    listeners = [js for js in scripts if "window.plausible(" in js and "data-windows-download" in js]
    assert len(listeners) == 1
    placement = "hardware" if page == "index.html" else "page"
    run(node, stdin=f"""
const assert = require('node:assert/strict');
const calls = [];
let listener;
const window = {{plausible: (...args) => calls.push(args)}};
const document = {{
  querySelector: () => null,
  addEventListener: (name, handler) => {{
    assert.equal(name, 'click');
    listener = handler;
  }},
}};
{listeners[0]}
const link = {{
  hasAttribute: name => name === 'data-windows-download',
  getAttribute: () => null,
  closest: () => ({json.dumps({"id": placement} if placement != "page" else None)}),
}};
listener({{target: {{closest: selector => selector.includes('[data-windows-download]') ? link : null}}}});
assert.deepEqual(calls, [['Download', {{props: {{placement: '{placement}', platform: 'windows'}}}}]]);
const macLink = {{...link, hasAttribute: () => false}};
listener({{target: {{closest: selector => selector.includes('.dmg') ? macLink : null}}}});
if ({json.dumps(page == "index.html")}) {{
  assert.deepEqual(calls.slice(1), [['Download', {{props: {{placement: '{placement}'}}}}]]);
}} else {{
  assert.equal(calls.length, 1);
}}
""")
