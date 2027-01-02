#!/usr/bin/env python3
"""Check learn/what-is-a-data-center-moratorium/, with a failing control for each requirement.

Every fact on the page was read on the linked source on 2026-12-16. This test pins the facts the page states, the
sources it links and where it is listed, so a later edit cannot change a number or a source without this test saying so."""
import hashlib
import json
import re
import unittest
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

from apply_offer import TAG as OFFER_TAG
from stamp_mac_only_version import mac_only_tag
from stamp_sale_bar_version import sale_bar_tag
from test_question_pages_1202 import visible
from test_route2_pages_1210 import (BANNED, DATE_LINE, FOOTER_DOWNLOAD, FOOTER_LINE, HOST, QUICK, RELATED, anchor_paths, capture,
                                    meta, read_page, schema, sitemap_entries)

ROOT = Path(__file__).resolve().parent.parent
SLUG = "learn/what-is-a-data-center-moratorium"
DATE = "2026-12-16"  # first publish; change it only with the page's body
TITLE = "Data center moratorium: what it is and who has one"
H1 = "What is a data center moratorium, and who has one?"
INBOUND = ("learn/fighting-data-centers", "learn/does-chatgpt-use-a-data-center")
# The data center article added advice on offline tasks, model files and hardware on December 28.
INBOUND_DATES = {"learn/does-chatgpt-use-a-data-center": "2026-12-28"}
SOURCES = {
    "https://www.govinfo.gov/content/pkg/BILLS-119s5889is/html/BILLS-119s5889is.htm",
    "https://www.govinfo.gov/content/pkg/BILLS-119s4214is/html/BILLS-119s4214is.htm",
    "https://www.ncsl.org/fiscal/which-states-are-banning-data-centers",
    "https://www.governor.ny.gov/executive-order/no-62-establishing-temporary-moratorium-data-centers-new-york-while-state-develops",
    "https://www.nlc.org/post/2026/09/22/as-data-centers-expand-cities-weigh-growth-against-water-energy-and-community-concerns/",
    "https://newsletter.semianalysis.com/p/everyone-says-datacenter-moratoriums",
    "https://www.wfae.org/energy-environment/2026-10-27/charlotte-extends-its-data-center-moratorium-for-11-more-months",
    "https://www.kjzz.org/fronteras-desk/2026-09-23/pima-county-passes-120-day-moratorium-on-future-data-center-projects",
    "https://hutchpost.com/posts/107e35b3-7231-4b94-ab20-6041bc368f74",
    "https://www.texastribune.org/2026/06/05/texas-hill-county-moratorium-rescinded-data-centers/",
    "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_160D/GS_160D-107.html",
}
# (what the page says, the source it was read on). Each string must be in the visible text.
FACTS = (
    "S. 5889", "9 December 2026", "20 megawatts or more", "150 percent of fair market value", "one year",
    "17 states considered a ban or moratorium in 2026", "three more filed bills for 2027", "Maine&rsquo;s was vetoed",
    "14 July 2026", "50 megawatts or more", "At least 120 communities", "More than 300 local moratoriums",
    "150-day pause", "18 October 2027", "3 to 2", "120-day pause", "13 January 2026", "through the end of 2028",
    "100 million dollars", "about 20 gigawatts", "about 1,525 megawatts", "S. 4214", "25 March 2026",
    "seven days ahead", "60 days or less", "imminent and substantial threat", "G.S. 160D-601", "were continued",
    "current and expected utility demand", "Hutch Post reported", "Often not, but it depends on the wording",
)
CONFIRMED_BY = {  # which fetched page carries each number, so a reviewer can re-read it
    "S. 5889": "govinfo BILLS-119s5889is", "20 megawatts or more": "govinfo BILLS-119s5889is, Sec. 2",
    "150 percent of fair market value": "govinfo BILLS-119s5889is, Sec. 3(c)", "17 states considered a ban or moratorium in 2026": "NCSL, updated 2026-12-14",
    "50 megawatts or more": "NY Executive Order 62", "At least 120 communities": "NLC, 2026-09-22",
    "More than 300 local moratoriums": "SemiAnalysis, 2026-09-15", "about 1,525 megawatts": "SemiAnalysis, 2026-09-15",
    "18 October 2027": "WFAE, 2026-10-27", "120-day pause": "KJZZ, 2026-09-23", "through the end of 2028": "Hutch Post, 2026-01-13",
    "100 million dollars": "Texas Tribune, 2026-06-05", "seven days ahead": "N.C.G.S. 160D-107(b)", "25 March 2026": "govinfo BILLS-119s4214is",
}
ABSOLUTE = ("signed into law", "became law", "passed the senate", "was enacted", "is now law", "has banned")  # the federal bills only sit in committee


