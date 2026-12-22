#!/usr/bin/env python3
"""Fail when the stored offer on the live site does not match the clock.

Every price the pages store (box, hero, bundle, meta, JSON-LD, llms.txt) is written by apply_offer.py for the
offer that is on at the moment of the write. Visitors with JavaScript are corrected by js/offer-price.js, but
crawlers and readers without JavaScript see the stored text, so a sale boundary needs a rewrite and a push.

    python3 scripts/verify_live_offer.py                 reads https://outlier.host now
    OUTLIER_OFFER_NOW=2026-12-25T05:00:00Z python3 scripts/verify_live_offer.py
                                                         proves the check FAILS before a boundary rewrite

Ends with "LIVE ok" or "LIVE FAIL" and exits 0 or 1. Reading the live site, not the checkout, is the point.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
import re
import sys
import time
import urllib.request

import apply_offer
from offer_source import javascript, offer_at

HOST = "https://outlier.host"


def now_utc():
    """The clock, or OUTLIER_OFFER_NOW when proving the check fails before a boundary."""
    forced = os.environ.get("OUTLIER_OFFER_NOW")
    if not forced:
        return datetime.now(timezone.utc)
    when = datetime.fromisoformat(forced.replace("Z", "+00:00"))
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def file_name(url):
    """Map a live URL to the repo file that serves it."""
    path = url.split(HOST, 1)[1].split("?", 1)[0].lstrip("/")
    if path == "" or path.endswith("/"):
        return path + "index.html"
    return path


def fetch(url):
    request = urllib.request.Request(f"{url}{'&' if '?' in url else '?'}chk={int(time.time())}",
                                     headers={"User-Agent": "outlier-offer-verify", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return reply.read().decode("utf-8")


def stale_page(name, raw, offer):
    """True when the stored page differs from what apply_offer.py would write for this offer."""
    return apply_offer.render(raw, offer, name) != raw


def wrong_llms_prices(llms, offer):
    """Outlier prices in llms.txt that are not today's; a sale price may say "until" its last day."""
    found = re.findall(apply_offer.PRICE + r"(?= once(?: until [A-Z][a-z]+ \d{1,2})?(?:, activates|\.))", llms)
    return [p for p in found if p != offer.price] if found else ["none found"]


def main():
    when = now_utc()
    offer = offer_at(when)
    urls = sorted(set(re.findall(r"<loc>([^<]+)</loc>", fetch(HOST + "/sitemap.xml"))))
    urls = [u for u in urls if u.startswith(HOST)]
    if len(urls) < 280:
        print(f"LIVE FAIL: sitemap lists only {len(urls)} URLs")
        return 1

    def check(url):
        name = file_name(url)
        if not apply_offer.assigned(name):
            return None
        return None if not stale_page(name, fetch(url), offer) else url

    with ThreadPoolExecutor(max_workers=8) as pool:
        stale = [u for u in pool.map(check, urls) if u]
    llms = fetch(HOST + "/llms.txt")
    wrong_llms = wrong_llms_prices(llms, offer)
    script = fetch(HOST + "/js/offer-price.js")
    script_ok = script == javascript()
    print(f"clock {when.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}Z -> offer {offer.price}, {offer.hero or 'no sale'}; "
          f"{len(urls)} sitemap URLs read, {len(stale)} stale, llms.txt {'ok' if not wrong_llms else 'WRONG ' + str(wrong_llms)}, "
          f"offer-price.js {'ok' if script_ok else 'DIFFERS from the repo generator'}")
    for url in stale[:8]:
        print("  stale:", url)
    if stale or wrong_llms or not script_ok:
        print(f"LIVE FAIL: unexpected stored offer, the clock says '{offer.price}'. "
              f"Run: python3 scripts/apply_offer.py --write, gate, push, then this check again")
        return 1
    print("LIVE ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
