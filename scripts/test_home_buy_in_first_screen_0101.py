"""1 Jan 2027: on a 1366x768 laptop the home page's Buy button was cut off by the bottom edge and named no price.
Buy must lie wholly inside the first screen, with the price in its label, for Mac and Windows visitors."""
import pytest

from offer_source import current

from test_tap_safety_1216 import browser, opener, visitor  # noqa: F401  (browser is a fixture)


@pytest.mark.parametrize("height, limit", [(768, 768), (650, 640)])
@pytest.mark.parametrize("system", ["Mac", "Windows"])
def test_buy_is_inside_the_first_screen_with_its_price(browser, system, height, limit):
    context = visitor(browser, system)
    for load in opener(context, "2027-01-01T12:00:00Z"):
        p, _ = load("/", 1366)
        p.set_viewport_size({"width": 1366, "height": height})
        p.wait_for_timeout(300)
        buy = p.locator('.hero [data-buy="hero"]')
        box = buy.bounding_box()
        reason = p.locator(".hero .lead-short").bounding_box()
        assert reason["y"] >= 0 and reason["y"] + reason["height"] <= box["y"], (reason, box)
        assert box["y"] + box["height"] <= limit, box
        offer, terms = p.locator(".hero .hero-top-cta .offer"), p.locator(".hero .hero-top-cta .hero-terms")
        assert terms.is_visible() and not offer.is_visible() and terms.inner_text().endswith("30-day refund.")
        assert terms.evaluate("e => getComputedStyle(e, '::before').content") == '"Free to download. Pro: pay once, $39 from February 1. "'
        assert terms.bounding_box()["height"] < 30, "the line must stay one line"
        does = p.locator(".hero .jobs:visible").bounding_box()
        assert does["y"] >= height or does["y"] + does["height"] <= height, ("cut by the bottom edge", does)
        # The date and price written there must be the running sale's: a changed sale fails here until the line is read again.
        assert current().line == "Only $16.99 until January 31. Then $39.", current().line
        assert box["x"] >= 0 and box["x"] + box["width"] <= 1366, box
        assert box["y"] >= 0 and box["y"] + box["height"] <= 768, box
        assert " ".join(buy.inner_text().split()) == "Buy Outlier Pro, only $16.99 until January 31"
    context.close()


@pytest.mark.parametrize("system", ["Mac", "Windows"])
def test_after_the_sale_buy_and_the_price_line_say_39(browser, system):
    context = visitor(browser, system)
    for load in opener(context, "2027-02-01T05:00:30Z"):
        p, _ = load("/", 1366)
        p.set_viewport_size({"width": 1366, "height": 768})
        p.wait_for_timeout(300)
        buy = p.locator('.hero [data-buy="hero"]')
        assert " ".join(buy.inner_text().split()) == "Buy Outlier Pro"
        assert buy.locator(".btn-label").evaluate("e => getComputedStyle(e, '::after').content") == '", $39"'
        assert p.locator(".hero .hero-price").inner_text() == "Free to download. Pro is $39 once, with a 30-day refund."
        assert not p.locator(".hero .hero-terms").is_visible()
        assert "16.99" not in p.locator("body").inner_text()
        box = buy.bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= 768, box
    context.close()
