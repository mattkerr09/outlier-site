#!/usr/bin/env python3
"""Refresh tracked Outlier offer carriers. Use --now ISO for a scratch preview.

At each sale start or expiry run python3 scripts/apply_offer.py --write
then python3 scripts/sitemap_lastmod_from_content.py --write and both --check
commands. Review the diff and rerun gates before the release owner publishes.
Check the live HTML with scripts off too. Only the release owner can update
cached or script-free HTML. This pass covers the site index pages, legal
documents, 404 and llms.txt. Receipt cross-sells belong to other products.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
from html import unescape
from pathlib import Path
import re
import subprocess
import sys

from tap_space import add_space, wants_space
from offer_source import BUNDLE, COPY, DATED, FREE_PRO, PAID, ROOT, STANDARD, SALES, dated_prices, javascript, offer_at, offer_date
from sitemap_lastmod_from_content import main_text, OFFER_PAGES
from touch_dateline import JSONLD, META

BOX_ONLY_PAGES = {"privacy.html", "terms.html", "404.html"}
# A cached writer can put an old price back even on a page with only a Buy box.
DIGEST = hashlib.sha256(javascript().encode("utf-8")).hexdigest()[:8]
TAG = f'<script src="/js/offer-price.js?v={DIGEST}" defer></script>\n'
LOADER = re.compile(r'<script src="/js/offer-price\.js(?:\?v=[0-9a-f]{8})?" defer></script>\n?')


PRICE = r'\$\d+(?:\.\d\d)?'
# The two price statements in llms.txt, as offer_source.dated_prices writes them.
_SALE = r'(?:\d+% off, o|O)nly ' + PRICE + r' until [A-Z][a-z]+ \d{1,2}, \d{4}\.'
LLMS_PRICES = _SALE + '(?: Then (?:' + _SALE + '|' + PRICE + r'\.))*|It costs ' + PRICE + r'\.'
PRODUCT = re.compile(r'(<[^<>]* (?:data-pro|data-pbox-regular(?! data-bundle-price)|data-lt-price|data-lt-btn)'
                     r'(?=[ >])[^<>]*>(?:: | of |only |Buy Outlier Lifetime Licence: )?)' + PRICE)
PACK = re.compile(r'(<span (?:data-pbox-regular )?data-bundle-price>)[^<]*(</span>)')
LINE = re.compile(r'(<p(?: class="[\w -]+")? data-hero-sale)(?: hidden)?>[^<]*'
                  r'(?:<span class="pbox-next">Then ' + PRICE + r'\.</span>)?</p>')
HERO = re.compile(r'<span data-sale-offer(?: hidden)?>[^<]*</span>')
# Home page, computers: the price and the day after the sale's last one, in the line under the hero buttons.
NEXT = re.compile(r'(content:"Free to download\. Pro: pay once, )' + PRICE + r' from [A-Z][a-z]+ \d{1,2}(\. ")')
PRICING_BUY_OFFER = re.compile(r'(<span data-pricing-buy-offer>)[^<]*(</span>)')
META_COPY = re.compile(r'<meta [^>]*description"[^>]*>|<script type="application/ld\+json">.*?</script>', re.S)
AMOUNTS = {STANDARD.price, f"${STANDARD.cents / 100:.2f}", *(row[4] for row in SALES), "$28.47", "$19.50"}
KNOWN = re.compile('(?:' + '|'.join(map(re.escape, sorted(AMOUNTS))) + r')(?!\d|\.\d)')
# A new amount can also be wrong. Require explicit ownership for new Outlier
# prices even if the kit has never sold the product at that price.
BARE = re.compile(r'(?:Outlier(?: Pro| Lifetime Licence)?(?: is| costs|:| at)? |'
                  r'Pro(?: is|:)? (?=\$[\d.]+ once))(' + PRICE + ')')
COPILOT = ('a $39 Pro+ plan', 'Pro+ $39 with $70', 'Enterprise $39 per granted seat',
           '$10 / $39 / $100 monthly', '$39 Enterprise seat prices')


def pages():
    files = subprocess.check_output(["git", "ls-files", "-z", "*.html"], cwd=ROOT)
    return [name for name in files.decode().split("\0") if name]


def assigned(name):
    p = Path(name)
    if name in BOX_ONLY_PAGES:
        return True
    return p.name == "index.html" and p.parts[0] not in {"_seo_build", "css", "fonts", ".github"}


def unmarked(name, text):
    """Refuse ambiguous new prose instead of guessing whose price it is."""
    text = re.sub(r'<!--.*?-->|<(script|style)\b[^>]*>.*?</\1>', '', text, flags=re.S)
    for carrier in (PRODUCT, LINE, HERO, PACK, PRICING_BUY_OFFER):
        text = carrier.sub('', text)
    if name == "vs/outlier-vs-github-copilot/index.html":
        for phrase in COPILOT:
            text = text.replace(phrase, '', 1)
    if name == "data/local-ai-math-word-problems-mac/index.html":
        # The model counted only two children. Preserve both the wrong answer
        # and its explanation, without exempting any other amount on the page.
        text = text.replace("2 adults and 3 children</td><td>$46.50</td><td>$39</td>", "", 1)
        text = text.replace("The ticket answer, $39, is what 2 adults and 2 children would pay.", "", 1)
    if name == "vs/otter-ai-alternative-local/index.html":
        # Otter's own monthly price is the same amount as Outlier's sale price.
        text = text.replace("Pro $16.99/user/month billed monthly", "", 1)
    if name == "learn/api-key-or-ai-plan-cost/index.html":
        # GitHub Copilot's own three monthly prices.
        text = text.replace("<td>$10, $39, $100</td>", "", 1)
    visible = unescape(re.sub(r'<[^>]*>', '', text))
    return KNOWN.findall(visible) + [m[1] for m in BARE.finditer(visible) if m[1] not in AMOUNTS]


def hero_span(offer):
    hidden = "" if offer.hero else " hidden"
    return f'<span data-sale-offer{hidden}>{offer.hero}</span>'


def sale_line(offer, once=False, *, top=False):
    """once: the first screen of the home page. js/year-sale.js keeps the word when js/offer-price.js writes the line again."""
    hidden = "" if offer.hero else " hidden"
    line = offer.once_line if once else offer.line
    if top and line:
        prefix, then = line.rsplit(" Then ", 1)
        line = f'{prefix} <span class="pbox-next">Then {then}</span>'
    return f'{hidden}>{line}</p>'


def mark_box(text):
    """Recognize fresh output from product_box.py without touching rival cells."""
    return re.sub(r'(<p class="pbox-price">Outlier Pro|Free: Nano \+ Lite\. Pro)(: '
                  + PRICE + r' once)', r'\1<span data-pbox-regular>\2</span>', text)


def render(text, offer, name=None):
    """Keep the page byte-for-byte outside the marked fields and loader."""
    def metadata(match):
        s = re.sub(COPY, lambda m: m[1] + offer.price, match[0])
        s = re.sub(PAID, lambda m: m[1] + offer.schema, s)
        s = re.sub(DATED, lambda m: m[1] + (offer.until and ' ' + offer.until), s)
        s = re.sub(FREE_PRO, lambda m: m[1] + offer.deal, s)
        return re.sub(BUNDLE, lambda m: m[1] + offer.bundle, s)

    text = META_COPY.sub(metadata, mark_box(text))
    text = HERO.sub(hero_span(offer), text)
    text = PRICING_BUY_OFFER.sub(lambda m: m[1] + (offer.hero or f", {offer.once}") + m[2], text)
    text = LINE.sub(lambda m: m[1] + sale_line(offer, 'class="offer once"' in m[1],
                                              top='class="pbox-offer"' in m[1]), text)
    if offer.valid:
        day = date.fromisoformat(offer.valid) + timedelta(days=1)
        text = NEXT.sub(lambda m: f'{m[1]}{offer.then} from {day:%B} {day.day}{m[2]}', text)
    text = PACK.sub(lambda m: m[1] + offer.bundle + m[2], text)
    text = PRODUCT.sub(lambda m: m[1] + offer.price, text)
    text = LOADER.sub("", text)
    if name is None or wants_space(name):
        text = add_space(text)
    return text.replace("<head>", "<head>\n" + TAG.rstrip(), 1)


def dated(text, day, name):
    # Legal dates track policy edits. The noindex 404 has no dateline or schema.
    if name in BOX_ONLY_PAGES:
        return text
    for rx in (JSONLD, META):
        text = rx.sub(lambda m: m[1] + day + m[3], text)
    if not JSONLD.search(text):
        schema = '<script type="application/ld+json">{"@context":"https://schema.org",' \
                 '"@type":"WebPage","dateModified":"' + day + '"}</script>\n'
        text = LOADER.sub(lambda m: m[0].rstrip('\n') + '\n' + schema, text, count=1)
    text = re.sub(r'Last updated <time datetime="[^"]+">[^<]+</time>',
                  f'Last updated <time datetime="{day}">{day}</time>', text)
    text = re.sub(r'(?:Last updated |(?<=class="updated-pill">)Updated )'
                  r'(?:\d{4}-\d\d-\d\d|(?:\d+ )?\w+ \d{4})', "Last updated " + day, text)
    text = re.sub(r'Last updated: \d{4}-\d\d-\d\d', 'Last updated: ' + day, text)
    if not re.search(r'Last updated:? (?:<time |\d{4}-)', text):
        footer = 'outlier.host</a></span>'
        if footer not in text:
            raise ValueError('Add a visible Last updated dateline to this page')
        text = text.replace(footer, f'outlier.host</a> · Last updated {day}</span>', 1)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--write', action='store_true')
    action.add_argument('--check', action='store_true')
    parser.add_argument('--now')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    if args.now:
        now = datetime.fromisoformat(args.now.replace('Z', '+00:00'))
        if not now.tzinfo:
            now = now.replace(tzinfo=timezone.utc)
    offer = offer_at(now)
    day = offer_date(now)
    changes = {}
    count = carriers = 0
    outside = []
    for name in pages():
        path = ROOT / name
        raw = path.read_text()
        if not assigned(name):
            if KNOWN.search(raw) and name != 'thank-you.html':
                outside.append(name)
            continue
        marked = mark_box(raw)
        if unmarked(name, marked):
            print(f"{name}: review unmarked price and wrap Outlier amounts in <span data-pro>")
            print("Run python3 scripts/apply_offer.py --write")
            return 1
        fields = (PRODUCT, HERO, PACK, LINE, PRICING_BUY_OFFER)
        if not any(rx.search(marked) for rx in fields):
            continue
        count += 1
        carriers += sum(len(rx.findall(marked)) for rx in fields)
        new = render(raw, offer, name)
        if len(LOADER.findall(new)) != 1:
            raise ValueError(f'{name}: missing offer loader')
        if new != raw:
            keep = name in OFFER_PAGES
            if main_text(raw, keep_offer=keep) != main_text(new, keep_offer=keep):
                new = dated(new, day, name)
            changes[path] = new

    llms = ROOT / "llms.txt"
    copy, n = re.subn(LLMS_PRICES, lambda m: dated_prices(now), llms.read_text())
    if n != 2:
        raise ValueError("Review llms.txt price lines")
    for path, new in [(llms, copy), (ROOT / 'js/offer-price.js', javascript())]:
        if path.read_text() != new:
            changes[path] = new
    print(f'{offer.price}, bundle {offer.bundle}: {carriers} display carriers on {count} assigned pages. '
          f'{len(outside)} price pages outside scope.')
    if outside:
        print('Review:', *outside)
        return 1
    if args.write:
        for path, new in changes.items():
            path.write_text(new)
        print(f'Wrote {len(changes)} files')
    elif changes:
        print(f'{len(changes)} stale files:', *(p.relative_to(ROOT) for p in changes))
        print('Run python3 scripts/apply_offer.py --write')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
