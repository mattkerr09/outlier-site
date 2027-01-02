#!/usr/bin/env python3
"""Offline checks for the three private AI articles, with failing controls."""
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from sitemap_test_helpers import assert_sitemap_lastmod
from apply_offer import TAG as OFFER_TAG
from stamp_mac_only_version import mac_only_tag
from stamp_sale_bar_version import sale_bar_tag

ROOT = Path(__file__).resolve().parent.parent
PAGES = (
    "learn/fireworks-ai-breach-notion-ai-chats/index.html",
    "learn/ai-chatbots-share-chats-with-trackers/index.html",
    "learn/check-an-ai-app-is-offline-on-mac/index.html",
)
PUBLISH_DATE = "2026-11-20"
EDIT_DATE = "2026-12-10"
# Four of the supplied URLs. The optional press comparison is not used.
SOURCES = {
    "https://www.bleepingcomputer.com/news/security/notion-says-fireworks-breach-exposed-customer-ai-chat-transcripts/",
    "https://gizmodo.com/hackers-stole-thousands-of-uber-drivers-data-through-an-ai-startup-2000839947",
    "https://arxiv.org/abs/2610.37467",
    "https://networks.imdea.org/your-conversations-with-ai-may-not-be-as-private-as-you-think/",
}
BANNED = ("can't leak", "cannot leak", "unhackable", "100% secure",
          "completely secure", "immune to prompt injection", "HIPAA",
          "GDPR compliant", "cloud AI leaks")
SENTENCE = "Your chats are never on our servers, because we never receive them."
HOME_ANCHOR = ("With a local model in Chat or Code and optional online tools off, your chats, answers, "
               "attached files and saved memory stay on your Mac.")
