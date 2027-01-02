"""PRICE-1214. Static offer sweep plus a network-free Chromium DOM replay."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

import apply_offer
from apply_offer import HERO, LINE, LOADER, PACK, PRODUCT, TAG, assigned, pages, render, unmarked
from offer_source import ROOT, current, javascript, offer_at
from sitemap_lastmod_from_content import sitemap_entries
from test_page_dates_not_after_last_text_change import declared_dates

HOLIDAY = ("$16.99", ", only $16.99 until December 24", "$34.99 once through December 24")
NEW_YEAR = ("$16.99", ", only $16.99 until January 31", "$34.99 once through January 31")
# After the sale the checkout charges $69: worker.js BUNDLE_STANDARD_CENTS = 9700 - 2800.
LIST = ("$39", "", "$69 once")
# The words Matthew asked for on 23 Dec 2026 ("Yes, on every app"), by the sale that is running.
LINES = {HOLIDAY: "Only $16.99 until December 24. Then $39.",
         NEW_YEAR: "Only $16.99 until January 31. Then $39.", LIST: ""}
TIMES = {
    "2026-12-06T08:16:43Z": LIST,
    "2026-12-06T08:16:44Z": HOLIDAY,
    "2026-12-16T00:00:00Z": HOLIDAY,
    "2026-12-24T23:59:58-05:00": HOLIDAY,
    # Matthew via CEO, 21 Dec 2026: the New Year sale starts the moment Holiday ends, 2026-12-25T05:00:00Z (kit 2d50ac92ff).
    # Each sale ends when Dodo stops taking its code (kit PORT-2026-12-16-last-second.md, 20 Dec update).
    "2026-12-24T23:59:59-05:00": LIST,
    "2026-12-25T05:00:00Z": NEW_YEAR,
    "2026-12-31T23:59:59-05:00": NEW_YEAR,
    "2027-02-01T04:59:58.999Z": NEW_YEAR,
    "2027-02-01T04:59:59Z": LIST,
    "2027-02-01T05:00:00Z": LIST,
}


# Include these documents even if a generator drops a marker or the writer
# stops claiming a directory. The five scenarios must exercise the same set.
ROOT_PRICES = {"privacy.html": 1, "terms.html": 1, "404.html": 1}


def rest(name):
    return name in ROOT_PRICES or name.startswith(("macs/", "data/"))


def documents():
    for name in pages():
        if assigned(name) or rest(name):
            s = (ROOT / name).read_text()
            if rest(name) or re.search(r'\$(?:39\b|19\.50|26\.13)|data-pbox-regular|data-pro>|pbox-price">|data-sale-offer|data-hero-sale', s):
                yield name, s


def test_static_inventory():
    bad = {}
    count = total = 0
    offer = current()
    for name, raw in documents():
        count += 1
        total += len(PRODUCT.findall(raw)) + len(HERO.findall(raw)) + len(LINE.findall(raw)) + len(PACK.findall(raw))
        missed = unmarked(name, raw)
        if missed or render(raw, offer, name) != raw or len(LOADER.findall(raw)) != 1:
            bad[name] = len(missed) + sum(offer.price not in m[0] for m in PRODUCT.finditer(raw))
    assert not bad, f"{len(bad)} pages, {sum(bad.values())} unmarked or stale Pro amounts: {list(bad)[:5]}"
    assert count >= 291 and total >= 633 + sum(ROOT_PRICES.values())
    js = (ROOT / 'js/offer-price.js').read_text()
    assert js == javascript() and len(js.encode()) < 2000
    assert 'setInterval' not in js and 'fetch(' not in js


def test_rest_inventory():
    docs = {name: raw for name, raw in documents() if rest(name)}
    assert len([n for n in docs if n.startswith("macs/")]) >= 59
    assert len([n for n in docs if n.startswith("data/")]) >= 11
    assert ROOT_PRICES.keys() <= docs.keys()
    bad = {}
    for name, raw in docs.items():
        expected = ROOT_PRICES.get(name, 1 if name.startswith("macs/") else 2)
        if name in {"data/index.html", "data/mac-ram-to-model-size/index.html"}:
            expected = 1
        elif name == "data/local-ai-benchmarks-mac-2026/index.html":
            expected = 5
        elif name == "data/v11-streaming-engine-benchmarks/index.html":
            expected = 3
        prices = [m[0] for m in PRODUCT.finditer(raw)]
        if not assigned(name) or len(prices) != expected or any(not p.endswith(current().price) for p in prices):
            bad[name] = prices
    assert not bad, f"{len(bad)} missing or stale pages: {list(bad)[:5]}"


def write_offer(tmp_path, monkeypatch, name, when):
    """Exercise the real writer with a one-page inventory and disposable outputs."""
    monkeypatch.setattr(apply_offer, "ROOT", tmp_path)
    monkeypatch.setattr(apply_offer, "pages", lambda: [name])
    monkeypatch.setattr(sys, "argv", ["apply_offer.py", "--write", "--now", when])
    (tmp_path / "js").mkdir(exist_ok=True)
    for rel in ("llms.txt", "js/offer-price.js"):
        shutil.copyfile(ROOT / rel, tmp_path / rel)
    assert apply_offer.main() == 0
    return (tmp_path / name).read_bytes()


@pytest.mark.parametrize("name", ROOT_PRICES)
def test_box_only_boundaries(tmp_path, monkeypatch, name):
    raw = (ROOT / name).read_bytes()
    (tmp_path / name).write_bytes(raw)
    box = b'<span data-pbox-regular>: ' + current().price.encode() + b' once</span>'
    assert raw.count(box) == 1
    for when, price in (("2026-12-25T05:00:00Z", NEW_YEAR[0]), ("2027-02-01T05:00:00Z", LIST[0])):
        written = write_offer(tmp_path, monkeypatch, name, when)
        expected = b'<span data-pbox-regular>: ' + price.encode() + b' once</span>'
        assert written == raw.replace(box, expected)
    if name == "404.html":
        assert b'<meta name="robots" content="noindex">' in raw
        assert b"Last updated" not in raw and b"application/ld+json" not in raw
    else:
        # CEO 2026-12-22, ops launch/ORG/putoff/outlier.md: the terms reworded where the key is stored, so that page's
        # visible date, its dateModified and its sitemap date all moved together.
        # privacy.html moved again on 2026-12-25: it now says the "New models worth running" form is still on many pages.
        # And on 2026-12-29: it now also names our own server's daily count of presses on Download and Buy.
        edited = {"terms.html": "2026-12-22", "privacy.html": "2026-12-29"}.get(name, "2026-12-16")
        assert f"Last updated: {edited}".encode() in raw and f'"dateModified":"{edited}"'.encode() in raw
        assert sitemap_entries((ROOT / "sitemap.xml").read_text())["https://outlier.host/" + name] == edited


@pytest.mark.parametrize("late,day,price", [("2027-01-02", "2026-12-30", NEW_YEAR[0]), ("2027-02-02", "2027-02-01", LIST[0])])
def test_late_write_uses_boundary_day(tmp_path, monkeypatch, late, day, price):
    name = "index.html"
    december = offer_at(datetime.fromisoformat("2026-12-16T00:00:00+00:00"))
    (tmp_path / name).write_text(render((ROOT / name).read_text(), december, name))
    written = write_offer(tmp_path, monkeypatch, name, f"{late}T05:00:00Z").decode()
    # 2027-01-02: the home's own words changed after the sale boundary (owner's order); a late price write keeps that later day.
    day = max([day] + [d for _, d in declared_dates((ROOT / name).read_text())])
    assert f'data-lt-price>{price}' in written
    assert sorted(declared_dates(written)) == sorted([
        ("visible", day), ("JSON-LD dateModified", day), ("meta last-modified", day),
    ])


def test_reject_mixed_copy():
    assert unmarked('index.html', '<p>Pro is $39 once</p><span data-pro>$16.99</span>')
    assert unmarked('index.html', '<p>Pro is $16.99 once</p><span data-pro>$39</span>')
    for bare in ('Pro is $39.00 (list)', 'Outlier Pro costs $49', 'Pro is &#36;49 once'):
        assert unmarked('index.html', f'<p>{bare}</p><span data-pro>$16.99</span>')
    assert render('<span data-pro>$1</span>', current()) == f'<span data-pro>{current().price}</span>'
    rival = '<script type="application/ld+json">{"text":"Ollama cloud plans (Pro is $20 a month)"}</script>'
    assert render(rival, current()) == rival


def test_repair_mixed_page():
    raw = (ROOT / 'index.html').read_text()
    planted = raw.replace('data-lt-price>' + current().price, 'data-lt-price>$1', 1)
    assert planted != raw and render(planted, current()) == raw
    raw = (ROOT / 'pricing/index.html').read_text()
    planted = raw.replace('data-bundle-price>' + current().bundle, 'data-bundle-price>$1 once', 1)
    assert planted != raw and render(planted, current()) == raw


def test_no_javascript():
    docs = list(documents())
    for when, expected in TIMES.items():
        offer = offer_at(datetime.fromisoformat(when.replace('Z', '+00:00')))
        assert (offer.price, offer.hero, offer.bundle) == expected
        for name, raw in docs:
            page = render(raw, offer, name)
            assert PRODUCT.search(page), name
            assert all(m[0].endswith(offer.price) for m in PRODUCT.finditer(page)), name
            assert not unmarked(name, page), name
            for m in LINE.finditer(page):
                # Matthew, 23 Dec 2026 ("Yes, on every app"): the line beside the price also names the next price.
                # Matthew, 30 Dec 2026: the home page's first screen says "once" beside the price again.
                said = LINES[expected] if offer.hero else ''
                if 'class="offer once"' in m[1]:
                    assert name == 'index.html'
                    said = said.replace(' until ', ' once until ', 1)
                if 'class="pbox-offer"' in m[1] and offer.hero:
                    said = said.replace('Then $39.', '<span class="pbox-next">Then $39.</span>')
                assert m[0] == m[1] + (f'>{said}</p>' if offer.hero else ' hidden></p>'), name
            schema = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
            metadata = ''.join(schema + re.findall('<meta [^>]*description"[^>]*>', page))
            assert 'Then $39' not in metadata, name
            for amount in re.findall(r'\$(?:39\b|16\.99|19\.50|26\.13|28\.47|34\.99|64\.99|69\b|79\b|53\.50|71\.69)', metadata):
                assert amount in {offer.price, offer.bundle.split()[0]}, (name, amount)
            assert all(m[0] == m[1] + offer.bundle + m[2] for m in PACK.finditer(page)), name
            if name == 'index.html':
                assert f'"price": "{offer.price[1:]}"' in page
                assert f'<span data-sale-offer{"" if offer.hero else " hidden"}>{offer.hero}</span>' in page
            assert re.findall(r'href="[^"]*"', raw) == re.findall(r'href="[^"]*"', page)


def test_browser(tmp_path):
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        shells = sorted((Path.home() / "Library/Caches/ms-playwright").glob(
            "chromium_headless_shell-*/*/chrome-headless-shell"))
        if not shells:
            pytest.skip("Chrome Headless Shell unavailable")
        chrome = str(shells[-1])
    # A named browser that is not there (it lives on the external drive) must fail in plain words, never skip.
    ready = subprocess.run([chrome, '--version'], capture_output=True, text=True, timeout=60) if Path(chrome).is_file() else None
    assert ready is not None and ready.returncode == 0 and ready.stdout.strip(), (
        f"The test browser at {chrome} is missing or does not start. Is the external drive connected? {ready.stderr[-300:] if ready else ''}")
    # Inert documents keep third-party, tracking, downloads and other scripts off.
    # Inject only the two production scripts under a controlled clock.
    fixtures = {}
    for name, raw in documents():
        assert len(LOADER.findall(raw)) == 1 and '<head>\n' + TAG in raw, name
        fixtures[name] = re.sub(r'<script(?! type="application/ld\+json")[^>]*>.*?</script>'
                                r'|<style[^>]*>.*?</style>', '', raw, flags=re.S)
    payload = json.dumps([fixtures, {t: [*e, LINES[e]] for t, e in TIMES.items()}, (ROOT / 'js/offer-price.js').read_text(),
                          (ROOT / 'sale-bar.js').read_text()]).replace('<', r'\u003c')
    probe = (ROOT / 'scripts/one_price_dom.js').read_text()
    path = tmp_path / 'offers.html'
    path.write_text("""<meta http-equiv="Content-Security-Policy" content="default-src 'none';
        script-src 'unsafe-inline' 'unsafe-eval'"><body><script>const inputs=""" + payload +
                    ";\n" + probe + "</script>")
# A plain start first. Single-process mode is Chromium's unsupported mode: on this Mac it died with EXC_BREAKPOINT and put a crash
# box on the screen (chrome-headless-shell, 2026-12-17). It stays only as the fallback for a runner whose restrictions stop a
# plain start from producing any output at all.
    flags = ['--headless', '--no-sandbox',
             '--disable-gpu', '--mute-audio', '--disable-background-networking',
             '--disable-component-update', '--host-resolver-rules=MAP * ~NOTFOUND',
             '--no-first-run', '--dump-dom', f'--user-data-dir={tmp_path / "profile"}',
             path.as_uri()]
    result = subprocess.run([chrome, *flags], capture_output=True, text=True, timeout=90)
    if result.returncode != 0 and not result.stdout:
        result = subprocess.run([chrome, '--single-process', '--in-process-gpu', *flags],
                                capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr[-1000:]
    assert f'<body>PASS {len(fixtures)} pages' in result.stdout, result.stdout[-900:]
