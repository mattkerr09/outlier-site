"""Count sale DOM writes with the real shop scripts and a fixed clock in Node."""

from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
HARNESS = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const sale = ', only $16.99 until January 31';
const end = Date.parse('2027-02-01T04:59:59Z');
let now = Date.parse('2026-12-27T12:00:00Z');
let tick;
const writes = [];
const storage = new Map();

class Clock extends Date {
  static now() { return now; }
}

class Element {
  constructor(name, text = '', hidden = false) {
    this.name = name;
    this.text = text;
    this.isHidden = hidden;
    this.children = [];
    this.attrs = new Map();
    this.listeners = new Map();
    this.style = new Proxy({}, {
      get: (styles, key) => styles[key] ?? '',
      set: (styles, key, value) => {
        this.write('style.' + key);
        styles[key] = value;
        return true;
      },
    });
  }

  write(prop) { writes.push(this.name + '.' + prop); }
  get textContent() { return this.children.length ? this.children.map(n => n.textContent).join('') : this.text; }
  set textContent(value) { this.write('textContent'); this.children = []; this.text = value; }
  get data() { return this.text; }
  get hidden() { return this.isHidden; }
  set hidden(value) { this.write('hidden'); this.isHidden = value; }
  get className() { return this.classes || ''; }
  set className(value) { this.write('className'); this.classes = value; }
  get firstChild() { return this.children[0] || null; }
  getAttribute(name) { return this.attrs.get(name) ?? null; }
  setAttribute(name, value) { this.write(name); this.attrs.set(name, value); }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  querySelector(selector) { return this.children.find(n => '.' + n.className === selector) || null; }
  appendChild(child) { this.insertBefore(child, null); }
  append(...children) { children.forEach(child => this.appendChild(child)); }
  prepend(child) { this.insertBefore(child, this.firstChild); }
  insertBefore(child, before) {
    this.write('insert');
    this.children.splice(before ? this.children.indexOf(before) : this.children.length, 0, child);
    child.parentNode = this;
  }
  removeChild(child) {
    this.write('remove');
    this.children.splice(this.children.indexOf(child), 1);
    child.parentNode = null;
  }
  remove() { this.parentNode?.removeChild(this); }
}

const buy = new Element('Buy offer', '', true);
buy.tagName = 'SPAN';
const offer = new Element('Other offer', '', true);
offer.tagName = 'SPAN';
const next = new Element('Next-price line', '', true);
next.tagName = 'P';
const regular = new Element('Regular-price bar');
const lifetime = new Element('Lifetime Buy');
const price = new Element('Lifetime Buy text', 'Buy Outlier Lifetime Licence: $39');
lifetime.appendChild(price);
const bundle = new Element('Bundle price');
const root = new Element('Root');
const classes = new Set();
root.classList = {
  contains: name => classes.has(name),
  toggle(name, force) {
    root.write(name);
    if (force) classes.add(name);
    else classes.delete(name);
  },
};
const body = new Element('Body');
const banner = () => body.children.find(n => n.className === 'kc-sale');
const selectors = new Map([
  ['[data-sale-bar]', [regular]],
  ['[data-sale-then]', []],
  ['[data-sale-offer]', [buy, offer]],
  ['[data-sale-offer],[data-hero-sale]', [buy, offer, next]],
  ['[data-pbox-regular]:not([data-bundle-price]),[data-lt-price],[data-lt-btn],[data-pro]', [lifetime]],
  ['[data-bundle-price]', [bundle]],
  ['meta[content*="$"],script[type="application/ld+json"]', []],
]);
const document = {
  body,
  documentElement: root,
  readyState: 'complete',
  currentScript: { getAttribute: () => 'outlier' },
  querySelector: selector => selector === 'body > .kc-sale:not(.kc-sale-preview)'
    ? banner() : document.querySelectorAll(selector)[0] || null,
  querySelectorAll(selector) {
    if (selector === 'body>.kc-sale') return body.children.filter(n => n.className.startsWith('kc-sale'));
    assert.ok(selectors.has(selector), selector);
    return selectors.get(selector);
  },
  createElement: tag => new Element(tag),
  addEventListener() {},
  outlierShowSale: () => now < end,
  outlierSaleCode: () => 'NEWYEAR27',
};
const sessionStorage = {
  getItem: key => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value),
};
const context = vm.createContext({
  Date: Clock, document, sessionStorage,
  setInterval(callback, period) { assert.equal(period, 30000); tick = callback; return 1; },
  clearInterval(id) { assert.equal(id, 1); tick = undefined; },
  setTimeout() {}, clearTimeout() {}, addEventListener() {},
  MutationObserver: class { observe() {} },
});
context.window = context;
function load(file) {
  vm.runInContext(fs.readFileSync(file, 'utf8'), context, { filename: file });
}

