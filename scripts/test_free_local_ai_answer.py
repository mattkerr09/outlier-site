#!/usr/bin/env python3
"""Offline checks for the free local AI answer. No app or model is run.

Use --page /tmp/base.html to check the saved base page with these same tests.
Protected-block hashes come from base commit 8cc083026, before this job's edits.
"""
import argparse
import hashlib
import html
import json
from pathlib import Path
from offer_source import current
import re
import unittest
from urllib.parse import urlsplit

from sitemap_test_helpers import assert_sitemap_lastmod

import top_download
from phone_send_top import BLOCKS
from typed_url_pages import strip_page
from windows_buy_line import BUY_LINES as WINDOWS_LINE
from offer_source import offer_date
from test_measured_answers import lead_of

ROOT = Path(__file__).resolve().parent.parent
PAGE_PATH = "best/free-local-ai-mac/index.html"
PAGE = ROOT / PAGE_PATH
CANONICAL = "https://outlier.host/best/free-local-ai-mac/"
EDIT_DATE = max(offer_date(), "2027-01-02")   # 2027-01-02: rivals are no longer called free (owner); 2026-12-29: the answer's first sentence stands under the headline (CEO); before that: a price change moves it too; re-pinned 2026-12-18: the AI-referral edit added the promise sentence and price row; earlier 2026-12-17: the claims1 re-read (read 2026-12-16) re-dated the page; before that 2026-11-20, the CEO-ordered /best/ unranking (8560cbe7d, 118acb694)


def text(raw):
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


def block(pattern, raw):
    match = re.search(pattern, raw, re.S)
    if not match:
        raise AssertionError("Missing HTML block: " + pattern)
    return match.group(1) if match.lastindex else match.group(0)


# Keep the protected-block pins across release URL updates and the company footer's rel change.
RELEASE_ASSET = re.compile(r"(releases/download/v)\d+(?:\.\d+)+(/Outlier-)\d+(?:\.\d+)+(-arm64\.dmg)")
# The pins were taken with the mac-only.js stamp of 23 Nov; a later stamp (the script changed 16 Dec) is not a change to the block.
MAC_ONLY_STAMP = re.compile(r"(mac-only\.js\?v=)[0-9a-f]{8}")


# RULES 112 (17 Dec 2026): the engine reads the same words leading to two places as unclear, so buttons and tables carry an aria-label.
# A label is a name, not wording: the pins compare the block without it, so every word, link and hash stays protected.
ARIA_NAME = re.compile(r' aria-label="[^"]*"')
FOOTER_LINKS = re.compile(r'<a href="/pricing/">Pricing</a> (?:·|&middot;) <a href="/download/">Download</a> (?:·|&middot;) ')


def release_neutral(raw):
    raw = ARIA_NAME.sub("", raw)
    # CEO 2026-12-22: each Buy box gained this one sentence. Take out exactly it; every other byte stays pinned.
    raw = raw.replace(WINDOWS_LINE + " ", "", 1)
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


