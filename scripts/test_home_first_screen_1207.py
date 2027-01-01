#!/usr/bin/env python3
"""Check the home hero's first-screen actions, price, and screenshot."""

from html import unescape
from pathlib import Path
from offer_source import current
import json
import re
from urllib.parse import parse_qs, urlsplit

from windows_switch import HERO_WINDOWS_PRO, RECORD, live_installer_url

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
    actions = re.findall(r"(<a\b[^>]*>)(.*?)</a>", row[1], re.S)
    # The platform-specific alternatives precede the Mac download and Buy pair.
    assert [visible_text(label) for _, label in actions] == [
        "Download for Windows", "Email the Mac link", "Download for Mac", "Buy Outlier Pro" + current().hero,
    ]
    windows, email, download, buy = [tag for tag, _ in actions]
    assert 'href="#windows-download"' in windows and 'href="mailto:?subject=' in email
    assert row[1].count('data-send-mac-link') == 1
    assert 'class="btn btn-ghost"' in buy and 'data-buy="hero"' in buy
    assert 'href="https://outlier.host/buy/outlier?src=home-hero"' in buy
    assert download == downloads[0] and 'class="btn btn-primary hero-download"' in download


def test_hero_price():
    page = home()
    markup = hero(page)
    assert not re.search(r'class="[^"]*\bcta-bar\b', markup), "old CTA bar remains"
    price = re.search(
        r'<div class="cta-row hero-top-cta">(?:(?!</div>).)*data-buy="hero".*?</a>\s*'
        r'<p class="offer once" data-hero-sale( hidden)?>(.*?)</p>\s*'
        r'<p class="hero-price">(.*?)</p>\s*<p class="hero-terms">30-day refund\.</p>\s*</div>', markup, re.S,
    )
    assert price and price[2] == current().once_line and bool(price[1]) == (not current().line)
    assert price[3] == f'Free to download. Pro is <span data-pbox-regular>{current().once}</span>, with a 30-day refund.'
    css = (HOME.parent / "css/outlier-home.css").read_text()
    assert "[data-hero-sale]:not([hidden]) + :is(.hero-price," in css
    assert ".offer, .hero-price { font-size: 18px" in css


def test_hero_layout():
    markup = hero(home())
    assert (markup.index("<h1>") < markup.index('class="lead"') < markup.index("hero-top-cta")
            < markup.index("hero-price") < markup.index('class="samples"'))
    # A single sheet replaces the tab switch. Neither the prompt nor the
    # reply requires a click, JS or an image download.
    sheet = markup.split('<div class="samples"', 1)[1]
    assert sheet.index('class="s-u"') < sheet.index('class="s-an"') < sheet.index('class="s-one"')
    sheet = sheet.split('<aside', 1)[0]
    assert "<input" not in sheet and "<details" not in sheet and "popover" not in sheet
    assert "About Outlier and the downloads" not in markup


def test_hero_copy():
    markup = hero(home())
    if live_installer_url(HOME.parent / RECORD) is not None:
        tagline = "Outlier is a private AI chat and coding assistant for Mac and Windows."
    else:
        tagline = "Outlier is a private AI chat and coding assistant for your Mac."
    support = re.search(r'<p class="sub[^"]*">(.*?)</p>', markup, re.S)
    assert support and visible_text(support[1]).startswith(tagline)
    assert "eyebrow" not in markup
    headline = re.search(r"<h1\b[^>]*>(.*?)</h1>", markup, re.S)
    assert headline and headline[1] == (
        'Fight data&nbsp;centers.<br><span class="accent">Run AI on the computer you already own.</span>'
    )


def test_full_exchange_and_current_window():
    page = home()
    # The old blue setup screens predate this UI. Nano's heat-pump photo
    # cuts off after "This", so it cannot stand for a complete reply either.
    assert "outlier-install-dmg.webp" not in page and "outlier-first-launch" not in page
    assert "heat-pump" not in hero(page)
    # Since 29 December 2026 the scene is a film of the app itself; the words in the page are that recorded run.
    record = json.loads((HOME.parent / "scripts/home_hero_run.json").read_text(encoding="utf-8"))
    assert (record["computer"], record["web_search"]) == ("M1 Ultra Mac", "off")
    asked, said = re.findall(r'<blockquote[^>]*>(.*?)</blockquote>', hero(page))
    assert asked == record["question"]
    assert re.findall(r"<li>(.*?)</li>", said) == record["answer"]
    assert "A practice lease. The answer is from Outlier Nano on an M1 Ultra Mac, web search off." in hero(page)
    window = re.search(r'<a class="window" href="([^"]+)"[^>]*>\s*<img ([^>]+)>', page)
    assert window
    attrs = dict(re.findall(r'(\w+)="([^"]*)"', window[2]))
    assert (attrs["src"], attrs["width"], attrs["height"]) == (
        "/shots/home-core-meeting-rooms.webp", "1600", "1000"
    )
    assert window[1] == attrs["src"] and "Python" in attrs["alt"]
    assert (HOME.parent / attrs["src"][1:]).is_file()


def test_intro_then_project_and_pro_features():
    page = home()
    between = re.search(r'</h1>(.*?)<div class="cta-row hero-top-cta">', hero(page), re.S)[1]
    assert visible_text(between) == (
        "No usage caps. Your chats and files stay on your own computer. Free on Mac and Windows. Pro is one payment. "
        "No usage caps. Your chats and files stay on your own computer. "
        "With Pro it can read your codebase, edit files, run your tests and search the web. "
        "With Pro it can search the web and, on a Mac, read your code, edit files and run your tests."
    )
    project = re.search(r'<section [^>]*id="app"[^>]*>(.*?)</section>', page, re.S)[1]
    assert "On Mac, the Pro coding agent can read your project, change files and run your tests." in project
    plans = page.split('id="features"', 1)[1].split("</section>", 1)[0]
    assert "Mac: all six models and every feature. Windows: Nano and Lite only" in plans
    assert "Web search, projects and memory" in plans and "Coding agent on Mac" in plans


def test_a_windows_visitor_is_not_promised_the_coding_agent():
    page = home()
    pricing = page.split('id="pricing"', 1)[1].split("</section>", 1)[0]
    assert HERO_WINDOWS_PRO in pricing
    assert "The coding agent requires a Mac." in hero(page)
    windows = page.split('id="windows">', 1)[1].split("</section>", 1)[0]
    assert "Windows: Nano and Lite only</a>, even with Pro." in hero(page)
    assert windows.count("<td>Nano and Lite</td>") == 2
    assert "Pro adds web search, projects and memory. The coding agent and larger models need a Mac." in windows