const tests = {
  home() {
    const bar = new Element('year-sale', '', true);
    document.getElementById = id => id === 'year-sale' ? bar : null;
    document.createTextNode = text => new Element('text', text);
    bar.querySelector = tag => bar.firstChild.children.find(n => n.name === tag);
    selectors.set('.hero .offer.once', []);
    now = end - 1;
    load('js/year-sale.js');
    load('js/offer-price.js');
    assert.equal(bar.hidden, false);
    assert.ok(bar.textContent.includes('Only $16.99 until January 31. Then $39.'));
    // A suspended tab can refresh its price before its independent countdown timer runs.
    now = Date.parse('2027-02-01T05:00:00Z');
    document.refreshOffer();
    assert.equal(price.textContent, 'Buy Outlier Lifetime Licence: $39');
    assert.equal(next.hidden, true);
    assert.equal(bar.hidden, true, bar.textContent);
  },
  dismissed() {
    load('sale-bar.js');
    assert.equal(buy.textContent, sale);
    assert.equal(buy.hidden, false);
    banner().children.find(n => n.getAttribute('aria-label') === 'Hide the sale bar').listeners.get('click')();
    assert.equal(sessionStorage.getItem('kc-sale-hidden-New Year sale $16.99'), '1');
    assert.equal(body.children.length, 0);

    writes.length = 0;
    now += 30000;
    tick();
    assert.deepEqual(writes.filter(write => write.startsWith('Buy offer.')), [], 'Buy was rewritten');
    assert.deepEqual(writes, [], 'The same dismissed offer should make zero DOM writes');
    assert.equal(body.children.length, 0);
  },
  countdown() {
    now = Date.parse('2027-02-01T04:55:05Z');
    load('sale-bar.js');
    const bar = banner();
    const countdown = bar.querySelector('.kc-sale-left');
    assert.equal(countdown.textContent, '4 minutes left');

    writes.length = 0;
    now += 30000;
    tick();
    assert.deepEqual(writes, [], 'An identical countdown should make zero DOM writes');
    now += 30000;
    tick();
    assert.deepEqual(writes, ['span.textContent']);
    assert.equal(banner(), bar);
    assert.equal(bar.querySelector('.kc-sale-left'), countdown);
    assert.equal(countdown.textContent, '3 minutes left');
  },
  preview() {
    load('js/tap-safety.js');
    load('js/offer-price.js');
    const preview = body.firstChild;
    assert.match(preview.className, /kc-sale-preview/);
    assert.equal(preview.firstChild.textContent, 'Outlier' + sale);
    assert.ok(root.classList.contains('kc-sale-space'));
    assert.equal(price.textContent, 'Buy Outlier Lifetime Licence: $16.99');
    assert.equal(next.textContent, 'Only $16.99 until January 31. Then $39.');
    assert.equal(bundle.textContent, '$34.99 once through January 31');

    writes.length = 0;
    document.refreshOffer();
    assert.deepEqual(writes, [], 'The same offer should leave the Buy labels, prices and preview alone');
    assert.equal(body.firstChild, preview);

    now = end;
    document.refreshOffer();
    assert.equal(body.firstChild, null);
    assert.equal(root.classList.contains('kc-sale-space'), false);
    assert.equal(next.textContent, '');
    assert.equal(next.hidden, true);
    assert.equal(price.textContent, 'Buy Outlier Lifetime Licence: $39');
    assert.equal(bundle.textContent, '$69 once');
    writes.length = 0;
    document.refreshOffer();
    assert.deepEqual(writes, []);
  },
  boundaries() {
    const start = Date.parse('2026-12-25T05:00:00Z');
    now = start - 1001;
    storage.set('kc-sale-hidden-Holiday sale $16.99', '1');
    load('sale-bar.js');
    assert.match(buy.textContent, /only \$16.99/);
    assert.equal(body.firstChild, null);

    now = start - 1000;
    tick();
    assert.equal(buy.textContent, '');
    assert.equal(buy.hidden, true);
    assert.equal(regular.style.display, '');
    now = start;
    tick();
    assert.equal(buy.textContent, sale);
    assert.equal(buy.hidden, false);
    assert.equal(regular.style.display, 'none');
    assert.equal(banner().getAttribute('aria-label'), 'New Year sale');
    now = end - 1;
    tick();
    assert.equal(buy.textContent, sale);
    now = end;
    tick();
    assert.equal(buy.textContent, '');
    assert.equal(offer.textContent, '');
    assert.equal(buy.hidden, true);
    assert.equal(regular.style.display, '');
    assert.equal(body.firstChild, null);
    assert.equal(tick, undefined);
  },
};
tests[process.argv[1]]();
"""


@pytest.mark.parametrize("scenario", ["dismissed", "countdown", "preview", "boundaries", "home"])
def test_sale_bar_writes_only_changes(scenario):
    result = subprocess.run(
        ["node", "-e", HARNESS, scenario], cwd=ROOT, capture_output=True, text=True, timeout=15
    )
    assert result.returncode == 0, result.stderr
