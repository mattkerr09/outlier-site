#!/usr/bin/env python3
"""Offline audit regression checks. Each fix has a planted failing CONTROL."""
from html.parser import HTMLParser
import json
from pathlib import Path
from offer_source import current
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import typed_url_pages
from founding_offer_strip import strip_home, swap_text
from sitemap_test_helpers import assert_sitemap_lastmod, fixture_commit
from test_help_pages_1120 import write_generator_fixture
from test_home_says_the_price_early import check_no_home_sale_copy, check_no_sale_copy

ROOT = Path(__file__).resolve().parents[1]
SALE = "Black Friday sale: $16.99 once through December 2. Then $39"
BUNDLE = "Black Friday sale: $34.99 once through December 2. Then $79"
# 2026-12-22: the internal "Corrected ... Both removed." note came off the page; the price sentence stays.
CORRECTION = ('Outlier has one price, paid once: <strong>$39 once</strong>; '
              'the Black Friday sale lowers it through December 2.')
PRICE_QUESTION = "What happens after December 2?"
PRICE_ANSWER = "The Black Friday sale ends. From December 3, Outlier is $39 once and the bundle is $79 once. Nano and Lite stay free."
HOME_PRICE_COMMENT = "the current $39 regular price and $16.99 sale price"
HOME_BNPL_COMMENT = "$39 and $16.99 are under Dodo's $50.01"
RECEIPT_FALLBACK = "if (_o && _o.offer === 'founding' && (Date.now() - (_o.t || 0)) < 864e5) _value = 16.99;"
# 2026-12-22 (CEO): the licence activates on a Mac or a Windows PC, so the terms say "3 Macs or PCs".
# 2026-12-22: terms.html names Windows PCs and support@ (CEO order of the same day), so its change note grew by one entry.
TERMS_UPDATED = ('<p class="updated">Last updated: 2026-12-22 (one licence, one price, up to 3 Macs or PCs at a time; '
                 '2026-11-02: a lost or dead Mac, we release its seat; 2026-12-16: the price is no longer written '
                 'into these terms; the pricing page and checkout show it; '
                 '2026-12-22: Windows PCs named beside Macs, including for a lost computer, and a new support address) · Kerr &amp; Company LLC, Grand Rapids, MI</p>')
TERMS_CHANGED = ('<p class="updated">Changed 2026-11-04: "lifetime" means the same for every Outlier lifetime licence, '
                 'the current licence and the earlier Founding 200 and Founders 500 tiers: the lifetime of the '
                 "Outlier product, with 90 days' notice and a final binary release if it is ever sunset.</p>")


