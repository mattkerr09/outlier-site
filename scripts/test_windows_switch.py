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
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest

import bump_site_version
import home_faq_jsonld
import top_download
import windows_switch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/windows_switch.py"
PAGES = ("index.html", "download/index.html", "pricing/index.html", "thank-you.html", "llms.txt", *windows_switch.ARTICLE_EDITS)
RELEASES = "https://github.com/Outlier-host/outlier-app-releases/releases/download"
RELEASE = {
    "live": True,
    "windows_pro_features_confirmed": True,
    "version": "9.8.7",
    "installer_url": f"{RELEASES}/v9.8.7/Outlier-9.8.7-x64-setup.exe",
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
    # Overlay the working page's assets so a new link is tested before the runner commits it.
    for directory in ("css", "fonts", "shots"):
        shutil.copytree(ROOT / directory, site / directory, dirs_exist_ok=True)
    for rel in (*PAGES, "scripts/offer_source.py", "scripts/claim_freshness_gate.py",
                "scripts/founding_offer_gate.py", "js/offer-price.js", "sale-bar.js"):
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
    url = f"{RELEASES}/v{version}/Outlier-{version}-x64-setup.exe"
    write_release(site, dict(RELEASE, version=version, installer_url=url))
    feed["platforms"]["windows-x86_64"] = {"signature": "synthetic updater signature", "url": url}
    feed_path.write_text(json.dumps(feed), encoding="utf-8")
    switch(site)
    after = hashes(site)
    assert after.keys() == before.keys()
    # The Download strip above the Quick answer (top_download) follows the same switch, so its pages change too.
    strip_pages = set(top_download.pages(site))
    assert strip_pages, "no answer page carries the Download strip"
    assert {name for name in before if before[name] != after[name]} == set(PAGES) | strip_pages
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


def test_tracked_docs_have_no_internal_markers():
    files = run("git", "ls-files", "-z", "--", "docs/").stdout.split("\0")
    markers = (b"/Users/", b"TODO-CONFIRM", b"WINDOWS_PLAN")
    failures = []
    for name in filter(None, files):
        path = ROOT / name
        if path.exists():
            failures.extend(f"{name}: {marker.decode()}" for marker in markers if marker in path.read_bytes())
    assert not failures, "\n".join(failures)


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


def test_live_site_routes_downloads_and_shows_plan_requirements(live_site):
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
        assert mac_label == "Download for Mac"
        windows_url = urlsplit(attrs["href"])
        mac_url = urlsplit(mac_attrs["href"])
        assert (windows_url.scheme, windows_url.netloc, windows_url.path) == (
            mac_url.scheme, mac_url.netloc, mac_url.path
        ) == ("https", "outlier.host", "/dl/outlier")
        mac_query = parse_qs(mac_url.query)
        assert mac_query["to"][0].endswith(".dmg")
        assert parse_qs(windows_url.query) == {
            "src": [mac_query["src"][0] + "-windows"],
            "to": [release["installer_url"]],
        }
        if page != "index.html":  # 16 Dec (Matthew's order): the home title and description lead with the data-center angle and name no platform
            assert "Mac and Windows" in re.search(r"<title>.*?</title>", raw)[0]
            description = re.search(r'<meta name="description" content="[^"]+">', raw)[0]
            if page == "pricing/index.html":  # CEO 2026-12-22: his description names no platform, so pin it word for word
                assert description == ('<meta name="description" content="Run AI models on your own computer. Nano and Lite are free. '
                                       'Pro is a one-time purchase with no subscription and a 30-day refund.">')
            else:
                assert "Mac and Windows" in description
        assert "Windows 10 22H2 or Windows 11 on a 64-bit x86 processor with AVX2." in raw
        assert "16 GB RAM recommended" not in raw and "NVIDIA or AMD GPU optional" not in raw
        assert "Windows version is in testing" not in raw

    homepage = (live_site / "index.html").read_text(encoding="utf-8")
    assert re.search(r'"operatingSystem": "[^"]*macOS[^"]*Windows 10', homepage)
    assert "data-win-notify" not in homepage
    llms = (live_site / "llms.txt").read_text(encoding="utf-8")
    assert "- Windows: Windows 10 22H2 or Windows 11" in llms
    assert "Windows version is in testing" not in llms
    assert "runs only on Apple Silicon" not in llms


def test_live_home_privacy_copy_covers_both_platforms(live_site):
    homepage = (live_site / "index.html").read_text(encoding="utf-8")
    # 18 Dec (CEO, Matthew's order): the line in the hero carries the approved promise. 23 Dec 2026 (CEO): the four descriptions
    # end with the price again.
    claim = ("AI that runs on your computer, with no data center. Private, offline, yours. "
             "Paid once, no subscription.")
    assert homepage.count(claim) == 1
    assert homepage.count(claim.replace("Paid once, no subscription.", "Free to start. Pro is ")) == 4
    assert "Chats stay on your Mac" not in homepage
    hero = homepage.split('<section class="hero">', 1)[1].split("</section>", 1)[0]
    # 16 Dec (Matthew's order): the h1 names no platform, so the switch has no entry for it.
    assert "Run AI on the computer you already own.</span></h1>" in hero
    assert f'<p class="future-line reveal d2 in">{claim}</p>' in hero
    # 18 Dec: the caveat sits lower, in the Private by default lead, and still says computer, not Mac.
    caveat = ("Outlier runs the model on your computer, so your code and chats stay there unless "
              "you use web search, Research or a cloud model.")
    assert caveat not in hero and homepage.count(caveat) == 1
    assert f'<p class="lead">{caveat} ' in homepage
    assert "on your Mac" not in hero and "on your&nbsp;Mac" not in hero


def test_live_home_hero_keeps_coding_assistant_pitch(live_site):
    homepage = (live_site / "index.html").read_text(encoding="utf-8")
    hero = homepage.split('<section class="hero">', 1)[1].split("</section>", 1)[0]
    # 23 Dec 2026 (CEO): the label above the headline gave its place to the line that says what Pro does; its words lead the
    # support line.
    assert '<p class="sub reveal d2 in">Outlier is a private AI chat and coding assistant for Mac and Windows. ' in hero


def test_live_home_faq_uses_platform_neutral_copy(live_site):
    homepage = (live_site / "index.html").read_text(encoding="utf-8")
    answers = {item["q"]: item["a"] for item in home_faq_jsonld.faq_items(homepage)}
    assert answers["Does my data stay private?"].startswith(
        "The model runs on your computer. Chat history and memory stay on your disk. "
    )
    assert answers["Do I need an internet connection?"].startswith(
        "Not to use it. The model runs on your computer and answers with the network off: "
    )
    assert home_faq_jsonld.current(homepage) == home_faq_jsonld.block(homepage)


@pytest.mark.parametrize("page", PAGES[1:3])
def test_confirmed_windows_release_renders_without_internal_comment(live_site, page):
    raw = (live_site / page).read_text(encoding="utf-8")
    assert "TODO-CONFIRM" not in raw
    assert "On Mac, Pro adds Quick, Core, Vision and Plus" in raw


def test_unconfirmed_windows_release_refuses_before_writing_pages(small_site):
    before = hashes(small_site)
    write_release(small_site, dict(RELEASE, windows_pro_features_confirmed=False))
    assert "confirm Windows Pro features before going live" in switch(small_site, expected=1).stderr
    assert hashes(small_site) == before


@pytest.mark.parametrize("old", ("9.8.6", "9.8.7"), ids=("different-versions", "same-version"))
def test_mac_version_bump_leaves_the_windows_installer_alone(small_site, monkeypatch, old):
    monkeypatch.setattr(bump_site_version, "ROOT", small_site)
    # Give the fixture its own Mac version so historical references to the
    # checkout's real version do not get in the way of this bump.
    current = bump_site_version.current_version()
    for page in bump_site_version.FILES:
        path = small_site / page
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / page, path)
        markup = path.read_text(encoding="utf-8")
        for before, after in bump_site_version.shapes(current, old).items():
            markup = markup.replace(before, after)
        path.write_text(markup, encoding="utf-8")
    assert bump_site_version.current_version() == old

    write_release(small_site, RELEASE)
    switch(small_site)
    pages = [small_site / name for name in ("index.html", "download/index.html")]
    original = {path: path.read_text(encoding="utf-8") for path in pages}
    new = "9.8.8"
    # Run the normal page writes without refreshing the app catalog or release size.
    with patch.object(bump_site_version.subprocess, "run",
                      return_value=subprocess.CompletedProcess([], 0, "", "")), \
            patch.object(bump_site_version, "write_size", return_value=0):
        assert bump_site_version.main([new]) == 0
    assert bump_site_version.current_version() == new

    mac_href = re.compile(r'href="([^"]+-arm64\.dmg)"')
    windows_link = re.compile(r'<a\b[^>]* data-windows-download [^>]*>Download for Windows</a>')
    old_asset = f"/v{old}/Outlier-{old}-arm64.dmg"
    new_asset = f"/v{new}/Outlier-{new}-arm64.dmg"
    for path, before in original.items():
        after = path.read_text(encoding="utf-8")
        old_mac_links = mac_href.findall(before)
        assert old_mac_links and all(href.endswith(old_asset) for href in old_mac_links)
        assert mac_href.findall(after) == [href.replace(old_asset, new_asset) for href in old_mac_links]
        button, = windows_link.findall(before)
        assert windows_link.findall(after) == [button]
        attrs, _ = Links(button).links[0]
        assert parse_qs(urlsplit(attrs["href"]).query)["to"] == [RELEASE["installer_url"]]
        assert bump_site_version._pointer_count(before, old) == before.replace(button, "").count(old)
        assert bump_site_version._pointer_count(after, old) == 0


