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
    # The sole plan list now lives in the price section. Cross-check it
    # against /pricing/ instead of requiring another list under the hero.
    plans = visible_text(page.split('id="features"', 1)[1].split("</section>", 1)[0])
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
    assert f"Free Nano (4B) and Lite (9B)" in plans and free[1] == "Nano and Lite"
    assert f"{free_context[1]} of context per chat (Pro on Mac: up to {pro_context[1]})" in plans
    assert "Coding agent on Mac" in plans and "Web search, projects and memory" in plans
    assert model_sizes == ["27B", "397B"]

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
    why = page.split('<section id="why">', 1)[1].split('</section>', 1)[0]
    assert "24-second Core answer on November 4, 2026" in why
    assert "<strong>22</strong> checks" in why and "<strong>0</strong> connections left the Mac" in why
    assert 'data-job="no-data-centers" href="/learn/fighting-data-centers/"' in page.split("<footer", 1)[1]


def test_home_hero_freepro():
    check(home(), (ROOT / "pricing/index.html").read_text(encoding="utf-8"),
          (ROOT / MEASUREMENT.lstrip("/") / "index.html").read_text(encoding="utf-8"))


def test_single_plan_comparison_with_lifetime_offer():
    page = home()
    assert page.count("data-price-card") == 1
    markup = re.search(r'<section [^>]*id="pricing"[^>]*>(.*?)</section>', page, re.S)[1]
    purchase, plans = markup.split("data-price-card>", 1)
    assert "Pay once for Outlier Pro" in purchase
    assert re.findall('data-buy="(.*?)"', markup) == ["lifetime"]
    assert 'data-lt-btn href="https://outlier.host/buy/outlier?src=home-pricing"' in purchase
    assert f'<span data-lt-price>{current().price}</span>' in purchase
    assert purchase.index('data-hero-sale') < purchase.index('data-lt-btn') < purchase.index('30-day refund, no questions asked.')
    assert "up to 3 computers" in purchase and "future model releases for as long as Outlier exists" in purchase
    free, pro = plans.split('<div class="pc-col pc-pro">')
    assert "Nano (4B) and Lite (9B), offline" in free
    assert "Unlimited chat and saved conversations. No account." in free
    assert "8K of context per chat (Pro on Mac: up to 128K)" in free
    assert "Mac: all six models and every feature. Windows: Nano and Lite only" in pro
    assert "Quick, Core, Vision 3.8 and Plus are Pro" in pro
    assert ("An M1 or newer Mac on macOS 15+. Memory each model needs: Nano 6 GB, Lite 12 GB, "
            "Quick, Core and Vision 3.8 24 GB, Plus 64 GB.") in pro
    assert "90 days’ notice and a final release" in pro


def test_home_dates_match_offer_and_edit():
    date = max(offer_date(), "2027-01-02")  # 2027-01-02: the why-Outlier section
    assert_offer_sitemap_date("/", date)
    assert date and sorted(declared_dates(home())) == [
        ("JSON-LD dateModified", date), ("meta last-modified", date), ("visible", date),
    ]
