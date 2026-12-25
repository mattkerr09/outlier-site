"""Check the thank-you offers against the sale schedule without a network."""

from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest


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
APPROVED_DISCOUNT = re.compile(r"(?<![\w.,])(?:50% off with code HOLIDAY|27% off with code NEWYEAR27)\b")
LIST_PRICES = ("$19 once.", "$39 once.")  # Crisp lists at $19 since 18 Dec 2026 (dodo-facts.json 1900, kit 3ee7715a10)
HOLIDAY_LINES = ("Holiday sale: 50% off with code HOLIDAY, applied at checkout. Ends December 24 at midnight Eastern.",) * 2
# Matthew, 2026-12-25T00:33Z: the New Year sale is 27% off, not 33% (ops launch/ORG/NEW-YEAR-27.md).
NEW_YEAR_LINES = ("New Year sale: 27% off with code NEWYEAR27, applied at checkout. Ends January 31 at midnight Eastern.",) * 2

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

    def test_only_the_27_line_tells_checkout_27(self):
        plain = [o["link"]["href"] for o in self.offers]
        for now, mark in ((None, ""), ("2026-12-24T12:00:00Z", ""), ("2026-12-25T05:00:00Z", "&sb=27"), ("2027-02-01T05:00:00Z", "")):
            with self.subTest(now=now):
                got = run_node(HARNESS, {"script": self.script, "offers": self.offers, "now": now, "hrefs": True})
                self.assertEqual(got, [h + mark for h in plain])

    def test_sales_match_master(self):
        sources = [self.script, MASTER.read_text(encoding="utf-8")]
        arrays = [re.search(r"\bvar SALES = (\[.*?\]);", source, re.S)[1] for source in sources]
        evaluator = """
const vm = require('node:vm');
const arrays = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(arrays.map(array => vm.runInNewContext(array))));
"""
        page, master = run_node(evaluator, arrays)
        self.assertEqual(page, master)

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
                    self.assertNotRegex(APPROVED_DISCOUNT.sub("", line, count=1), BANNED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
