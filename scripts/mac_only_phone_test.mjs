#!/usr/bin/env node
// Run the shared js/mac-only.js offline against a small DOM with the page shapes the site really has (23 Nov 2026 tally
// of every .dmg link's parents): the home hero's .cta-bar > .cta-row, a p.pbox-btns pricing box, an article's div.cta card
// with Download and Buy inline, a lone a.cta in the page wrapper, a list, and nav/header/footer (skipped).
//
// What it holds (CEO, 23 Nov 2026, under RULES 71, keeping the 21 Nov call):
// - phones/tablets: a full-width OUTLINE button "Email yourself the Mac download link" right under Download and Buy,
//   that always opens an email (its label says email), then the requirement line; Download and Buy are untouched;
// - ChromeOS/Linux: the one plain line with "Send yourself the Mac link." (share sheet, else email);
// - Windows: the line names both systems and links to the Windows download. What Pro runs on Windows is in the page's own
//   text beside each Buy (scripts/windows_buy_line.py), for every visitor;
// - a Mac: nothing at all.
// CONTROL: MAC_ONLY_JS=<the 21 Nov js/mac-only.js> node scripts/mac_only_phone_test.mjs  -> every non-Mac case FAILs
// (no phone button, and the lone a.cta's note lands after the whole page wrapper).
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const source = readFileSync(process.env.MAC_ONLY_JS || new URL('../js/mac-only.js', import.meta.url), 'utf8');
const DMG = 'https://outlier.host/dl/outlier?src=phone-test&to=https://example.test/Outlier-1.11.1020-arm64.dmg';

class Text {
  constructor(value) { this.nodeType = 3; this.nodeValue = value; }
  get textContent() { return this.nodeValue; }
  hasAttribute() { return false; }
}

