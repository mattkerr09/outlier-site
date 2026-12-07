#!/usr/bin/env python3
"""Check the home page's download and buy link slots without visiting them."""

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

HOME = Path(__file__).resolve().parents[1] / "index.html"
DMG = ("https://github.com/Outlier-host/outlier-app-releases/releases/download/"
       "v1.11.1020/Outlier-1.11.1020-arm64.dmg")


class HomeLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.slots = {"dl": set(), "buy": set()}

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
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
            assert query.get("to") == [DMG], f"line {line}: download target changed"


def check(page):
    links = HomeLinks()
    links.feed(page)
    assert len(links.slots["dl"]) == 10, f"expected 10 download links, found {len(links.slots['dl'])}"
    assert len(links.slots["buy"]) == 7, f"expected 7 buy links, found {len(links.slots['buy'])}"


if __name__ == "__main__":
    check(HOME.read_text(encoding="utf-8"))
    print("PASS: 10 download links and 7 buy links have distinct slots per route")
