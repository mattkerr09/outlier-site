"""1 Jan 2027: on a 1366x768 laptop the home page's Buy button was cut off by the bottom edge and named no price.
Buy must lie wholly inside the first screen, with the price in its label, for Mac and Windows visitors."""
import pytest

from test_tap_safety_1216 import browser, opener, visitor  # noqa: F401  (browser is a fixture)


@pytest.mark.parametrize("system", ["Mac", "Windows"])
def test_buy_is_inside_the_first_screen_with_its_price(browser, system):
    context = visitor(browser, system)
    for load in opener(context, "2027-01-01T12:00:00Z"):
        p, _ = load("/", 1366)
        p.set_viewport_size({"width": 1366, "height": 768})
        p.wait_for_timeout(300)
        buy = p.locator('.hero [data-buy="hero"]')
        box = buy.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 1366, box
        assert box["y"] >= 0 and box["y"] + box["height"] <= 768, box
        assert " ".join(buy.inner_text().split()) == "Buy Outlier Pro, only $16.99 until January 31"
    context.close()
