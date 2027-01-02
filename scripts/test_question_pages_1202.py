#!/usr/bin/env python3
"""Offline checks for the three December question pages, with failing controls."""
from html import unescape
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from sitemap_test_helpers import assert_sitemap_lastmod
from stamp_mac_only_version import mac_only_tag
from stamp_sale_bar_version import sale_bar_tag
from apply_offer import TAG as OFFER_TAG, sale_line
from offer_source import SALES, STANDARD, at_ms

ROOT = Path(__file__).resolve().parent.parent
DATE = "2026-12-02"
PORT, BANDWIDTH, AIR = PAGES = (
    "learn/what-is-127-0-0-1-8766/index.html",
    "learn/apple-silicon-memory-bandwidth/index.html",
    "learn/is-the-macbook-air-good-for-on-device-ai/index.html",
)
EDIT_DATES = {AIR: "2026-12-10",
              # 2026-12-22: the withdrawn speeds came out of this page
              "learn/apple-silicon-memory-bandwidth/index.html": "2026-12-22",
              # 2026-12-28: a "Works today" section, and the sentence with the search counts put right
              "learn/what-is-127-0-0-1-8766/index.html": "2026-12-28"}
NEWSROOM = "https://www.apple.com/newsroom/"
M1_PRO_MAX = NEWSROOM + "2021/10/introducing-m1-pro-and-m1-max-the-most-powerful-chips-apple-has-ever-built/"
M1_ULTRA = NEWSROOM + "2022/03/apple-unveils-m1-ultra-the-worlds-most-powerful-chip-for-a-personal-computer/"
M2 = NEWSROOM + "2022/06/apple-unveils-m2-with-breakthrough-performance-and-capabilities/"
M2_PRO_MAX = NEWSROOM + "2023/01/apple-unveils-m2-pro-and-m2-max-next-generation-chips-for-next-level-workflows/"
M2_ULTRA = NEWSROOM + "2023/06/apple-introduces-m2-ultra/"
M4 = NEWSROOM + "2024/10/apple-introduces-m4-pro-and-m4-max/"
M3_ULTRA = NEWSROOM + "2025/03/apple-unveils-new-mac-studio-the-most-powerful-mac-ever/"
M5 = NEWSROOM + "2025/10/apple-unleashes-m5-the-next-big-leap-in-ai-performance-for-apple-silicon/"
CHIPS = {
    "M1": ("About 67 GB/s", M2),
    "M1 Pro": ("Up to 200 GB/s", M1_PRO_MAX),
    "M1 Max": ("Up to 400 GB/s", M1_PRO_MAX),
    "M1 Ultra": ("800 GB/s", M1_ULTRA),
    "M2": ("100 GB/s", M2),
    "M2 Pro": ("200 GB/s", M2_PRO_MAX),
    "M2 Max": ("400 GB/s", M2_PRO_MAX),
    "M2 Ultra": ("800 GB/s", M2_ULTRA),
    "M3": (None, M4),
    "M3 Pro": ("About 156 GB/s", M4),
    "M3 Max": (None, M4),
    "M3 Ultra": ("Over 800 GB/s", M3_ULTRA),
    "M4": ("120 GB/s", M4),
    "M4 Pro": ("273 GB/s", M4),
    "M4 Max": ("Up to 546 GB/s", M4),
    "M5": ("153 GB/s", M5),
}
SOURCES = {url for _, url in CHIPS.values()}
FIGURES = {re.search(r"\d+", figure).group() for figure, _ in CHIPS.values() if figure}
WORKED_OUT = "worked out from Apple's ratio, not stated by Apple"
NOT_STATED = "not stated in Apple's release"
READ_DATE = "read 2 December 2026"
LOOPBACK = "http://127.0.0.1:8766/"
LSOF = "lsof -nP -iTCP:8766 -sTCP:LISTEN"
SEARCH_FIGURES = ("4,544", "1,893", "2,651", "58%", "512")
BANNED = ("always Outlier", "% off", "was $")
QUICK = re.compile(r'<div class="quick-answer">.*?</div>', re.S)
ARTICLE = re.compile(r"<article>.*?</article>", re.S)
SCHEMA = re.compile(r'<script type="application/ld\+json">\s*(.*?)</script>', re.S)
# Only the port page's answer box has a sale. Accept the exact scheduled paragraph beside Buy once.
GENERATED_OFFERS = {f'Buy Outlier Pro</a></p>\n<p data-hero-sale{sale_line(offer)}'
                    for offer in [STANDARD, *(at_ms(start) for start, *_ in SALES)]}
