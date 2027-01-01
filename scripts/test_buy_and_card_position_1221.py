#!/usr/bin/env python3
"""Buy sits beside Download with the price directly below. The plans follow the examples.

The CEO's order of 21 December, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md: Buy clicks fell from 3.2 to 0.5 per 100
visitors after Buy dropped to its own row and the price card moved down. Measured in a browser, Buy / price card, from the top:

  width    2 Dec (f3de14362)   21 Dec before (b4a81bda6)
  390 px   592 / 1603          675 / 2806
  1280 px  569 / 782           626 / 1556
"""

from pathlib import Path
import re

from test_home_hero_fills_its_columns import rule

ROOT = Path(__file__).resolve().parents[1]
HOME = (ROOT / "index.html").read_text(encoding="utf-8")


def hero(page):
    return page.split('<section class="hero">', 1)[1].split("</section>", 1)[0]


def buy_follows_download(page):
    """Nothing but white space between the two buttons."""
    return bool(re.search(r'<a class="btn btn-primary hero-download"(?:(?!</a>).)*</a>\s*<a class="btn btn-ghost" data-buy="hero"',
                          hero(page), re.S))


def lines_after_buy(page):
    intro = hero(page).split('data-buy="hero"', 1)[1].split("</header>", 1)[0]
    return re.findall(r'<(?:p|div) class="([a-z-]+)', intro)


def buy_shares_the_row(page):
    return '@media (min-width:561px){.hero-top-cta [data-buy="hero"]{max-width:calc(100% - 17.5rem);}}' in page


def test_buy_comes_straight_after_download():
    assert buy_follows_download(HOME)
    assert not buy_follows_download(HOME.replace('<a class="btn btn-ghost" data-buy="hero"', '<p>x</p><a class="btn btn-ghost" data-buy="hero"', 1))


def test_buy_keeps_the_same_row_on_a_computer():
    assert buy_shares_the_row(HOME)
    assert not buy_shares_the_row(HOME.replace("calc(100% - 17.5rem)", "100%"))


def test_price_stays_with_buy_and_the_comparison_follows_the_examples():
    # Dec 27: the full comparison moved out of the opening. Both the dated
    # price and its fallback still belong with Buy, before the answer sheet.
    assert lines_after_buy(HOME) == ["offer", "hero-price", "hero-terms", "platform-limit"]
    assert hero(HOME).index('data-hero-sale') < hero(HOME).index('class="hero-price"') < hero(HOME).index('id="demos"')
    assert HOME.count("data-price-card") == 1
    assert (HOME.index('id="coding"') < HOME.index('id="pricing"') < HOME.index("data-price-card")
            < HOME.index('id="models"'))
    moved = HOME.replace('<p class="hero-price">', '<div class="hero-details"></div><p class="hero-price">', 1)
    assert lines_after_buy(moved) != lines_after_buy(HOME)


def test_a_phone_stacks_the_answer_after_buy_and_free_before_pro():
    # The old phone order rules put a card ahead of the setup steps. Setup
    # now opens on request and the two grids use their reading order.
    css = (ROOT / "css/outlier-home.css").read_text(encoding="utf-8")
    base, narrow = css.split("@media (max-width: 600px)", 1)
    phone = narrow.split("@media", 1)[0]
    assert "grid-template-columns:minmax(0,1fr)" in rule(base, ".hero .wrap")
    assert "grid-template-columns:minmax(0,1fr)" in rule(phone, ".price-card")
    assert hero(HOME).index('data-buy="hero"') < hero(HOME).index('id="demos"') < hero(HOME).index('popover id="setup"')
    plans = HOME.split("data-price-card>", 1)[1].split("</section>", 1)[0]
    assert re.findall(r"<h3>(.*?)</h3>", plans) == ["Free", "Pro"]


def test_every_moved_line_is_still_on_the_page():
    more = hero(HOME).split('<div class="hero-more">', 1)[1]
    for name in ("hero-fits", "hero-details", "hero-after", "hero-who", "hero-maker"):
        assert len(re.findall(rf'class="{name}\b', hero(HOME))) == 1 and re.search(rf'class="{name}\b', more), name
