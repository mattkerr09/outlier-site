#!/usr/bin/env python3
"""Check the regular and sale prices near the home page buttons."""

from pathlib import Path
from offer_source import current
import re

from founding_offer_strip import CARD_COMMENT_NEW
from typed_url_pages import is_sale

HOME = Path(__file__).resolve().parents[1] / "index.html"
PROMISE = "AI that runs on your computer, with no data center. Private, offline, yours. Free to start. "
REGULAR_PRICE = r"Pro is <span data-pbox-regular>([^<]*)</span>"
PRICE = REGULAR_PRICE + r"<span data-pbox-founding hidden>([^<]*)</span>"


def check_no_sale_copy(page):
    for marker in ("data-pbox-founding", "data-founding"):
        assert marker not in page, f"sale markup remains: {marker}"
    for word in ("16.99", "34.99", "Black Friday"):
        assert word not in page, f"static sale price or wording remains: {word}"


def check_no_home_sale_copy(page):
    # The strip writes this exact history note after removing the sale branch.
    check_no_sale_copy(page.replace(CARD_COMMENT_NEW, "", 1))


def check(page):
    descriptions = re.findall(r'<meta name="description" content="([^"]*)">', page)
    assert len(descriptions) == 1, "expected one meta description"
    description = descriptions[0]
    # 23 Dec 2026 (CEO): Google, Bing and ChatGPT read this line, so it names the price checkout charges, from the sale source.
    assert description == f"{PROMISE}Pro is {current().deal}." and len(description) < 160, description

    hero = re.search(r'<section class="hero">(.*?)</section>', page, re.S)
    assert hero, "hero section missing"
    price_area = re.search(
        r'<div class="cta-row hero-top-cta">.*?</div>\s*'
        # 23 Dec 2026 (CEO): the scores moved up beside the card, and the job links stand here in the page's order.
        r'<nav class="hero-jobs"[^>]*>(?:(?!</nav>).)*</nav>\s*'
        r'<p class="hero-price">Free to download\. (.*?), with a 30-day refund\.</p>\s*'
        r'<p class="trust">[^<]*</p>\s*<p class="phone-link">',
        hero[1],
        re.S,
    )
    assert price_area, "hero buttons, price line, trust line or phone line missing"
    assert price_area[1].count("data-pbox-regular") == 1, "expected one hero regular price"
    sale = is_sale("index.html", page)
    if sale:
        assert price_area[1].count("data-pbox-founding") == 1, "expected one hero sale price"
        hero_price = re.fullmatch(PRICE, price_area[1])
        assert hero_price and hero_price[1] == "$39 once", "hero price or hidden sale span missing"
    else:
        check_no_home_sale_copy(page)
        hero_price = re.fullmatch(REGULAR_PRICE, price_area[1])
        assert hero_price and hero_price[1] == current().once, "expected one current hero price"

    pricing = re.search(r'<section id="pricing">(.*?)</section>', page, re.S)
    assert pricing, "pricing section missing"
    pricing_heading = re.search(r"<h2>(.*?)</h2>", pricing[1], re.S)
    assert pricing_heading, "pricing heading missing"
    if sale:
        pricing_price = re.search(PRICE, pricing_heading[1])
        assert pricing_price and hero_price[2] == pricing_price[2], "hero and pricing sale wording differ"
    else:
        pricing_price = re.search(REGULAR_PRICE, pricing_heading[1])
        assert pricing_price and pricing_price[1] == current().once, "pricing heading must match the current offer"


if __name__ == "__main__":
    check(HOME.read_text(encoding="utf-8"))
    print("PASS: the meta description is the approved promise and the hero shows the price early")
