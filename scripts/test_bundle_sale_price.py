#!/usr/bin/env python3
"""Check the bundle copy on both pages without a browser or network."""
from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from windows_switch import RECORD, live_installer_url, windows_button


ROOT = Path(__file__).resolve().parents[1]
BASE = "406e5d06b85d814333b73ceb61f883f3c606b1b7"
KIT_MASTER = Path("/Users/matthewkerr/ops/kit/sale-bar/sale-bar.js")
PAGES = {"pricing/index.html": 2, "download/index.html": 1}
REGULAR = "$79 once"
HOLIDAY = "50% off with code HOLIDAY, applied at checkout until December 31 at midnight Eastern"
NEWYEAR = "33% off with code NEWYEAR, applied at checkout until January 31 at midnight Eastern"
TIMES = {
    "2026-12-06T08:16:43Z": REGULAR,
    "2026-12-06T08:16:44Z": HOLIDAY,
    "2026-12-06T09:00:00Z": HOLIDAY,
    "2027-01-01T04:59:59Z": HOLIDAY,
    "2027-01-01T04:59:59.001Z": REGULAR,
    "2027-01-01T05:00:00Z": NEWYEAR,
    "2027-02-01T04:59:59Z": NEWYEAR,
    "2027-02-01T04:59:59.001Z": REGULAR,
    "2027-02-01T05:00:00Z": REGULAR,
}
LINKS = re.compile(rb"<a(?=[\s>])[^>]*>.*?</a>|<link(?=[\s/>])[^>]*>", re.I | re.S)
JSON_LD = re.compile(rb'<script type="application/ld\+json">.*?</script>', re.S)
TURKEY_FAQ_ENTRY = (
    b', {"@type": "Question", "name": "Can I pay from Turkey?", "acceptedAnswer": {"@type": "Answer", '
    b'"text": "Paying from Turkey? Use a Visa or Mastercard with international online purchases turned on."}}'
)
PARAGRAPHS = re.compile(r"<p\b[^>]*>.*?</p>", re.S)
PRICE_SPAN = re.compile(r"<span( data-pbox-regular)? data-bundle-price>([^<]*)</span>")
SALE_TABLE = re.compile(r"\bvar SALES\s*=\s*(\[.*?\]);", re.S)
BANNED = re.compile(
    r"%|\.\s*\.|\b(?:percent|save|saving|was|off|half|discount|regular\s+price|normally|"
    r"only\s+\w+\s+left|hurry)\b",
    re.I,
)
APPROVED_DISCOUNT = re.compile(r"(?<![\w.,])(?:50% off with code HOLIDAY|33% off with code NEWYEAR)\b")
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
      throw Error('Unexpected selector ' + selector);
    },
  };
  vm.runInNewContext(script, { Date: Clock, document }, { filename: page });
  return fragments.map(([before, , after], i) => before + prices[i].textContent + after);
});

process.stdout.write(JSON.stringify({
  pageTable: vm.runInNewContext(pageTable),
  masterTable: vm.runInNewContext(masterTable),
  rendered,
}));
"""


def visible(markup):
    return unescape(re.sub(r"<[^>]+>", "", markup))


class BundleSalePrice(unittest.TestCase):
    def test_bundle_prices(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required to test the bundle sale price")
        master = KIT_MASTER if KIT_MASTER.is_file() else ROOT / "sale-bar.js"
        master_table, = SALE_TABLE.findall(master.read_text(encoding="utf-8"))
        for page, count in PAGES.items():
            with self.subTest(page=page):
                self.check_page(page, count, node, master_table)

    def check_page(self, page, count, node, master_table):
        base = subprocess.check_output(["git", "show", f"{BASE}:{page}"], cwd=ROOT)
        raw = (ROOT / page).read_bytes()
        expected_links = LINKS.findall(base)
        url = live_installer_url(ROOT / RECORD)
        if url is not None:
            index, = [i for i, link in enumerate(expected_links) if b'class="pbox-dl"' in link]
            mac = expected_links[index].replace(b">Download free</a>", b">Download for Mac</a>")
            expected_links[index:index + 1] = [mac, windows_button(page, url).encode("utf-8")]
        self.assertEqual(LINKS.findall(raw), expected_links, "Links differ from the expected slots")
        expected_schema = JSON_LD.findall(base)
        if page == "pricing/index.html":
            webpage, faq = expected_schema
            suffix = b']}</script>'
            self.assertIn(b'"@type": "FAQPage"', faq)
            self.assertTrue(faq.endswith(suffix))
            expected_schema = [webpage, faq[:-len(suffix)] + TURKEY_FAQ_ENTRY + suffix]
        self.assertEqual(JSON_LD.findall(raw), expected_schema, "JSON-LD differs from the expected bytes")

        markup = raw.decode("utf-8")
        self.assertNotRegex(markup, STRIKE)
        script, = re.findall(r"<script data-bundle-sale>(.*?)</script>", markup, re.S)
        self.assertNotIn("innerHTML", script)
        page_table, = SALE_TABLE.findall(script)

        original = [p for p in PARAGRAPHS.findall(base.decode("utf-8")) if REGULAR in visible(p)]
        paragraphs = [p for p in PARAGRAPHS.findall(markup) if " data-bundle-price>" in p]
        self.assertEqual(len(original), count)
        self.assertEqual(len(paragraphs), count)
        fragments = []
        for paragraph, old in zip(paragraphs, original):
            match, = PRICE_SPAN.finditer(paragraph)
            attrs, price = match.groups()
            self.assertEqual(price, REGULAR)
            before, after = paragraph[:match.start()], paragraph[match.end():]
            unmarked = f"<span{attrs}>{price}</span>" if attrs else price
            self.assertEqual(before + unmarked + after, old, "Bundle paragraph changed beyond marking the price")
            self.assertNotRegex(visible(paragraph), BANNED)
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
        self.assertEqual(output["pageTable"], output["masterTable"], "Sale schedule differs from the master")
        self.assertEqual(len(output["rendered"]), len(TIMES))
        for (time, price), sentences in zip(TIMES.items(), output["rendered"]):
            with self.subTest(time=time):
                self.assertEqual(sentences, [visible(p).replace(REGULAR, price) for p in original])
                for sentence in sentences:
                    self.assertNotRegex(APPROVED_DISCOUNT.sub("", sentence, count=1), BANNED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
