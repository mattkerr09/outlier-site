#!/usr/bin/env python3
"""Offline regression checks for the seven unranked comparison pages."""
from functools import lru_cache
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
from offer_source import current, offer_date
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET

from typed_url_pages import is_sale, strip_page

ROOT = Path(__file__).resolve().parent.parent
# 11-20: re-based on the commit that carries the live re-read's 12 rival corrections (ops qa/best-pages-2026-11-20/
# claims_reread.md); rival text and claim dates may change only with a new dated re-read.
BASE = "118acb694"
PAGES = (
    "best/index.html",
    "best/local-llm-for-coding/index.html",
    "best/free-local-ai-mac/index.html",
    "best/private-ai-no-cloud/index.html",
    "best/local-ai-for-mac/index.html",
    "best/local-llm-2026/index.html",
    "best/best-ai-assistant-mac-2026/index.html",
)
METHOD = "How this page compares them"
DATE = "2026-11-20"
# Later reviewed upgrades, pinned per page as literals (every other page keeps DATE and its table count):
# 2026-12-21: best/private-ai-no-cloud/ dropped its hosting table. The original rivals table stays pinned.
# 2026-11-24: four pages changed (Nano 92.6 at the data source, RED row 26; "unlock" out, rule 11).
# 2026-12-17: five pages were re-read against their rivals' own pages on 2026-12-16 and their datelines moved to the
# day that edit landed (REREAD_PAGES below). 2026-12-18: the AI-referral edit (promise sentence, price row, retitles) moved three of them again. best-ai-assistant keeps following the offer date once that passes 12-17.
PAGE_DATES = {"best/private-ai-no-cloud/index.html": max(offer_date(), "2026-12-21"),
              "best/local-llm-for-coding/index.html": "2026-12-17", "best/index.html": "2026-12-17",
              "best/free-local-ai-mac/index.html": max(offer_date(), "2026-12-29"), "best/local-llm-2026/index.html": "2026-12-17",
              "best/local-ai-for-mac/index.html": max(offer_date(), "2026-12-29"),  # 2026-12-29: the answer stands under the headline
              "best/best-ai-assistant-mac-2026/index.html": max(offer_date(), "2026-12-21")}
# 2027-01-02: rivals are no longer called free (owner), so these six pages changed.
# 2026-12-22: the withdrawn Lite, Quick, Core and Vision speeds came out of these two pages.
PAGE_DATES.update({"best/local-llm-2026/index.html": "2026-12-22", "best/local-llm-for-coding/index.html": "2026-12-28",
                   "best/private-ai-no-cloud/index.html": max(offer_date(), "2026-12-28")})   # 2026-12-28 (CEO): the page says how to turn memory on
# 2027-01-02: Ollama and LM Studio are no longer called free (owner), so these six pages changed.
PAGE_DATES.update({f"best/{p}index.html": "2027-01-02" for p in ("", "best-ai-assistant-mac-2026/", "free-local-ai-mac/",
                   "local-ai-for-mac/", "local-llm-2026/", "local-llm-for-coding/")})
EXTRA_TABLES = {"best/best-ai-assistant-mac-2026/index.html": [
    # 2026-12-21: the cost-over-a-year table from the CEO's rewrite list.
    "ChatGPT Go", "ChatGPT Plus", "Claude Pro, billed annually", "Outlier Nano and Lite", "Outlier Pro",
]}   # 2026-12-22: the Ollama speed table left best/local-ai-for-mac/ (CEO: both must run the same test on the same day first).
# 2026-12-22: Ollama was timed on our M1 Ultra on 2026-11-23 (data/local-ai-benchmarks-mac-2026/ prints the figures), so
# "We have not run the other apps on the same Mac" is false. Each page now says which app was timed, or which were not.
FALSE_LIMIT = "We have not run the other apps on the same Mac"
# 2026-12-22 (owner: no line that puts a buyer off): three pages say whose speeds they print instead of what was not timed.
# The other pages keep the older sentence. No page may rank: every ranking check below stays.
# 2026-12-22, later: no page prints an Ollama speed of ours any more, so the two sentences about timing Ollama are out.
NEW_LIMITS = ("Speeds here are Outlier's own.", "The speeds here are for Outlier.")
TEST_LIMITS = NEW_LIMITS
CLAIMS = re.compile(r'<span\b[^>]*data-claims-checked="[^"]+"[^>]*>.*?</span>', re.S)

