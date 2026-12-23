#!/usr/bin/env python3
"""Check the home hero's first-screen actions, price, and screenshot."""

from html import unescape
from pathlib import Path
from offer_source import current
import re
from urllib.parse import parse_qs, urlsplit

from windows_switch import RECORD, live_installer_url

HOME = Path(__file__).resolve().parents[1] / "index.html"


def home():
    return re.sub(r"<!--.*?-->", "", HOME.read_text(encoding="utf-8"), flags=re.S)


def hero(page):
    match = re.search(r'^<section class="hero">(.*?)^</section>', page, re.M | re.S)
    assert match, "missing home hero"
    return match[1]


def visible_text(markup):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", markup)).split())


def test_hero_actions():
    markup = hero(home())
    links = re.findall(r"(<a\b[^>]*>)(.*?)</a>", markup, re.S)
    downloads = [tag for tag, label in links if visible_text(label) == "Download for Mac"]
    assert len(downloads) == 1, f"expected one hero Download, found {len(downloads)}"
    href = re.search(r'href="([^"]+)"', downloads[0])
    assert href and parse_qs(urlsplit(unescape(href[1])).query).get("src") == ["home-top"]

    row = re.search(r'<div class="cta-row hero-top-cta">(.*?)</div>', markup, re.S)
    assert row, "missing hero button row"
    # The three job chips sit in the same row, under the funding line; they are not buttons (counted as "Job Click").
    actions = re.findall(r"(<a\b[^>]*>)(.*?)</a>", re.sub(r'<nav class="hero-jobs".*?</nav>', "", row[1], flags=re.S), re.S)
    # 16 Dec (CEO lever L13, replacing the 19:32Z Buy-first ruling): Download is the big first button, Buy the second.
    assert [visible_text(label) for _, label in actions] == ["Download for Mac", "Buy Outlier Pro" + current().hero]
    download, buy = [tag for tag, _ in actions]
    assert 'class="btn btn-ghost"' in buy and 'data-buy="hero"' in buy
    assert 'href="https://outlier.host/buy/outlier?src=home-hero"' in buy
    assert download == downloads[0] and 'class="btn btn-primary hero-download"' in download


def test_hero_price():
    page = home()
    markup = hero(page)
    assert not re.search(r'class="[^"]*\bcta-bar\b', markup), "old CTA bar remains"
    price = re.search(r'<div class="cta-row hero-top-cta">.*?</div>\s*'
                      r'(?:<div class="hero-details">.*?</div>\s*)?<p class="([^"]+)">(.*?)</p>',
                      markup, re.S)
    assert price and price[1] == "hero-price", "price must appear below the buttons in normal text"
    assert price[2] == f'Free to download. Pro is <span data-pbox-regular>{current().once}</span>, with a 30-day refund.'
    style = re.search(r"\.hero-price\s*\{([^{}]+)\}", page)
    assert style and not re.search(r"font(?:-size|-family)?\s*:", style[1]), "price must inherit body type"


def test_hero_layout():
    page = home()
    media_rules = r"\s*\{((?:[^{}]|\{[^{}]*\})*)\}"
    phone = re.search(r"@media \(max-width:560px\)" + media_rules, page)
    assert phone, "missing phone hero rules"
    for selector in (".hero-top-cta", ".mac-only-note"):
        assert re.search(r"\.hero-intro > " + re.escape(selector) + r"\b[^{}]*\{\s*order:1\b", phone[1]), (
            f"{selector} must use the phone headline's order"
        )
    desktop = re.search(r"@media \(min-width:1200px\)" + media_rules, page)
    assert desktop and re.search(r"\[data-price-card\]\s*\{\s*grid-column:1\s*;", desktop[1]), (
        "price card must use the left desktop column"
    )


def test_hero_copy():
    markup = hero(home())
    if live_installer_url(HOME.parent / RECORD) is not None:
        tagline = "Outlier is a private AI chat and coding assistant for Mac and Windows."
        privacy = None
    else:
        tagline = "Outlier is a private AI chat and coding assistant for your Mac."
        privacy = None
    # 23 Dec 2026 (CEO, sales investigation): every buyer the counter saw came through a page that said on its first screen what
    # Pro does. That sentence is back under the headline, in place of the label above it; the label's words lead the support line.
    support = re.search(r'<p class="sub[^"]*">(.*?)</p>', markup, re.S)
    assert support and visible_text(support[1]).startswith(tagline)
    assert "eyebrow" not in markup
    headline = re.search(r"<h1\b[^>]*>(.*?)</h1>", markup, re.S)
    assert privacy is None  # the headline names no platform (Matthew's order, 16 Dec), so both switch states share it
    assert headline and headline[1] == (
        'Fight data&nbsp;centers.<br><span class="accent">Run AI on the computer you already own.</span>'
    )


def test_hero_first_still():
    page = home()
    assert "outlier-install-dmg.webp" not in page, "home still names the installer image"
    row = re.search(r'<figure class="real-screens">\s*<ul>\s*<li><img\b([^>]+)>', hero(page))
    assert row, "missing first real-screens image"
    attrs = dict(re.findall(r'(\w+)="([^"]*)"', row[1]))
    assert (attrs.get("src"), attrs.get("width"), attrs.get("height")) == (
        "/shots/outlier-first-launch.webp", "920", "611"
    )


PRO_LINE = "With Pro it can read your codebase, edit files, run your tests and search the web."


def test_what_pro_does_sits_between_the_headline_and_the_buttons_once():
    markup = hero(home())
    between = re.search(r"</h1>(.*?)<div class=\"cta-row hero-top-cta\">", markup, re.S)[1]
    line = re.search(r'<p class="hero-pro" data-mac-pro>(.*?)</p>', between, re.S)
    assert line and visible_text(line[1]) == PRO_LINE
    assert visible_text(markup).count("read your codebase, edit files") == 1


def test_a_windows_visitor_is_not_promised_the_coding_agent():
    """The coding agent runs on a Mac only, so the line goes away on Windows, where the line under Buy says what Pro adds there."""
    script = re.search(r"data-mac-pro>.*?</p>\s*<script>([^<]*)</script>", hero(home()), re.S)[1]
    assert script == 'if(/Windows/.test(navigator.userAgent))document.querySelector("[data-mac-pro]").hidden=true;'
