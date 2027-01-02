#!/usr/bin/env python3
"""Check the ten December guides, with a failing control for each requirement."""
import hashlib
import csv
from html import escape, unescape
import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree

from apply_offer import TAG as OFFER_TAG
from stamp_mac_only_version import mac_only_tag
from stamp_sale_bar_version import sale_bar_tag
from test_question_pages_1202 import visible

ROOT = Path(__file__).resolve().parent.parent
DATE = "2026-12-16"  # the ten pages first publish and last change on this date
RAM_DATE = "2026-12-10"  # the RAM guide only had its descriptions changed by this job
HOST = "https://outlier.host"
PAGES = {
    "how-to/choose-an-mlx-version-of-a-gguf-model": (
        "vs/gguf-vs-mlx-model-formats", "how-to/import-your-own-model-into-a-mac-ai-app"),
    "how-to/test-sustained-local-ai-speed-on-macbook-air": (
        "vs/macbook-air-vs-pro-local-ai", "how-to/speed-up-local-ai-mac"),
    "vs/lm-studio-vs-msty-for-local-document-work": (
        "vs/mac-native-ai-comparison", "vs/outlier-vs-msty"),
    "how-to/check-an-imac-for-local-ai": (
        "how-to/install-local-ai-on-mac", "vs/mac-vs-pc-for-local-ai"),
    "learn/kv-cache-quantization-vs-model-quantization": (
        "vs/4-bit-vs-8-bit-quantization", "learn/what-is-prefix-caching"),
    "learn/when-to-run-local-ai-across-multiple-macs": (
        "vs/mlx-vs-llama-cpp", "vs/self-hosted-vs-on-device-ai"),
    "how-to/check-local-ai-answers-for-factual-errors": (
        "how-to/chat-with-a-pdf-or-csv-offline-on-mac", "how-to/compare-ai-models-side-by-side-mac"),
    "how-to/limit-file-access-for-a-local-ai-agent": (
        "how-to/run-a-local-coding-assistant-on-mac", "learn/is-local-ai-safe-from-prompt-injection"),
    "how-to/save-local-ai-chats-before-an-app-update": (
        "how-to/use-ai-in-incognito-mac", "how-to/move-from-chatgpt-to-local-ai"),
    "learn/how-much-to-download-for-your-first-local-ai-chat": (
        "how-to/install-local-ai-on-mac", "how-to/free-up-disk-space-for-ai-models"),
}
IMAC = "how-to/check-an-imac-for-local-ai"
BUDGET = "learn/how-much-to-download-for-your-first-local-ai-chat"
CHANGED = {BUDGET: "2026-12-27"}  # it states the installer's size: 1.11.1040 is 278 MB, not 277, so its text changed that day
RAM = "how-to/how-much-ram-for-local-ai"
FOOTER_LINE = "Cloud models and online tools send requests when you use them."
FAQ_HEADING = "<h2>Frequently asked questions</h2>"
LIMIT_HEADING = "<h2>What I did not test</h2>"
RELATED = r'<section aria-labelledby="related">(.*?)</section>'
BANNED = (
    "nothing leaves", "always private", "100% private", "only reads files you",
    "% off", "was $", "—", "–", "Matt ",
)
SCHEMA = re.compile(r'<script type="application/ld\+json">\s*(.*?)</script>', re.S)
QUICK = re.compile(r'<div class="quick-answer">\s*<span class="qa-label">Quick answer</span>\s*<p>(.*?)</p>\s*</div>', re.S)
DATE_LINE = re.compile(r'<span class="updated-pill">Last updated <time datetime="([^"]+)">([^<]+)</time></span>')
TRUSTED_EXTERNAL = {
    "https://huggingface.co/mlx-community",
    "https://lmstudio.ai/docs/app",
    "https://docs.msty.ai/",
    "https://docs.msty.ai/studio/managing-models/online-providers",
}


def page_path(slug):
    return ROOT / slug / "index.html"


def read_page(slug):
    path = page_path(slug)
    assert path.is_file(), f"missing page: {slug}"
    return path.read_text(encoding="utf-8")


def capture(pattern, raw, message):
    found = re.search(pattern, raw, re.S)
    assert found, message
    return found.group(1)


def meta(raw, kind, key):
    return unescape(capture(rf'<meta {kind}="{re.escape(key)}" content="([^"]*)"', raw, f"missing {key} meta"))


