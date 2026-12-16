"""Check static installer links, including the no-JavaScript path."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

from windows_switch import installer_url

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ("mac-8gb", "mac-16gb", "mac-24gb", "gpt-oss-20b",
          "qwen3-14b", "qwen3-8-27b", "qwen3-8b")


class Downloads(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.links = []
        self.anchor = None
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            attrs = dict(attrs)
            url = urlsplit(attrs.get("href") or "")
            if url.path.rstrip("/") == "/dl/outlier":
                self.anchor = (attrs, parse_qs(url.query, keep_blank_values=True), [])
                self.links.append(self.anchor)

    def handle_data(self, text):
        if self.anchor:
            self.anchor[2].append(text)

    def handle_endtag(self, tag):
        if tag == "a":
            self.anchor = None


def targets():
    version = json.loads((ROOT / "seo/_data/release.json").read_bytes())["version"]
    mac = ("https://github.com/Outlier-host/outlier-app-releases/releases/download/"
           f"v{version}/Outlier-{version}-arm64.dmg")
    windows = installer_url(json.loads((ROOT / "data/windows_release.json").read_bytes()))
    return mac, windows


def failures(links, mac, windows):
    # An unqualified legacy source is a Mac download. Neither a label nor
    # swapping the actual target may hide a conflicting platform signal.
    both = any("data-windows-download" in attrs or query.get("to") == [windows]
               or "windows" in "".join(parts).lower() for attrs, query, parts in links)
    for attrs, query, parts in links:
        label = " ".join("".join(parts).split())
        src = " ".join(query.get("src", []))
        accessible = attrs.get("aria-label") or ""
        win = bool(re.search(r"\bWindows\b", label, re.I))
        apple = bool(re.search(r"\b(?:Mac|macOS)\b", label, re.I))
        win_tag = bool(re.search(r"(?:^|[-_])windows(?:$|[-_])", src, re.I))
        mac_tag = bool(re.search(r"(?:^|[-_])mac(?:os)?(?:$|[-_])", src, re.I)) and not win_tag
        win_button = "data-windows-download" in attrs or win_tag
        if (query.get("to") != [windows if win_button else mac]
                or (win and not win_button) or ((apple or mac_tag) and win_button)
                or (win_button and re.search(r"\b(?:Mac|macOS)\b", accessible, re.I))
                or (not win_button and re.search(r"\bWindows\b", accessible, re.I))
                or (both and not (win or apple))):
            yield f"{src} ({label}) -> {query.get('to')}"


def test_tracked_downloads():
    mac, windows = targets()
    pages = subprocess.check_output(["git", "ls-files", "-z", "--", "*.html"], cwd=ROOT)
    errors = []
    total = 0
    for name in filter(None, pages.decode().split("\0")):
        markup = (ROOT / name).read_text(encoding="utf-8")
        if name == "_seo_build/templates/_base.html":
            # The tracked Jinja source is not a published page. Resolve its
            # version parameter and check the complete destination too.
            version = json.loads((ROOT / "seo/_data/release.json").read_bytes())["version"]
            markup = markup.replace("{{ app_version }}", version)
        links = Downloads(markup).links
        total += len(links)
        errors.extend(f"{name}: {error}" for error in failures(links, mac, windows))
    print(f"{total} anchors checked, {len(errors)} failures")
    assert total >= 491
    assert not errors, "\n".join(errors)


def test_reject_misdirected_or_ambiguous_buttons():
    mac, windows = targets()
    buttons = (f'<a href="/dl/outlier?src=sample-mac&amp;to={mac}">Download for Mac</a>'
               f'<a href="/dl/outlier?src=sample-windows&amp;to={windows}">Download for Windows</a>')
    assert not list(failures(Downloads(buttons).links, mac, windows))
    for old, new in (
        (mac, windows), (windows, mac), (mac, mac.replace("arm64", "x64")),
        (windows, windows.replace("x64", "arm64")), ("&amp;to=" + mac, ""),
        ("Download for Mac", "Download"), ("Download for Windows", "Download for Mac"),
        ("Download for Mac", "Download for Windows"), (mac, mac + "&amp;to=" + windows),
    ):
        broken = buttons.replace(old, new)
        assert list(failures(Downloads(broken).links, mac, windows)), (old, new)


def test_guide_sources_and_targets():
    mac, _ = targets()
    for slug in GUIDES:
        page = ROOT / "will-it-run" / slug / "index.html"
        main = slug if slug.startswith("mac-") else "model-" + slug
        sources = [f"will-it-run-{slug}-box", f"will-it-run-{main}"]
        links = Downloads(page.read_text(encoding="utf-8")).links
        assert [attrs["href"] for attrs, _, _ in links] == [
            f"https://outlier.host/dl/outlier?src={src}&to={mac}" for src in sources
        ]


if __name__ == "__main__":
    test_tracked_downloads()
    test_reject_misdirected_or_ambiguous_buttons()
    test_guide_sources_and_targets()
