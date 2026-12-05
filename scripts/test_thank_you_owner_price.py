"""Run the thank-you cross-sell script without a browser or network."""

import json
from pathlib import Path
import re
import subprocess

import pytest


PAGE = Path(__file__).resolve().parents[1] / "thank-you.html"
NODE = Path("/opt/homebrew/bin/node")
HUB = "https://kerr-affiliate-hub.kerrco.workers.dev"
CRISP_PRICE = "$19 once through January 31. Then $29."
CODE = "OWNABCDEFGHJ"

HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const { page, options } = JSON.parse(fs.readFileSync(0, 'utf8'));
process.env.TZ = 'America/Los_Angeles';

class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.textContent = '';
    this.hidden = false;
  }
  appendChild(child) {
    this.children.push(child);
  }
}

function find(element, tag) {
  if (element.tag === tag) return [element];
  return element.children.flatMap(child => find(child, tag));
}

function text(element) {
  if (element.tag === 'br') return '\n';
  return element.textContent + element.children.map(text).join('');
}

const owner = new Element('p');
owner.hidden = page.ownerHidden;
const prices = page.prices.map(value => Object.assign(new Element('span'), { textContent: value }));
const stop = new Element('span');
stop.hidden = page.stopHidden;
prices[0].nextElementSibling = stop;
const plain = prices.map(price => Object.assign(new Element('p'), {
  querySelector(selector) {
    if (selector === '[data-pbox-regular]') return price;
    throw Error(`Unexpected selector ${selector}`);
  },
}));

let timer, delay;
let aborted = false;
const requests = [];
function answer(value, stage) {
  if (options.timeout !== stage) return Promise.resolve(value);
  return new Promise(resolve => setImmediate(() => {
    timer();
    resolve(value);
  }));
}

class Clock extends Date {
  static now() { return Date.parse(options.now); }
}

const context = {
  Date: Clock,
  AbortController: options.abortController ? AbortController : undefined,
  window: { __outlierReturn: options.returnData },
  document: {
    querySelector(selector) {
      if (selector === '[data-owner-offer]') return owner;
      throw Error(`Unexpected selector ${selector}`);
    },
    querySelectorAll(selector) {
      if (selector === '.xsell > p:not([data-owner-offer])') return plain;
      throw Error(`Unexpected selector ${selector}`);
    },
    createElement: tag => new Element(tag),
  },
  setTimeout(callback, duration) {
    timer = callback;
    delay = duration;
    return 1;
  },
  clearTimeout() { timer = undefined; },
  fetch(url, { credentials, signal }) {
    requests.push({ url, credentials });
    signal?.addEventListener('abort', () => { aborted = true; });
    if (options.fetchError) throw Error('Network failure');
    return answer({
      status: options.status,
      json() {
        if (options.badJson) return Promise.reject(new SyntaxError('Invalid JSON'));
        return answer(options.body, 'json');
      },
    }, 'fetch');
  },
};