def schema(raw, kind):
    matches = [item for item in map(json.loads, SCHEMA.findall(raw)) if item["@type"] == kind]
    assert len(matches) == 1, f"expected one {kind} schema"
    return matches[0]


def sitemap_entries(raw):
    result = {}
    for item in ElementTree.fromstring(raw).findall("{*}url"):
        url = item.findtext("{*}loc")
        assert url not in result, f"duplicate sitemap URL: {url}"
        result[url] = item.findtext("{*}lastmod")
    assert len(result) >= 300, f"expected at least 300 sitemap URLs, got {len(result)}"  # the floor, not a pin: new pages add URLs
    return result


def check_discovery(raw, slug, entries, hub, hosts):
    url = f"/{slug}/"
    dates = DATE_LINE.search(raw)
    changed = CHANGED.get(slug, DATE)
    assert dates and dates.groups() == (changed, changed), "missing or incorrect visible update date"
    assert f"published {DATE}" in raw, "byline must show the first live date"
    assert HOST + url in entries, "new page missing from sitemap"
    assert entries[HOST + url] == dates[2], "sitemap lastmod must match visible date"
    assert url in anchor_paths(hub), "new page missing from hub"
    assert len(hosts) >= 2 and all(url in anchor_paths(src) for src in hosts),         "new page needs both editorial inbound links"
    related = capture(RELATED, raw, "missing related list")
    links = visible(related).anchors
    assert 3 <= len(set(links)) <= 5 and len(set(links)) == len(links), "expected three to five distinct related links"
    assert all(href.startswith("/") and HOST + href in entries and href.strip("/") not in PAGES for href in links),         "related links must point to existing sitemap pages"


FOOTER_DOWNLOAD = '<a href="/download/" aria-label="Download, in the footer">Download</a>'


def anchor_paths(raw):
    return [urlsplit(link).path for link in visible(raw).anchors]


def substance_words(raw):
    article = capture(r'<article>(.*?)</article>', raw, "missing article")
    chrome = r'<div class="(?:crumb|byline-row|pbox)"[^>]*>.*?</div>'
    body = re.sub(chrome + "|" + RELATED + r'|<h1>.*?</h1>|<span class="qa-label">.*?</span>', "", article, flags=re.S)
    return len(visible(body).text.split())


