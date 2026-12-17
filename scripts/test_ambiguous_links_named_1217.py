#!/usr/bin/env python3
"""RULES 112 (Matthew, 17 Dec): outlier.host must score 90+ in Check Engine. These tests keep what that rescore fixed from coming back.

The engine's onpage.identical_links_purpose groups the links of a page by (visible words, accessible name) and fires when a group
leads to two or more different places. Different means different after the host is dropped: a ?src= tag is a different place.
So a page may repeat a link name only where every link with that name goes to one place; where the same words lead to two places
(a Buy button in the answer box and another at the end, "Pricing" in the nav and in the text) each carries an aria-label that
starts with its visible words and says which one it is.

Also pinned here: one <main> on a page that has an article, every data table named, and no nofollow on a link to one of our own
pages (the /dl/ and /buy/ redirects keep theirs; a sister site keeps its nofollow, RULES 52, test_sister_links_nofollow).
The generators that write the buttons must emit the labels themselves, or the next regeneration drops them.
"""
import collections
import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import product_box  # noqa: E402
import top_download  # noqa: E402


def pages():
    return sorted(p for p in ROOT.rglob("index.html") if ".git" not in p.parts)


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.cur, self.mains = [], None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.mains += 1
        if tag == "a" and a.get("href") is not None:
            self.cur = {"href": a["href"], "name": a.get("aria-label") or a.get("title") or "",
                        "rel": (a.get("rel") or "").split(), "text": []}

    def handle_endtag(self, tag):
        if tag == "a" and self.cur is not None:
            self.links.append(self.cur)
            self.cur = None

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"].append(data)


def parse(path):
    parser = Anchors()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def place(href):
    """The link's destination on this site with the host dropped and no fragment; None for another site."""
    href = html.unescape(href).split("#")[0]
    href = re.sub(r"^https://outlier\.host", "", href)
    if not href.startswith("/"):
        return None
    path, _, query = href.partition("?")
    return (path.rstrip("/") or "/") + ("?" + query if query else "")


def test_a_repeated_link_name_leads_to_one_place_on_every_page():
    bad = []
    for path in pages():
        groups = collections.defaultdict(set)
        for link in parse(path).links:
            where, words = place(link["href"]), " ".join("".join(link["text"]).split()).casefold()
            if where is not None and words:
                groups[(words, link["name"].casefold())].add(where)
        bad += [f"{path.relative_to(ROOT)}: {key[0]!r} -> {sorted(places)[:3]}"
                for key, places in groups.items() if len(places) >= 2]
    assert not bad, "give each link its own aria-label (visible words first, then which one):\n" + "\n".join(bad[:40])


def test_an_aria_label_on_a_link_starts_with_its_visible_words():
    """WCAG 2.5.3, label in name: a voice-control user says what they see."""
    bad = []
    for path in pages():
        for link in parse(path).links:
            words = " ".join("".join(link["text"]).split())
            if link["name"] and words and not html.unescape(link["name"]).casefold().startswith(words.casefold()):
                bad.append(f"{path.relative_to(ROOT)}: {words!r} named {link['name']!r}")
    assert not bad, "\n".join(bad[:40])


def test_a_page_with_an_article_has_exactly_one_main():
    bad = [f"{p.relative_to(ROOT)}: {parse(p).mains} main elements" for p in pages()
           if "<article" in p.read_text(encoding="utf-8") and parse(p).mains != 1]
    assert not bad, "\n".join(bad[:40])


def test_no_link_to_one_of_our_own_pages_is_nofollow():
    bad = []
    for path in pages():
        for link in parse(path).links:
            where = place(link["href"])
            if where is not None and "nofollow" in link["rel"] and not re.match(r"/(dl|buy)/", where):
                bad.append(f"{path.relative_to(ROOT)}: {link['href']}")
    assert not bad, "\n".join(bad[:40])


def test_every_data_table_has_a_name():
    table = re.compile(r"<table\b([^>]*)>(.*?)</table>", re.S)
    heading = re.compile(r"<(h[1-6]|figcaption)\b[^>]*>(.*?)</\1>\s*(?:<(?:p|div|figure)[^>]*>\s*)?$", re.S)
    bad = []
    for path in pages():
        text = path.read_text(encoding="utf-8")
        for m in table.finditer(text):
            attrs, body = m.groups()
            if re.search(r"aria-label|aria-labelledby|\btitle=", attrs) or "<caption" in body:
                continue
            if len(re.findall(r"<tr\b", body)) < 2 or "<th" not in body:
                continue
            if heading.search(text[max(0, m.start() - 400):m.start()]):
                continue
            bad.append(str(path.relative_to(ROOT)))
    assert not bad, "name these tables (aria-label = the heading above plus the first column titles):\n" + "\n".join(sorted(set(bad))[:40])


def test_the_product_box_emits_the_position_names_itself():
    for spot, where in (("answer", "in the answer box"), ("end", "in the closing box")):
        box = product_box.box("x-y", spot, "1.11.1020")
        assert f'aria-label="Download free, {where}"' in box, spot
        assert f'aria-label="Buy Pro, {where}"' in box, spot
    assert 'aria-label="Buy Pro, in the closing box"' in product_box.end_box("x-y", "1.11.1020")
    assert "aria-label" not in product_box.box("x-y", "answer", "1.11.1020", plain_links=True)


def test_renaming_a_box_button_keeps_its_name_in_step():
    page = ('<div class="pbox" data-pbox="answer">\n<p class="pbox-btns">'
            f'<a class="pbox-dl" href="{top_download.DL_WORKER}?src=x-box-answer&amp;to=https://github.com/a/b/releases/download/v1/Outlier-1-arm64.dmg" '
            'rel="nofollow" aria-label="Download free, in the answer box">Download free</a></p>\n</div>\n')
    named = top_download.relabel(page, "x/index.html", True)
    assert 'aria-label="Download for Mac, in the answer box">Download for Mac</a>' in named
    assert top_download.relabel(named, "x/index.html", False) == page
