"""Exercise the real checkout return scripts offline, including the purchase event."""

from itertools import product
import json
from pathlib import Path
import subprocess
import unittest


PAGE = Path(__file__).resolve().parents[1] / "thank-you.html"
KEY = "TEST-KEY"
HARNESS = r"""
const vm = require('node:vm');
const {page, query} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const scripts = [...page.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const body = page.split('<body>')[1].replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, '');
const text = html => html.replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim();

// Keep the actual HTML for the lead and offers so the link check sees both
// static links and those added by the return script.
function element(attribute) {
  const [markup, , content] = body.match(
    new RegExp('<(\\w+) [^>]*' + attribute + '[^>]*>([\\s\\S]*?)</\\1>'));
  return {
    markup, innerHTML: content, hidden: /\bhidden\b/.test(markup.split('>')[0]),
    set textContent(value) { this.innerHTML = value; },
    get textContent() { return text(this.innerHTML); },
    addEventListener() {},
  };
}
const ids = {};
for (const id of ['ty-h', 'ty-lead', 'licence-box', 'licence-key', 'licence-copy', 'step-receipt']) {
  ids[id] = element('id="' + id + '"');
}
const offers = element('class="xsell"');
const owner = element('data-owner-offer');
const plain = [0, 1].map(() => ({querySelector: () => ({})}));
const events = [], requests = [], stored = new Map();
const context = vm.createContext({
  URLSearchParams, location: {search: '?' + new URLSearchParams(query), pathname: '/thank-you.html', hash: ''},
  history: {replaceState() {}},
  document: {
    getElementById: id => ids[id],
    querySelector: selector => ({'.xsell': offers, '[data-owner-offer]': owner})[selector],
    querySelectorAll: selector => selector === '.xsell > p:not([data-owner-offer])' ? plain : [],
    createElement: () => ({}), head: {appendChild() {}},
  },
  sessionStorage: {getItem: k => stored.get(k), setItem: (k, v) => stored.set(k, v)},
  plausible: event => events.push(event),
  setTimeout: () => 1, clearTimeout() {},
  fetch(url) { requests.push(url); return Promise.resolve({ok: false, status: 404}); },
});
context.window = context;
(async () => {
  for (const script of scripts) await vm.runInContext(script, context);
  const lead = ids['ty-lead'];
  const visible = body.replace(lead.markup, lead.innerHTML)
                      .replace(offers.markup, offers.hidden ? '' : offers.innerHTML);
  const links = [...visible.matchAll(/<a\b[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/gi)];
  process.stdout.write(JSON.stringify({
    heading: ids['ty-h'].textContent, message: lead.textContent, html: lead.innerHTML,
    offersHidden: offers.hidden, keyHidden: ids['licence-box'].hidden, key: ids['licence-key'].textContent,
    pay: links.filter(([, href, label]) => /pricing|checkout|\/buy\//i.test(href) || /\bbuy\b/i.test(text(label)))
              .map(m => m[1]),
    purchases: events.filter(e => e === 'Purchase').length, requests, stored: stored.size,
  }));
})();
"""


def render(status, key=KEY):
    query = {}
    if status is not None:
        query["payment_id"] = "pay_test"
        query["status"] = status
    if key:
        query["license_key"] = key
    result = subprocess.run(
        ["node", "-e", HARNESS], capture_output=True, text=True, timeout=10,
        input=json.dumps({"page": PAGE.read_text(encoding="utf-8"), "query": query}),
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


class ThankYouPayment(unittest.TestCase):
    def assert_no_key_or_purchase(self, page):
        self.assertTrue(page["keyHidden"])
        self.assertEqual(page["key"], "")
        self.assertEqual(page["purchases"], 0)
        self.assertEqual(page["stored"], 0)
        self.assertEqual(page["requests"], [])

    def test_pending(self):
        statuses = ("processing", "requires_customer_action", "requires_merchant_action",
                    "requires_confirmation", "requires_capture", "partially_captured",
                    "partially_captured_and_capturable", "future_status", "PrOcEsSiNg")
        for status, key in product(statuses, (None, KEY)):
            with self.subTest(status=status, has_key=bool(key)):
                page = render(status, key)
                self.assertEqual(page["heading"], "Your payment is not finished yet")
                self.assertEqual(page["message"], "Please don't pay again now. If your payment goes through, "
                                 "your license key comes by email. Nothing after a day, or your bank shows "
                                 "a charge? Email matt@outlier.host and I will sort it out.")
                self.assertEqual(page["pay"], [])
                self.assertTrue(page["offersHidden"])
                self.assert_no_key_or_purchase(page)

    def test_retry(self):
        for status in ("failed", "cancelled", "canceled", "requires_payment_method", "FaIlEd"):
            with self.subTest(status=status):
                page = render(status)
                self.assertEqual(page["heading"], "Your payment did not go through")
                self.assertEqual(page["html"], 'Nothing was charged. You can <a href="/#pricing">try again '
                                 'from the pricing page</a>, or email <a href="mailto:matt@outlier.host">'
                                 'matt@outlier.host</a> and I will sort it out.')
                self.assertIn("/#pricing", page["pay"])
                self.assertFalse(page["offersHidden"])
                self.assert_no_key_or_purchase(page)

    def test_success_and_key_only(self):
        for status, key in (("succeeded", KEY), ("SuCcEeDeD", None), (None, KEY)):
            with self.subTest(status=status):
                page = render(status, key)
                self.assertEqual(page["heading"], "Thank you \u2014 you own it.")
                self.assertEqual(page["keyHidden"], not key)
                self.assertEqual(page["key"], key or "")
                self.assertEqual(page["purchases"], int(status is not None))
                self.assertEqual(len(page["requests"]), 2 if status else 0)
                self.assertNotIn("/#pricing", page["pay"])
                self.assertFalse(page["offersHidden"])

    def test_no_status_or_key(self):
        page = render(None, None)
        self.assertEqual(page["heading"], "Get Outlier running")
        self.assert_no_key_or_purchase(page)


if __name__ == "__main__":
    unittest.main(verbosity=2)
