#!/usr/bin/env python3
"""Check the regular and sale prices near the home page buttons."""

from pathlib import Path
import re

from founding_offer_strip import CARD_COMMENT_NEW
from typed_url_pages import is_sale

HOME = Path(__file__).resolve().parents[1] / "index.html"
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
    assert "$39 once" in description and len(description) < 160, description

    hero = re.search(r'<section class="hero">(.*?)</section>', page, re.S)
    assert hero, "hero section missing"
    price_area = re.search(
        r'<p class="hero-price">Outlier (.*?) for a lifetime licence\. No subscription\.</p>\s*'
        r'<p class="hero-price" data-hero-sale hidden></p>\s*'
        r'<p class="hero-price" data-hero-reasons>[^<]+</p>\s*'
        r'<div class="cta-row hero-top-cta">.*?</div>\s*'
        r'<p class="trust">[^<]*30-day refund on Pro</p>',
        hero[1],
        re.S,
    )
    assert price_area, "hero buttons, price line or trust line missing"
    assert re.search(r'<div class="hero-notes">\s*<p class="phone-link">[^<]*'
                     r'<button type="button" data-send-mac-link>', hero[1][price_area.end():]), (
        "hero phone link missing after the price area"
    )
    assert price_area[1].count("data-pbox-regular") == 1, "expected one hero regular price"
    sale = is_sale("index.html", page)
    if sale:
        assert price_area[1].count("data-pbox-founding") == 1, "expected one hero sale price"
        hero_price = re.fullmatch(PRICE, price_area[1])
        assert hero_price and hero_price[1] == "$39 once", "hero price or hidden sale span missing"
    else:
        check_no_home_sale_copy(page)
        hero_price = re.fullmatch(REGULAR_PRICE, price_area[1])
        assert hero_price and hero_price[1] == "$39 once", "expected one hero price of $39 once"

    pricing = re.search(r'<section id="pricing">(.*?)</section>', page, re.S)
    assert pricing, "pricing section missing"
    pricing_heading = re.search(r"<h2>(.*?)</h2>", pricing[1], re.S)
    assert pricing_heading, "pricing heading missing"
    if sale:
        pricing_price = re.search(PRICE, pricing_heading[1])
        assert pricing_price and hero_price[2] == pricing_price[2], "hero and pricing sale wording differ"
    else:
        pricing_price = re.search(REGULAR_PRICE, pricing_heading[1])
        assert pricing_price and pricing_price[1] == "$39 once", "pricing heading must say $39 once"


if __name__ == "__main__":
    check(HOME.read_text(encoding="utf-8"))
    print("PASS: the meta description and hero show the price early")
