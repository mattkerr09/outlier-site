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
    # 21 Dec 2026 (CEO, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md): the three lines sit in the block
    # below the price card, so the card is back where it was on 2 December.
    details = re.search(r'data-price-card>.*?<div class="hero-more">\s*<p class="hero-fits">[^<]*</p>\s*'
                        r'<p class="hero-after">[^<]*</p>\s*<p class="hero-who">[^<]*</p>\s*<div class="hero-details">\s*<p>(.*?)</p>\s*<p>(.*?)</p>\s*<p>(.*?)</p>\s*</div>',
                        markup, re.S)
    assert details, "expected the three lines at the top of the block below the price card"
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

    sample = re.search(r'<p id="home-sample">(.*?)</p>', measurement, re.S)
    assert sample, "missing the recorded home sample"
    assert "recorded 2026-08-18," in visible_text(sample[1])
    # The 18 Aug recording has no app version on file, so the socket line quotes the versioned 4 Nov capture on this page.
    capture = visible_text(page)
    assert "Captured 2026-11-04 on Outlier 1.11.992 while Core was answering, web search off." in capture
    assert "sampled 22\u00d7 across a 24s answer \u00b7 sockets leaving this Mac: 0" in capture
    assert "socket samples" not in capture
    offline = "work with the Wi-Fi off."
    assert f"Local models {offline}" in visible_text(page)
    assert f"chats {offline}" in visible_text(measurement)
    assert proof == (
        f'Chats {offline} <a href="#why">On 4 Nov 2026 we looked at the AI engine&rsquo;s connections 22 times '
        'during a 24-second Core answer. None left the Mac.</a>'
    )
    # Matthew Kerr's line, 2026-12-16. The link goes to the page that says what one Mac does and does not change.
    assert movement == (
        'Join the movement: fight data centers, data-centerless AI. '
        '<a href="/learn/fighting-data-centers/">What one Mac changes.</a>'
    )


def test_home_hero_freepro():
    check(home(), (ROOT / "pricing/index.html").read_text(encoding="utf-8"),
          (ROOT / MEASUREMENT.lstrip("/") / "index.html").read_text(encoding="utf-8"))


def test_november_price_card():
    markup = hero(home())
    assert markup.count("data-price-card") == 1
    card = markup.split("data-price-card>", 1)[1].split('<div class="nosub whypay', 1)[0]
    free, pro = card.split('<div class="pc-col pc-pro">')
    assert visible_text(free.split('<div class="pc-col">', 1)[1]) == (
        "Free $0 no account Nano (4B) and Lite (9B), offline Local chat and sessions "
        "Quick, Core, Vision 3.8 and Plus are Pro 8K of context per chat (Pro on Mac: up to 128K)"
    )
    assert re.findall(r'<li class="(pc-.)">', free) == ["pc-y", "pc-y", "pc-n", "pc-n"]
    assert visible_text(pro) == (
        f"Pro only {current().once} Mac: all six models and every feature. Windows: Nano and Lite only Up to 3 Macs or PCs, no subscription "
        "Buy Pro 30-day refund, no questions asked "
        # Matthew, 23 Dec 2026 ("Yes, on every app"): the card also says the sale price, its last day and the next price.
        + (current().line + " " if current().line else "") +
        "An M1 or newer Mac on macOS 15+. Memory each model needs: Nano 6 GB, Lite 12 GB, "
        # Quick needs 15.61 GB plus 1.5 GB free, so it cannot load on a 16 GB or 18 GB Mac.
        "Quick, Core and Vision 3.8 24 GB, Plus 64 GB."
    )
    assert re.findall(r'<li class="(pc-.)">', pro) == ["pc-y", "pc-y"]
    assert f'<p class="pc-price" data-pbox-regular>only {current().price} <small>once</small></p>' in pro
    assert re.search(
        r'<a class="btn btn-primary btn-sm pc-buy" data-buy="hero-card" '
        r'href="https://outlier\.host/buy/outlier\?src=home-card" rel="noopener noreferrer nofollow" '
        r'aria-label="Buy Pro, on the Pro card">Buy Pro</a>\s*'
        r'<p class="pc-refund">30-day refund, no questions asked</p>', pro,
    )


def test_home_dates_match_offer_and_edit():
    date = offer_date()
    assert_offer_sitemap_date("/", date)
    assert date and sorted(declared_dates(home())) == [
        ("JSON-LD dateModified", date), ("meta last-modified", date), ("visible", date),
    ]