def check_page(raw, slug):
    quick = list(QUICK.finditer(raw))
    assert len(quick) == 1, "expected one quick answer"
    answer = quick[0]
    assert raw.index("<h1") < answer.start() < answer.end() < raw.index("<h2"),         "quick answer must precede the first h2"
    text = visible(answer[1]).text
    assert 2 <= len(re.split(r'(?<=[.!?])\s+(?=[A-Z])', text)) <= 4, "quick answer needs two to four sentences"
    assert 500 <= substance_words(raw) <= 900, "expected 500 to 900 words of substance"

    title = visible(capture(r"<h1>(.*?)</h1>", raw, "missing h1")).text
    article = schema(raw, "Article")
    titles = (unescape(capture(r"<title>(.*?)</title>", raw, "missing title")),
              meta(raw, "property", "og:title"), meta(raw, "name", "twitter:title"), article["headline"])
    assert all(value == title for value in titles), "titles must agree"
    desc = meta(raw, "name", "description")
    assert 0 < len(title) <= 60 and 0 < len(desc) <= 155, "title or description exceeds search snippet length"
    assert desc == meta(raw, "property", "og:description") == meta(raw, "name", "twitter:description") == article["description"],         "descriptions must agree"
    crumbs = schema(raw, "BreadcrumbList")
    for item in (article, crumbs):
        assert (item.get("datePublished"), item.get("dateModified")) == (DATE, CHANGED.get(slug, DATE)), "schema dates must match the visible date"
    assert meta(raw, "name", "last-modified") == CHANGED.get(slug, DATE), "meta date must match the visible date"
    assert article["author"]["name"] == "Matthew Kerr", "wrong author"
    url = f"{HOST}/{slug}/"
    assert article["mainEntityOfPage"]["@id"] == crumbs["itemListElement"][-1]["item"] == url, "wrong schema URL"
    assert crumbs["itemListElement"][-1]["name"] == title, "wrong breadcrumb title"

    faq = schema(raw, "FAQPage")["mainEntity"]
    section = capture(rf'{re.escape(FAQ_HEADING)}(.*?)<div class="pbox" data-pbox="end">', raw, "missing visible FAQ")
    pairs = [(visible(q).text, visible(a).text) for q, a in re.findall(r"<h3>(.*?)</h3>\s*<p>(.*?)</p>", section, re.S)]
    assert 2 <= len(pairs) <= 4, "expected two to four visible FAQ questions"
    assert [(item["name"], item["acceptedAnswer"]["text"]) for item in faq] == pairs, "FAQ schema must match visible questions and answers"

    footer = capture(r'<footer>(.*?)</footer>', raw, "missing footer")
    assert FOOTER_LINE in visible(footer).text, "missing footer disclosure"
    # CEO 2026-12-22: the footer's own Download link is extra; the page body still needs exactly one.
    paths = anchor_paths(raw.replace(FOOTER_DOWNLOAD, "", 1))
    for required in ("/download/", "/privacy.html"):
        assert paths.count(required) == 1, f"expected one {required} link"
    assert LIMIT_HEADING in raw, "missing test limits heading"
    sale = sale_bar_tag(ROOT / "sale-bar.js")
    assert raw.count(sale) == 1, "missing or incorrect sale-bar tag"
    assert raw.count(OFFER_TAG) == 1, "missing or incorrect price script"
    links = raw.replace(OFFER_TAG, "", 1).replace(sale, "", 1).replace(mac_only_tag(ROOT / "js/mac-only.js"), "", 1)
    for href in visible(links).links:
        dest = urlsplit(href)
        # The one exception: the top bar's own two files, named by their exact hash.
        assert not dest.query or (dest.query and href in {f"/{n}?v={hashlib.sha256((ROOT / n).read_bytes()).hexdigest()[:12]}" for n in ("css/topbar.css", "js/topbar.js")}), f"tracking parameters in {href}"
        assert not dest.netloc or dest.netloc == "outlier.host" or href in TRUSTED_EXTERNAL, f"unexpected external link: {href}"
    copy = unescape(raw).casefold()
    for phrase in BANNED:
        assert phrase.casefold() not in copy, f"forbidden phrase: {phrase}"


def models():
    with (ROOT / "seo/_data/models.csv").open(encoding="utf-8", newline="") as source:
        return {row["display_name"].removeprefix("Outlier "): row for row in csv.DictReader(source)}


def check_tier_figures(raw, slug, tiers):
    schema_text = schema(raw, "Article")["description"]
    faq = schema(raw, "FAQPage")["mainEntity"]
    passages = [visible(raw).text, schema_text, *(item["acceptedAnswer"]["text"] for item in faq)]
    for tier, row in tiers.items():
        name = rf"\b{re.escape(tier)}\b"
        for passage in passages:
            floors = re.findall(rf"{name}\s+(?:needs|requires)\s+(?:at least\s+)?(\d+)\s*GB\b", passage)
            floors += re.findall(rf"\b(\d+)\s*GB\s+(?:of (?:unified )?memory\s+)?(?:minimum |needed )?for\s+(?:Outlier\s+)?{name}", passage)
            assert all(floor == row["min_ram_gb"] for floor in floors), f"incorrect minimum for {tier}"
            sizes = re.findall(rf"{name}\s+(?:model\s+)?download(?:\s+is)?\s+(\d+(?:\.\d+)?)\s*GB\b", passage)
            assert all(size == row["disk_gb"] for size in sizes), f"incorrect download size for {tier}"
    if slug == IMAC:
        fits = [tier for tier, row in tiers.items() if int(row["min_ram_gb"]) <= 8]
        assert fits == ["Nano"], "the 8 GB iMac fit must match the tier table"
        assert "only fit on an iMac with 8 GB of memory is Nano" in visible(raw).text, "wrong 8 GB iMac fit"
    if slug == BUDGET:
        release = json.loads((ROOT / "seo/_data/release.json").read_text(encoding="utf-8"))
        nano = tiers["Nano"]["disk_gb"]
        dmg = release["dmg_mb"]
        total = f"{dmg / 1000 + float(nano):.2f}"
        copy = visible(raw).text
        for expected in (f"Outlier Mac installer {dmg} MB", f"Nano model download {nano} GB",
                         f"App and model together About {total} GB"):
            assert expected in copy, f"wrong download budget: {expected}"
        assert f"installer is about {dmg} MB" in copy and f"Budget about {total} GB" in copy, "wrong download quick answer"


