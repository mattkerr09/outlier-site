#!/usr/bin/env python3
"""Check the home hero's first-screen actions, price, and screenshot."""

from html import unescape
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from windows_switch import RECORD, live_installer_url

HOME = Path(__file__).resolve().parents[1] / "index.html"
LOOK_OWN_CSS = HOME.parent / "css" / "look-own.css"


def home():
    return re.sub(r"<!--.*?-->", "", HOME.read_text(encoding="utf-8"), flags=re.S)


def home_css():
    return LOOK_OWN_CSS.read_text(encoding="utf-8") + "\n" + home()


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
    actions = re.findall(r"(<a\b[^>]*>)(.*?)</a>", row[1], re.S)
    assert [visible_text(label) for _, label in actions] == ["Buy Outlier Pro", "Download for Mac"]
    buy, download = [tag for tag, _ in actions]
    assert 'class="btn btn-primary"' in buy and 'data-buy="hero"' in buy
    assert 'href="https://outlier.host/buy/outlier?src=home-hero"' in buy
    assert download == downloads[0] and 'class="btn btn-ghost"' in download


def test_hero_price():
    page = home()
    markup = hero(page)
    assert not re.search(r'class="[^"]*\bcta-bar\b', markup), "old CTA bar remains"
    price = re.search(r'<p class="hero-price">([^\n]*?)</p>\s*'
                      r'<p class="hero-price" data-hero-sale hidden></p>\s*'
                      r'<p class="hero-price" data-hero-reasons>([^<]+)</p>\s*<div class="cta-row hero-top-cta">', markup)
    assert price, "price and reasons must precede the first buttons in normal text"
    assert price[1] == 'Outlier Pro is <span data-pbox-regular>$39 once</span> for a lifetime licence. No subscription.'
    assert price[2] == "Runs on your own chip. Chat privately with Wi-Fi off. Pro adds bigger models and the coding agent."
    style = re.search(r"\.hero-price\s*\{([^{}]+)\}", home_css())
    assert style and not re.search(r"font(?:-size|-family)?\s*:", style[1]), "price must inherit body type"


def test_hero_layout():
    page = home_css()
    media_rules = r"\s*\{((?:[^{}]|\{[^{}]*\})*)\}"
    phone = re.search(r"@media \(max-width:640px\)" + media_rules, page)
    assert phone, "missing phone hero rules"
    for selector in (".hero-price", ".hero-top-cta", ".mac-only-note"):
        assert re.search(r"\.hero-intro > " + re.escape(selector) + r"\b[^{}]*\{\s*order:1\b", phone[1]), (
            f"{selector} must use the phone headline's order"
        )
    desktop = re.search(r"@media \(min-width:1200px\)" + media_rules, page)
    assert desktop and re.search(r"\[data-price-card\]\s*\{\s*grid-column:2\s*;", desktop[1]), (
        "price card must use the right desktop column"
    )


def test_hero_copy():
    markup = hero(home())
    if live_installer_url(HOME.parent / RECORD) is not None:
        tagline = "Private AI chat and coding assistant · Mac and Windows"
        privacy = "Private and offline on Mac and Windows."
    else:
        tagline = "Private AI chat and coding assistant · runs on your Mac · notarized by Apple"
        privacy = "Private and offline, on your&nbsp;Mac."
    eyebrow = re.search(r'<div class="eyebrow[^"]*">(.*?)</div>', markup, re.S)
    assert eyebrow and visible_text(eyebrow[1]) == tagline
    headline = re.search(r"<h1\b[^>]*>(.*?)</h1>", markup, re.S)
    assert headline and headline[1] == (
        f'AI without the data&nbsp;center.<br><span class="accent">{privacy}</span>'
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