(async () => {
  await vm.runInNewContext(page.script, context, { filename: 'thank-you.html' });
  process.stdout.write(JSON.stringify({
    ownerHidden: owner.hidden,
    plainHidden: plain.map(p => p.hidden),
    prices: prices.map(text),
    stopHidden: stop.hidden,
    lines: text(owner).split('\n'),
    links: find(owner, 'a').map(a => [a.textContent, a.href, a.rel]),
    codes: find(owner, 'code').map(text),
    requests,
    delay,
    aborted,
    timerCleared: timer === undefined,
  }));
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
"""


@pytest.fixture(scope="module")
def page():
    raw = PAGE.read_text(encoding="utf-8")
    crisp, docket = re.findall(r'<p><strong>(?:Crisp Video|Check Engine SEO)</strong>.*?</p>', raw, re.S)
    scripts = [s for s in re.findall(r'<script\b[^>]*>(.*?)</script>', raw, re.S) if '/owner?payment_id=' in s]
    assert len(scripts) == 1
    return {
        "script": scripts[0],
        "prices": [re.search(r'<span data-pbox-regular>([^<]*)</span>', line)[1] for line in (crisp, docket)],
        "ownerHidden": '<p data-owner-offer hidden></p>' in raw,
        "stopHidden": '</span><span hidden>.</span>' in crisp,
    }


def offer(app, name, price):
    return {
        "app": app,
        "name": name,
        "price_usd": price,
        "buy_url": f"{HUB}/owner/go?payment_id=pay_test&app={app}",
    }


def run_page(page, *, code=CODE, expires="2027-02-03", offers=None, **options):
    if not NODE.exists():
        pytest.skip(f"Node is missing at {NODE}")
    body = {
        "code": code,
        "expires": expires,
        "offers": [offer("crisp", "Crisp", 14.25), offer("docket", "Check Engine SEO", 29.25)] if offers is None else offers,
    }
    config = {
        "returnData": {"status": "succeeded", "payment_id": "pay_test"},
        "now": "2027-02-01T07:59:59Z",
        "status": 200,
        "abortController": True,
        "body": body,
        **options,
    }
    result = subprocess.run([str(NODE), "-e", HARNESS], input=json.dumps({"page": page, "options": config}),
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def assert_plain(result):
    assert result["ownerHidden"] is True
    assert result["plainHidden"] == [False, False]
    assert result["lines"] == [""]


def test_static_prices_and_safe_rendering(page):
    assert page["prices"] == [CRISP_PRICE, "$39 once"]
    assert page["ownerHidden"] and page["stopHidden"]
    assert re.search(r'Date\.UTC\(2027,\s*1,\s*1,\s*8\b|2027-02-01T08:00:00Z', page["script"])
    assert "innerHTML" not in page["script"]


def test_owner_prices_replace_plain_prices(page):
    result = run_page(page, returnData={"status": "succeeded", "payment_id": "pay_test&app=docket"})
    assert result["ownerHidden"] is False
    assert result["plainHidden"] == [True, True]
    assert result["lines"] == [
        "Owner price, for you only:",
        "Crisp: $14.25 once. Get Crisp",
        "Check Engine SEO: $29.25 once. Get Check Engine SEO",
        f"Works once, until February 3, 2027. If the checkout asks for a code, paste {CODE}.",
    ]
    assert result["links"] == [
        ["Get Crisp", f"{HUB}/owner/go?payment_id=pay_test&app=crisp", "nofollow"],
        ["Get Check Engine SEO", f"{HUB}/owner/go?payment_id=pay_test&app=docket", "nofollow"],
    ]
    assert result["codes"] == [CODE]
    assert result["requests"] == [{"url": f"{HUB}/owner?payment_id=pay_test%26app%3Ddocket", "credentials": "omit"}]
    assert result["timerCleared"]
    rendered = "\n".join(result["lines"]).lower()
    assert all(word not in rendered for word in ("% off", " off", "was ", "save", "discount", "deal", "%"))


def test_null_and_whole_prices(page):
    result = run_page(page, offers=[offer("crisp", "Crisp", None), offer("docket", "Check Engine SEO", 15)])
    assert result["lines"][1:3] == ["Crisp Get Crisp", "Check Engine SEO: $15 once. Get Check Engine SEO"]


def test_single_offer_replaces_both_plain_prices(page):
    result = run_page(page, offers=[offer("crisp", "Crisp", 14.5)])
    assert result["ownerHidden"] is False
    assert result["plainHidden"] == [True, True]
    assert result["lines"][1:-1] == ["Crisp: $14.50 once. Get Crisp"]


@pytest.mark.parametrize("options", [
    pytest.param({"status": 404, "body": {"error": "not found"}}, id="404"),
    pytest.param({"status": 503}, id="503"),
    pytest.param({"status": 201}, id="not-200"),
    pytest.param({"fetchError": True}, id="thrown-fetch"),
    pytest.param({"badJson": True}, id="bad-json"),
    pytest.param({"code": "ownabc"}, id="bad-code"),
    pytest.param({"expires": "2027-2-03"}, id="bad-date-format"),
    pytest.param({"expires": "2027-02-30"}, id="bad-calendar-date"),
    pytest.param({"offers": []}, id="no-offers"),
    pytest.param({"offers": [offer("crisp", "Crisp", 15)] * 3}, id="too-many-offers"),
    pytest.param({"offers": [offer("crisp", "Crisp", 15)] * 2}, id="duplicate-app"),
    pytest.param({"offers": [offer("outlier", "Outlier", 15)]}, id="outlier-app"),
    pytest.param({"offers": [offer("crisp", "Crisp 25% off", 15)]}, id="comparison-in-name"),
    pytest.param({"offers": [offer("crisp", "Crisp", "15")]}, id="string-price"),
    pytest.param({"offers": [offer("crisp", "Crisp", 0.99)]}, id="price-too-low"),
    pytest.param({"offers": [offer("crisp", "Crisp", 1000.01)]}, id="price-too-high"),
    pytest.param({"offers": [dict(offer("crisp", "Crisp", 15), buy_url="https://example.org/owner/go?app=crisp")]}, id="other-host"),
    pytest.param({"offers": [dict(offer("crisp", "Crisp", 15), buy_url="javascript:void(0)")]}, id="javascript-url"),
])
def test_invalid_owner_answer_leaves_plain_prices(page, options):
    result = run_page(page, **options)
    assert_plain(result)
    assert result["timerCleared"]


@pytest.mark.parametrize("abort_controller", [True, False])
@pytest.mark.parametrize("stage", ["fetch", "json"])
def test_owner_timeout_ignores_late_answer(page, abort_controller, stage):
    result = run_page(page, abortController=abort_controller, timeout=stage)
    assert_plain(result)
    assert result["delay"] == 4000
    assert result["aborted"] is abort_controller
    assert result["timerCleared"]


@pytest.mark.parametrize("return_data", [
    {"status": "failed", "payment_id": "pay_test"},
    {"status": "succeeded"},
])
def test_owner_request_needs_succeeded_payment(page, return_data):
    result = run_page(page, returnData=return_data)
    assert result["requests"] == []
    assert_plain(result)


@pytest.mark.parametrize("now,price,stop_hidden", [
    ("2027-02-01T07:59:59Z", CRISP_PRICE, True),
    ("2027-02-01T08:00:00Z", "$29 once", False),
])
def test_crisp_switches_at_pacific_midnight(page, now, price, stop_hidden):
    result = run_page(page, now=now, status=404)
    assert_plain(result)
    assert result["prices"] == [price, "$39 once"]
    assert result["stopHidden"] is stop_hidden
