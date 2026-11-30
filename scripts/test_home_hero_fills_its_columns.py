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
    assert "grid-column:1" in rule(css, ".hero .wrap > .hero-intro"), "intro belongs on the left"
    assert "grid-row:5" in rule(css, ".hero .wrap > .nosub"), "both cards must share a row"
    assert "grid-column:1" in rule(css, ".hero .wrap > [data-price-card]"), (
        "keep the price card and its Pro list on the left, away from the right-side button"
    )
    assert "grid-column:2" in rule(css, ".hero .wrap > .nosub.whypay"), "the Why pay card belongs beside the price card"

    fallback = page[:desktop.start()].decode("utf-8")
    assert "display:contents" in rule(fallback, ".hero-intro"), "the intro wrapper must have no box below 1200px"
    assert "order:1" in rule(fallback, ".hero-intro > h1"), "keep the headline ahead of the phone buttons"
    assert "order:3" in rule(fallback, ".hero-intro > .hero-maker,.hero-intro > .hero-proof"), (
        "keep the maker and proof after the phone buttons"
    )

    hero = page.decode("utf-8").split('<section class="hero">', 1)[1].split('</figure>', 1)[0]
    intro, rest = hero.split('\n    </div>\n      <p class="future-line', 1)
    assert re.search(r'<div class="hero-intro">\s*<h1\b.*?class="hero-maker\b.*?class="hero-proof\b', intro, re.S), (
        "the headline, maker and proof must be grouped in reading order"
    )
    assert re.search(r'class="cta-bar".*?data-price-card>.*?class="pc-col pc-pro".*?'
                     r'<ul class="pc-list">.*?class="nosub whypay\b.*?class="showcase\b', rest, re.S), (
        "keep the buttons, price card with its Pro list, Why pay card and demo in reading order"
    )


if __name__ == "__main__":
    check(HOME.read_bytes())
    print("PASS: the desktop hero fills both columns, keeps Pro on the left, and preserves the phone rules")