NUMBER =r"\d+(?:[.,]\d+)?"
RATE = re.compile(
    rf"({NUMBER}(?:\s*(?:[-–—]|to)\s*{NUMBER})?)\s*(?:GB\s*/\s*s\b|(?:GB|gigabytes) per second\b)",
    re.I,
)


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.anchors = []
        self.skip = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for key in ("href", "src", "action"):
            if key in attrs:
                self.links.append(attrs[key])
        if tag == "a" and "href" in attrs:
            self.anchors.append(attrs["href"])
        if tag in {"script", "style", "template"}:
            self.skip.append(tag)
        if tag in {"p", "li", "td", "th", "div", "br", "h1", "h2", "h3", "pre"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()
        if tag in {"p", "li", "td", "th", "div", "h1", "h2", "h3", "pre"}:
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


def article_words(raw):
    article = ARTICLE.search(raw).group()
    body = re.sub(r'<div class="(?:crumb|byline-row|pbox|cta|related)"[^>]*>.*?</div>',
                  "", article, flags=re.S)
    return len(visible(body).text.split())


def check_page(raw, rel):
    matches = list(QUICK.finditer(raw))
    assert len(matches) == 1, "expected one quick answer"
    quick = matches[0]
    assert raw.index("<h1") < quick.start() < quick.end() < raw.index("<h2"), \
        "quick answer must precede the first h2"
    paragraphs = re.findall(r"<p>(.*?)</p>", quick.group(), re.S)
    assert paragraphs, "expected a quick answer paragraph"
    assert rel == PORT or len(paragraphs) == 1, "expected one answer paragraph"
    answer = visible(paragraphs[0]).text
    assert 2 <= len(re.split(r"(?<=[.!?])\s+(?=[A-Z])", answer)) <= 4, \
        "expected two to four answer sentences"
    assert article_words(raw) > 300, "article needs more than 300 words"
    assert raw.count(OFFER_TAG) == 1, "missing or incorrect price script"
    page = visible(raw.replace(OFFER_TAG, "", 1).replace(sale_bar_tag(ROOT / "sale-bar.js"), "", 1)
                   .replace(mac_only_tag(ROOT / "js/mac-only.js"), "", 1))
    copy = raw
    if rel == PORT:
        for offer in GENERATED_OFFERS:
            if offer in copy:
                copy = copy.replace(offer, "Buy Outlier Pro</a></p>", 1)
                break
    all_text = (visible(copy.replace(sale_bar_tag(ROOT / "sale-bar.js"), "", 1)).text + " "
                + unescape(copy)).replace("’", "'").casefold()
    for phrase in BANNED:
        assert phrase.casefold() not in all_text, f"forbidden phrase: {phrase}"
    # The existing port page has shared site scripts and a mailing-list form.
    for href in page.anchors if rel == PORT else page.links:
        url = urlsplit(href)
        if rel != PORT:
            # The one exception: our own sheets and bar script (css/outlier-inner.css, css/topbar.css, js/topbar.js) named by their exact hash.
            own = {f"/{name}?v={hashlib.sha256((ROOT / name).read_bytes()).hexdigest()[:size]}"
                   for name, size in (("css/outlier-inner.css", 8), ("css/topbar.css", 12), ("js/topbar.js", 12))}
            assert not url.query or href in own, f"link has query parameters: {href}"
        if href == LOOPBACK and rel == PORT:
            continue
        if url.scheme or url.netloc:
            assert url.scheme == "https" and (url.netloc == "outlier.host" or href in SOURCES), \
                f"unknown external URL: {href}"
    if rel != PORT:
        paths = {urlsplit(href).path for href in page.anchors}
        assert {"/download/", "/privacy.html"} <= paths, "missing download/privacy link"
        assert "What I did not test" in page.text, "missing test limits"
    edit_date = EDIT_DATES.get(rel, DATE)
    assert f"Last updated {edit_date}" in page.text, "missing visible update date"
    assert f'name="last-modified" content="{edit_date}"' in raw, "missing meta date"
    schemas = [json.loads(s) for s in SCHEMA.findall(raw)]
    articles = [s for s in schemas if s.get("@type") == "Article"]
    assert len(articles) == 1, "expected Article schema"
    schema = articles[0]
    assert schema["dateModified"] == edit_date, "schema date mismatch"
    assert rel == PORT or schema["datePublished"] == DATE, "publication date mismatch"
    assert schema["author"] == {"@type": "Person", "name": "Matthew Kerr", "url": "https://outlier.host/about/"}, \
        "author must match existing form"
    title = visible(re.search(r"<h1>(.*?)</h1>", raw, re.S).group(1)).text
    assert schema["headline"] == title, "schema headline mismatch"
    url = "https://outlier.host/" + rel.removesuffix("index.html")
    assert schema["mainEntityOfPage"]["@id"] == url, "schema URL mismatch"
    breadcrumbs = [s for s in schemas if s.get("@type") == "BreadcrumbList"]
    assert len(breadcrumbs) == 1, "expected BreadcrumbList schema"
    assert breadcrumbs[0]["itemListElement"][-1]["item"] == url, "missing matching breadcrumbs"
    assert breadcrumbs[0]["itemListElement"][-1]["name"] == title, "breadcrumb title mismatch"
    return answer


def check_rates(raw, rel):
    # Check metadata and structured data as well as visible prose.
    for match in RATE.findall(visible(raw).text + " " + unescape(raw)):
        assert set(re.findall(NUMBER, match)) <= FIGURES, f"unknown bandwidth figure: {match}"
    if rel == AIR:
        for figure, source in (("120 GB/s", M4), ("153 GB/s", M5)):
            assert any(figure in visible(p).text and source in visible(p).anchors and READ_DATE in visible(p).text
                       for p in re.findall(r"<p>.*?</p>", raw, re.S)), f"missing dated Air source for {figure}"


def check_chip_table(raw):
    rows = re.findall(r'<tr><th scope="row">([^<]+)</th>(.*?)</tr>', raw, re.S)
    assert sorted(chip for chip, _ in rows) == sorted(CHIPS), "expected one row for every chip"
    for chip, row in rows:
        figure, source = CHIPS[chip]
        cells = [visible(cell) for cell in re.findall(r"<td>(.*?)</td>", row, re.S)]
        assert len(cells) == 2 and cells[1].anchors == [source], f"wrong Apple source for {chip}"
        assert READ_DATE in cells[1].text, f"missing source read date for {chip}"
        expected = figure or NOT_STATED
        if chip in {"M1", "M3 Pro"}:
            assert WORKED_OUT in cells[0].text, f"missing worked-out label for {chip}"
            expected += " " + WORKED_OUT
        elif figure:
            expected += " Stated by Apple"
        assert cells[0].text == expected, f"wrong bandwidth or status for {chip}"
    for chip in ("M1", "M4"):
        assert f"What is the memory bandwidth of the {chip}?" in visible(raw).text, f"missing visible FAQ for {chip}"


def check_port(raw):
    quick = QUICK.search(raw).group()
    assert re.search(rf'<a href="{re.escape(LOOPBACK)}">{re.escape(LOOPBACK)}</a>', quick), \
        "missing clickable loopback URL in the quick answer"
    other_program = re.search(r"<h2>If another program told you to open it</h2>(.*?)<h2>How to check that it is Outlier</h2>",
                              raw, re.S)
    assert other_program and f"<pre><code>{LSOF}</code></pre>" in other_program[1], "missing lsof in new section"
    for figure in SEARCH_FIGURES:
        assert figure in visible(quick).text, f"missing search figure {figure}"


class QuestionPages(unittest.TestCase):
    def test_pages(self):
        for rel in PAGES:
            with self.subTest(page=rel):
                raw = (ROOT / rel).read_text()
                check_page(raw, rel)
                check_rates(raw, rel)
                print(f"{rel}: answer, substance, links, bandwidth, dates and schema pass", flush=True)
        check_chip_table((ROOT / BANDWIDTH).read_text())
        check_port((ROOT / PORT).read_text())

    def check_control(self, check, raw, old, new, message):
        self.assertIn(old, raw, "control did not land")
        with self.assertRaisesRegex(AssertionError, message):
            check(raw.replace(old, new, 1))

    def test_controls(self):
        for rel in PAGES:
            with self.subTest(page=rel):
                raw = (ROOT / rel).read_text()

                def check(candidate):
                    check_page(candidate, rel)

                plants = [(f"<p>{phrase}.</p>", "forbidden phrase") for phrase in BANNED]
                plants.append(('<a href="https://example.invalid/">Unknown source</a>', "unknown external URL"))
                # A typed offer in the generator's own span shape is not the generator's bytes, so it still fails.
                plants.append(('<span data-sale-offer>, 90% off, $1 until December 24</span>', "forbidden phrase"))
                plants.append((f'<p data-hero-sale>90% off, only $1 until December 24. Then {STANDARD.price}.</p>', "forbidden phrase"))
                if rel != PORT:
                    plants.append(('<a href="/download/?utm_source=test">Tracked link</a>', "query parameters"))
                for plant, error in plants:
                    self.check_control(check, raw, "</article>", plant + "</article>", error)
                quick = QUICK.search(raw).group()
                moved = raw.replace(quick, "", 1).replace("</article>", quick + "</article>", 1)
                with self.assertRaisesRegex(AssertionError, "precede the first h2"):
                    check(moved)
                short = re.sub(r"<p>.*?</p>", "<p>Yes.</p>", quick, count=1, flags=re.S)
                self.check_control(check, raw, quick, short, "two to four")
                edit_date = EDIT_DATES.get(rel, DATE)
                self.check_control(check, raw, f'"dateModified": "{edit_date}"', '"dateModified": "2026-12-01"',
                                   "schema date mismatch")
                self.check_control(lambda s: check_rates(s, rel), raw, "</article>",
                                   "<p>999 GB/s.</p></article>", "unknown bandwidth figure")
                print(f"CONTROLS {rel}: claims, links, answer order and length, date and extra bandwidth fail", flush=True)

        raw = (ROOT / BANDWIDTH).read_text()
        for old, new, error in (
            ('<th scope="row">M1</th>', '<th scope="row">M2</th>', "one row for every chip"),
            (f'<a href="{M2}">Apple\'s M2 release</a>', f'<a href="{M5}">Apple\'s M2 release</a>', "wrong Apple source"),
            (f"{READ_DATE}</td>", "read 1 December 2026</td>", "source read date"),
            (f"About 67 GB/s<br>{WORKED_OUT}", "About 67 GB/s", "worked-out label for M1"),
            (f"About 156 GB/s<br>{WORKED_OUT}", "About 156 GB/s", "worked-out label for M3 Pro"),
            (f">M3</th><td>{NOT_STATED}", ">M3</th><td>120 GB/s", "wrong bandwidth or status for M3"),
            (f">M3 Max</th><td>{NOT_STATED}", ">M3 Max</th><td>120 GB/s", "wrong bandwidth or status for M3 Max"),
            ("<td>Up to 200 GB/s<br>", "<td>Up to 400 GB/s<br>", "wrong bandwidth or status"),
            ("<h3>What is the memory bandwidth of the M1?</h3>", "<h3>M1 source</h3>", "missing visible FAQ"),
        ):
            self.check_control(check_chip_table, raw, old, new, error)
        raw = (ROOT / AIR).read_text()
        self.check_control(lambda s: check_rates(s, AIR), raw, f'<a href="{M5}">', f'<a href="{M2}">',
                           "missing dated Air source")
        print("CONTROLS: wrong chip rows, sources, dates, statuses and a hidden FAQ fail", flush=True)

        raw = (ROOT / PORT).read_text()
        self.check_control(check_port, raw, f'href="{LOOPBACK}"', 'href="/download/"', "clickable loopback URL")
        self.check_control(check_port, raw, f"<pre><code>{LSOF}", "<pre><code>lsof", "missing lsof")
        for figure in SEARCH_FIGURES:
            self.check_control(check_port, raw, figure, "0", "missing search figure")
        print("CONTROLS: missing loopback link, lsof and search figures fail", flush=True)

    def test_discovery(self):
        hub = "learn/index.html"
        memory = "learn/what-is-unified-memory/index.html"
        comparison = "vs/macbook-air-vs-pro-local-ai/index.html"
        offline = "learn/can-ai-run-without-internet/index.html"
        for rel in (*PAGES, hub, memory, comparison, offline):
            path = "/" + rel.removesuffix("index.html")
            assert_sitemap_lastmod(ROOT, "https://outlier.host" + path)
        for rel, hosts in ((BANDWIDTH, (hub, memory)), (AIR, (hub, comparison))):
            path = "/" + rel.removesuffix("index.html")
            for host in hosts:
                with self.subTest(page=host, link=path):
                    links = visible((ROOT / host).read_text()).anchors
                    self.assertIn(path, {urlsplit(href).path for href in links})


if __name__ == "__main__":
    unittest.main(verbosity=2)
