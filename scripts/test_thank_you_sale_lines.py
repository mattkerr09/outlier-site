"""Check the thank-you offers against the sale schedule without a network."""

from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from kit_edge import site_rows


ROOT = Path(__file__).resolve().parents[1]
KIT_MASTER = Path.home() / "ops" / "kit" / "sale-bar" / "sale-bar.js"
MASTER = KIT_MASTER if KIT_MASTER.is_file() else ROOT / "sale-bar.js"
BASE = "7908c2e0b466fff67cd4aa5fe5587fc92cd8398f"

def _current_dmg(link):
    """2026-12-20: the base commit names the Mac installer of its day; the pin is the words and hrefs, so the version follows seo/_data/release.json."""
    import json as _json
    v = _json.loads((ROOT / "seo/_data/release.json").read_text(encoding="utf-8"))["version"].encode()
    return re.sub(rb"v1\.11\.\d+/Outlier-1\.11\.\d+-arm64\.dmg", b"v" + v + b"/Outlier-" + v + b"-arm64.dmg", link)


ANCHOR = re.compile(rb"<a\b[^>]*>.*?</a>", re.I | re.S)
BANNED = re.compile(
    r"%|\b(?:percent|save|saving|was|off|half|discount|regular\s+price|normally|"
    r"only\s+\d[\d,]*\s+left|hurry)\b|\.\s*\.",
    re.I,
)
LIST_PRICES = ("$29.99 once.", "$39 once.")
HOLIDAY_LINES = ("Holiday sale: Only $9.99 until December 24. Then $29.99.", "Holiday sale: Only $19.99 until December 24. Then $39.")
NEW_YEAR_LINES = ("New Year sale: Only $9.99 until January 31. Then $29.99.", "New Year sale: Only $19.99 until January 31. Then $39.")

HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const { script, offers, now, hrefs } = JSON.parse(fs.readFileSync(0, 'utf8'));
const owner = { hidden: true };
const plain = offers.map(({ price, link }) => ({
  hidden: false,
  querySelector(selector) {
    if (selector === '[data-pbox-regular]') return price;
    if (selector === 'a') return link;
    throw Error(`Unexpected selector ${selector}`);
  },
}));
class Clock extends Date {
  static now() { return Date.parse(now); }
}

