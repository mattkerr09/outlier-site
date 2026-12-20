#!/usr/bin/env python3
"""Check the home page's download and buy link slots without visiting them."""

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from windows_switch import BUTTONS, RECORD, live_installer_url

HOME = Path(__file__).resolve().parents[1] / "index.html"
# 2026-12-20: the Mac installer follows the version the site advertises (seo/_data/release.json), so a bump needs no edit here.
_VERSION = __import__("json").loads((HOME.parent / "seo/_data/release.json").read_text(encoding="utf-8"))["version"]
DMG = ("https://github.com/Outlier-host/outlier-app-releases/releases/download/"
       f"v{_VERSION}/Outlier-{_VERSION}-arm64.dmg")


class HomeLinks(HTMLParser):
    def __init__(self, windows_url):
        super().__init__()
        self.slots = {"dl": set(), "buy": set()}
        self.windows_url = windows_url

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        href = attrs.get("href")
        if tag != "a" or not href:
            return
        url = urlsplit(href)
        route = url.path.split("/")[1] if url.path.startswith("/") else ""
        if url.netloc != "outlier.host" or route not in self.slots:
            return
        line = self.getpos()[0]
        assert url.scheme == "https" and url.path == f"/{route}/outlier", f"line {line}: {href}"
        query = parse_qs(url.query, keep_blank_values=True)
        src = query.get("src", [])
        assert len(src) == 1 and re.fullmatch(r"home-[a-z0-9-]+", src[0]), f"line {line}: invalid src {src}"
        assert src[0] not in self.slots[route], f"line {line}: duplicate {route} src {src[0]}"
        self.slots[route].add(src[0])
        if route == "dl":
            placement, _ = BUTTONS["index.html"]
            windows = self.windows_url is not None and src[0] == f"{placement}-windows"
            target = self.windows_url if windows else DMG
            assert ("data-windows-download" in attrs) == windows, f"line {line}: unexpected download platform"
            assert query.get("to") == [target], f"line {line}: download target changed"


def check(page, windows_url=None):
    links = HomeLinks(windows_url)
    links.feed(page)
    downloads = 9
    if windows_url is not None:
        placement, _ = BUTTONS["index.html"]
        assert {placement, f"{placement}-windows"} <= links.slots["dl"], "missing hardware download link"
        downloads += 1
    assert len(links.slots["dl"]) == downloads, f"expected {downloads} download links, found {len(links.slots['dl'])}"
    assert len(links.slots["buy"]) == 7, f"expected 7 buy links, found {len(links.slots['buy'])}"


if __name__ == "__main__":
    url = live_installer_url(HOME.parent / RECORD)
    check(HOME.read_text(encoding="utf-8"), url)
    print("PASS: download and buy links have distinct slots per route")