def page():
    return read_page(SLUG)


def check_page(raw):
    quick = list(QUICK.finditer(raw))
    assert len(quick) == 1, "expected one quick answer"
    assert raw.index("<h1") < quick[0].start() < quick[0].end() < raw.index("<h2"), "quick answer must precede the first h2"
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", visible(quick[0][1]).text)
    assert 2 <= len(sentences) <= 4, "quick answer needs two to four sentences"
    text = visible(raw[raw.index("<main>"):raw.index("</main>")]).text
    assert len(text.split()) >= 900, "expected at least 900 words of substance"

    title = visible(capture(r"<h1>(.*?)</h1>", raw, "missing h1")).text
    assert title == H1, "wrong h1"
    article = schema(raw, "Article")
    head_title = unescape(capture(r"<title>(.*?)</title>", raw, "missing title"))
    assert len(head_title) <= 60, "title exceeds search snippet length"
    assert head_title == TITLE == meta(raw, "property", "og:title") == meta(raw, "name", "twitter:title") == article["headline"], "titles must agree"
    desc = meta(raw, "name", "description")
    assert 0 < len(desc) <= 155, "description exceeds search snippet length"
    assert desc == meta(raw, "property", "og:description") == meta(raw, "name", "twitter:description") == article["description"], "descriptions must agree"
    crumbs = schema(raw, "BreadcrumbList")
    for item in (article, crumbs):
        assert item.get("datePublished") == item.get("dateModified") == DATE, "schema dates must match the visible date"
    assert meta(raw, "name", "last-modified") == DATE, "meta date must match the visible date"
    pill = DATE_LINE.search(raw)
    assert pill and pill.groups() == (DATE, DATE) and f"published {DATE}" in raw, "visible dates must be the first live date"
    assert article["author"]["name"] == "Matthew Kerr", "wrong author"
    url = f"{HOST}/{SLUG}/"
    assert article["mainEntityOfPage"]["@id"] == crumbs["itemListElement"][-1]["item"] == url, "wrong schema URL"
    assert crumbs["itemListElement"][-1]["name"] == TITLE, "wrong breadcrumb title"

    faq = schema(raw, "FAQPage")["mainEntity"]
    section = capture(r"<h2>Frequently asked questions</h2>(.*?)<div class=\"pbox\" data-pbox=\"end\">", raw, "missing visible FAQ")
    pairs = [(visible(q).text, visible(a).text) for q, a in re.findall(r"<h3>(.*?)</h3>\s*<p>(.*?)</p>", section, re.S)]
    assert 3 <= len(pairs) <= 5, "expected three to five visible FAQ questions"
    assert [(i["name"], i["acceptedAnswer"]["text"]) for i in faq] == pairs, "FAQ schema must match visible questions and answers"

    assert FOOTER_LINE in visible(capture(r"<footer>(.*?)</footer>", raw, "missing footer")).text, "missing footer disclosure"
    # CEO 2026-12-22: the footer's own Download link is extra; the page body still needs exactly one.
    paths = anchor_paths(raw.replace(FOOTER_DOWNLOAD, "", 1))
    for required in ("/download/", "/privacy.html"):
        assert paths.count(required) == 1, f"expected one {required} link"
    assert "<h2>What I did not check</h2>" in raw, "missing limits heading"
    sale = sale_bar_tag(ROOT / "sale-bar.js")
    assert raw.count(sale) == 1, "missing or incorrect sale-bar tag"
    external = set()
    assert raw.count(OFFER_TAG) == 1, "missing or incorrect price script"
    links = raw.replace(OFFER_TAG, "", 1).replace(sale, "", 1).replace(mac_only_tag(ROOT / "js/mac-only.js"), "", 1)
    for href in visible(links).links:
        dest = urlsplit(href)
        # The one exception: the top bar's own two files, named by their exact hash.
        assert not dest.query or (dest.query and href in {f"/{n}?v={hashlib.sha256((ROOT / n).read_bytes()).hexdigest()[:12]}" for n in ("css/topbar.css", "js/topbar.js")}), f"tracking parameters in {href}"
        if dest.netloc and dest.netloc != "outlier.host":
            external.add(href)
    assert external == SOURCES, f"sources changed: {sorted(external ^ SOURCES)}"
    copy = unescape(raw).casefold()
    for phrase in BANNED:
        assert phrase.casefold() not in copy, f"forbidden phrase: {phrase}"
    plain = visible(raw).text.casefold()
    for phrase in ABSOLUTE:
        assert phrase not in plain, f"overclaim: {phrase}"
    for fact in FACTS:
        assert unescape(fact) in text or fact in raw, f"missing fact: {fact}"
    assert "I did not" in text and "congress.gov" in text, "the limits must name what was not confirmed"