# 2026-12-17: the claims1 re-read. On 2026-12-16 the rivals' own pages were read again for these five pages and every
# rival claim that could not be confirmed was removed (not re-dated). Rival text and claim dates may change only with
# a new dated re-read, so each change is pinned as old -> new and applied to the base text before it is compared.
# A fragment that is not on a page is simply not applied there.
REREAD_PAGES = (
    "best/local-llm-for-coding/index.html", "best/free-local-ai-mac/index.html", "best/private-ai-no-cloud/index.html",
    "best/local-llm-2026/index.html", "best/best-ai-assistant-mac-2026/index.html",
)
MOVED_LINKS = {"https://www.apple.com/macos/": "https://www.apple.com/os/macos/"}  # apple.com/macos now redirects
REREAD_1216 = (
    ("is free and deeply integrated into the OS: summarizing notifications, rewriting text in any app, generating images in Messages. It's useful precisely because it requires no extra app or subscription and reads your existing mail, messages and notes without setup.",
     "is free and deeply integrated into the OS. It's useful precisely because it requires no extra app or subscription."),
    ("It handles text, images, voice, and code in a single interface. Its plugin and GPT store adds breadth few others match: you can connect it to web search, image generation, code interpreter, and a long list of third-party integrations. The Mac app",
     "Its plugins and web search add breadth few others match. The Mac app"),
    ("(OpenAI's pricing page, read in a browser on 2026-10-19)", "(OpenAI's pricing page, read on 2026-12-16)"),
    ("Anthropic's Claude (Sonnet and Opus models)", "Anthropic's Claude (Haiku, Sonnet, Opus and Fable models)"),
    ("Microsoft's Copilot has a free tier with limited usage on a free Microsoft account; the paid features ride on a Microsoft 365 subscription, and Microsoft's plan comparison",
     "Microsoft's Copilot paid features ride on a Microsoft 365 subscription, and Microsoft's plan comparison"),
    ("The value proposition is largely about Microsoft 365 integration: it can draft in Word, summarize in Outlook, and generate in PowerPoint. If you use those apps heavily, Copilot earns its keep. Microsoft says Microsoft 365 Personal works on PCs, Macs, phones and tablets, and that features vary by platform.",
     "The value proposition is largely about Microsoft 365 integration. If you live in those apps, Copilot earns its keep. Microsoft says Microsoft 365 Personal works on PCs, Macs, phones and tablets."),
    ("LM Studio is a free, cross-platform desktop app with", "LM Studio is a free desktop app with"),
    ("(it also has a basic chat app on Mac and Windows), and it exposes", "and it exposes"),
    ("<td>On-device; Private Cloud Compute for larger requests</td>", "<td>On-device; server-side models for some features</td>"),
    ("<td>Very wide (plugins, image generation, voice)</td>", "<td>Very wide (plugins and web search)</td>"),
    ("<td>Free / $9.99/mo (M365 Personal)</td>", "<td>$9.99/mo (M365 Personal)</td>"),
    ("<td>Microsoft 365 apps (features vary by platform)</td>\n          <td>No</td>\n          <td>Yes</td>",
     "<td>Microsoft 365 apps</td>\n          <td>No</td>\n          <td>Higher usage on paid plans</td>"),
    ("<td>Microsoft 365 apps (features vary by platform)</td>", "<td>Microsoft 365 apps</td>"),
    ("<td>Desktop (cross-platform)</td>\n          <td>Yes</td>\n          <td>None</td>\n          <td>Wide model library, ships Bionic agent</td>",
     "<td>Desktop</td>\n          <td>Yes</td>\n          <td>None</td>\n          <td>Wide model library, ships Bionic agent</td>"),
    ("<td>Terminal-first, plus a basic chat app</td>", "<td>Terminal-first</td>"),
    ("<td>Terminal-first</td>\n          <td>Yes</td>\n          <td>None</td>", "<td>Terminal-first</td>\n          <td>Not stated by Ollama</td>\n          <td>None</td>"),
    ("<tr><td>Ollama</td><td>Yes</td><td>Yes</td><td>Open source (MIT)", "<tr><td>Ollama</td><td>Not stated by Ollama</td><td>Yes</td><td>Open source (MIT)"),
)


from rivals_0102 import ordered


