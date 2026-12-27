#!/usr/bin/env python3
"""Offline content checks. Never run the app, load a model or change networking.

Use --page /tmp/base.html to run a control against saved old text.
Protected hashes are from c03fa1f98 with re-pins noted below.
"""
import argparse
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
from offer_source import current
import re
import unittest
from urllib.parse import unquote, urljoin, urlsplit

from sitemap_test_helpers import assert_sitemap_lastmod

from typed_url_pages import strip_page
from windows_buy_line import BUY_LINES as WINDOWS_LINE

ROOT = Path(__file__).resolve().parent.parent
PAGE_PATH = "how-to/keep-prompts-private-on-mac/index.html"
PAGE = ROOT / PAGE_PATH
CANONICAL = "https://outlier.host/how-to/keep-prompts-private-on-mac/"
EDIT_DATE = "2026-12-10"


class Visible(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            a = dict(attrs)
            style = re.sub(r"\s+", "", a.get("style", "").lower())
            hidden = ("hidden" in a or a.get("aria-hidden") == "true"
                      or "display:none" in style or "visibility:hidden" in style
                      or tag in {"head", "script", "style", "template", "noscript"})
            self.stack.append((tag, hidden))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not any(hidden for _, hidden in self.stack):
            self.parts.append(data)


def text(raw):
    parser = Visible()
    parser.feed(raw)
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def block(pattern, raw):
    match = re.search(pattern, raw, re.S)
    if not match:
        raise AssertionError("Missing HTML block: " + pattern)
    return match.group(1) if match.lastindex else match.group(0)


# Keep the protected-block pins across release URL updates and the company footer's rel change.
RELEASE_ASSET = re.compile(r"(releases/download/v)\d+(?:\.\d+)+(/Outlier-)\d+(?:\.\d+)+(-arm64\.dmg)")
# The pins were taken with the mac-only.js stamp of 23 Nov; a later stamp (the script changed 16 Dec) is not a change to the block.
MAC_ONLY_STAMP = re.compile(r"(mac-only\.js\?v=)[0-9a-f]{8}")


# RULES 112 (17 Dec 2026): buttons carry an aria-label that names their place on the page. A label is a name, not wording:
# the pins compare the block without it, so every word, link and hash stays protected.
ARIA_NAME = re.compile(r' aria-label="[^"]*"')


def release_neutral(raw):
    raw = ARIA_NAME.sub("", raw)
    # CEO 2026-12-22: the bottom row (inside the CTA pin) gained this one line of links. Take out exactly it.
    raw = raw.replace('<p><a href="/pricing/">Pricing</a> · <a href="/download/">Download</a></p>\n', "", 1)
    # CEO 2026-12-22: each Buy box gained this one sentence. Take out exactly it; every other byte stays pinned.
    raw = raw.replace(WINDOWS_LINE + " ", "", 1)
    # This page's one-column wrapper became the page's <main> (RULES 112); the tail pin reads it as the <div> it was.
    raw = raw.replace("</main>", "</div>")
    # The CTA pin extends through the phone script. Require the guarded
    # binding, then compare every other byte against the original pins.
    if raw.startswith('<a class="cta"'):
        binding = "  document.onOutlierSend(b, function () {"
        assert raw.count(binding) == 1
        raw = raw.replace(binding, "  b.addEventListener('click', function () {")
    # Verify the live amount before comparing the original protected bytes.
    for price in re.findall(r'<span data-pbox-regular>: ([^<]+)</span>', raw):
        assert price == current().once
    raw = raw.replace(f'<span data-pbox-regular>: {current().once}</span>',
                      '<span data-pbox-regular>: $39 once</span>')
    raw = raw.replace('href="https://kerrandcompanyholdings.com/" rel="nofollow noopener"',
                      'href="https://kerrandcompanyholdings.com/"')
    raw = RELEASE_ASSET.sub(r"\1VERSION\2VERSION\3", raw)
    # The pins were taken when the installer was 277 MB. Only the size this release really has reads as that one;
    # any other figure still breaks the pin (1.11.1040 is 278 MB; with 277 put back both pins match byte for byte).
    size = json.loads((ROOT / "seo/_data/release.json").read_text(encoding="utf-8"))["dmg_mb"]
    raw = raw.replace(f"{size} MB", "277 MB")
    return MAC_ONLY_STAMP.sub(r"\g<1>20261123", raw)


class PrivateOfflineGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = PAGE.read_text(encoding="utf-8")
        cls.body = block(r"<body>.*?</body>", cls.raw)
        cls.prose = text(cls.body)
        cls.schemas = [json.loads(s) for s in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', cls.raw, re.S)]

    def test_early_direct_answer(self):
        quick = block(r'<div class="qa">.*?</div>', self.body)
        answer = text(quick)
        for phrase in ("Outlier", "private AI chat on a Mac", "local model",
                       "no online tools", "prompts, chat history or files",
                       "model files live on your disk", "computed on Apple silicon",
                       "Download the app and a model while connected first",
                       "local chat works with Wi-Fi off",
                       "Other app features can still make connections"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, answer)
        self.assertLess(len(text(self.body.split(quick)[0]).split()), 70)
        self.assertLess(self.body.index(quick), self.body.index('data-pbox="answer"'))
        self.assertNotIn("The whole sequence below stays on the Mac", self.prose)

    def test_setup_distinguishes_downloads_from_local_chat(self):
        steps = block(r'<h2>Set up a private local chat</h2>\s*<ol>(.*?)</ol>', self.body)
        self.assertEqual(len(re.findall(r"<li>", steps)), 4)
        for phrase in ("Install while connected", "Applications", "Download & start",
                       "download finish before going offline", "model already on disk",
                       "Settings > Models", "green check", "Switch to that tier in chat",
                       "web search switch off", "avoid asking for a search", "local model", "1.11.1004",
                       "Settings > Advanced > Update automatically", "Earlier versions",
                       "Wi-Fi off", "ask a new question", "Ethernet",
                       "These are steps for you to try"):
            self.assertIn(phrase, text(steps))
        install = text((ROOT / "how-to/install-local-ai-on-mac/index.html").read_text())
        models = text((ROOT / "how-to/download-a-model-tier/index.html").read_text())
        self.assertIn("Download & start", install)
        self.assertIn("Settings > Models", models)
        self.assertIn("green check", models)

    def test_documented_connection_exceptions(self):
        exceptions = text(block(r'<h2>What still needs a connection\?</h2>(.*?)'
                                r'<h2>Check where requests go</h2>', self.body))
        for phrase in ("Hugging Face", "IP address", "repository",
                       "no prompts, chats or model output", "own API key",
                       "prompts and conversation history",
                       "Search words go to search sites when web search is on or you ask for a search directly.",
                       "GitHub", "unless you turn it off",
                       "Until 3 December 2026, Outlier went online for the price when you opened an upgrade window.",
                       "no licence key, device ID or text you typed",
                       "Activate a Pro key while connected",
                       "Pro activation sends your licence key and a label with Mac and a short install ID to Dodo or Polar.",
                       "at startup and once a day", "Pro keeps working",
                       "MCP server", "Google Custom Search", "Gist import",
                       "With web search off, Outlier asks first when it recognises a command that goes online.",
                       "A command that goes online can send the inputs you give it.",
                       "desktop app has no analytics SDK or inference telemetry"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, exceptions)
        privacy = text((ROOT / "privacy.html").read_text())
        for phrase in ("Hugging Face sees your IP address", "conversation history",
                       "Anthropic can get your key, task, instructions, file text and command output",
                       "at startup and once a day", "Pro keeps working",
                       "MCP server", "asks you first, every time"):
            self.assertIn(phrase, privacy)
        self.assertNotIn("Cloudflare’s own page analytics", self.prose)

    def test_visible_faq_matches_schema_questions_and_answers(self):
        visible = [(text(q), text(a)) for q, a in re.findall(
            r'<div class="faq-item">\s*<h3>(.*?)</h3>\s*<p>(.*?)</p>\s*</div>',
            self.body, re.S)]
        faqs = [s for s in self.schemas if s.get("@type") == "FAQPage"]
        self.assertEqual(len(faqs), 1)
        schema = [(q["name"], q["acceptedAnswer"]["text"])
                  for q in faqs[0]["mainEntity"]]
        self.assertEqual(len(visible), 3)
        self.assertEqual(visible, schema)
        for question, answer in schema:
            self.assertIn(question, self.prose)
            self.assertIn(answer, self.prose)

    def test_canonical_and_only_page_dates(self):
        self.assertEqual(re.findall(r'<link rel="canonical" href="([^"]+)">', self.raw),
                         [CANONICAL])
        self.assertIn("Last updated " + EDIT_DATE, self.prose)
        article = next(s for s in self.schemas if s.get("@type") == "Article")
        self.assertEqual(article["dateModified"], EDIT_DATE)
        self.assertEqual(article["datePublished"], "2026-06-17")
        assert_sitemap_lastmod(ROOT, CANONICAL)


    def test_local_links_resolve_and_useful_guides_are_linked(self):
        links = [html.unescape(h) for h in re.findall(r'href=["\']([^"\']+)["\']', self.raw)]
        for path in ("/how-to/install-local-ai-on-mac/", "/how-to/download-a-model-tier/",
                     "/how-to/use-ai-offline-mac/", "/learn/can-ai-run-without-internet/",
                     "/privacy.html"):
            self.assertIn(path, links)
        for href in links:
            url = urlsplit(urljoin(CANONICAL, href))
            if url.hostname != "outlier.host":
                continue
            if url.path in {"/dl/outlier", "/buy/outlier"}:
                continue
            target = ROOT / unquote(url.path).lstrip("/")
            if target.is_dir():
                target /= "index.html"
            self.assertTrue(target.is_file(), href)
            if url.fragment and target.suffix == ".html":
                self.assertIn('id="' + unquote(url.fragment) + '"', target.read_text())
        external = [h for h in links if urlsplit(h).hostname not in (None, "outlier.host")]
        self.assertEqual(external, ["https://kerrandcompanyholdings.com/"])

    def test_legal_price_product_blocks_and_evidence_unchanged(self):
        # Each entry pins the sale hash and the stripped hash. None means the strip leaves the block as it is.
        protected = (
            # re-pinned 2026-11-20: Matthew's exact sale line (2fa7aa899) and no former price (f5a7902b2) changed this box
            # re-pinned 2026-12-07 (CEO): the only change is the new first line "Outlier is AI without the data center..." (job 1642); without it the box hashes to the old pin
            (r'<div class="pbox" data-pbox="answer">.*?</div>',
             "13b4e87871517637be5ed3bfa4956fd935992668dfbe12e2fea0c62ba1e081bc",
             "2d459ee67206254f3c7e0abc57f7daa9150f50f3dc5d26f824871ff976aec58d"),
            # re-pinned 2026-11-20 with the sale-wording and no-former-price changes (2fa7aa899, f5a7902b2)
            (r'<div class="pbox" data-pbox="end">.*?</div>',
             "ccee6c35f715af115dea091254d870a8182eba9e15c2a6b6784bd85510fc18f1",
             "29fdfe391c2e23f3b6d243a4512d122f4b592b7ccc1f3fc30a75e9077f004758"),
            # re-pinned 2026-11-20 with the sale-wording and no-former-price changes (2fa7aa899, f5a7902b2)
            # re-pinned 2026-12-10: footer wording corrected for privacy accuracy.
            (r'<a class="cta".*',
             "e9fb5ad8e769961b1ee87e17ffe3db68d921d648189af16fb622628b98d959ff",
             # re-pinned 2026-12-22: the signup note says "We use your address for this email and nothing else."
             "a794429419ad572e17c1820951d4b2800cb11a4b15997b71efd80ffe3000dc71"),
            (r'<p>The chat path calls only .*?</p>',
             "0a5dc7e6a4df08f0c90e44428481c732df32e4854617878124bd4fc908bb2b39", None),
        )
        old_footer = "Cloud models and online tools send requests only when you turn them on."
        new_footer = "Cloud models and online tools send requests when you use them."
        self.assertEqual(self.raw.count(new_footer), 1)
        self.assertNotIn(old_footer, self.raw)
        stripped = strip_page(PAGE_PATH, self.raw)
        for pattern, sale_pin, after_pin in protected:
            with self.subTest(block=pattern):
                after_pin = after_pin or sale_pin
                if stripped != self.raw:
                    self.assertEqual(hashlib.sha256(release_neutral(block(pattern, self.raw)).encode()).hexdigest(),
                                     sale_pin)
                self.assertEqual(hashlib.sha256(release_neutral(block(pattern, stripped)).encode()).hexdigest(),
                                 after_pin)

    def test_useful_body_word_floor_and_download_next_step(self):
        useful = self.body.split('<a class="cta"')[0]
        useful = re.sub(r'<div class="pbox"[^>]*>.*?</div>|<nav.*?</nav>',
                        " ", useful, flags=re.S)
        self.assertGreaterEqual(len(text(useful).split()), 300)
        cta = block(r'<a class="cta".*?</a>', self.body)
        self.assertIn("Download Outlier for Mac", text(cta))
        self.assertIn("https://outlier.host/dl/outlier?src=", cta)
        self.assertIn('data-plausible="Download"', cta)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=Path, default=PAGE)
    args, remaining = parser.parse_known_args()
    PAGE = args.page
    unittest.main(argv=[__file__] + remaining)