(async () => {
  if (now !== null) {
    await vm.runInNewContext(script, {
      Date: Clock,
      window: { __outlierReturn: { status: 'succeeded', payment_id: 'pay_test' } },
      document: {
        querySelector(selector) {
          if (selector === '[data-owner-offer]') return owner;
          throw Error(`Unexpected selector ${selector}`);
        },
        querySelectorAll(selector) {
          if (selector === '.xsell > p:not([data-owner-offer])') return plain;
          throw Error(`Unexpected selector ${selector}`);
        },
      },
      setTimeout: () => 1,
      clearTimeout() {},
      fetch: async () => ({ status: 404 }),
    }, { filename: 'thank-you.html' });
  }
  if (!owner.hidden || plain.some(p => p.hidden)) throw Error('Expected both plain offers');
  const lines = offers.map(({ before, price, after }) => {
    return (before + price.textContent + after).replace(/\s+/g, ' ').trim();
  });
  process.stdout.write(JSON.stringify(hrefs ? offers.map(({ link }) => link.href) : lines));
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
"""


def run_node(program, payload):
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Node.js is required to test the thank-you sale lines")
    result = subprocess.run(
        [node, "-e", program], input=json.dumps(payload),
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def visible_text(markup):
    markup = re.sub(r"<span hidden>[^<]*</span>", "", markup)
    return unescape(re.sub(r"<[^>]+>", "", markup))


def parse_offer(paragraph):
    before, price, after = re.fullmatch(
        r"(.*?)<span data-pbox-regular>([^<]*)</span>(.*)", paragraph, re.S,
    ).groups()
    return {
        "before": visible_text(before),
        "price": {"textContent": unescape(price)},
        "after": visible_text(after),
        "link": {"href": unescape(re.search(r'href="([^"]+)"', after)[1])},
    }


class ThankYouSaleLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "thank-you.html").read_bytes()
        page = cls.page.decode("utf-8")
        cls.block = re.search(r'<div class="xsell"[^>]*>.*?</div>', page, re.S)[0]
        cls.offers = [parse_offer(p) for p in re.findall(r"<p>(.*?)</p>", cls.block, re.S)]
        cls.script, = [
            script for script in re.findall(r"<script>(.*?)</script>", page, re.S)
            if "/owner?payment_id=" in script
        ]

    def test_links_match_base(self):
        base = subprocess.check_output(["git", "show", f"{BASE}:thank-you.html"], cwd=ROOT)
        expected = [anchor.replace(b'rel="nofollow"', b'rel="nofollow noopener"')
                    if anchor.startswith(b'<a href="https://kerr-affiliate-hub.kerrco.workers.dev/') else anchor
                    for anchor in map(_current_dmg, ANCHOR.findall(base))]
        # CEO, 21 Dec 2026 (buying-path finding 6): a Windows buyer was offered only the Mac file, so the page now carries
        # both installers with matching names. Every other link still matches the base.
        expected = [a.replace(b">Download Outlier for Mac<", b">Download for Mac<") for a in expected]
        found = ANCHOR.findall(self.page)
        windows = [a for a in found if b"data-windows-download" in a]
        self.assertEqual(len(windows), 1)
        self.assertIn(b"?src=thank-you-windows&amp;to=", windows[0])
        self.assertEqual([a for a in found if a not in windows], expected)

    def test_no_link_carries_a_sale_mark(self):
        plain = [o["link"]["href"] for o in self.offers]
        for now in (None, "2026-12-24T12:00:00Z", "2026-12-25T05:00:00Z", "2027-02-01T05:00:00Z"):
            with self.subTest(now=now):
                got = run_node(HARNESS, {"script": self.script, "offers": self.offers, "now": now, "hrefs": True})
                self.assertEqual(got, plain)
                self.assertFalse([h for h in got if "sb=" in h])

    def test_the_typed_prices_match_the_sale_bar(self):
        kit = subprocess.check_output(["node", "-e", "const k = require('./sale-bar.js');"
                                       "console.log(JSON.stringify(['crisp', 'checkengine'].map(a => [k.FIXED[a], k.APPS[a][1]])))"], cwd=ROOT)
        said = re.search(r"var prices = (\[\[.*?\]\]);", self.script)[1].replace("'", '"')
        cents = [[round(float(p[1:]) * 100) for p in pair] for pair in json.loads(said)]
        self.assertEqual(cents, json.loads(kit))

    def test_sales_match_master(self):
        sources = [self.script, MASTER.read_text(encoding="utf-8")]
        arrays = [re.search(r"\bvar SALES = (\[.*?\]);", source, re.S)[1] for source in sources]
        evaluator = """
const vm = require('node:vm');
const arrays = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(arrays.map(array => vm.runInNewContext(array))));
"""
        page, master = run_node(evaluator, arrays)
        self.assertEqual(page, site_rows(master) if MASTER == KIT_MASTER else master)

    def test_offer_text(self):
        self.assertNotIn("innerHTML", self.script)
        self.assertNotRegex(self.block, r"(?i)<(?:s|del|strike)\b|line-through")
        self.assertNotRegex(visible_text(self.block), BANNED)
        for now, offers in (
            (None, LIST_PRICES),
            ("2026-12-06T08:16:43Z", LIST_PRICES),
            ("2026-12-06T08:16:43.999Z", LIST_PRICES),
            ("2026-12-06T08:16:44Z", HOLIDAY_LINES),
            ("2026-12-06T09:00:00Z", HOLIDAY_LINES),
            ("2026-12-25T04:59:58.999Z", HOLIDAY_LINES),
            # Matthew via CEO, 21 Dec 2026: the New Year sale starts the moment Holiday ends, 2026-12-25T05:00:00Z (kit 2d50ac92ff).
            # Each sale ends when Dodo stops taking its code (kit PORT-2026-12-16-last-second.md, 20 Dec update).
            ("2026-12-25T04:59:59Z", LIST_PRICES),
            ("2026-12-25T05:00:00Z", NEW_YEAR_LINES),
            ("2027-02-01T04:59:58.999Z", NEW_YEAR_LINES),
            ("2027-02-01T04:59:59Z", LIST_PRICES),
            ("2027-02-01T05:00:00Z", LIST_PRICES),
            ("2027-02-01T08:00:00Z", LIST_PRICES),
        ):
            with self.subTest(now=now):
                lines = run_node(HARNESS, {"script": self.script, "offers": self.offers, "now": now})
                self.assertEqual(lines, [
                    f"Crisp Video: restores and upscales old video to 4K on your own Mac or PC. {offers[0]} Get Crisp",
                    "Check Engine SEO: audits your whole website on your own computer and tells you what to fix first."
                    f" {offers[1]} Get Check Engine",
                ])
                for line in lines:
                    self.assertNotRegex(line, BANNED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