def _reread_1216(raw, path):
    """The base text as it reads after the 2026-12-16 re-read: rival changes applied, claim dates moved."""
    # 2026-12-22: the four "(not timed by us)" notes came out of the rival cells; the cells' facts are unchanged.
    raw = raw.replace("Pages from disk (not timed by us)", "Pages from disk")
    for old, new in REREAD_1216:
        raw = raw.replace(old, new)
    if path in REREAD_PAGES:
        raw = CLAIMS.sub(lambda m: m.group(0).replace("2026-11-20", "2026-12-16"), raw)
    return raw


RELEASE_ASSET = re.compile(r"(releases/download/v)\d+(?:\.\d+)+(/Outlier-)\d+(?:\.\d+)+(-arm64\.dmg)")


def release_neutral(link):
    """The same Download link across releases: only the version in the release-asset path is replaced."""
    return RELEASE_ASSET.sub(r"\1VERSION\2VERSION\3", link)


@lru_cache(maxsize=None)
def reread_1216(raw, path):
    """...and then the owner's order of 2 January 2027 (rivals are not called free)."""
    return ordered(_reread_1216(raw, path), path)


def base_text(path):
    return subprocess.run(
        ["git", "show", f"{BASE}:{path}"], cwd=ROOT, check=True,
        capture_output=True, text=True,
    ).stdout


def _old_urls_kept(base, now):
    return now[:len(base)] == base


def text(raw):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", raw)).split())


def schemas(raw):
    result = []
    for script in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        data = json.loads(script)
        result.extend(data.get("@graph", [data]))
    return result


class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.canonical = []
        self.links = []
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            self.meta[attrs.get("name", attrs.get("property"))] = attrs.get("content")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs["href"])
        if "href" in attrs:
            self.links.append(attrs["href"])