def test_switch_can_be_retried_updated_and_reversed(small_site):
    before = hashes(small_site)
    write_release(small_site, RELEASE)
    switch(small_site)
    live = hashes(small_site)
    assert live != before
    assert "no pages changed" in switch(small_site).stdout
    assert hashes(small_site) == live

    url = f"{RELEASES}/v9.8.8-rc.1%2Bbuild.2/Outlier_9.8.8-rc.1%2Bbuild.2_x64-setup.exe"
    write_release(small_site, dict(RELEASE, version="9.8.8-rc.1+build.2", installer_url=url))
    switch(small_site)
    for page in PAGES[:3]:
        links = Links((small_site / page).read_text(encoding="utf-8")).links
        (href,) = [attrs["href"] for attrs, _ in links if "data-windows-download" in attrs]
        assert parse_qs(urlsplit(href).query)["to"] == [url]

    write_release(small_site, {"live": False})
    switch(small_site)
    assert hashes(small_site) == before


@pytest.mark.parametrize("field,value", [
    ("live", "true"), ("windows_pro_features_confirmed", "true"), ("version", ""), ("version", "9.8"),
    ("installer_url", ""), ("installer_url", RELEASE["installer_url"].replace("https:", "http:")),
    ("installer_url", RELEASE["installer_url"].replace("9.8.7-x64", "9.8.8-x64")),
    ("installer_url", RELEASE["installer_url"].replace("/v9.8.7/", "/v9.8.8/")),
    ("installer_url", RELEASE["installer_url"].replace("github.com", "example.invalid")),
    ("installer_url", RELEASE["installer_url"].replace("outlier-app-releases", "another-repo")),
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
import json
import sys
sys.path.insert(0, 'scripts')
import download_size
import download_version_gate
from pathlib import Path
mac = download_size.load(Path('.'))['version']
win = json.loads(Path('data/windows_release.json').read_text())['version']
download_version_gate.published = lambda: (max(mac, win, key=lambda v: [int(n) for n in v.split('.')]), mac)   # each system has its own latest release
sys.exit(download_version_gate.main('.'))
""", cwd=live_site)


@pytest.mark.parametrize("page", PAGES[1:3])
def test_sales_pages_have_no_separate_download_event(live_site, page):
    raw = (live_site / page).read_text(encoding="utf-8")
    assert "window.plausible(" not in raw


def test_home_uses_same_plausible_listener_for_mac_and_windows(live_site):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is needed to run the inline click listener")
    raw = (live_site / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", raw, re.S)
    listeners = [js for js in scripts if "window.plausible(" in js and "'Download'" in js]
    assert len(listeners) == 1
    run(node, stdin=f"""
const assert = require('node:assert/strict');
const calls = [];
let listener;
const window = {{plausible: (...args) => calls.push(args)}};
const document = {{
  afterOutlierClick: (event, fn) => {{ if (event.isTrusted && !event.defaultPrevented) fn(); }},
  addEventListener: (name, handler) => {{
    assert.equal(name, 'click');
    listener = handler;
  }},
}};
{listeners[0]}
const link = {{
  href: 'https://outlier.host/dl/outlier?src=hardware',
  hasAttribute: name => name === 'data-windows-download',
  getAttribute: () => null,
  closest: () => ({{id: 'hardware'}}),
}};
listener({{isTrusted: true, target: {{closest: selector => selector.includes('[data-windows-download]') ? link : null}}}});
const macLink = {{...link, hasAttribute: () => false}};
listener({{isTrusted: true, target: {{closest: selector => selector.includes('/dl/outlier?') ? macLink : null}}}});
const event = ['Download', {{props: {{placement: 'hardware'}}}}];
assert.deepEqual(calls, [event, event]);
""")
