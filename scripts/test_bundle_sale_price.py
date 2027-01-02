#!/usr/bin/env python3
"""Check the bundle copy on both pages without a browser or network."""
from decimal import Decimal
from html import unescape
import json
from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys
import unittest

# The gate uses -I. Load the local helpers without creating cache files.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from kit_edge import site_rows  # noqa: E402
from offer_source import current, javascript, offer_date  # noqa: E402
from typed_url_pages import bundle_sale_script  # noqa: E402
from windows_switch import RECORD, live_installer_url, windows_button  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
BASE = "406e5d06b85d814333b73ceb61f883f3c606b1b7"
KIT_MASTER = Path("/Users/matthewkerr/ops/kit/sale-bar/sale-bar.js")
BUNDLE = "Or all three apps, Outlier, Crisp and Check Engine SEO, {price}. Get the bundle."
FAQ = f"Outlier is {current().once} and the bundle is {{price}}. Nano and Lite stay free."
PAGES = {"pricing/index.html": (BUNDLE, FAQ), "download/index.html": (BUNDLE,)}
# After the sale the checkout charges $69: worker.js BUNDLE_STANDARD_CENTS = 9700 - 2800.
REGULAR = "$69 once"
HOLIDAY = "$34.99 once through December 24"
NEWYEAR = "$34.99 once through January 31"
TIMES = {
    "2026-12-06T08:16:43Z": REGULAR,
    "2026-12-06T08:16:44Z": HOLIDAY,
    "2026-12-06T09:00:00Z": HOLIDAY,
    "2026-12-25T04:59:58.999Z": HOLIDAY,
    # Matthew via CEO, 21 Dec 2026: the New Year sale starts the moment Holiday ends, 2026-12-25T05:00:00Z (kit 2d50ac92ff).
    # Each sale ends when Dodo stops taking its code (kit PORT-2026-12-16-last-second.md, 20 Dec update).
    "2026-12-25T04:59:59Z": REGULAR,
    "2026-12-25T05:00:00Z": NEWYEAR,
    "2027-02-01T04:59:58.999Z": NEWYEAR,
    "2027-02-01T04:59:59Z": REGULAR,
    "2027-02-01T05:00:00Z": REGULAR,
}
LINKS = re.compile(rb"<a(?=[\s>])[^>]*>.*?</a>|<link(?=[\s/>])[^>]*>", re.I | re.S)
JSON_LD = re.compile(rb'<script type="application/ld\+json">.*?</script>', re.S)
TURKEY_FAQ_ENTRY = (
    b', {"@type": "Question", "name": "Can I pay from Turkey?", "acceptedAnswer": {"@type": "Answer", '
    b'"text": "Paying from Turkey? Use a Visa or Mastercard with international online purchases turned on."}}'
)
PARAGRAPHS = re.compile(r"<p\b[^>]*>.*?</p>", re.S)
PRICE_SPAN = re.compile(r"<span(?: data-pbox-regular)? data-bundle-price>([^<]*)</span>")
SALE_TABLE = re.compile(r"\bvar SALES\s*=\s*(\[.*?\]);", re.S)
BANNED = re.compile(
    r"%|\b(?:percent|save|saving|was|off|half|discount|regular\s+price|normally|"
    r"only\s+\w+\s+left|hurry)\b",
    re.I,
)
BUNDLE_PUNCTUATION = re.compile(r":\s*:|\.\s*\.|:\s*Get the bundle")
STRIKE = re.compile(r"</?(?:s|del|strike)(?=[\s/>])|line-through", re.I)

HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const { page, script, pageTable, masterTable, fragments, times } = JSON.parse(fs.readFileSync(0, 'utf8'));

const rendered = times.map(time => {
  const prices = fragments.map(([, price]) => ({ textContent: price }));
  class Clock extends Date {
    static now() { return Date.parse(time); }
  }
  const document = {
    querySelectorAll(selector) {
      if (selector === '[data-bundle-price]') return prices;
      return [];
    },
  };
  document.querySelector = () => null;
  const noop = () => {};
  document.addEventListener = noop;
  vm.runInNewContext(script, { Date: Clock, document, setTimeout: noop, clearTimeout: noop,
    addEventListener: noop, MutationObserver: class { observe() {} } }, { filename: page });
  return fragments.map(([before, , after], i) => before + prices[i].textContent + after);
});