def check_ram(raw):
    fields = (meta(raw, "name", "description"), meta(raw, "property", "og:description"),
              meta(raw, "name", "twitter:description"), schema(raw, "Article")["description"])
    assert len(set(fields)) == 1, "RAM descriptions must agree"
    assert all(part in fields[0] for part in ("8 GB runs only Nano", "12 GB adds Lite", "16 GB is a comfortable start")),         "RAM descriptions must give the 8, 12 and 16 GB guidance"
    assert f'<span class="updated-pill">Updated {RAM_DATE}</span>' in raw, "RAM page date must stay in place"


class Route2Pages(unittest.TestCase):
    def test_pages(self):
        tiers = models()
        for slug in PAGES:
            with self.subTest(page=slug):
                raw = read_page(slug)
                check_page(raw, slug)
                check_tier_figures(raw, slug, tiers)

    def test_discovery(self):
        entries = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
        for slug, hosts in PAGES.items():
            with self.subTest(page=slug):
                check_discovery(read_page(slug), slug, entries, read_page(slug.split("/")[0]),
                                [read_page(host) for host in hosts])

    def test_ram_descriptions(self):
        check_ram(read_page(RAM))

    def assert_control(self, check, raw, old, new, error, count=1):
        self.assertIn(old, raw, "control did not land")
        with self.assertRaisesRegex(AssertionError, re.escape(error)):
            check(raw.replace(old, new, count))

    def test_page_controls(self):
        slug = IMAC
        raw = read_page(slug)
        quick = QUICK.search(raw)
        moved = raw.replace(quick[0], "", 1).replace("</article>", quick[0] + "</article>", 1)
        with self.assertRaisesRegex(AssertionError, "quick answer must precede"):
            check_page(moved, slug)
        body = capture(r"(<h2>Read the three lines.*?)(?=<h2>What I did not test</h2>)", raw, "missing control body")
        title = schema(raw, "Article")["headline"]
        crumb_title = f'"position": 3, "name": "{title}"'
        desc = escape(meta(raw, "name", "description"))
        faq = schema(raw, "FAQPage")["mainEntity"][0]
        for old, new, error in (
            ('class="quick-answer"', 'class="lead"', "expected one quick answer"),
            (quick[1], "Yes.", "quick answer needs two to four"),
            (body, "", "expected 500 to 900"),
            (f"<title>{title}</title>", "<title>Other</title>", "titles must agree"),
            (f'property="og:title" content="{title}"', 'property="og:title" content="Other"', "titles must agree"),
            (f'name="twitter:title" content="{title}"', 'name="twitter:title" content="Other"', "titles must agree"),
            (f"<h1>{title}</h1>", "<h1>Other</h1>", "titles must agree"),
            (f'"headline": "{title}"', '"headline": "Other"', "titles must agree"),
            (f'property="og:description" content="{desc}"', 'property="og:description" content="Other"', "descriptions must agree"),
            (f'"dateModified": "{DATE}"', '"dateModified": "2026-12-09"', "schema dates must match"),
            (f'"@type": "BreadcrumbList", "datePublished": "{DATE}"',
             '"@type": "BreadcrumbList", "datePublished": "2026-12-09"', "schema dates must match"),
            (f'name="last-modified" content="{DATE}"', 'name="last-modified" content="2026-12-09"', "meta date must match"),
            ('"name": "Matthew Kerr"', '"name": "Another Author"', "wrong author"),
            (f'"@id": "{HOST}/{slug}/"', f'"@id": "{HOST}/other/"', "wrong schema URL"),
            (crumb_title, '"position": 3, "name": "Other"', "wrong breadcrumb title"),
            (FAQ_HEADING, "<h2>Other questions</h2>", "missing visible FAQ"),
            (f'<h3>{faq["name"]}</h3>', '<h3>Another question?</h3>', "FAQ schema must match"),
            (f'<p>{faq["acceptedAnswer"]["text"]}</p>', '<p>Another answer.</p>', "FAQ schema must match"),
            (FOOTER_LINE, "Other footer copy.", "missing footer disclosure"),
            ('href="/download/"', 'href="/help/"', "expected one /download/ link"),
            ('href="/privacy.html"', 'href="/help/"', "expected one /privacy.html link"),
            (LIMIT_HEADING, "<h2>Test results</h2>", "missing test limits heading"),
            (sale_bar_tag(ROOT / "sale-bar.js"), "", "missing or incorrect sale-bar tag"),
            ('href="/about/"', 'href="/about/?utm_source=test"', "tracking parameters"),
            ('href="/about/"', 'href="https://example.invalid/"', "unexpected external link"),
        ):
            with self.subTest(control=old[:85]):
                self.assert_control(lambda src: check_page(src, slug), raw, old, new, error)
        for phrase in BANNED:
            with self.subTest(phrase=phrase):
                self.assert_control(lambda src: check_page(src, slug), raw, "</article>",
                                    f"<p>{phrase} here.</p></article>", "forbidden phrase")
        long_title = "A" * 61
        with self.assertRaisesRegex(AssertionError, "search snippet length"):
            check_page(raw.replace(title, long_title), slug)

    def test_discovery_controls(self):
        slug = IMAC
        raw = read_page(slug)
        url = f"/{slug}/"
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        entries = sitemap_entries(sitemap)
        hub = read_page("how-to")
        hosts = [read_page(host) for host in PAGES[slug]]
        with self.assertRaisesRegex(AssertionError, "missing page"):
            read_page(f"{slug}/missing-control")
        entry = capture(rf'(<url>\s*<loc>{HOST}{url}</loc>.*?</url>)', sitemap, "missing control entry")
        short = "</url>".join(sitemap.split("</url>")[:299]) + "</url>\n</urlset>\n"  # 299 URLs: under the floor
        with self.assertRaisesRegex(AssertionError, "expected at least 300 sitemap URLs"):
            sitemap_entries(short)
        self.assert_control(sitemap_entries, sitemap, entry, entry * 2, "duplicate sitemap URL")
        self.assert_control(lambda src: check_discovery(src, slug, entries, hub, hosts),
                            raw, 'Last updated <time', 'Updated <time', "visible update date")
        self.assert_control(lambda src: check_discovery(src, slug, entries, hub, hosts),
                            raw, f"published {DATE}", "published 2026-12-09", "byline must show the first live date")
        for new_entries, error in (
            ({key: value for key, value in entries.items() if key != HOST + url}, "missing from sitemap"),
            ({**entries, HOST + url: "2026-12-09"}, "sitemap lastmod must match"),
        ):
            with self.assertRaisesRegex(AssertionError, error):
                check_discovery(raw, slug, new_entries, hub, hosts)
        with self.assertRaisesRegex(AssertionError, "missing from hub"):
            check_discovery(raw, slug, entries, hub.replace(url, "/other/"), hosts)
        with self.assertRaisesRegex(AssertionError, "both editorial inbound links"):
            check_discovery(raw, slug, entries, hub, [hosts[0], hosts[1].replace(url, "/other/")])
        self.assert_control(lambda src: check_discovery(src, slug, entries, hub, hosts),
                            raw, 'href="/macs/m4-imac/"', 'href="/missing/"', "existing sitemap pages")

    def test_tier_and_ram_controls(self):
        tiers = models()
        raw = read_page(IMAC)
        self.assert_control(lambda src: check_tier_figures(src, IMAC, tiers), raw,
                            "Lite needs 12 GB", "Lite needs 8 GB", "incorrect minimum for Lite")
        self.assert_control(lambda src: check_tier_figures(src, IMAC, tiers), raw,
                            "8 GB of memory is Nano", "8 GB of memory is Lite", "wrong 8 GB iMac fit")
        self.assert_control(lambda src: check_tier_figures(src, BUDGET, tiers), read_page(BUDGET),
                            'Nano model download</th><td>2.37 GB', 'Nano model download</th><td>9.99 GB', "incorrect download size")
        raw = read_page(RAM)
        self.assert_control(check_ram, raw, "8 GB runs only Nano", "8 GB runs Lite", "RAM descriptions must agree")
        self.assert_control(check_ram, raw, "8 GB runs only Nano", "8 GB runs Lite",
                            "RAM descriptions must give the 8, 12 and 16 GB guidance", count=4)
        self.assert_control(check_ram, raw, f'Updated {RAM_DATE}</span>', 'Updated 2026-12-09</span>', "RAM page date must stay")


if __name__ == "__main__":
    unittest.main(verbosity=2)