class Element {
  constructor(tag, attributes = {}) {
    this.tagName = tag.toUpperCase();
    this.attributes = { ...attributes };
    this.children = [];
    this.parentNode = null;
    this.listeners = {};
    const self = this;
    this.classList = {
      contains: name => self.className.split(/\s+/).includes(name),
      add: name => { if (!self.classList.contains(name)) self.className = `${self.className} ${name}`.trim(); }
    };
  }
  get nodeType() { return 1; }
  get childNodes() { return this.children; }
  get href() { return this.attributes.href; }
  set href(value) { this.attributes.href = value; }
  hasAttribute(key) { return Object.hasOwn(this.attributes, key); }
  getAttribute(key) { return this.attributes[key]; }
  get className() { return this.attributes.class || ''; }
  set className(value) { this.attributes.class = value; }
  get textContent() { return this.children.map(child => child.textContent).join(''); }
  set textContent(value) { this.children = [new Text(value)]; }
  get nextSibling() {
    const siblings = this.parentNode.children;
    return siblings[siblings.indexOf(this) + 1] || null;
  }
  get nextElementSibling() {
    const siblings = this.parentNode.children;
    return siblings.slice(siblings.indexOf(this) + 1).find(node => node instanceof Element) || null;
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  appendChild(child) { return this.insertBefore(child, null); }
  insertBefore(child, reference) {
    if (child.parentNode) child.parentNode.children = child.parentNode.children.filter(n => n !== child);   // a move, as in a browser
    const index = reference === null ? this.children.length : this.children.indexOf(reference);
    assert.ok(index >= 0, 'insertBefore reference must be a child');
    child.parentNode = this;
    this.children.splice(index, 0, child);
    return child;
  }
  matches(selector) {
    if (selector === 'a[href*="/buy/outlier"]') return this.tagName === 'A' && this.href.includes('/buy/outlier');
    if (selector === 'a[data-buy-anyway]') return this.tagName === 'A' && this.hasAttribute('data-buy-anyway');
    if (selector === 'a[data-windows-download]') return this.tagName === 'A' && this.hasAttribute('data-windows-download');
    if (selector === 'a[data-phone-send]') return this.tagName === 'A' && this.hasAttribute('data-phone-send');
    if (selector === '[data-pbox="top"]') return this.attributes['data-pbox'] === 'top';
    if (selector.includes(',')) return selector.split(',').some(s => this.matches(s.trim()));
    if (selector === 'a[href*=".dmg&"]') return this.tagName === 'A' && this.href.includes('.dmg&');
    if (selector.startsWith('.')) return this.classList.contains(selector.slice(1));
    if (selector === 'a[href$=".dmg"]') return this.tagName === 'A' && (this.attributes.href || '').endsWith('.dmg');
    assert.match(selector, /^[a-z]+$/, `selector the fixture does not model: ${selector}`);
    return this.tagName === selector.toUpperCase();
  }
  closest(selector) {
    const selectors = selector.split(',').map(value => value.trim());
    for (let node = this; node instanceof Element; node = node.parentNode) {
      if (selectors.some(value => node.matches(value))) return node;
    }
    return null;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  querySelectorAll(selector) {
    return this.children.flatMap(child => child instanceof Element
      ? [...(child.matches(selector) ? [child] : []), ...child.querySelectorAll(selector)] : []);
  }
  addEventListener(name, handler, capture = false) { (this.listeners[name] ||= []).push({ handler, capture }); }
}

function fixture(navigator, pathname = '/phone-test/', schedule = setTimeout, windowsInstaller = false) {
  const document = new Element('document');
  document.documentElement = document.appendChild(new Element('html'));
  document.head = document.documentElement.appendChild(new Element('head'));
  const body = document.documentElement.appendChild(new Element('body'));
  document.createElement = tag => new Element(tag);
  document.createTextNode = value => new Text(value);
  const links = [];
  const el = (parent, tag, attributes) => parent.appendChild(new Element(tag, attributes));
  const download = (parent, cls = 'btn') => { const a = el(parent, 'a', { class: cls, href: DMG }); links.push(a); return a; };
  const buy = (parent, cls = 'btn') => {
    const href = 'https://outlier.host/buy/outlier?src=' + cls.split(' ')[0] + '&ct=1&via=a%20b&via=c';
    const a = el(parent, 'a', { class: cls, 'data-buy': cls, href });
    links.push(a);
    return a;
  };
  const space = parent => parent.children.push(new Text(' '));  // the " " between Download and Buy

  const skipped = ['nav', 'header', 'footer'].map(tag => { const c = el(body, tag); download(el(c, 'div')); return c; });
  const wrap = el(body, 'div', { class: 'wrap' });
  // where each note must land: [parent the note goes in, the element it must follow]
  const expect = [];

  const bar = el(wrap, 'div', { class: 'cta-bar' });                        // home hero
  const row = el(bar, 'div', { class: 'cta-row' });
  download(row, 'btn btn-primary'); buy(row, 'btn btn-ghost');
  el(bar, 'p', { class: 'trust' });
  expect.push(['hero row', bar, row]);

  const pbox = el(wrap, 'div', { class: 'pbox' });                          // pricing box (191 pages)
  const btns = el(pbox, 'p', { class: 'pbox-btns' });
  download(btns, 'pbox-dl'); space(btns); buy(btns, 'pbox-buy');
  el(pbox, 'p', { class: 'pbox-req' });
  expect.push(['pricing box', pbox, btns]);

  const card = el(wrap, 'div', { class: 'cta' });                           // article card (166 pages)
  el(card, 'h3'); el(card, 'p');
  download(card); space(card); const cardBuy = buy(card);
  el(card, 'p', { class: 'phone-link' });
  expect.push(['article card', card, cardBuy]);

  const lone = download(wrap, 'cta');                                       // a.cta straight in the wrapper (23 pages)
  el(wrap, 'p', { class: 'phone-link' });
  expect.push(['lone a.cta', wrap, lone]);

  const list = el(wrap, 'ul');                                              // a list item
  download(el(list, 'li'));
  expect.push(['list', wrap, list]);

  // Buy with no Download beside it: a button row, then a price tier that must stay as it is on the home page only.
  const buyRow = el(wrap, 'div', { class: 'cta-row' });
  buy(buyRow, 'btn buy-only');
  const tier = el(wrap, 'div', { class: 'tier' });
  const tierBuy = buy(tier, 'btn tier-buy');
  const expectBuy = [[wrap, buyRow], ...(pathname === '/' ? [] : [[tier, tierBuy]])];

  if (windowsInstaller) el(wrap, 'a', { 'data-windows-download': '', href: '/dl/outlier?to=test.exe' });
  const events = [];
  const window = { plausible: (name, options) => events.push({ name, ...options }) };
  const scripted = [];
  let href = 'https://outlier.host' + pathname;
  const location = { pathname, get href() { return href; }, set href(url) { scripted.push(url); href = url; },
    assign(url) { this.href = url; }, replace(url) { this.href = url; } };
  window.location = location;
  window.open = url => scripted.push(url);
  const before = links.map(a => ({ ...a.attributes }));
  runInNewContext(source, { document, navigator, window, location, URL, setTimeout: schedule });
  return { document, skipped, expect, expectBuy, links, before, events, window, location, scripted };
}

const mailto = url => 'mailto:?subject=' + encodeURIComponent('Outlier for Mac: download link') + '&body=' +
  encodeURIComponent('Outlier for Mac is free to start. Open this on your Mac to download it.\n\n' + url);
const SHARE_URL = 'https://outlier.host/?utm_source=phone-share&utm_medium=share';

const cases = [
  { name: 'iPhone', phone: true, navigator: { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)', platform: 'iPhone' } },
  { name: 'Android', phone: true, navigator: { userAgent: 'Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36', platform: 'Linux armv8l' } },
  { name: 'iPad', phone: true, navigator: { userAgent: 'Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X)', platform: 'iPad' } },
  { name: 'iPadOS desktop UA', kind: 'iPad', phone: true, navigator: { userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', platform: 'MacIntel', maxTouchPoints: 5 } },
  { name: 'Windows', navigator: { userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', platform: 'Win32' } },
  { name: 'Linux', navigator: { userAgent: 'Mozilla/5.0 (X11; Linux x86_64)', platform: 'Linux x86_64' } },
  { name: 'ChromeOS', navigator: { userAgent: 'Mozilla/5.0 (X11; CrOS x86_64 16093.0.0)', platform: 'Linux x86_64' } },
  { name: 'Mac', mac: true, navigator: { userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', platform: 'MacIntel' } }
];

// Keep every capture handler. The base registers Buy and Download on the same document.
function trace(test, path) {
  const pending = [];
  const f = fixture({ ...test.navigator }, path, fn => pending.push(fn));
  const a = f.links.find(link => link.hasAttribute('data-buy'));
  const markup = f.before[f.links.indexOf(a)].href;
  const navigations = [], prevented = [], clickHrefs = [];
  const tree = n => n instanceof Element
    ? [n.tagName, n.attributes, n.type, n.rel, n.children.map(tree)] : n.textContent;
  function snapshot() {
    return structuredClone({ markup, navigations, prevented, clickHrefs, scripted: f.scripted, events: f.events,
      notes: f.document.querySelectorAll('.mac-buy-note').length,
      anyway: f.document.querySelectorAll('a[data-buy-anyway]').length,
      dom: createHash('sha256').update(JSON.stringify(tree(f.document))).digest('hex') });
  }
  function tap() {
    const e = { target: a, isTrusted: true, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
    for (const node of [f.document, a]) {
      for (const { handler } of node.listeners.click || []) handler(e);
    }
    clickHrefs.push(a.href);
    prevented.push(e.defaultPrevented);
    if (!e.defaultPrevented) navigations.push(a.href); // native anchor default
    for (const fn of pending.splice(0)) fn();
    return snapshot();
  }
  return [snapshot(), tap(), tap()];
}

// Windows visitors (CEO, 21 Dec 2026, buying-path finding 6): on a page with a Windows button, every Mac download button takes
// the Windows name and file, a row that holds both puts Windows first, and nobody else's page changes.
const WINDOWS_RUNS = 'Outlier runs on Apple Silicon Macs (macOS 15+) and Windows PCs (10 22H2 or 11, 64-bit with AVX2).';
const WINDOWS_NOTE = WINDOWS_RUNS + ' Get Outlier for Windows.';

function windowsLabels(test) {
  const EXE = 'https://github.com/Outlier-host/outlier-app-releases/releases/download/v9.8.7/Outlier_9.8.7_x64-setup.exe';
  const MAC = 'https://github.com/Outlier-host/outlier-app-releases/releases/download/v9.8.7/Outlier-9.8.7-arm64.dmg';
  const build = (navigator, exe = EXE, tagged = false) => {
    const document = new Element('document');
    document.documentElement = document.appendChild(new Element('html'));
    document.head = document.documentElement.appendChild(new Element('head'));
    const body = document.documentElement.appendChild(new Element('body'));
    document.createElement = tag => new Element(tag);
    document.createTextNode = value => new Text(value);
    const button = (parent, text, attributes) => {
      const a = parent.appendChild(new Element('a', attributes));
      a.textContent = text;
      return a;
    };
    const nav = button(body.appendChild(new Element('nav')), 'Download for Mac',
      { href: `https://outlier.host/dl/outlier?src=home-nav&to=${MAC}&ls=abc`, 'aria-label': 'Download for Mac, in the menu bar' });
    const hero = button(body.appendChild(new Element('div')), '', { href: `https://outlier.host/dl/outlier?src=home-top&to=${MAC}` });
    hero.children = [new Element('svg'), new Text(' Download for Mac (277 MB) ')];
    const row = body.appendChild(new Element('p'));
    const mac = button(row, 'Download for Mac', { href: `https://outlier.host/dl/outlier?src=box&to=${MAC}` });
    row.children.push(new Text(' '));
    const win = exe && button(row, 'Download for Windows', { 'data-windows-download': '', href: `https://outlier.host/dl/outlier?src=box-windows&to=${exe}` });
    const buy = button(row, 'Buy Pro', { href: 'https://outlier.host/buy/outlier?src=box' });
    const captions = ['v9.8.7 · Free · M1 or newer · macOS 15+ · 277 MB', 'M1 or newer · macOS 15+ (free update) · 277 MB',
      'Free · M1 or newer · macOS 15+ (free update) · 277 MB. Intel Macs are not supported. Pro is ',
      '. macOS 15+. On Windows, only Nano and Lite run, even with Pro. Refund window: 30 days.', 'Mac: macOS 15+, Apple silicon. Windows: 10 22H2 or 11.', 'It needs macOS 15+.']
      .map(text => { const p = body.appendChild(new Element('p')); p.textContent = text; return p; });
    // js/tap-safety.js rewrites every hub link through URL on a tagged visit, before this script runs.
    if (tagged) for (const a of [nav, hero, mac, win]) {
      const url = new URL(a.href);
      url.searchParams.set('ls', 'google');
      a.setAttribute('href', url.href);
    }
    const location = { pathname: '/', href: 'https://outlier.host/' };
    runInNewContext(source, { document, navigator: { ...navigator }, window: { location }, location, URL, setTimeout });
    return { captions: captions.map(p => p.textContent), nav, hero, row, mac, win, buy, links: row.children.filter(n => n instanceof Element && n.tagName === 'A') };
  };
  const p = build(test.navigator);
  assert.equal(p.mac.href, `https://outlier.host/dl/outlier?src=box&to=${MAC}`, 'the Mac button in a row with both stays');
  assert.equal(p.mac.textContent, 'Download for Mac');
  if (test.name !== 'Windows') {
    assert.equal(p.nav.textContent, 'Download for Mac');
    assert.ok(!p.captions.some(text => text.includes('AVX2')));
    assert.ok(p.nav.href.includes('.dmg') && p.hero.href.includes('.dmg'));
    assert.deepEqual(p.links, [p.mac, p.win, p.buy]);
    return;
  }
  assert.equal(p.nav.textContent, 'Download for Windows');
  assert.equal(p.nav.getAttribute('aria-label'), 'Download for Windows, in the menu bar');
  assert.equal(p.hero.textContent, ' Download for Windows ', 'the Mac file size goes with the Mac file');
  assert.equal(p.hero.children[0].tagName, 'SVG', 'the icon stays');
  const parts = a => Object.fromEntries(new URL(a.href).searchParams);
  assert.deepEqual(parts(p.nav), { src: 'home-nav-windows', to: EXE, ls: 'abc' });
  assert.deepEqual(parts(p.hero), { src: 'home-top-windows', to: EXE });
  const tagged = build(test.navigator, EXE, true);
  assert.deepEqual(parts(tagged.nav), { src: 'home-nav-windows', to: EXE, ls: 'google' }, 'a tagged visit gets the same file');
  assert.deepEqual(parts(tagged.hero), { src: 'home-top-windows', to: EXE, ls: 'google' });
  assert.equal(tagged.nav.textContent, 'Download for Windows');
  assert.deepEqual(p.captions, ['v9.8.7 · Free · Windows 10 22H2 or 11 · 64-bit with AVX2', 'Windows 10 22H2 or 11 · 64-bit with AVX2',
    'Free · Windows 10 22H2 or 11 · 64-bit with AVX2. Pro is ', '. Windows 10 22H2 or 11, 64-bit with AVX2. On Windows, only Nano and Lite run, even with Pro. Refund window: 30 days.',
    'Mac: macOS 15+, Apple silicon. Windows: 10 22H2 or 11.', 'It needs macOS 15+.'], 'the line beside the button names Windows');
  assert.deepEqual(p.links, [p.win, p.mac, p.buy], 'Windows first where both are offered');
  const off = build(test.navigator, null);
  assert.equal(off.nav.textContent, 'Download for Mac', 'no Windows button on the page: nothing is promised');
  assert.ok(off.nav.href.includes('.dmg'));
}

if (process.argv.includes('--first-tap')) {
  const traces = {};
  for (const path of ['/', '/phone-test/']) {
    traces[path] = Object.fromEntries(cases.map(test => [test.name, trace(test, path)]));
  }
  console.log(JSON.stringify(traces));
} else for (const test of cases) {
  try {
    windowsLabels(test);
    const kind = test.kind || test.name;
    const f = fixture({ ...test.navigator });
    // MISTAKES.md M-014 and M-043, CEO 2026-12-21: 08cd1cccc dropped
    // tap one (test_first_tap_1221.py). Buy notes now precede any input.
    const buyNotes = f.document.querySelectorAll('.mac-buy-note');
    const notes = f.document.querySelectorAll('.mac-only-note').filter(n => !buyNotes.includes(n));
    const css = f.document.head.textContent;
    f.links.forEach((a, i) => assert.deepEqual(a.attributes, f.before[i], 'Download and Buy links are never changed'));
    for (const c of f.skipped) assert.equal(c.querySelectorAll('.mac-only-note').length, 0, 'skip nav, header and footer');
    if (test.mac) {
      assert.equal(notes.length, 0);
      assert.equal(buyNotes.length, 0);
      assert.equal(css, '');
      assert.equal(f.document.documentElement.className, '');
      // 2026-12-22: one listener, the "Buy Click" count for every page (test_buy_click_on_every_page_1222.py); a Mac gets nothing else.
      assert.deepEqual(Object.keys(f.document.listeners), ['click']);
      assert.equal(f.document.listeners.click.length, 1);
      console.log(`PASS ${test.name}`);
      continue;
    }
    assert.equal(buyNotes.length, 2, 'a note under each Buy that has no Download note, before the first tap');
    assert.equal(f.document.querySelectorAll('a[data-buy-anyway]').length, 0);
    const withWindows = fixture({ ...test.navigator }, '/phone-test/', setTimeout, true);
    const withWindowsNotes = withWindows.document.querySelectorAll('.mac-buy-note');
    assert.equal(withWindowsNotes.length, kind === 'Windows' ? 0 : 2);
    for (const n of withWindowsNotes) {
      assert.ok(n.textContent.startsWith('Outlier runs on Apple Silicon Macs (macOS 15+) and Windows PCs (10 22H2 or 11, 64-bit with AVX2).'));
    }
    const shown = buyNotes.map(() => ({ name: 'Buy note shown', props: { platform: kind, page: '/phone-test/' }, interactive: false }));
    assert.equal(JSON.stringify(f.events), JSON.stringify(shown));
    assert.equal(notes.length, f.expect.length, 'one note per Download group');
    assert.ok(f.document.documentElement.classList.contains('not-mac'));
    assert.ok(css.includes('html.not-mac .phone-link{display:none !important;}'), 'the pages\' own phone line hides');
    for (const [where, parent, follows] of f.expect) {
      const note = parent.children[parent.children.indexOf(follows) + 1];
      assert.ok(!buyNotes.includes(note.nextSibling), `${where}: never the same sentence twice`);
      assert.ok(note && notes.includes(note), `${where}: the note sits right after Download/Buy`);
      assert.equal(note.attributes.role, 'note');
      const button = note.querySelectorAll('button')[0];
      if (kind !== 'Windows') assert.equal(button.type, 'button');
      if (kind === 'Windows') {
        assert.equal(note.className, 'mac-only-note', `${where}: Windows note`);
        // Mac-only Download rows put a Windows button above the requirements.
        // A Buy-only row still ends with the inline link checked below.
        assert.equal(note.querySelectorAll('a').length, 1);
        const link = note.querySelectorAll('a')[0];
        assert.equal(note.childNodes[0], link);
        assert.equal(link.className, 'mac-link-btn mac-win-btn');
        assert.equal(link.href, '/download/');
        assert.equal(link.textContent, 'Get Outlier for Windows');
        assert.equal(note.textContent, 'Get Outlier for Windows' + WINDOWS_RUNS);
      } else if (test.phone) {
        assert.equal(note.className, 'mac-only-note mac-only-phone', `${where}: phone note`);
        assert.equal(button.className, 'mac-link-btn');
        assert.equal(button.attributes['data-kc-cta'], '', 'the shared pill steps aside from it');
        assert.equal(button.textContent, 'Email yourself the Mac download link');
        assert.equal(note.children[1].textContent, 'Outlier runs on Apple Silicon Macs (macOS 15+).');
      } else {
        assert.equal(note.className, 'mac-only-note', `${where}: desktop note`);
        assert.equal(note.textContent, 'Outlier runs on Apple Silicon Macs (macOS 15+). Not at your Mac? Send yourself the Mac link.');
      }
    }
    const home = fixture({ ...test.navigator }, '/');
    for (const [page, wanted] of [[f, 2], [home, 1]]) {
      assert.equal(page.document.querySelectorAll('.mac-buy-note').length, wanted);
      assert.equal(page.expectBuy.length, wanted);
      for (const [parent, follows] of page.expectBuy) {
        const note = parent.children[parent.children.indexOf(follows) + 1];
        assert.equal(note.className, 'mac-only-note mac-buy-note');
        assert.equal(note.attributes.role, 'note');
        if (kind === 'Windows') {
          assert.equal(note.textContent, WINDOWS_NOTE);
          assert.equal(note.querySelectorAll('button').length, 0);
          assert.equal(note.querySelectorAll('a')[0].href, '/download/');
          continue;
        }
        assert.equal(note.textContent, 'Outlier runs on Apple Silicon Macs (macOS 15+). Not at your Mac? Send yourself the Mac link.');
        assert.equal(note.querySelectorAll('button')[0].className, 'mac-link-line');
        assert.equal(note.querySelectorAll('a').length, 0);
      }
    }
    assert.match(css, /\.mac-buy-note\{flex:0 0 auto;width:100%;\}/, 'no tall gap in a column card');
    if (test.phone) {
      // full width, outlined (not filled), 44 px tall
      assert.match(css, /\.mac-only-phone \.mac-link-btn\{display:block;width:100%;min-height:44px;/);
      assert.match(css, /\.mac-link-btn\{[^}]*background:transparent;border:1\.5px solid currentColor;/);
      assert.match(css, /\.mac-link-btn\{[^}]*border-color:color-mix\(in srgb,currentColor 45%,transparent\);/,
        'a softer outline than Buy Pro');
      assert.match(css, /\.mac-only-phone\{flex:1 0 100%;width:100%;/, 'takes its own row in the hero flex bar');
    }

    if (kind !== 'Windows') {                          // a Windows note has a download link, not a Mac link to send
    // Sending: a phone always opens an email, even where a share sheet exists; a desktop shares, else emails.
    let shared = null;
    const s = fixture({ ...test.navigator, share: data => { shared = data; return Promise.resolve(); } });
    s.window.kcCarry = url => url + '&carried=1';
    const downloadNote = s.document.querySelectorAll('.mac-only-note').find(n => !n.classList.contains('mac-buy-note'));
    downloadNote.querySelectorAll('button')[0].listeners.click[0].handler({ isTrusted: true });
    await new Promise(r => setTimeout(r, 5));
    const from = test.phone ? 'phone-button' : 'mac-only-note';
    if (test.phone) {
      assert.equal(shared, null, 'the "Email" button never opens the share sheet');
      assert.equal(s.location.href, mailto(SHARE_URL + '&carried=1'));
    } else {
      assert.equal(JSON.stringify(shared), JSON.stringify({ title: 'Outlier for Mac',
        text: 'Outlier for Mac is free to start. Open this on your Mac to download it.', url: SHARE_URL + '&carried=1' }));
      notes[0].querySelectorAll('button')[0].listeners.click[0].handler({ isTrusted: true });
      await new Promise(r => setTimeout(r, 5));     // no share sheet: an email
      assert.equal(f.location.href, mailto(SHARE_URL));
    }
    assert.equal(JSON.stringify(s.events), JSON.stringify([...shown, { name: 'Send Mac Link', props: { from, platform: kind } }]));

    shared = null;
    s.document.querySelectorAll('.mac-buy-note')[0].querySelectorAll('button')[0].listeners.click[0].handler({ isTrusted: true });
    await new Promise(r => setTimeout(r, 5));
    assert.equal(shared.url, SHARE_URL + '&carried=1');
    assert.equal(JSON.stringify(s.events.at(-1)), JSON.stringify({ name: 'Send Mac Link', props: { from: 'mac-only-note', platform: kind } }));
    }

    assert.equal(f.document.listeners.click.length, 2, 'only the Buy Click count and the Download watcher remain');
    assert.equal(f.document.listeners.click[1].capture, true);
    const hero = f.links[0];
    f.document.listeners.click[1].handler({ isTrusted: true, target: hero.appendChild(new Element('svg')) });
    await new Promise(r => setTimeout(r, 5));
    assert.equal(JSON.stringify(f.events.at(-1)), JSON.stringify({ name: 'Download non-Mac', props: { platform: kind, page: '/phone-test/' } }));
    console.log(`PASS ${test.name}`);
  } catch (error) {
    console.error(`FAIL ${test.name}: ${error.message}`);
    process.exitCode = 1;
  }
}
