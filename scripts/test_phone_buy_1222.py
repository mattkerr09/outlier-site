"""A real phone-size page: nothing slides sideways, and there is one Buy near the answer with its requirements under it.

Merge Desk found the slides and the far Buy links on 2026-12-22: 12 of these pages slid at 390 or 320 px, and on the GGUF page the
first Buy link was 11,060 px down. Offline; no checkout is opened (test_tap_safety_1216.opener stops /buy/ and /dl/).
"""
import pytest

import product_box
from test_tap_safety_1216 import browser, load  # noqa: F401  (pytest fixtures)

GGUF = "vs/gguf-vs-mlx-model-formats"
SLID = """how-to/fix-local-ai-wont-load-mac how-to/use-open-webui-with-outlier learn/does-thinking-mode-help-math
    how-to/organize-ai-chats-into-projects-mac learn/self-healing-builds-explained how-to/run-long-ai-jobs-unattended-mac
    how-to/install-local-ai-on-mac how-to/run-deep-research-locally-mac learn/how-local-ai-gets-smarter
    best/best-ai-assistant-mac-2026 how-to/compare-ai-models-side-by-side-mac learn/how-often-ai-code-edits-fail""".split()

SHOWN = """() => {
  const seen = s => [...document.querySelectorAll(s)].filter(e => e.getBoundingClientRect().height > 1)
      .map(e => e.getBoundingClientRect()).map(r => [r.top + scrollY, r.bottom + scrollY]);
  const both = c => seen(`[data-pbox=topbuy] ${c}, [data-pbox=answer] ${c}`);
  return {buy: both('.pbox-buy'), terms: both('.pbox-req'), first: seen('main a[href*="/buy/"], body a[href*="/buy/"]')[0]};
}"""


@pytest.mark.parametrize("width", [390, 320])
@pytest.mark.parametrize("page", SLID + [GGUF])
def test_a_phone_page_does_not_slide_sideways(load, page, width):
    p, _ = load(f"/{page}/", width=width)
    assert p.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)") <= width


@pytest.mark.parametrize("width,limit", [(390, 1700), (320, 2200)])
def test_the_gguf_page_has_buy_near_its_answer(load, width, limit):
    p, _ = load(f"/{GGUF}/", width=width)
    assert p.evaluate(SHOWN)["first"][0] < limit


@pytest.mark.parametrize("width", [320, 375, 390, 560, 561, 1280])
@pytest.mark.parametrize("page", ["learn/what-is-a-system-prompt", "vs/outlier-vs-aider", "vs/mac-vs-nvidia-gpu-local-ai"])
def test_a_joined_box_shows_one_buy_and_its_requirements_once(load, page, width):
    assert product_box.TOP_BUY[f"{page}/index.html"] == "join"
    p, _ = load(f"/{page}/", width=width)
    shown = p.evaluate(SHOWN)
    assert len(shown["buy"]) == len(shown["terms"]) == 1, shown
    row = p.locator('[data-pbox="topbuy"]')
    if width >= 561:
        assert not row.is_visible()
        return
    line = row.locator("[data-hero-sale]").bounding_box()
    buy = row.locator(".pbox-buy").bounding_box()
    terms = row.locator(".pbox-req").bounding_box()
    assert buy["y"] + buy["height"] <= line["y"]
    assert line["y"] + line["height"] <= terms["y"]
    assert terms["y"] - buy["y"] - buy["height"] - line["height"] < 40
    assert buy["height"] >= 44 and buy["width"] == line["width"] == terms["width"]
    assert buy["x"] == line["x"] == terms["x"]


@pytest.mark.parametrize("width", [320, 375, 390, 430, 560, 561, 1280])
@pytest.mark.parametrize("page", ["about", "best/best-ai-assistant-mac-2026"])
def test_next_price_survives_text_replacement(load, page, width):
    p, _ = load(f"/{page}/", width=width)
    box = p.locator('[data-pbox="topbuy"]')
    if width <= 560:
        buy = box.locator(".pbox-buy").bounding_box()
        price = box.locator("[data-hero-sale]").bounding_box()
        terms = box.locator(".pbox-req").bounding_box()
        assert buy["height"] >= 44 and buy["width"] == price["width"] == terms["width"]
        assert buy["y"] + buy["height"] <= price["y"] < terms["y"]
        if width == 375:
            assert buy["width"] == pytest.approx(303, abs=1)
        if page == "about":
            note = box.locator(".mac-buy-note").bounding_box()
            assert terms["y"] + terms["height"] <= note["y"]
    if box.is_visible():
        offer = box.locator("[data-hero-sale]")
        for rewrite in (False, True):
            if rewrite:
                offer.evaluate("p => p.textContent = p.textContent")
            assert offer.inner_text() == "Only $16.99 until January 31. Then $39."
            assert offer.locator(".pbox-next").evaluate("s => s.getClientRects().length") == 1
    banner = p.locator("body > .kc-sale > span:first-child")
    assert "Then $39." in banner.inner_text()
    assert banner.locator(".pbox-next").evaluate("s => s.getClientRects().length") == 1
