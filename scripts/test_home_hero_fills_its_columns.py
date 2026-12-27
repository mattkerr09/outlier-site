#!/usr/bin/env python3
"""The two-column opening and examples stack in reading order on small screens."""
from pathlib import Path
import re

from test_home_first_screen_1207 import hero, home

ROOT = Path(__file__).resolve().parents[1]


def rule(css, selector):
    match = re.search(re.escape(selector) + r"\s*\{([^{}]+)\}", css)
    assert match, f"missing rule for {selector}"
    return re.sub(r"\s+", "", match[1]).rstrip(";").split(";")


def test_home_hero_fills_its_columns():
    page = home()
    assert re.search(r'<link rel="stylesheet" href="/css/outlier-home\.css\?v=[0-9a-f]{8}">', page)
    css = (ROOT / "css/outlier-home.css").read_text()
    # The sheet now sits beside the headline. It used to sit below both
    # intro columns and the cropped screenshot could omit the function.
    mobile, wide = css.split("@media (min-width: 960px)", 1)
    assert {"display:grid", "grid-template-columns:minmax(0,1fr)"} <= set(rule(mobile, ".hero .wrap"))
    assert "grid-template-columns:minmax(0,1.08fr)minmax(0,1fr)" in rule(wide, ".hero .wrap")
    assert "width:100%" in rule(mobile, ".samples")
    assert "background:white" in rule(mobile, ".sample.nano")
    assert "background:var(--purple)" in rule(mobile, ".masthead, .hero, #pricing")
    assert "width:100%" in rule(mobile, ".window img")
    assert "object-fit:contain" in rule(mobile, ".window img")
    assert {"white-space:pre-wrap", "overflow-wrap:anywhere"} <= set(rule(mobile, ".transcript"))
    assert "min-height:48px" in rule(mobile, ".button, .btn, .buy")
    markup = hero(page)
    intro, sheet = markup.split('<div class="samples"', 1)
    assert re.search(r'class="hero-intro opening tier">\s*<h1>.*?</h1>\s*<div>\s*'
                     r'<p class="lead">.*?class="cta-row hero-top-cta".*?class="hero-price"', intro, re.S)
    assert not re.search(r'class="hero-(?:details|maker|fits|after|who)\b', intro)
    assert re.search(r'class="sample nano".*?class="question".*?class="result".*?class="byline"', sheet, re.S)
    assert re.search(r'id="app".*?class="sample core".*?class="window".*?class="question".*?'
                     r'class="result transcript".*?class="explanation"', page, re.S)
    assert "reveal" not in intro + sheet.split("</figure>")[0]


if __name__ == "__main__":
    test_home_hero_fills_its_columns()
    print("PASS: headline and examples share columns and stack at phone width")