def check_unranked(raw):
    page = Page(raw)
    headings = [text(s) for s in re.findall(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>', raw, re.S)]
    title = re.findall(r'<title>(.*?)</title>', raw, re.S)
    h1 = re.findall(r'<h1\b[^>]*>(.*?)</h1>', raw, re.S)
    assert len(title) == len(h1) == 1, "expected one title and H1"
    for label in title + h1 + [page.meta.get("og:title", ""), page.meta.get("twitter:title", "")]:
        assert label, "missing title"
        assert not re.search(r"\b(?:best|picks?|top|winner)\b", text(label), re.I), "ranked title"
    assert not any(re.match(r"\s*\d+\s*[.)]\s*", h) for h in headings), "numbered option heading"
    prose = unescape(re.sub(r'<(script|style)\b.*?</\1>', '', raw, flags=re.S | re.I))
    assert not re.search(r"\bwinners?\b|\bour pick\b|\bbest overall\b|#1\b", unescape(raw), re.I), "ranking label"
    assert not re.search(r"\bbest\s+(?:for|all-in-one|bundled|polished|open-source|simple)\b", text(prose), re.I), "ranked feature label"
    assert METHOD in headings, "missing comparison method"
    section = re.search(r'<h2>'+METHOD+r'</h2>\s*<p>(.*?)</p>', raw, re.S)
    assert section, "missing comparison method paragraph"
    method = text(section[1])
    assert "M1 Ultra" in method and "64 GB" in method and "Outlier" in method, "missing measured hardware"
    assert '/data/' in section[1], "missing measurement source"
    assert "own" in method and "pages" in method and "date" in method, "missing vendor source limits"
    assert any(limit in method for limit in TEST_LIMITS), "missing test limit"
    assert FALSE_LIMIT not in raw, "says no other app was run, but Ollama was"
    assert any(limit in method for limit in ("there is no speed ranking",) + NEW_LIMITS), "missing speed limit"
    # "Speeds here are Outlier's own" may not stand on a page that prints a speed of Ollama's.
    assert NEW_LIMITS[0] not in method or not re.search(r"Ollama[^<]{0,80}\d tok(?:ens a second|/s)", raw), "prints an Ollama speed"
    assert not re.search(r"\b(?:fastest|faster than)\b", method, re.I), "speed ranking without same-Mac runs"
    assert raw.index('<h1') < section.start(), "method must follow title"
    first_options = re.search(r'<(?:table|div class="cards")', raw)
    if first_options:
        assert section.end() < first_options.start(), "method must precede options"
    assert 'All tools were run on my own Mac' not in raw, "unsupported testing claim"
    assert 'All tools in this roundup have been run' not in raw, "unsupported testing notes"


def rows(raw):
    result = []
    for body in re.findall(r'<tbody>(.*?)</tbody>', raw, re.S):
        table = []
        for row in re.findall(r'<tr>(.*?)</tr>', body, re.S):
            cells = re.findall(r'<td>(.*?)</td>', row, re.S)
            if cells and text(cells[0]).isdigit():
                cells = cells[1:]
            table.append(cells)
        result.append(table)
    return result


def visible_faq(raw):
    return [(text(q), text(a)) for q, a in re.findall(
        r'<div class="faq-item">\s*<h3>(.*?)</h3>\s*<p>(.*?)</p>\s*</div>', raw, re.S)]


def check_faq(raw):
    visible = visible_faq(raw)
    faq = [s for s in schemas(raw) if s.get("@type") == "FAQPage"]
    assert len(faq) == bool(visible), "FAQ schema count differs from visible FAQ"
    if faq:
        structured = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq[0]["mainEntity"]]
        assert structured == visible, "FAQ schema differs from visible text"


class BestPagesUnranked(unittest.TestCase):
    def test_all_seven_pages_are_unranked(self):
        self.assertEqual(len(PAGES), 7)
        for path in PAGES:
            with self.subTest(page=path):
                check_unranked((ROOT / path).read_text())

    def test_original_claim_spans_byline_and_publication_dates(self):
        for path in PAGES:
            with self.subTest(page=path):
                before, after = base_text(path), (ROOT / path).read_text()
                # 2026-12-16 re-read of Ollama, LM Studio, Jan and GPT4All prices and licences (ops wall/facts/G1.md)
                before = before.replace(
                    'data-claims-checked="2026-11-20" data-claims-set="Ollama, LM Studio, Jan, GPT4All">Ollama, LM Studio, Jan and GPT4All prices and licences checked 2026-11-20',
                    'data-claims-checked="2026-12-16" data-claims-set="Ollama, LM Studio, Jan, GPT4All">Ollama, LM Studio, Jan and GPT4All prices and licences checked 2026-12-16')
                if path == "best/local-ai-for-mac/index.html":
                    # 2026-12-22: the same four rivals' own pages were read again, and Private LLM's price was added.
                    before = before.replace(
                        'data-claims-checked="2026-12-16" data-claims-set="Ollama, LM Studio, Jan, GPT4All">Ollama, LM Studio, Jan and GPT4All prices and licences checked 2026-12-16',
                        'data-claims-checked="2026-12-22" data-claims-set="Ollama, LM Studio, Jan, GPT4All, Private LLM">Ollama, LM Studio, Jan and GPT4All prices and licences, and the Private LLM price, checked 2026-12-22')
                before = reread_1216(before, path)  # 2026-12-17: the claims1 re-read moved five claim sets to 2026-12-16
                self.assertEqual(CLAIMS.findall(before), CLAIMS.findall(after))
                for byline in re.findall(r'<span class="byline">.*?</span>', before):
                    self.assertIn(byline, after)
                old = [s for s in schemas(before) if "datePublished" in s]
                new = [s for s in schemas(after) if "datePublished" in s]
                self.assertEqual(len(old), len(new))
                for a, b in zip(old, new):
                    self.assertEqual(a["datePublished"], b["datePublished"])
                    self.assertEqual(a.get("author"), b.get("author"))

    def test_page_datelines_and_sitemap_membership(self):
        sitemap = ET.fromstring((ROOT / "sitemap.xml").read_text())
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = {u.findtext("s:loc", namespaces=ns) for u in sitemap.findall("s:url", ns)}
        for path in PAGES:
            with self.subTest(page=path):
                raw = (ROOT / path).read_text()
                page = Page(raw)
                date = PAGE_DATES.get(path, DATE)
                self.assertEqual(page.meta["last-modified"], date)
                self.assertIn("Last updated " + date, text(raw))
                dated = [s for s in schemas(raw) if s.get("@type") in {"Article", "CollectionPage"}]
                self.assertEqual(len(dated), 1)
                self.assertEqual(dated[0]["dateModified"], date)
                self.assertIn(page.canonical[0], urls)

    def test_urls_unchanged(self):
        base_locs = [loc.text for loc in ET.fromstring(base_text("sitemap.xml")).findall(".//{*}loc")]
        now_locs = [loc.text for loc in ET.parse(ROOT / "sitemap.xml").findall(".//{*}loc")]
        # 2026-12-02: Keep all old sitemap URLs unchanged and in order so existing links stay put.
        # New pages may add URLs at the end.
        self.assertTrue(_old_urls_kept(base_locs, now_locs), "existing sitemap URLs changed or moved")
        self.assertEqual(len(now_locs), len(set(now_locs)), "duplicate sitemap URL")
        # 2026-11-23 (RULES 77 fix 2): llms.txt grew sections at its END. The guard keeps its purpose: every URL it had stays,
        # unchanged and in order; new URLs may only follow them.
        base_urls = re.findall(r'https://[^\s)]+', base_text("llms.txt"))
        now_urls = re.findall(r'https://[^\s)]+', (ROOT / "llms.txt").read_text())
        self.assertEqual(now_urls[:len(base_urls)], base_urls)
        for path in PAGES:
            with self.subTest(page=path):
                before, after = Page(base_text(path)), Page((ROOT / path).read_text())
                self.assertEqual(before.canonical, after.canonical)
                self.assertEqual(before.meta["og:url"], after.meta["og:url"])
                # A release moves every Download link to the new version's DMG (ship_chain's site bump); that is the
                # same link, not a removed one. Only the version inside a release-asset URL is compared loosely.
                # 2026-12-17: apple.com/macos moved to apple.com/os/macos; that is the same source, not a removed one.
                self.assertTrue({release_neutral(MOVED_LINKS.get(link, link)) for link in before.links}
                                <= {release_neutral(link) for link in after.links}, "existing link removed")

    def test_sitemap_urls_only_added_at_end(self):
        a, b, c, d, e = [f"https://example.com/{slug}/" for slug in "abcde"]
        base = [a, b, c]
        for change, now, kept in (
            ("unchanged", [a, b, c], True),
            ("two URLs added at the end", [a, b, c, d, e], True),
            ("old URL removed", [a, c, d], False),
            ("old URL renamed", [a, d, c], False),
            ("two old URLs swapped", [b, a, c], False),
            ("new URL in the middle", [a, d, b, c], False),
            ("new URL at the start", [d, a, b, c], False),
            ("shorter list", [a, b], False),
        ):
            with self.subTest(change=change):
                self.assertEqual(_old_urls_kept(base, now), kept)

    def test_tables_are_alphabetical_and_rival_cells_unchanged(self):
        for path in PAGES:
            with self.subTest(page=path):
                # 2026-12-16 re-read of apple.com/apple-intelligence: expanded access now comes with certain iCloud+ plans in select markets (support.apple.com/127901)
                old_tables = rows(reread_1216(base_text(path).replace(
                    "Daily limits on some server features; Apple says expanded access will come for a fee",
                    "Daily limits on some server features; Apple says expanded access comes with certain iCloud+ plans in select markets"), path))
                new_raw = (ROOT / path).read_text()
                new_tables = rows(new_raw)
                if path in EXTRA_TABLES:
                    extra = [t for t in new_tables if [text(r[0]) for r in t] == EXTRA_TABLES[path]]
                    self.assertEqual(len(extra), 1, "the pinned extra table is missing or changed")
                    new_tables = [t for t in new_tables if t is not extra[0]]
                if path == "best/private-ai-no-cloud/index.html":
                    tables = lambda raw: re.findall(r'<table\b.*?</table>', raw, re.S)
                    expected = reread_1216(base_text(path).replace("bundled agent + memory; Mac-only",
                                                                   "bundled agent + memory on Mac (memory is off until "
                                                                   "you turn it on in Settings, Privacy, Long-term Memory)"), path)   # our own row; 2026-12-28 (CEO): the page says how to turn memory on
                    self.assertEqual(tables(new_raw), tables(expected), "original rivals table changed")
                self.assertEqual(len(old_tables), len(new_tables))
                for old, new in zip(old_tables, new_tables):
                    names = [text(row[0]) for row in new]
                    self.assertEqual(names, sorted(names, key=str.casefold))
                    old_cells = {text(row[0]): row for row in old if not text(row[0]).startswith("Outlier")}
                    new_cells = {text(row[0]): row for row in new if not text(row[0]).startswith("Outlier")}
                    self.assertEqual(old_cells, new_cells)

    def test_app_descriptions_are_alphabetical_and_rival_prose_unchanged(self):
        path = "best/local-ai-for-mac/index.html"
        raw = (ROOT / path).read_text()
        names = re.findall(r'<h2>(GPT4All|Jan|LM Studio|Ollama|Outlier):', raw)
        self.assertEqual(names, ["GPT4All", "Jan", "LM Studio", "Ollama", "Outlier"])
        assistant = (ROOT / "best/best-ai-assistant-mac-2026/index.html").read_text()
        self.assertEqual(re.findall(r'<h3>([^<]+)</h3>', assistant)[:-1], [
            "Apple Intelligence", "ChatGPT", "Claude", "Copilot", "Google AI Plus",
            "Jan", "LM Studio", "Ollama", "Outlier",
        ])
        for path, tag, rival in (
            (path, "h2", r'(?:\d+\. )?(?:GPT4All|Jan|LM Studio|Ollama):[^<]+'),
            ("best/best-ai-assistant-mac-2026/index.html", "h3", r'Jan|LM Studio|Ollama|Apple Intelligence|ChatGPT|Claude|Copilot|Google AI Plus'),
        ):
            before, after = base_text(path), (ROOT / path).read_text()
            # 2026-12-16 re-read: Ollama made MLX its default on Apple silicon in 0.40.0 (github.com/ollama/ollama/releases/tag/v0.40.0)
            before = before.replace(
                "Cross-platform, runs GGUF models via llama.cpp, and has one of the largest model libraries around",
                "Cross-platform, runs GGUF models via llama.cpp (and, since version 0.40.0, runs supported models on MLX by default on Apple silicon), and has one of the largest model libraries around")
            # 2026-12-16 re-read of apple.com/macos and apple.com/apple-intelligence: Apple Intelligence runs on most Macs from the M1 on, and apple.com no longer states "macOS 15 or later"
            before = before.replace(
                "Apple's built-in AI layer (macOS 15 or later, on Macs with M1 or later and the MacBook Neo)",
                "Apple's built-in AI layer (on most Macs from the M1 on and the MacBook Neo)")
            before = reread_1216(before, path)  # 2026-12-17: the claims1 re-read of the rivals' own pages
            blocks = re.findall(r'<'+tag+r'>(?:'+rival+r')</'+tag+r'>(.*?)(?=<h[23]>|\Z)', before, re.S)
            self.assertTrue(blocks)
            for block in blocks:
                for paragraph in re.findall(r'<p>.*?</p>', block, re.S):
                    self.assertIn(paragraph, after, "rival description changed")

    def test_sale_wording_unchanged(self):
        for path in PAGES:
            with self.subTest(page=path):
                before, after = base_text(path), (ROOT / path).read_text()
                expected = before if is_sale(path, after) else strip_page(path, before)
                expected = expected.replace('<span data-pbox-regular>: $39 once</span>',
                                            f'<span data-pbox-regular>: {current().once}</span>')
                pattern = r'<span data-pbox-(?:regular|founding)\b[^>]*>.*?</span>'
                self.assertEqual(re.findall(pattern, expected), re.findall(pattern, after))
                self.assertEqual(
                    re.findall(r'<div data-founding\b[^>]*></div>', expected),
                    re.findall(r'<div data-founding\b[^>]*></div>', after),
                )

    def test_faq_schema_matches_visible_text_exactly(self):
        for path in PAGES:
            with self.subTest(page=path):
                check_faq((ROOT / path).read_text())

    def test_controls_reject_rankings_and_missing_method(self):
        raw = (ROOT / "best/local-ai-for-mac/index.html").read_text()
        for plant in (
            raw.replace('<title>', '<title>Best '),
            raw.replace('<h1>', '<h1>Top picks: '),
            # CEO 2026-12-22: the page was retitled.
            raw.replace('content="Apps to run AI models locally on a Mac, compared (2026)"', 'content="Our pick: best overall"'),
            raw.replace('<h2>GPT4All:', '<h2>1. GPT4All:'),
            raw.replace('GPT4All: simple', 'GPT4All: winner'),
            raw.replace('GPT4All: simple', 'GPT4All: our pick'),
            raw.replace('GPT4All: simple', 'GPT4All: best overall'),
            raw.replace('GPT4All: simple', 'GPT4All: #1'),
            raw.replace(METHOD, 'Method removed'),
            raw.replace('speeds here are', 'speed details').replace('there is no speed ranking', 'speed details'),
        ):
            with self.assertRaises(AssertionError):
                check_unranked(plant)
        plant = raw.replace('<p>Yes. Ollama, Jan, and GPT4All', '<p>Changed. Ollama, Jan, and GPT4All')
        with self.assertRaises(AssertionError):
            check_faq(plant)


if __name__ == "__main__":
    unittest.main()
