"""Run with the offline browser tests outside the build sandbox."""
import pytest

from test_tap_safety_1216 import ROOT, WIDTHS, browser, computer, load  # noqa: F401 (pytest fixtures)


@pytest.mark.parametrize("width", WIDTHS)
def test_phone_pricing_layout(load, width):
    check_layout(load, width, phone=True)


def test_computer_pricing_layout(computer):
    _, open_page = computer
    check_layout(open_page, 1280, phone=False)


def check_layout(load, width, phone):
    page, _ = load("/pricing/", width=width, delay=True)

    def positions():
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        buttons = []
        for spot in ("answer", "end"):
            box = page.locator(f'[data-pbox="{spot}"]')
            advice = box.locator(".pro-fit").bounding_box()
            buy = box.locator(".pbox-buy").bounding_box()
            row = box.locator(".pbox-btns").bounding_box()
            table = box.locator(".pro-memory").bounding_box()
            assert advice and buy and row and table
            assert advice["y"] + advice["height"] <= buy["y"]
            assert row["y"] + row["height"] <= table["y"]
            assert table["x"] >= 0 and table["x"] + table["width"] <= width
            if phone:
                note = box.locator(".mac-only-note").bounding_box()
                assert note and table["y"] + table["height"] <= note["y"]
            buttons.append(buy)
        return buttons

    before = positions()
    page.evaluate("""code => {
        const script = document.createElement('script');
        script.dataset.app = 'outlier';
        script.textContent = code;
        document.head.append(script);
    }""", (ROOT / "sale-bar.js").read_text(encoding="utf-8"))
    assert page.locator(".kc-sale-left").count() == 1
    assert positions() == before