HOME_SENTENCE = "We do not receive those chats."
COMMAND = "lsof -a -p $(pgrep -x outlier-cli) -i -n -P"
QUICK = re.compile(r'<div class="quick-answer">.*?</div>', re.S)
CAPTURE = re.compile(r'<div class="receipts" id="capture">.*?</div>', re.S)


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.skip = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for key in ("href", "src", "action"):
            if key in attrs:
                self.links.append(attrs[key])
        if tag in {"script", "style", "template"}:
            self.skip.append(tag)
        if tag in {"p", "li", "td", "th", "div", "br", "h1", "h2", "pre"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()
        if tag in {"p", "li", "td", "th", "div", "h1", "h2", "pre"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

    @property
    def text(self):
        return " ".join("".join(self.parts).split())


def visible(raw):
    page = Visible()
    page.feed(raw)
    page.close()
    return page


def check_capture(raw, home):
    capture = CAPTURE.search(raw)
    assert capture, "missing dated capture"
    text = visible(capture.group()).text
    home_text = visible(home).text
    head = re.search(r"Captured (\d{4}-\d{2}-\d{2}) on Outlier ([\d.]+) while Core was answering, web search off\.", home_text)
    assert head, "home capture not found"
    date, version = head.groups()
    assert re.findall(r"Captured (\d{4}-\d{2}-\d{2}) on Outlier ([\d.]+)", text) == [(date, version)], \
        "capture date/version differ from home"
    assert "while Core was answering, web search off." in text, "missing capture conditions"
    assert "A past capture, not a live reading." in text, "missing past-capture limit"
    counts = re.search(r"sampled (\d+)× across a (\d+)s answer .*?sockets leaving this Mac: (\d+)", home_text)
    assert counts, "home capture counts not found"
    samples, seconds, sockets = counts.groups()
    assert (date, version, samples, seconds, sockets) == ("2026-11-04", "1.11.992", "22", "24", "0"), \
        "home measurement changed"
    actual = re.search(r"sampled (\d+) times across a (\d+)s answer\. Sockets leaving this Mac: (\d+)\.", text)
    assert actual and actual.groups() == counts.groups(), "capture counts differ from home"
    assert "127.0.0.1" in text, "missing local address"
    assert COMMAND in visible(raw).text, "missing exact lsof command"


def check_page(raw, home, rel):
    matches = list(QUICK.finditer(raw))
    assert len(matches) == 1, "expected one quick answer"
    quick = matches[0]
    assert raw.index("<h1") < quick.start() < quick.end() < raw.index("<h2"), \
        "quick answer must precede the first h2"
    paragraphs = re.findall(r"<p>(.*?)</p>", quick.group(), re.S)
    assert len(paragraphs) == 1, "expected one answer paragraph"
    answer = visible(paragraphs[0]).text
    assert 2 <= len(re.split(r"(?<=[.!?])\s+(?=[A-Z])", answer)) <= 4, \
        "expected two to four answer sentences"
    assert SENTENCE in answer, "missing first-screen server statement"
    article = re.search(r"<article>.*?</article>", raw, re.S)
    assert article and len(visible(article.group()).text.split()) > 300, "article needs substance"
    text = visible(raw).text.replace("’", "'").casefold()
    # Check raw text too, including descriptions and structured data.
    from html import unescape
    all_text = text + " " + unescape(raw).replace("’", "'").casefold()
    for phrase in BANNED:
        assert phrase.casefold() not in all_text, f"forbidden phrase: {phrase}"
    assert raw.count(OFFER_TAG) == 1, "missing or incorrect price script"
    page = visible(raw.replace(OFFER_TAG, "", 1).replace(sale_bar_tag(ROOT / "sale-bar.js"), "", 1)
                   .replace(mac_only_tag(ROOT / "js/mac-only.js"), "", 1))
    for href in page.links:
        url = urlsplit(href)
        # The one exception: the top bar's own two files, named by their exact hash.
        assert not url.query or (url.query and href in {f"/{n}?v={hashlib.sha256((ROOT / n).read_bytes()).hexdigest()[:12]}" for n in ("css/topbar.css", "js/topbar.js")}), f"link has query parameters: {href}"
        if url.scheme or url.netloc:
            assert url.scheme == "https" and (url.hostname == "outlier.host" or href in SOURCES), \
                f"unknown external URL: {href}"
    paths = {urlsplit(href).path for href in page.links}
    assert {"/download/", "/privacy.html"} <= paths, "missing download/privacy link"
    assert f"Last updated {EDIT_DATE}" in page.text, "missing visible update date"
    assert f'name="last-modified" content="{EDIT_DATE}"' in raw, "missing meta date"
    schemas = [json.loads(s) for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
    articles = [s for s in schemas if s.get("@type") == "Article"]
    assert len(articles) == 1, "expected Article schema"
    article = articles[0]
    assert article["dateModified"] == EDIT_DATE, "schema date mismatch"
    assert article["datePublished"] == PUBLISH_DATE, "publication date mismatch"
    assert article["author"] == {"@type": "Person", "name": "Matthew Kerr", "url": "https://outlier.host/about/"}, \
        "author must match existing form"
    assert any(s.get("@type") == "BreadcrumbList" for s in schemas), "missing breadcrumbs"
    check_capture(raw, home)
    return quick


def check_home(raw):
    section = re.search(r'<section id="why">.*?</section>', raw, re.S)
    assert section, "missing Private by default section"
    text = visible(section.group()).text
    assert text.count(HOME_SENTENCE) == 1, "missing home server sentence"
    assert HOME_ANCHOR + " " + HOME_SENTENCE in text, "sentence must follow privacy statement"


class PrivateAIPages(unittest.TestCase):
    def test_pages(self):
        home = (ROOT / "index.html").read_text()
        for rel in PAGES:
            with self.subTest(page=rel):
                check_page((ROOT / rel).read_text(), home, rel)
                print(f"{rel}: answer, sources, dates and capture pass", flush=True)

    def test_controls(self):
        home = (ROOT / "index.html").read_text()
        for rel in PAGES:
            with self.subTest(page=rel):
                raw = (ROOT / rel).read_text()
                sale_tag = sale_bar_tag(ROOT / "sale-bar.js")
                for plant, error in (
                    ("<p>This can't leak.</p>", "forbidden phrase"),
                    ('<a href="https://example.invalid/unknown">Unknown source</a>', "unknown external URL"),
                ):
                    planted = raw.replace("</article>", plant + "</article>", 1)
                    self.assertNotEqual(raw, planted, "control plant did not land")
                    with self.assertRaisesRegex(AssertionError, error):
                        check_page(planted, home, rel)
                self.assertIn(sale_tag, raw)
                with self.assertRaisesRegex(AssertionError, "query parameters"):
                    check_page(raw.replace(sale_tag, sale_tag.replace('?v=', '?tracking='), 1), home, rel)
                with self.assertRaisesRegex(AssertionError, "incorrect price script"):
                    check_page(raw.replace(OFFER_TAG, OFFER_TAG.replace('?v=', '?tracking='), 1), home, rel)
                mac_tag = mac_only_tag(ROOT / "js/mac-only.js")
                self.assertIn(mac_tag, raw)
                with self.assertRaisesRegex(AssertionError, "query parameters"):
                    check_page(raw.replace(mac_tag, mac_tag.replace('?v=', '?tracking='), 1), home, rel)
                quick = QUICK.search(raw).group()
                moved = raw.replace(quick, "", 1).replace("</article>", quick + "</article>", 1)
                with self.assertRaisesRegex(AssertionError, "precede the first h2"):
                    check_page(moved, home, rel)
                for original, wrong in (("2026-11-04", "2026-11-05"), ("1.11.992", "1.11.993"),
                                        ("sampled 22 times", "sampled 23 times"),
                                        ("24s answer", "25s answer"),
                                        ("Sockets leaving this Mac: 0.", "Sockets leaving this Mac: 1.")):
                    self.assertIn(original, raw)
                    with self.assertRaisesRegex(AssertionError, "capture (date/version|counts)"):
                        check_page(raw.replace(original, wrong), home, rel)
                print(f"CONTROLS {rel}: banned claim, unknown URL, moved answer and five altered capture facts fail", flush=True)

    def test_home_sentence_and_control(self):
        raw = (ROOT / "index.html").read_text()
        check_home(raw)
        # Unrelated home copy is allowed; removing this job's sentence is not.
        check_home(raw.replace("</body>", "<p>Extra copy.</p></body>"))
        planted = raw.replace(HOME_SENTENCE, "", 1)
        self.assertNotEqual(raw, planted, "CONTROL plant did not land")
        with self.assertRaisesRegex(AssertionError, "home server sentence"):
            check_home(planted)
        print("CONTROL home server sentence: removal rejected", flush=True)

    def test_discovery(self):
        for rel in PAGES:
            path = "/" + rel.removesuffix("index.html")
            for hub in ("learn/index.html", "learn/is-local-ai-safe/index.html"):
                links = visible((ROOT / hub).read_text()).links
                self.assertIn(path, {urlsplit(href).path for href in links}, hub)
            assert_sitemap_lastmod(ROOT, "https://outlier.host" + path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
