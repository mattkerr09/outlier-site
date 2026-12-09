#!/usr/bin/env python3
"""Check the redesigned hero and preserve the pinned inline phone rules."""

from hashlib import sha256
from pathlib import Path
import re

HOME = Path(__file__).resolve().parents[1] / "index.html"
LOOK_OWN_CSS = HOME.parent / "css" / "look-own.css"
MEDIA_BODY = rb"\s*\{(?:[^{}]|\{[^{}]*\})*\}"
# The four max-width:640px blocks from 04819b7, in source order.
PHONE_RULES = "e678a9b0803fb7c2c0a079304417f332ffba628c254746a88c6ab451703c4ada"


def rule(css, selector):
    match = re.search(r"(?:^|[{},])\s*" + re.escape(selector) + r"(?:\s*,[^{}]*)?\s*\{([^{}]+)\}", css)
    assert match, f"missing rule for {selector}"
    return re.sub(r"\s+", "", match[1]).rstrip(";").split(";")


def check(page, css):
    phone = re.findall(rb"@media\s*\(max-width:\s*640px\)" + MEDIA_BODY, page)
    assert sha256(b"\n".join(phone)).hexdigest() == PHONE_RULES, "phone rules changed"

    desktop = re.search(rb"@media\s*\(min-width:\s*1200px\)" + MEDIA_BODY, css)
    assert desktop, "desktop hero rules missing"
    assert "grid-column:2" in rule(desktop[0].decode("utf-8"), "body.look-own .hero-layout > [data-price-card]"), (
        "keep the cost chart in the right desktop column"
    )
    grid = rule(css.decode("utf-8"), "body.look-own .hero-layout")
    assert {"display:grid", "grid-template-columns:minmax(0,7fr)minmax(0,5fr)"} <= set(grid), (
        "expected two desktop hero columns with a 7/5 split"
    )

    phone_layout = re.search(rb"@media\s*\(max-width:\s*640px\)" + MEDIA_BODY, css)
    assert phone_layout, "scoped phone hero rules missing"
    phone_css = phone_layout[0].decode("utf-8")
    assert "display:grid" in rule(phone_css, "body.look-own .hero-intro"), "phone intro must use a grid"
    for selector in ("h1", ".hero-price", ".hero-top-cta", ".mac-only-note"):
        assert "order:1" in rule(phone_css, f"body.look-own .hero-intro > {selector}"), (
            f"keep {selector} at the top on phones"
        )
    assert not any(prop.startswith("grid-row:") for prop in rule(phone_css, "body.look-own .hero-intro > .hero-price")), (
        "price and buttons must follow their source order"
    )
    assert "order:2" in rule(phone_css, "body.look-own .hero-intro > *"), "maker follows the actions"
    stacked = re.search(rb"@media\s*\(max-width:\s*900px\)" + MEDIA_BODY, css)
    assert stacked and "grid-template-columns:1fr" in rule(stacked[0].decode("utf-8"), "body.look-own .hero-layout"), (
        "the phone chart must stack below the intro"
    )

    html = page.decode("utf-8")
    hero = re.search(r'<section class="hero">(.*?)</section>', html, re.S)
    assert hero, "hero section missing"
    intro = re.search(r'<div class="hero-layout">\s*<div class="hero-intro">(.*?)'
                      r'</div>\s*<figure class="cost-chart" data-price-card\b', hero[1], re.S)
    assert intro, "intro and chart must sit in the left and right columns"
    assert re.search(r'^\s*<h1\b.*?class="hero-price".*?data-hero-reasons.*?'
                     r'class="cta-row hero-top-cta".*?class="hero-maker"', intro[1], re.S), (
        "keep the desktop intro in reading order"
    )
    assert re.search(r'<figure class="cost-chart"[^>]*>.*?</figure>.*?'
                     r'<figure class="real-screens">\s*<ul>\s*<li><img src="/shots/outlier-first-launch.webp"',
                     hero[1], re.S), "the real first-launch screenshot follows the chart in the hero"

    app = re.search(r'<section class="alt" id="app">(.*?)</section>', html[hero.end():], re.S)
    assert app and '<figure class="showcase">' in app[1], "the app demo follows the hero"
    why = re.search(r'<section id="why">\s*<div class="wrap">\s*<div class="whypay">.*?'
                    r'<ul class="whypay-list">(.*?)</ul>', html, re.S)
    assert why and why[1].count("<li>") == 3, "all three Why pay items belong in the separate Why section"
    pricing = re.search(r'<section id="pricing">(.*?)</section>', html, re.S)
    assert pricing and re.search(r'<div class="price-card" data-price-card>.*?class="pc-col pc-pro".*?'
                                 r'<ul class="pc-list">', pricing[1], re.S), (
        "keep the price card with its Pro list in Pricing"
    )


def test_hero_fills_its_columns():
    check(HOME.read_bytes(), LOOK_OWN_CSS.read_bytes())


if __name__ == "__main__":
    test_hero_fills_its_columns()
    print("PASS: two desktop hero columns, phone actions first, and the real screenshot after the chart")