class Visible(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append((tag, tag in {"script", "style", "template"} or "hidden" in dict(attrs)))
        if tag in {"p", "div", "li", "td", "th", "h1", "h2", "h3", "br"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break
        if tag in {"p", "div", "li", "td", "th", "h1", "h2", "h3"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if not any(off for _, off in self.stack):
            self.parts.append(data)


def visible(raw):
    parser = Visible()
    parser.feed(raw)
    return " ".join("".join(parser.parts).split())


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def price_answer(marked=False):
    price = current().price
    bundle = current().bundle
    if marked:
        price = f'<span data-pro>{price}</span>'
        bundle = f'<span data-bundle-price>{bundle}</span>'
    return swap_text(PRICE_ANSWER).replace("$39", price).replace("$79 once", bundle)


def check_pricing(raw):
    assert not re.search(r'<meta\b[^>]*name="robots"[^>]*noindex', raw), "pricing is noindex"
    assert '<link rel="canonical" href="https://outlier.host/pricing/">' in raw
    article = re.search(r'<article>.*?</article>', raw, re.S)[0]
    text = visible(article)
    assert len(text.split()) >= 400, "pricing has too little content"
    for fact in ("Nano 4B", "Lite 9B", "Quick, Core, Vision and Plus", "8K context window",
                 "128K context window", "up to 3 Macs", "future model releases", "no subscription",
                 "30 days, no questions asked", current().once, current().bundle,
                 "Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update."):
        assert fact in text, f"missing pricing fact: {fact}"
    sale = typed_url_pages.is_sale("pricing/index.html", raw)
    question = PRICE_QUESTION
    if sale:
        spans = re.findall(r'<span data-pbox-founding hidden>(.*?)</span>', raw, re.S)
        assert all(any(line in span for span in spans) for line in (SALE, BUNDLE)), "pricing sale lines must be in hidden founding spans"
        static = re.sub(r'<span data-pbox-founding hidden>.*?</span>', "", raw, flags=re.S)
        static = re.sub(r'<script\b[^>]*>.*?</script>', "", static, flags=re.S)
        static = re.sub(r'data-now="[^"]*"', "", static)
        assert not re.search(r'\$(?:16\.99|34\.99)(?![\d.])', static), "static pricing sale price outside hidden founding spans"
    else:
        check_no_sale_copy(raw)
        assert f'<span data-pbox-regular>{current().once}</span>' in article
        assert f'<span data-pbox-regular data-bundle-price>{current().bundle}</span>' in article
        question = swap_text(question)
        answer = price_answer(True)
        assert f"<h3>{question}</h3>\n    <p>{answer}</p>" in article
    schemas = [json.loads(s) for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
    faq = next(s for s in schemas if s.get("@type") == "FAQPage")
    assert [q["name"] for q in faq["mainEntity"]] == [
        "Is it a subscription?", question, "Is there a free version?", "Can I pay from Turkey?"]
    if not sale:
        assert faq["mainEntity"][1]["acceptedAnswer"]["text"] == price_answer()
    for q in faq["mainEntity"]:
        assert q["name"] in text and q["acceptedAnswer"]["text"] in text, "FAQ does not match visible copy"


def correction_sentence():
    return swap_text(CORRECTION).replace("$39", f'<span data-pro>{current().price}</span>')


def check_correction(raw):
    if typed_url_pages.is_sale("data/local-ai-benchmarks-mac-2026/index.html", raw):
        sentence = CORRECTION
    else:
        check_no_sale_copy(raw)
        sentence = correction_sentence()
    text = visible(raw)
    assert visible(sentence) in text, "benchmark correction is stale"
    assert "$49 once" not in text, "benchmark still says $49 once"


def check_terms(raw):
    assert "$49" not in raw, "terms still say $49"
    assert raw.count(TERMS_UPDATED) == 1, "terms Last updated note differs"
    assert raw.count(TERMS_CHANGED) == 1, "terms Changed note differs"


def check_thanks(raw):
    lines = [s for s in re.findall(r'<p><strong>.*?</p>', raw, re.S) if "once" in s]
    assert len(lines) == 2
    sale_state = typed_url_pages.is_sale("thank-you.html", raw)
    if not sale_state:
        # The strip keeps the receipt's fallback for a purchase started during the sale.
        check_no_sale_copy(raw.replace(RECEIPT_FALLBACK, "", 1))
    # 2026-11-20 (Matthew, 13:04:44Z): the sale line carries no comparison ("% off", "November price") any more.
    # 2026-12-21: Crisp's checkout price is $19 (dodo-facts.json, 1900 cents), so the old $29 list price is gone from the page.
    expected = (("Crisp Video", "$19", "$9.99", "$19"),
                ("Check Engine SEO", "$39", "$19.99", "$39"))
    for line, (name, regular, sale, later) in zip(lines, expected):
        assert name in line
        if sale_state:
            assert re.findall(r'\$\d+(?:\.\d+)?', line) == [regular, sale, later], "cross-sell prices differ"
            assert f"Black Friday sale: {sale} once through December 2. Then {later}" in line
        else:
            assert re.findall(r'\$\d+(?:\.\d+)?', line) == [regular], "cross-sell prices differ"
            assert f'<span data-pbox-regular>{regular} once</span>.' in line
        assert "% off" not in line and "November price" not in line


def check_home(raw):
    assert "reaches Matthew directly" in raw and "reaches Matt directly" not in raw, "maker name is stale"
    if typed_url_pages.is_sale("index.html", raw):
        assert HOME_PRICE_COMMENT in raw, "instalment comment is stale"
        assert HOME_BNPL_COMMENT in raw, "BNPL comment is stale"
    else:
        check_no_home_sale_copy(raw)
        assert strip_home(f"and {HOME_PRICE_COMMENT} are under both floors") in raw, "instalment comment is stale"
        assert strip_home(f"// 2026-11-19: {HOME_BNPL_COMMENT} instalment floor") in raw, "BNPL comment is stale"
    comments = " ".join(re.findall(r'/\*.*?\*/|//[^\n]*', raw, re.S))
    assert not re.search(r'\$49(?![\d.])', comments), "comment still says $49"



class AuditFixes(unittest.TestCase):
    def control(self, check, good, bad, label):
        check(good)
        self.assertNotEqual(good, bad, "CONTROL plant did not land")
        with self.assertRaises(AssertionError):
            check(bad)
        print(f"CONTROL {label}: planted error rejected", flush=True)

    def test_1_pricing_and_rebuild(self):
        raw = read("pricing/index.html")
        self.control(check_pricing, raw, raw.replace('<meta charset="UTF-8">',
                     '<meta charset="UTF-8"><meta name="robots" content="noindex">'), "pricing noindex")
        self.control(check_pricing, raw, raw.replace('<h3>Is it a subscription?</h3>',
                     '<h3>Another question?</h3>'), "FAQ not visible")
        for price in ("$16.99", "$34.99"):
            # CEO 2026-12-22: the pricing H1 changed.
            self.control(check_pricing, raw, raw.replace('<h1>Outlier pricing: local AI you pay for once</h1>',
                         f'<h1>Outlier pricing: local AI you pay for once</h1><p>{price}</p>'), f"static pricing {price}")
        if typed_url_pages.is_sale("pricing/index.html", raw):
            planted = raw.replace('data-pbox-founding hidden>', 'data-pbox-founding>', 1)
        else:
            planted = raw.replace(f'<span data-pbox-regular>{current().once}</span>',
                                  f'<span data-pbox-regular>{current().once}</span><span data-pbox-founding>{SALE}</span>', 1)
        self.control(check_pricing, raw, planted, "pricing sale span visible")
        planted = raw.replace(price_answer(),
                              "Outlier is $16.99 once and the bundle is $34.99 once")
        planted = planted.replace(price_answer(True),
                                  'Outlier is $16.99 once and the bundle is <span data-bundle-price>$34.99 once</span>')
        self.control(check_pricing, raw, planted, "FAQ sale prices")
        self.assertIn('<loc>https://outlier.host/pricing/</loc>', read("sitemap.xml"))
        # Exercise --check's exit code on drift without writing to the checkout.
        with tempfile.TemporaryDirectory() as tmp:
            write_generator_fixture(Path(tmp))
            target = Path(tmp) / "pricing/index.html"
            planted = target.read_text().replace("you pay for once</h1>", "Old pricing</h1>")  # CEO 2026-12-22: new H1
            self.assertNotEqual(planted, target.read_text())
            with patch.object(typed_url_pages, "ROOT", Path(tmp)):
                self.assertEqual(typed_url_pages.main(["--check"]), 0)
                target.write_text(planted)
                self.assertEqual(typed_url_pages.main(["--check"]), 1)
            self.assertEqual(target.read_text(), planted)
        print(f"pricing: {len(visible(re.search(r'<article>.*?</article>', raw, re.S)[0]).split())} visible article words")

    def test_2_benchmark_correction_only(self):
        rel = "data/local-ai-benchmarks-mac-2026/index.html"
        raw = read(rel)
        sale = typed_url_pages.is_sale(rel, raw)
        sentence = CORRECTION if sale else correction_sentence()
        price = "$39" if sale else current().price
        self.control(check_correction, raw, raw.replace(sentence, sentence.replace(price, "$49")),
                     "benchmark $49 once")
        self.control(check_correction, raw, raw.replace(sentence,
                     'Both removed; <strong>$49 once</strong> is the only Outlier price.'),
            "restored old benchmark correction")

    def test_3_terms_prices_only(self):
        raw = read("terms.html")
        self.control(check_terms, raw, raw.replace("one licence, one price", "one licence, $49", 1), "terms $49")
        self.control(check_terms, raw, raw.replace("one licence, one price", "one licence, same price", 1), "terms Last updated note")
        self.control(check_terms, raw, raw.replace("the current licence and the earlier", "the current licence and earlier", 1), "terms Changed note")
        if (ROOT / "terms/index.html").exists():
            check_terms(read("terms/index.html"))

    def test_4_crisp_and_other_receipt_prices(self):
        raw = read("thank-you.html")
        self.control(check_thanks, raw, raw.replace('data-pbox-regular>$19 once',
                     'data-pbox-regular>$29 once', 1), "Crisp $29 once")

    def test_5_home_name_and_comments(self):
        raw = read("index.html")
        self.control(check_home, raw, raw.replace("reaches Matthew directly", "reaches Matt directly"), "Matt directly")
        comment = "the current $39 regular price" if typed_url_pages.is_sale("index.html", raw) else "the current $39 price"
        self.control(check_home, raw, raw.replace(comment, comment.replace("$39", "$49")), "stale price comment")

    def test_unrelated_copy_is_allowed(self):
        for check, rel in ((check_pricing, "pricing/index.html"),
                           (check_correction, "data/local-ai-benchmarks-mac-2026/index.html"),
                           (check_terms, "terms.html"), (check_thanks, "thank-you.html"),
                           (check_home, "index.html")):
            with self.subTest(page=rel):
                check(read(rel).replace("</body>", "<p>Extra copy.</p></body>"))

    def test_sitemap_includes_audited_pages(self):
        for rel in ("index.html", "pricing/index.html", "terms.html",
                    "data/local-ai-benchmarks-mac-2026/index.html"):
            url = "https://outlier.host/" + rel.removesuffix("index.html")
            assert_sitemap_lastmod(ROOT, url)

    def test_sitemap_lastmod_break_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "index.html").write_text("<p>A useful answer.</p>", encoding="utf-8")
            sitemap = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                       '<url><loc>https://outlier.host/</loc><lastmod>2026-01-02</lastmod>'
                       '</url></urlset>')
            target = root / "sitemap.xml"
            target.write_text(sitemap, encoding="utf-8")
            fixture_commit(root, ["index.html", "sitemap.xml"], "2026-01-02T09:00:00Z", "Add the page")
            script = str(ROOT / "scripts/sitemap_lastmod_from_content.py")
            command = [sys.executable, script, "--check", str(root)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            planted = sitemap.replace("2026-01-02", "2026-01-01")
            target.write_text(planted, encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            self.assertEqual(target.read_text(encoding="utf-8"), planted, "--check wrote to the sitemap")
            wrapper = [sys.executable, str(ROOT / "scripts/sitemap_lastmod.py"), str(root)]
            result = subprocess.run(wrapper, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(result.stdout.splitlines(), ["sitemap lastmod: FAIL, 1 URLs checked"])
            self.assertEqual(target.read_text(encoding="utf-8"), planted, "no-flag check wrote to the sitemap")
            self.assertEqual(subprocess.run(command[:2] + ["--write", str(root)], capture_output=True).returncode, 0)
            result = subprocess.run(wrapper, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.splitlines(), ["sitemap lastmod: PASS, 1 URLs checked"])
            self.assertEqual(target.read_text(encoding="utf-8"), sitemap)


if __name__ == "__main__":
    unittest.main(verbosity=2)
