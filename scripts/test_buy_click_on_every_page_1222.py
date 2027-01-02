"""Every Buy press sends "Buy Click" once, on any page and any computer. Until 22 December only the home page sent it."""
from pathlib import Path

import pytest

from test_tap_safety_1216 import MAC_VISITOR, browser, load, result  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[1]
BUY = 'a[href*="/buy/outlier"]:not([data-buy])'


def buys(p):
    return [e for e in result(p)[0] if e[0] == "Buy Click"]


@pytest.mark.parametrize("init", ["", MAC_VISITOR], ids=["phone", "mac"])
@pytest.mark.parametrize("tapjs", [True, False])
@pytest.mark.parametrize("path, place", [("/pricing/", "pricing-page"), ("/learn/cloud-ai-vs-local-ai-cost/", None)])
def test_a_buy_press_is_counted_once(load, path, place, init, tapjs):
    p, nav = load(path, init=init, tapjs=tapjs)
    link = p.locator(BUY + ":not(.tb a):visible").first  # the page's own button; the bar's Buy is tested in tap_safety
    want = place or link.evaluate("n => new URL(n.href).searchParams.get('src')")
    link.tap()
    assert buys(p) == [["Buy Click", {"placement": want}]]
    assert nav == ["/buy/outlier"]


def test_a_cancelled_press_is_not_counted(load):
    p, nav = load("/pricing/")
    p.evaluate("window.addEventListener('click', e => e.preventDefault())")
    p.locator(BUY + ":visible").first.tap()
    assert buys(p) == [] and nav == []


def test_every_page_with_a_buy_link_loads_the_counter():
    missing = [str(f.relative_to(ROOT)) for f in ROOT.rglob("*.html")
               if 'href="' in (t := f.read_text(encoding="utf-8")) and "/buy/" in t and "/js/mac-only.js?v=" not in t and "node_modules" not in f.parts]
    assert not missing
