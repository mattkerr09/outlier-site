#!/usr/bin/env python3
"""Check that each privacy article offers a Download near the top."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    "ai-chatbots-share-chats-with-trackers",
    "can-chrome-extensions-read-chatgpt-chats",
    "check-an-ai-app-is-offline-on-mac",
    "fireworks-ai-breach-notion-ai-chats",
    "is-local-ai-safe-from-prompt-injection",
    "paste-passwords-or-api-keys-into-chatgpt",
)


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.counting = False
        self.in_code = False
        self.words = 0
        self.words_before_download = None
        self.boxes = 0
        self.divs = []
        self.tagged_links = []
        self.hub_download_links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        is_box = "data-pbox" in attrs
        if is_box:
            self.boxes += 1
        if tag == "div":
            self.divs.append(is_box)
        if tag == "h1":
            self.counting = True
        if tag in ("script", "style"):
            self.in_code = True
        if tag == "a":
            href = attrs.get("href") or ""
            path = urlsplit(href).path
            if is_box or any(self.divs):
                if "?" in href or "#" in href:
                    self.tagged_links.append(href)
                if path == "/dl/outlier":
                    self.hub_download_links.append(href)
            if self.counting and self.words_before_download is None and path == "/download/":
                self.words_before_download = self.words

    def handle_endtag(self, tag):
        if tag == "div" and self.divs:
            self.divs.pop()
        if tag == "article":
            self.counting = False
        if tag in ("script", "style"):
            self.in_code = False

    def handle_data(self, data):
        if self.counting and not self.in_code:
            self.words += len(data.split())


class TestLearnDeadEnds(unittest.TestCase):
    def check_page(self, raw):
        article = Article()
        article.feed(raw)
        article.close()
        self.assertLessEqual(article.boxes, 2, "more than two product boxes")
        self.assertIsNotNone(article.words_before_download, "no /download/ link in the article")
        self.assertLessEqual(
            article.words_before_download, 0.4 * article.words,
            "first /download/ link is after 40% of the article text",
        )
        self.assertFalse(article.tagged_links, "product box links have a query string or fragment")
        self.assertFalse(article.hub_download_links, "product box links to /dl/outlier")

    def test_privacy_articles_offer_an_early_download(self):
        for slug in PAGES:
            page = Path("learn") / slug / "index.html"
            with self.subTest(page=page):
                self.check_page((ROOT / page).read_text(encoding="utf-8"))

    def test_controls(self):
        raw = (ROOT / "learn" / PAGES[0] / "index.html").read_text(encoding="utf-8")
        missing_download = re.sub(r'<a\b[^>]*\bhref="/download/"[^>]*>[^<]*</a>', "", raw)
        controls = (
            (missing_download, "no /download/ link in the article"),
            (missing_download.replace("</article>", '<a href="/download/">Download</a></article>', 1),
             "first /download/ link is after 40%"),
            (raw.replace("</article>", '<div data-pbox="extra"></div></article>', 1),
             "more than two product boxes"),
            (raw.replace('/buy/outlier"', '/buy/outlier?src=test"', 1),
             "query string or fragment"),
            (raw.replace('/buy/outlier"', '/buy/outlier#test"', 1),
             "query string or fragment"),
            (raw.replace('/buy/outlier"', '/dl/outlier"', 1),
             "product box links to /dl/outlier"),
        )
        for planted, error in controls:
            with self.subTest(error=error):
                self.assertNotEqual(raw, planted, "control plant did not land")
                with self.assertRaisesRegex(AssertionError, error):
                    self.check_page(planted)


if __name__ == "__main__":
    unittest.main()
