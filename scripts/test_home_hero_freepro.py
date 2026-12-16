"""Check the home hero's plan summary and link to the measured answer."""

from pathlib import Path
from offer_source import current, offer_date
import re

from test_home_first_screen_1207 import hero, home, visible_text
from test_home_says_the_price_early import REGULAR_PRICE
from test_home_stays_leaves_box_1210 import assert_offer_sitemap_date
from test_page_dates_not_after_last_text_change import declared_dates

ROOT = Path(__file__).resolve().parents[1]
MEASUREMENT = "/data/outlier-tier-benchmarks-2026-08/"


def check(page, pricing, measurement):
    markup = hero(page)
    details = re.search(r'<div class="cta-row hero-top-cta">.*?</div>\s*'
                        r'<div class="hero-details">\s*<p>(.*?)</p>\s*<p>(.*?)</p>\s*<p>(.*?)</p>\s*</div>',
                        markup, re.S)
    assert details, "expected the three lines directly after the hero buttons"
    plans, proof, movement = details.groups()
    price = re.search(REGULAR_PRICE, markup)
    assert price and price[1] == current().once, "missing the current price below the hero buttons"

    free = re.search(r'<h2>Free: ([^<]+)</h2>(.*?)<h2>Pro:', pricing, re.S)
    pro = re.search(r'<h2>Pro:[^<]+</h2>(.*?)<h2>', pricing, re.S)
    assert free and pro, "missing plan sections on the pricing page"
    free_context = re.search(r"\b(\d+K) context window\b", visible_text(free[2]))
    pro_text = visible_text(pro[1])
    pro_context = re.search(r"\b(\d+K) context window\b", pro_text)
    tiers = re.search(r"Pro adds (.*?) to " + re.escape(free[1]), pro_text)
    assert free_context and pro_context and tiers and "the coding agent" in pro_text
    model_sizes = []
    for tier in ("Core", "Plus"):
        assert re.search(rf"\b{tier}\b", tiers[1]), f"{tier} must be a Pro tier on the pricing page"
        size = re.search(rf'<div class="tname">Outlier {tier}</div><div class="tbase">[^<]*?-(\d+B)\b', page)
        assert size, f"missing {tier} model size on the home page"
        model_sizes.append(size[1])
    assert plans == (
        f'<a href="/pricing/">Free: {free[1]}, {free_context[1]} context. '
        f'Pro on Mac, <span data-pbox-regular>{price[1]}</span>: the {model_sizes[0]} and {model_sizes[1]} models, '
        f'the coding agent, {pro_context[1]} context.</a>'
    ), "expected one regular price in the plans link to /pricing/"

    replay = re.search(r'<span class="rm-net">([^<]+)</span>', markup)
    sample = re.search(r'<p id="home-sample">(.*?)</p>', measurement, re.S)
    assert replay and sample, "missing the recorded home sample"
    sample_text = visible_text(sample[1])
    assert "recorded 2026-08-18," in sample_text and replay[1] in sample_text
    offline = "work with the Wi-Fi off."
    assert f"Local models {offline}" in visible_text(page)
    assert f"chats {offline}" in visible_text(measurement)
    assert proof == (
        f'Chats {offline} <a href="{MEASUREMENT}#home-sample">On 18 Aug 2026, {replay[1]}.</a>'
    )
    # Matthew Kerr's line, 2026-12-16. The link goes to the page that says what one Mac does and does not change.
    assert movement == (
        'Join the movement: fight data centers, data-centerless AI. '
        '<a href="/learn/fighting-data-centers/">What one Mac changes, and what it doesn\'t.</a>'
    )


def test_home_hero_freepro():
    check(home(), (ROOT / "pricing/index.html").read_text(encoding="utf-8"),
          (ROOT / MEASUREMENT.lstrip("/") / "index.html").read_text(encoding="utf-8"))


def test_home_dates_match_offer_and_edit():
    date = offer_date()
    assert_offer_sitemap_date("/", date)
    assert date and sorted(declared_dates(home())) == [
        ("JSON-LD dateModified", date), ("meta last-modified", date), ("visible", date),
    ]
