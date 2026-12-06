#!/usr/bin/env python3
"""Check the bundle copy on both pages without a browser or network."""
from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASE = "7908c2e0b466fff67cd4aa5fe5587fc92cd8398f"
MASTER = Path("/Users/matthewkerr/ops/kit/sale-bar/sale-bar.js")
PAGES = {"pricing/index.html": 2, "download/index.html": 1}
REGULAR = "$79 once"
HOLIDAY = "$48.50 once with code HOLIDAY, applied at checkout until December 31 at midnight Eastern"
NEWYEAR = "$64.99 once with code NEWYEAR, applied at checkout until January 31 at midnight Eastern"
TIMES = {
    "2026-12-06T08:16:43Z": REGULAR,
    "2026-12-06T08:16:44Z": HOLIDAY,
    "2026-12-06T09:00:00Z": HOLIDAY,
    "2027-01-01T04:59:59Z": HOLIDAY,
    "2027-01-01T05:00:00Z": NEWYEAR,
    "2027-02-01T04:59:59Z": NEWYEAR,
    "2027-02-01T05:00:00Z": REGULAR,
}
LINKS = re.compile(rb"<a(?=[\s>])[^>]*>.*?</a>|<link(?=[\s/>])[^>]*>", re.I | re.S)
JSON_LD = re.compile(rb'<script type="application/ld\+json">.*?</script>', re.S)
PARAGRAPHS = re.compile(r"<p\b[^>]*>.*?</p>", re.S)
PRICE_SPAN = re.compile(r"<span data-pbox-regular>([^<]*)</span>")
SALE_TABLE = re.compile(r"\bvar SALES\s*=\s*(\[.*?\]);", re.S)
BANNED_COPY = re.compile(
    r"%|\.\.|\b(?:percent|save|saving|was|off|half|discount|regular price|normally|only \w+ left|hurry)\b",
    re.I,
)
STRIKE = re.compile(r"</?(?:s|del)(?=[\s/>])|line-through", re.I)

HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const { page, script, pageTable, masterTable, fragments, times } = JSON.parse(fs.readFileSync(0, 'utf8'));

function readTable(table) {
  return vm.runInNewContext(table).map(({ code, bp, starts, ends, endsText }) =>
    ({ code, bp, starts, ends, endsText }));
}

const rendered = times.map(time => {
  const prices = fragments.map(([, price]) => ({ textContent: price }));
  class Clock extends Date {
    static now() { return Date.parse(time); }
  }
  const document = {
    querySelectorAll(selector) {
      if (selector === '[data-bundle-price] [data-pbox-regular]') return prices;
      throw Error('Unexpected selector ' + selector);
    },
  };
  vm.runInNewContext(script, { Date: Clock, document }, { filename: page });
  return fragments.map(([before, , after], i) => before + prices[i].textContent + after);
});

process.stdout.write(JSON.stringify({
  pageTable: readTable(pageTable),
  masterTable: readTable(masterTable),
  rendered,
}));
"""


def visible(markup):
    return unescape(re.sub(r"<[^>]+>", "", markup))


class BundleSalePrice(unittest.TestCase):
    def test_bundle_prices(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required to test the bundle sale price")
        master_table, = SALE_TABLE.findall(MASTER.read_text(encoding="utf-8"))
        for page, count in PAGES.items():
            with self.subTest(page=page):
                self.check_page(page, count, node, master_table)

    def check_page(self, page, count, node, master_table):
        base = subprocess.check_output(["git", "show", f"{BASE}:{page}"], cwd=ROOT)
        raw = (ROOT / page).read_bytes()
        self.assertEqual(LINKS.findall(raw), LINKS.findall(base), "Links differ from the base commit")
        self.assertEqual(JSON_LD.findall(raw), JSON_LD.findall(base), "JSON-LD differs from the base commit")

        markup = raw.decode("utf-8")
        self.assertNotRegex(markup, STRIKE)
        script, = re.findall(r"<script data-bundle-sale>(.*?)</script>", markup, re.S)
        self.assertNotIn("innerHTML", script)
        page_table, = SALE_TABLE.findall(script)

        original = [
            p for p in PARAGRAPHS.findall(base.decode("utf-8")) if REGULAR in visible(p)
        ]
        paragraphs = [p for p in PARAGRAPHS.findall(markup) if " data-bundle-price>" in p]
        self.assertEqual(len(original), count)
        self.assertEqual(len(paragraphs), count)
        fragments = []
        for paragraph, old in zip(paragraphs, original):
            match, = PRICE_SPAN.finditer(paragraph)
            self.assertEqual(match[1], REGULAR)
            unmarked = paragraph.replace(" data-bundle-price>", ">", 1)
            if not PRICE_SPAN.search(old):
                unmarked = PRICE_SPAN.sub(r"\1", unmarked)
            self.assertEqual(unmarked, old, "Bundle paragraph has edits beyond marking the price")
            fragments.append([visible(paragraph[:match.start()]), match[1], visible(paragraph[match.end():])])
            self.assertNotRegex(visible(paragraph), BANNED_COPY)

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
                    self.assertNotRegex(sentence, BANNED_COPY)


if __name__ == "__main__":
    unittest.main(verbosity=2)