process.stdout.write(JSON.stringify({
  pageTable: vm.runInNewContext(pageTable),
  masterTable: vm.runInNewContext(masterTable),
  rendered,
}));
"""



def _current_dmg(link):
    """2026-12-20: the base commit names the Mac installer of its day; the pin is the words and hrefs, so the version follows seo/_data/release.json."""
    import json as _json
    v = _json.loads((ROOT / "seo/_data/release.json").read_text(encoding="utf-8"))["version"].encode()
    return re.sub(rb"v1\.11\.\d+/Outlier-1\.11\.\d+-arm64\.dmg", b"v" + v + b"/Outlier-" + v + b"-arm64.dmg", link)

def visible(markup):
    return unescape(re.sub(r"<[^>]+>", "", markup))


class BundleSalePrice(unittest.TestCase):
    def test_the_bundle_costs_less_than_its_apps(self):
        # The bundle has its own sale price; the three apps in the sale are $9.99, $16.99 and $19.99.
        total = Decimal("9.99") + Decimal("16.99") + Decimal("19.99")
        self.assertEqual(HOLIDAY.split()[0], "$34.99")
        self.assertLess(Decimal("34.99"), total)

    def test_bundle_prices(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required to test the bundle sale price")
        master = KIT_MASTER if KIT_MASTER.is_file() else ROOT / "sale-bar.js"
        master_table, = SALE_TABLE.findall(master.read_text(encoding="utf-8"))
        for page, lines in PAGES.items():
            with self.subTest(page=page):
                self.check_page(page, lines, node, master_table)

    def check_page(self, page, lines, node, master_table):
        base = subprocess.check_output(["git", "show", f"{BASE}:{page}"], cwd=ROOT)
        raw = (ROOT / page).read_bytes()
        expected_links = [link.replace(b'href="https://kerrandcompanyholdings.com/">',
                                       b'href="https://kerrandcompanyholdings.com/" rel="nofollow noopener">')
                          for link in map(_current_dmg, LINKS.findall(base))]
        index, = [i for i, link in enumerate(expected_links) if b"/buy/bundle?" in link]
        bundle, mac, buy = expected_links[index:index + 3]
        bundle = bundle.replace(b'rel="nofollow">the bundle</a>',
                                b'rel="nofollow noopener">Get the bundle</a>')
        mac = mac.replace(b">Download free</a>", b">Download for Mac</a>")
        buy = buy.replace(b">Buy Pro</a>", b">Buy Outlier Pro</a>")
        if page == "pricing/index.html":
            suffix = current().hero or f", {current().once}"
            buy = buy.replace(b"</a>", f"<span data-pricing-buy-offer>{suffix}</span></a>".encode())
        url = live_installer_url(ROOT / RECORD)
        windows = [windows_button(page, url).encode("utf-8")] if url is not None else []
        expected_links[index:index + 3] = [buy, mac, *windows, bundle]
        if page == "download/index.html":
            # 2026-12-18: the after-download panel follows the box and carries one Buy link of its own (src=download-after).
            expected_links.insert(index + len(windows) + 3, re.sub(rb"src=[^\"&]*", b"src=download-after", buy))
            # CEO, 2026-12-22: the page had no contact email; its last FAQ answer gives it and links the help page.
            home, = [i for i, link in enumerate(expected_links) if "Back to outlier.host" in link.decode("utf-8")]
            expected_links[home:home] = [b'<a href="mailto:matt@outlier.host">matt@outlier.host</a>', b'<a href="/help/">help page</a>']
        if page == "pricing/index.html":
            # CEO GO for the new home page, 2026-12-27: refunds are asked for at support@outlier.host (an outside mail arrived there on 2026-12-08).
            refund, = [i for i, link in enumerate(expected_links) if b"subject=Refund%20request" in link]
            expected_links[refund] = b'<a href="mailto:support@outlier.host?subject=Refund%20request">support@outlier.host</a>'
            paid = " ".join(re.sub(r"<[^>]+>", "", (ROOT / page).read_text(encoding="utf-8")).split())
            self.assertIn("Refund window: 30 days, no questions asked. To get a refund, email support@outlier.host.", paid)
            terms, = [i for i, link in enumerate(expected_links) if b'href="/terms.html"' in link]
            expected_links.insert(terms + 1, b'<a href="/privacy.html">Read the privacy policy</a>')
            # CEO, 2026-12-22: the pricing footer's one company link is the partner programme.
            company, = [i for i, link in enumerate(expected_links) if b'href="https://kerrandcompanyholdings.com/"' in link]
            expected_links[company] = (b'<a href="https://kerrandcompanyholdings.com/affiliates/" rel="nofollow noopener">'
                                       b'Earn with us</a>')
        # CEO GO, 2026-12-29: one line under the Back link names the three pages a buyer choosing an app reads.
        back, = [i for i, link in enumerate(expected_links) if "Back to outlier.host" in link.decode("utf-8")]
        expected_links[back + 1:back + 1] = [
            b'<a href="/best/local-ai-for-mac/">apps to run AI models locally on a Mac</a>',
            b'<a href="/vs/lm-studio-alternative/">LM Studio alternatives for Mac</a>',
            b'<a href="/best/local-llm-mac-one-time/">local LLM apps for Mac you pay for once</a>']
        # CEO, 2026-12-22: every footer links the pricing and download pages, ahead of its other links.
        faq_link, = [i for i, link in enumerate(expected_links) if b'href="https://outlier.host/#faq">FAQ</a>' in link]
        expected_links[faq_link:faq_link] = [b'<a href="/pricing/">Pricing</a>', b'<a href="/download/">Download</a>']
        # 2026-12-29: the inner pages take the home page's look: one font and one sheet after the canonical link, and the white mark.
        after = [i for i, link in enumerate(expected_links) if b'rel="canonical"' in link][0] + 1
        expected_links[after:after] = [
            b'<link rel="preload" as="font" type="font/woff2" href="/fonts/hanken-grotesk-latin.woff2" crossorigin>',
            b'<link rel="stylesheet" href="/css/outlier-inner.css?v=%s">'
            % hashlib.sha256((ROOT / "css/outlier-inner.css").read_bytes()).hexdigest()[:8].encode(),
            # The top bar's sheet (css/topbar.css) follows it.
            b'<link rel="stylesheet" href="/css/topbar.css?v=%s" data-topbar>'
            % hashlib.sha256((ROOT / "css/topbar.css").read_bytes()).hexdigest()[:12].encode()]
        old_mark = b'src="https://outlier.host/logo.png" alt="" class="nav-logo" width="26" height="26"'
        new_mark = b'src="/brand/outlier-mark-white.svg" alt="" class="nav-logo" width="38" height="38"'
        self.assertEqual(sum(old_mark in link for link in expected_links), 1)
        expected_links = [link.replace(old_mark, new_mark) for link in expected_links]
        # RULES 112 (17 Dec 2026): a button may carry an aria-label naming its place on the page; the words and hrefs are what is pinned.
        named = [re.sub(rb' aria-label="[^"]*"', b"", link) for link in LINKS.findall(raw)]
        self.assertEqual(named, expected_links, "Links differ from the expected slots")
        expected_schema = JSON_LD.findall(base)
        old_date = b"2026-12-03" if page == "pricing/index.html" else b"2026-11-20"
        new_date = max(offer_date(), "2026-12-28").encode()  # 2026-12-28 (CEO): the page says how to turn memory on
        if page == "pricing/index.html":
            # CEO 2026-12-22: new title (the WebPage name).
            expected_schema[0] = expected_schema[0].replace(b'"name": "Outlier pricing"',
                b'"name": "Outlier price: local AI app for Mac and Windows, pay once"')
        expected_schema[0] = expected_schema[0].replace(old_date, new_date)
        if page == "pricing/index.html":
            webpage, faq = expected_schema
            suffix = b']}</script>'
            self.assertIn(b'"@type": "FAQPage"', faq)
            self.assertTrue(faq.endswith(suffix))
            faq = faq.replace(b"Outlier is $39 once and the bundle is $79 once. Nano and Lite stay free.",
                              FAQ.format(price=current().bundle).encode())
            expected_schema = [webpage, faq[:-len(suffix)] + TURKEY_FAQ_ENTRY + suffix]
        self.assertEqual(JSON_LD.findall(raw), expected_schema, "JSON-LD differs from the expected bytes")

        markup = raw.decode("utf-8")
        self.assertNotRegex(markup, STRIKE)
        self.assertEqual(markup.count(bundle_sale_script()), 1)
        self.assertNotIn("data-bundle-sale", markup)
        script = (ROOT / "js/offer-price.js").read_text()
        self.assertEqual(script, javascript())
        self.assertNotIn("innerHTML", script)
        page_table, = SALE_TABLE.findall((ROOT / "sale-bar.js").read_text())

        paragraphs = [p for p in PARAGRAPHS.findall(markup) if " data-bundle-price>" in p]
        self.assertEqual(len(paragraphs), len(lines))
        fragments = []
        for paragraph in paragraphs:
            match, = PRICE_SPAN.finditer(paragraph)
            price = match[1]
            self.assertEqual(price, current().bundle)
            before, after = paragraph[:match.start()], paragraph[match.end():]
            fragments.append([visible(before), price, visible(after)])

        result = subprocess.run(
            [node, "-e", HARNESS],
            input=json.dumps({
                "page": page, "script": script, "pageTable": page_table,
                "masterTable": master_table, "fragments": fragments, "times": list(TIMES),
            }),
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["pageTable"], site_rows(output["masterTable"]), "Sale schedule differs from the master")
        self.assertEqual(len(output["rendered"]), len(TIMES))
        for (time, price), sentences in zip(TIMES.items(), output["rendered"]):
            with self.subTest(time=time):
                for sentence in sentences:
                    self.assertNotRegex(sentence, BUNDLE_PUNCTUATION)
                    self.assertNotRegex(sentence, BANNED)
                self.assertEqual(sentences, [line.format(price=price) for line in lines])


if __name__ == "__main__":
    unittest.main(verbosity=2)