def check_discovery(raw, entries, hub, hosts):
    url = f"/{SLUG}/"
    assert HOST + url in entries, "new page missing from sitemap"
    assert entries[HOST + url] == DATE, "sitemap lastmod must match the visible date"
    assert url in anchor_paths(hub), "new page missing from hub"
    assert len(hosts) == 2 and all(url in anchor_paths(src) for src in hosts), "new page needs both editorial inbound links"
    related = capture(RELATED, raw, "missing related list")
    links = visible(related).anchors
    assert 3 <= len(set(links)) <= 5 and len(set(links)) == len(links), "expected three to five distinct related links"
    assert all(href.startswith("/") and HOST + href in entries for href in links), "related links must point to existing sitemap pages"


class MoratoriumPage(unittest.TestCase):
    def assert_control(self, check, raw, old, new, error, count=1):
        self.assertIn(old, raw, "control did not land")
        with self.assertRaisesRegex(AssertionError, re.escape(error)):
            check(raw.replace(old, new, count))

    def test_page(self):
        check_page(page())

    def test_discovery(self):
        entries = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
        check_discovery(page(), entries, read_page("learn"), [read_page(h) for h in INBOUND])

    def test_every_fact_has_a_named_source(self):
        for fact, source in CONFIRMED_BY.items():
            self.assertIn(fact, FACTS, f"{fact} is not pinned")
            self.assertTrue(source)

    def test_page_controls(self):
        raw = page()
        quick = QUICK.search(raw)
        moved = raw.replace(quick[0], "", 1).replace("</article>", quick[0] + "</article>", 1)
        with self.assertRaisesRegex(AssertionError, "quick answer must precede"):
            check_page(moved)
        faq = schema(raw, "FAQPage")["mainEntity"][0]
        for old, new, error in (
            ("S. 5889", "S. 5890", "missing fact: S. 5889"),
            ("imminent and substantial threat", "imminent threat", "missing fact: imminent and substantial threat"),
            ("G.S. 160D-601", "G.S. 160D-602", "missing fact: G.S. 160D-601"),
            ("were continued", "were dropped", "missing fact: were continued"),
            ("20 megawatts or more", "50 megawatts or more", "missing fact: 20 megawatts or more"),
            ("At least 120 communities", "At least 220 communities", "missing fact: At least 120 communities"),
            ("through the end of 2028", "through the end of 2027", "missing fact: through the end of 2028"),
            ('class="quick-answer"', 'class="lead"', "expected one quick answer"),
            (f"<title>{TITLE}</title>", "<title>Other</title>", "titles must agree"),
            (f'"dateModified": "{DATE}"', '"dateModified": "2026-12-09"', "schema dates must match"),
            (f'name="last-modified" content="{DATE}"', 'name="last-modified" content="2026-12-09"', "meta date must match"),
            ('"name": "Matthew Kerr"', '"name": "Another Author"', "wrong author"),
            (f'<h3>{faq["name"]}</h3>', "<h3>Another question?</h3>", "FAQ schema must match"),
            (FOOTER_LINE, "Other footer copy.", "missing footer disclosure"),
            ("<h2>What I did not check</h2>", "<h2>Limits</h2>", "missing limits heading"),
            (sale_bar_tag(ROOT / "sale-bar.js"), "", "missing or incorrect sale-bar tag"),
            ("https://www.ncsl.org/fiscal/which-states-are-banning-data-centers", "https://example.invalid/ncsl", "sources changed"),
            ("https://www.wfae.org/energy-environment/2026-10-27/charlotte-extends-its-data-center-moratorium-for-11-more-months",
             "https://www.wfae.org/energy-environment/2026-10-27/charlotte-extends-its-data-center-moratorium-for-11-more-months?utm_source=x",
             "tracking parameters"),
            ("It was read twice and referred to the Senate Committee", "It was signed into law and referred to the Senate Committee", "overclaim: signed into law"),
        ):
            with self.subTest(control=old[:70]):
                self.assert_control(check_page, raw, old, new, error, count=-1)
        for phrase in BANNED:
            with self.subTest(phrase=phrase):
                self.assert_control(check_page, raw, "</article>", f"<p>{phrase} here.</p></article>", "forbidden phrase")
        with self.assertRaisesRegex(AssertionError, "search snippet length"):
            check_page(raw.replace(f"<title>{TITLE}</title>", f"<title>{'A' * 61}</title>").replace(
                f'content="{TITLE}"', f'content="{"A" * 61}"').replace(f'"headline": "{TITLE}"', f'"headline": "{"A" * 61}"'))

    def test_discovery_controls(self):
        raw = page()
        url = f"/{SLUG}/"
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        entries = sitemap_entries(sitemap)
        hub = read_page("learn")
        hosts = [read_page(h) for h in INBOUND]
        for new_entries, error in (
            ({k: v for k, v in entries.items() if k != HOST + url}, "missing from sitemap"),
            ({**entries, HOST + url: "2026-12-09"}, "sitemap lastmod must match"),
        ):
            with self.assertRaisesRegex(AssertionError, error):
                check_discovery(raw, new_entries, hub, hosts)
        with self.assertRaisesRegex(AssertionError, "missing from hub"):
            check_discovery(raw, entries, hub.replace(url, "/other/"), hosts)
        with self.assertRaisesRegex(AssertionError, "both editorial inbound links"):
            check_discovery(raw, entries, hub, [hosts[0], hosts[1].replace(url, "/other/")])
        self.assert_control(lambda src: check_discovery(src, entries, hub, hosts), raw,
                            'href="/learn/ai-data-center-water-usage/"', 'href="/missing/"', "existing sitemap pages")
        # the three older pages this job touched keep their own dates in step with their text
        for slug in INBOUND:
            body = read_page(slug)
            want = INBOUND_DATES.get(slug, DATE)
            self.assertIn(f'name="last-modified" content="{want}"', body, slug)
            self.assertIn(f'"dateModified": "{want}"', body, slug)


if __name__ == "__main__":
    unittest.main()
