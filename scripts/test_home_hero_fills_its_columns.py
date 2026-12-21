#!/usr/bin/env python3
"""Check the desktop hero layout and preserve the existing phone rules."""

from hashlib import sha256
from pathlib import Path
import re

HOME = Path(__file__).resolve().parents[1] / "index.html"
MEDIA_BODY = rb"\s*\{(?:[^{}]|\{[^{}]*\})*\}"
# The four max-width:640px blocks from 04819b7, in source order.
PHONE_RULES = "e678a9b0803fb7c2c0a079304417f332ffba628c254746a88c6ab451703c4ada"


def rule(css, selector):
    match = re.search(re.escape(selector) + r"\s*\{([^{}]+)\}", css)
    assert match, f"missing rule for {selector}"
    return re.sub(r"\s+", "", match[1]).rstrip(";").split(";")


def check(page):
    phone = re.findall(rb"@media\s*\(max-width:\s*640px\)" + MEDIA_BODY, page)
    assert sha256(b"\n".join(phone)).hexdigest() == PHONE_RULES, "phone rules changed"

    desktop = re.search(rb"@media\s*\(min-width:\s*1200px\)" + MEDIA_BODY, page)
    assert desktop, "desktop hero rules missing"
    css = desktop[0].decode("utf-8")
    grid = rule(css, ".hero .wrap")
    assert "display:grid" in grid and "grid-template-columns:minmax(0,36.5rem)minmax(0,1fr)" in grid, (
        "expected two desktop hero columns"
    )
    assert {"grid-column:1", "grid-row:2/span3"} <= set(rule(css, ".hero .wrap > .hero-intro")), (
        "the intro must end above the price card"
    )
    assert {"grid-column:2", "grid-row:2"} <= set(rule(css, ".hero .wrap > .hero-shot")), (
        "the real screenshot belongs at the top of the right column, above the fold"
    )
    # a6da160ad: the price and Why pay cards share the row just before the demo.
    assert "grid-row:5" in rule(css, ".hero .wrap > .nosub")
    assert "grid-column:1" in rule(css, ".hero .wrap > [data-price-card]")
    assert "grid-column:2" in rule(css, ".hero .wrap > .nosub.whypay")
    # 21 Dec 2026 (CEO, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md): on 2 December (f3de14362) the price
    # card came right after the hero buttons. Lines added on 10 to 17 December had pushed it down, so they now sit below it.
    assert {"grid-column:1", "grid-row:6"} <= set(rule(css, ".hero .wrap > .hero-more"))
    assert {"grid-column:1/-1", "grid-row:7"} <= set(rule(css, ".hero .showcase"))

    fallback = page[:desktop.start()].decode("utf-8")
    assert "display:contents" in rule(fallback, ".hero-intro"), "the intro wrapper must have no box below 1200px"
    assert "order:1" in rule(fallback, ".hero-intro > h1"), "keep the headline ahead of the phone buttons"
    assert "order:3" in rule(fallback, ".hero .wrap > .hero-more"), "keep the detail lines after the price card on a phone"
    assert "order:2" in rule(fallback, ".hero .wrap > .nosub"), "the price card comes right after the phone's first block"
    styles = page.decode("utf-8").split("</head>", 1)[0]
    assert "grid-template-columns:1fr1fr" in rule(styles, ".price-card")
    assert re.search(r"@media\s*\(max-width:560px\)\s*\{\s*\.price-card\{grid-template-columns:1fr;", styles)

    hero = page.decode("utf-8").split('<section class="hero">', 1)[1].split('</figure>', 1)[0]
    intro, rest = hero.split('\n    </div>\n      <p class="future-line', 1)
    assert re.search(r'<div class="hero-intro">\s*<h1\b.*?class="cta-row hero-top-cta".*?class="hero-price"', intro, re.S), (
        "the headline, buttons and price must be grouped in reading order"
    )
    assert not re.search(r'class="hero-(?:details|maker|proof|fits|after|who)\b', intro), "detail lines belong below the price card"
    assert re.search(r'<p class="sub\b.*?data-price-card>.*?class="pc-col pc-pro".*?'
                     r'<ul class="pc-list">.*?class="nosub whypay\b.*?class="hero-more".*?class="hero-maker\b.*?class="hero-proof\b'
                     r'.*?class="showcase\b', rest, re.S), (
        "keep the description, price card with its Pro list, Why pay card, detail lines and demo in reading order"
    )


def test_home_hero_fills_its_columns():
    check(HOME.read_bytes())


if __name__ == "__main__":
    test_home_hero_fills_its_columns()
    print("PASS: the desktop hero puts the price card on the left beside Why pay")
