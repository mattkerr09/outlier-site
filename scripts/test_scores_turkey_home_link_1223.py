#!/usr/bin/env python3
"""CEO order of 23 December 2026 (ORG/sales-work/outlier-order-2026-12-23.txt).

The home description names the price from the sale source, the Turkey line shows only on Turkey's clock, and the ten most-read
articles (Mac and Windows visitors, 9 to 22 December) link to the home page near the top."""
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
import re
import subprocess

import pytest

import apply_offer
from offer_source import offer_at

ROOT = Path(__file__).resolve().parents[1]
ARTICLES = ("learn/what-is-127-0-0-1-8766", "learn/does-chatgpt-use-a-data-center", "vs/mac-vs-pc-for-local-ai",
            "how-to/run-qwen-locally-mac", "vs/mac-vs-nvidia-gpu-local-ai", "vs/4-bit-vs-8-bit-quantization",
            "how-to/run-ai-on-16gb-mac", "vs/m1-vs-m4-for-local-ai", "vs/local-ai-vs-claude-code", "best/local-llm-for-coding")
START = "AI that runs on your computer, with no data center. Private, offline, yours. Free to start. Pro is "
WHEN = {"2026-12-23T12:00:00": "50% off, only $19.50 once until December 24.",
        "2026-12-25T05:00:00": "27% off, only $28.47 once until January 31.",
        "2027-02-01T05:00:00": "$39 once."}


def descriptions(page):
    metas = re.findall(r'<meta (?:name|property)="(?:og:|twitter:)?description" content="([^"]*)">', page)
    return metas + re.findall(r'"@id": "https://outlier\.host/#webpage".*?"description": "([^"]*)"', page)


@pytest.mark.parametrize("when", WHEN)
def test_the_home_description_follows_the_sale(when):
    offer = offer_at(datetime.fromisoformat(when).replace(tzinfo=timezone.utc))
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    now = apply_offer.render(page, offer, "index.html")
    assert descriptions(now) == [START + WHEN[when]] * 4
    # From any sale state to any other, there and back.
    for other in WHEN:
        between = apply_offer.render(now, offer_at(datetime.fromisoformat(other).replace(tzinfo=timezone.utc)), "index.html")
        assert descriptions(apply_offer.render(between, offer, "index.html")) == [START + WHEN[when]] * 4


@pytest.mark.parametrize("when", WHEN)
def test_the_browser_writes_the_same_description(when, tmp_path):
    """js/offer-price.js itself, on the page as it stands, with the clock at each date."""
    js = (ROOT / "js/offer-price.js").read_text(encoding="utf-8")
    text = descriptions((ROOT / "index.html").read_text(encoding="utf-8"))[0]
    run = """const meta={tagName:'META',content:process.argv[1]};Date.now=()=>Date.parse(process.argv[2]+'Z');
      globalThis.document={body:null,querySelector:()=>null,addEventListener(){},querySelectorAll:s=>s.startsWith('meta')?[meta]:[]};
      globalThis.addEventListener=()=>{};globalThis.setTimeout=()=>0;globalThis.clearTimeout=()=>{};
      (0,eval)(process.argv[3]);process.stdout.write(meta.content)"""
    out = subprocess.run(["node", "-e", run, text, when, js], capture_output=True, text=True, check=True).stdout
    assert out == START + WHEN[when]


@pytest.mark.parametrize("zone,shown", [("Europe/Istanbul", True), ("Asia/Istanbul", True), ("Turkey", True),
                                        ("America/New_York", False), ("Europe/Athens", False), ("UTC", False)])
def test_the_turkey_line_shows_only_on_turkeys_clock(zone, shown):
    page = (ROOT / "pricing/index.html").read_text(encoding="utf-8")
    script, = re.findall(r'</span><script>(if\(/Istanbul.*?)</script>', page)
    run = "const e={hidden:true};globalThis.document={querySelector:s=>s==='[data-turkey]'?e:null};(0,eval)(process.argv[1]);process.stdout.write(String(!e.hidden))"
    out = subprocess.run(["node", "-e", run, script], capture_output=True, text=True, check=True, env={**__import__("os").environ, "TZ": zone}).stdout
    assert out == str(shown).lower()
    assert page.index("data-turkey hidden") < page.index(script)


@pytest.mark.parametrize("article", ARTICLES)
def test_a_most_read_article_links_home_near_the_top(article):
    page = (ROOT / article / "index.html").read_text(encoding="utf-8")
    body = page.split("</h1>", 1)[1].split("<h2", 1)[0]
    links = re.findall(r'<p>[^<]*<a href="/">([^<]+)</a>[^<]*</p>', body)
    # After the quick answer and its Buy box, so neither moves.
    assert "/\">Outlier" not in re.search(r'<div class="quick-answer">.*?</div>', page, re.S)[0]
    assert len(links) == 1 and unescape(links[0]).startswith("Outlier")
