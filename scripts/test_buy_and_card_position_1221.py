#!/usr/bin/env python3
"""Buy sits beside Download and the price card comes right after the buttons, as on 2 December 2026.

The CEO's order of 21 December, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md: Buy clicks fell from 3.2 to 0.5 per 100
visitors after Buy dropped to its own row and the price card moved down. Measured in a browser, Buy / price card, from the top:

  width    2 Dec (f3de14362)   21 Dec before (b4a81bda6)
  390 px   592 / 1603          675 / 2806
  1280 px  569 / 782           626 / 1556
"""

from pathlib import Path
import re

HOME = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")


def hero(page):
    return page.split('<section class="hero">', 1)[1].split("</section>", 1)[0]


def buy_follows_download(page):
    """Nothing but white space between the two buttons."""
    return bool(re.search(r'<a class="btn btn-primary hero-download"(?:(?!</a>).)*</a>\s*<a class="btn btn-ghost" data-buy="hero"',
                          hero(page), re.S))


def lines_above_card(page):
    """The text blocks a reader passes between the buttons and the price card."""
    between = hero(page).split('<div class="cta-row hero-top-cta">', 1)[1].split("data-price-card>", 1)[0].split("</div>", 1)[1]
    return re.findall(r'<(?:p|div) class="([a-z-]+)', between)


def buy_shares_the_row(page):
    return '@media (min-width:561px){.hero-top-cta [data-buy="hero"]{max-width:calc(100% - 17.5rem);}}' in page


def test_buy_comes_straight_after_download():
    assert buy_follows_download(HOME)
    assert not buy_follows_download(HOME.replace('<a class="btn btn-ghost" data-buy="hero"', '<p>x</p><a class="btn btn-ghost" data-buy="hero"', 1))


def test_buy_keeps_the_same_row_on_a_computer():
    assert buy_shares_the_row(HOME)
    assert not buy_shares_the_row(HOME.replace("calc(100% - 17.5rem)", "100%"))


def test_only_the_short_lines_sit_above_the_price_card():
    # 23 Dec 2026 (CEO): the three scores stand beside the card again, as on 28 November, so they come before it here.
    assert [line for line in lines_above_card(HOME) if not line.startswith("hp")] == [
        "hero-price", "trust", "phone-link", "win-link", "hero-proof", "future-line", "sub", "nosub"]
    moved = HOME.replace('<p class="hero-price">', '<div class="hero-details"></div><p class="hero-price">', 1)
    assert lines_above_card(moved) != lines_above_card(HOME)


def test_a_phone_shows_the_card_before_the_details():
    phone = re.search(r"@media \(max-width:560px\)\{((?:[^{}]|\{[^{}]*\})*)\}", HOME)[1]
    assert ".hero .wrap > .nosub{order:2;}" in phone and ".hero .wrap > *{order:3;}" in phone
    assert ".hero .wrap > .hero-more{order:3;" in HOME


def test_every_moved_line_is_still_on_the_page():
    more = hero(HOME).split('<div class="hero-more">', 1)[1]
    for name in ("hero-fits", "hero-details", "hero-after", "hero-who", "hero-maker"):
        assert len(re.findall(rf'class="{name}\b', hero(HOME))) == 1 and re.search(rf'class="{name}\b', more), name