class FreeLocalAIAnswer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = PAGE.read_text(encoding="utf-8")
        cls.article = block(r"<article>.*?</article>", cls.raw)
        cls.prose = text(cls.article)
        cls.schemas = [json.loads(s) for s in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', cls.raw, re.S)]

    def test_early_answer(self):
        quick = block(r'<div class="quick-answer">.*?</div>', self.article)
        # CEO, 2026-12-29: the answer's first sentence stands right under the headline; the two are read together.
        lead = lead_of(self.raw).group(1)
        answer = text(lead) + " " + text(block(r"<p>.*?</p>", quick))
        for phrase in ("Outlier", "free", "Apple silicon",   # "M1 or newer" left with the 11-20 /best/ rewrite; Apple silicon says the same
                       
                       "macOS 15 or later", "Nano 4B", "Lite 9B", "chat",
                       "writing", "summaries", "no account or API key", "8 GB Mac",
                       "Lite needs at least 12 GB",
                       "Download the app and a model", "internet", "offline"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, answer)
        # The phone order of 2026-12-22: the Send button only a phone sees (scripts/phone_send_top.py) is not prose.
        self.assertLess(len(text(BLOCKS.sub("", self.article.split(quick)[0].replace(lead, "", 1))).split()), 70)
        self.assertLess(self.article.index(quick), self.article.index('data-pbox="answer"'))
        self.assertNotIn("zero setup", self.prose.lower())
        self.assertNotIn("zero-setup", self.prose.lower())

    def test_models_and_requirements_match_repo(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        for tier, model, size, minimum in (
                ("Nano", "Qwen3.5-4B", "2.37 GB", "6 GB"),
                ("Lite", "Qwen3.5-9B", "5.04 GB", "12 GB")):
            row = text(block(r'<tr>\s*<td><div class="tname">Outlier ' + tier
                             + r'</div>.*?</tr>', home))
            for fact in (model, size, minimum):
                with self.subTest(tier=tier, fact=fact):
                    self.assertIn(fact, row)
                    self.assertIn(fact, self.prose)
        for phrase in ("8 GB Mac", "16 GB", "Intel Macs are not supported"):
            self.assertIn(phrase, self.prose)
        for tier in ("Quick", "Core", "Vision 3.8", "Plus"):
            self.assertIn(tier, self.prose)

    def test_setup_and_offline_use(self):
        steps = block(r'<h2>Start a free local chat in Outlier</h2>.*?<ol>(.*?)</ol>',
                      self.article)
        self.assertEqual(len(re.findall(r"<li>", steps)), 4)
        for phrase in ("Applications", "Download & start", "Type a question",
                       "Wi-Fi off", "new question"):
            self.assertIn(phrase, text(steps))
        for phrase in ("Settings > Models", "green check", "files must already be on your Mac",
                       "cloud-only file", "Web search", "internet connection"):
            self.assertIn(phrase, self.prose)
        install = text((ROOT / "how-to/install-local-ai-on-mac/index.html").read_text())
        models = text((ROOT / "how-to/download-a-model-tier/index.html").read_text())
        self.assertIn("Download & start", install)
        self.assertIn("Settings > Models", models)
        self.assertIn("green check", models)

    def test_faq_schema_matches_visible_questions_and_answers(self):
        visible = [(text(q), text(a)) for q, a in re.findall(
            r'<div class="faq-item">\s*<h3>(.*?)</h3>\s*<p>(.*?)</p>\s*</div>',
            self.article, re.S)]
        faqs = [s for s in self.schemas if s.get("@type") == "FAQPage"]
        self.assertEqual(len(faqs), 1)
        schema = [(q["name"], q["acceptedAnswer"]["text"])
                  for q in faqs[0]["mainEntity"]]
        self.assertEqual(visible, schema)
        self.assertEqual(len(visible), 4)
        self.assertIn("Can I use free local AI with Wi-Fi off?", dict(visible))

    def test_canonical_dates_and_links(self):
        self.assertEqual(re.findall(r'<link rel="canonical" href="([^"]+)">', self.raw),
                         [CANONICAL])
        self.assertIn('name="last-modified" content="' + EDIT_DATE + '"', self.raw)
        self.assertIn("Last updated " + EDIT_DATE, self.prose)
        article = next(s for s in self.schemas if s.get("@type") == "Article")
        self.assertEqual(article["dateModified"], EDIT_DATE)
        self.assertEqual(article["datePublished"], "2026-06-09")
        assert_sitemap_lastmod(ROOT, CANONICAL)
        links = re.findall(r'href="([^"]+)"', self.article)
        for path in ("download/", "pricing/", "how-to/install-local-ai-on-mac/",
                     "how-to/download-a-model-tier/", "how-to/use-ai-offline-mac/"):
            self.assertIn("https://outlier.host/" + path, links)
            self.assertTrue((ROOT / path / "index.html").is_file())

    def test_protected_blocks_unchanged(self):
        # 2026-11-20 re-pin: every block below was reviewed after that day's sale wording (2fa7aa899), no former price
        # (f5a7902b2), the /best/ unranking and live re-read (8560cbe7d, 118acb694) and the restored early-answer requirements.
        # Each entry pins the sale hash and the stripped hash. None means the strip leaves the block as it is.
        protected = (
            # re-pinned 2026-11-20: Matthew's exact sale line (2fa7aa899) and no former price (f5a7902b2) changed this box
            # re-pinned 2026-12-07 (CEO): the only change is the new first line "Outlier is AI without the data center..." (job 1642); without it the box hashes to the old pin
            (r'<div class="pbox" data-pbox="answer">.*?</div>',
             "ade7f948ace65d223b964cb0665a6b110826adba4fecfaf8c330ac1c2b603b55",
             "421d4bad933e1a3aa63a2298db93a946595af1264d2c0fe413b3e89012cbb546"),
            # re-pinned 2026-11-20 with the sale-wording and no-former-price changes (2fa7aa899, f5a7902b2)
            (r'<div class="cta">.*?</div>',
             "91502cf6791b7129351f19e72251b32a1aed9dc0773ae355da647b708bb4b5dc",
             "752c517a79741d955835aeead262a232bc76d87f5ded41f09ce5d53efc0146b5"),
            # re-pinned 2026-11-20: the rival rows were corrected from that day's live re-read (118acb694)
            # re-pinned 2027-01-02: two cells say what the paid plans of LM Studio and Ollama are for (independent review that day)
            (r'<table(?: aria-label="[^"]*")?>.*?</table>',
             "784f026a9084e69c1eb961b2a02bba86f63c9f471c5ed67434419f8f7ea287fb", None),
            # re-pinned 2026-12-17: the claims1 re-read moved the claim date from 2026-11-20 to 2026-12-16; only the date changed in these two blocks
            (r'<p>Prices and licences read .*?</p>',
             "0aa7aa30db3b3708de52c0ec8b0e6310bf5fe1feb34968e4629678150c836f68", None),
            (r'<span class="byline" data-claims-checked=.*?</span>',
             "4333a7cd85ff5e0eee034e57b1ec6ed74a6adba2e92ebbb070deb9f35eddbb92", None),
            (r'<section class="subscribe-strip">.*',
             "839ca422db5df9b97e694c7bbf7362562bbaa1ca950498d16639a4adb769bca2",  # 23 Nov: mac-only.js phone button update
             # re-pinned 2026-12-22: the signup note says "We use your address for this email and nothing else."
             "3c729f546feefb65ef62b7092210c18fd23c6582aaf55661dd74457cb78ec152"),
            # re-pinned 2026-12-17: the claims1 re-read could not confirm that Ollama works offline, so the third bullet now
            # says "Outlier, Jan and LM Studio also work offline." and the first two bullets are unchanged
            (r'<div class="quick-answer">.*?(<ul>.*?</ul>)',
             "0408c5184dac93d20a5d42be1df5f75d75c91de26b10f0459e3162ffef90953d", None),
        )
        stripped = strip_page(PAGE_PATH, self.raw)

        def neutral(markup):
            # The Windows switch names the Mac button ("Download for Mac") while the Download strip offers Windows
            # and says "Download free" when it does not (top_download.relabel). Pin the block in the old, platform-
            # neutral form, so the pins do not move every time the switch flips.
            # The phone order of 2026-12-22 added its own marked blocks (the closing one falls inside the last pin);
            # without them every block is byte for byte what was reviewed.
            # CEO 2026-12-22: the footer (inside the last pin) gained these two links; take out exactly them.
            return FOOTER_LINKS.sub("", release_neutral(top_download.relabel(BLOCKS.sub("", markup), PAGE_PATH, False)), count=1)

        for pattern, sale_pin, after_pin in protected:
            with self.subTest(block=pattern):
                after_pin = after_pin or sale_pin
                if stripped != self.raw:
                    self.assertEqual(hashlib.sha256(neutral(block(pattern, self.raw)).encode()).hexdigest(),
                                     sale_pin)
                self.assertEqual(hashlib.sha256(neutral(block(pattern, stripped)).encode()).hexdigest(),
                                 after_pin)

    def test_article_word_floor_and_no_new_external_links(self):
        useful = re.sub(r'<div class="(?:byline-row|pbox|cta|related)"[^>]*>.*?</div>',
                        " ", self.article, flags=re.S)
        self.assertGreaterEqual(len(text(useful).split()), 300)
        external = [html.unescape(h) for h in re.findall(r'href="([^"]+)"', self.raw)
                    if urlsplit(html.unescape(h)).hostname not in (None, "outlier.host")]
        self.assertCountEqual(external, [
            "https://ollama.com/pricing", "https://github.com/ollama/ollama",
            "https://jan.ai/", "https://github.com/janhq/jan/blob/main/LICENSE",
            "https://lmstudio.ai/pricing", "https://lmstudio.ai/app-terms",
            "https://kerrandcompanyholdings.com/",
        ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=Path, default=PAGE)
    args, remaining = parser.parse_known_args()
    PAGE = args.page
    unittest.main(argv=[__file__] + remaining)
