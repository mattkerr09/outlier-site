#!/usr/bin/env python3
"""A phone meets a Buy link early, or right after the Quick answer, on every page in the sitemap (CEO, 2026-12-22).

Measured in a browser at 390 px, 112 pages had their first Buy link lower than 1,200 px. This check opens nothing: it
counts the characters a phone shows before the first Buy link in the page's content.
"""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

import pytest

import product_box
import top_download

ROOT = Path(__file__).resolve().parents[1]
#: Characters of visible text a reader passes before Buy. About 1,100 px of a 390 px screen. A long Quick answer comes first
#: all the same: there Buy is the next thing after it, and may be ANSWER_LIMIT characters down (the longest today: 1,463).
LIMIT, ANSWER_LIMIT = 900, 1500
EXCEPTIONS = {
    "index.html": "the home page is frozen and has its own checks",
    "privacy.html": "legal page",
    "terms.html": "legal page",
    # Not fixed: the answer must come within 70 words of the headline (test_measured_answers*.py), so no box can sit above
    # it, and one below it would touch the box that already follows the answer.
    **{f"{page}/index.html": "answer-first rule" for page in (
        "best/free-local-ai-mac", "best/local-ai-for-mac", "best/private-ai-no-cloud", "vs/lm-studio-alternative",
        "vs/mac-native-ai-comparison")},
}
VOID = set("area base br col embed hr img input link meta source track wbr".split())


class BeforeBuy(HTMLParser):
    """Text length before the first content Buy link. Site chrome, hidden blocks and the strip a phone removes do not count."""

    def __init__(self, rel):
        super().__init__(convert_charrefs=True)
        self.keep_strip = rel in top_download.PHONE_SEND_PAGES
        self.stack, self.length, self.found = [], 0, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        out = bool(self.stack and self.stack[-1][1])
        out = (out or tag in {"head", "script", "style", "template", "nav", "header", "footer"} or "hidden" in a
               or a.get("class") in ("foot", "kc-sale") or (a.get("data-pbox") == "top" and not self.keep_strip))
        if tag == "a" and not out and self.found is None and "/buy/" in (a.get("href") or ""):
            self.found = self.length
        if tag not in VOID:
            self.stack.append((tag, out))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if not (self.stack and self.stack[-1][1]):
            self.length += len(" ".join(data.split()))


def before_buy(raw, rel):
    parser = BeforeBuy(rel)
    parser.feed(raw)
    parser.close()
    return parser.found


def sitemap_files():
    for loc in re.findall(r"<loc>([^<]+)</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8")):
        path = urlsplit(loc).path.lstrip("/")
        yield path + "index.html" if not path or path.endswith("/") else path


def late(read):
    bad = {}
    for rel in sitemap_files():
        if rel not in EXCEPTIONS:
            raw = read(rel)
            at = before_buy(raw, rel)
            if at is None or at > (ANSWER_LIMIT if product_box.top_buy_follows_answer(raw) else LIMIT):
                bad[rel] = at
    return bad


def test_every_page_offers_buy_early():
    bad = late(lambda rel: (ROOT / rel).read_text(encoding="utf-8"))
    assert not bad, f"{len(bad)} pages keep Buy too far down (characters before it): {dict(list(bad.items())[:12])}"


def test_the_check_fails_a_page_without_its_top_box():
    rel = "will-it-run/mac-16gb/index.html"
    raw = (ROOT / rel).read_text(encoding="utf-8")
    bare = product_box._TOP_BUY_BLOCK.sub("", raw)
    assert bare != raw and before_buy(bare, rel) > LIMIT >= before_buy(raw, rel)


def test_every_listed_page_holds_the_generators_box_once_with_its_own_tag():
    tags = []
    for rel in product_box.TOP_BUY:
        raw = (ROOT / rel).read_text(encoding="utf-8")
        assert raw.count(product_box.TOP_BUY_MARK) >= 1 and len(product_box._TOP_BUY_BLOCK.findall(raw)) == 1, rel
        assert product_box.top_buy(raw, rel) == raw, f"{rel}: run python3 scripts/product_box.py --top-buy"
        tag = product_box.top_buy_src(rel)
        assert tag.endswith("-top-buy") and len(tag) <= product_box.SRC_MAX and raw.count(f"src={tag}\"") == 1, rel
        tags.append(tag)
    assert len(tags) == len(set(tags))


def test_two_boxes_never_touch():
    """The row that joins the box after the answer is for phones, and there the two show one border and one Buy."""
    for rel, where in product_box.TOP_BUY.items():
        raw = (ROOT / rel).read_text(encoding="utf-8")
        block = product_box._TOP_BUY_BLOCK.search(raw)
        after = re.match(r'\s*<div class="pbox" data-pbox="(?!top")(\w+)', raw[block.end():])
        assert (product_box.PHONE_ONLY in block[0]) == (where == "join") == bool(after), rel
        assert not after or after[1] == "answer", rel
        if after:   # the requirements stand under the Buy a phone sees, word for word those of the box below
            words = re.findall(r'<p class="pbox-req">.*?</p>', raw[block.start():product_box._div_end(raw, block.end() + raw[block.end():].index("<div"))])
            assert len(words) == 2 and words[0] == words[1], rel


@pytest.mark.parametrize("joined", [True, False])
def test_phone_buy_fills_one_column_above_the_offer(joined):
    box = '.pbox[data-pbox="topbuy"]'
    for rel, where in product_box.TOP_BUY.items():
        if (where == "join") != joined:
            continue
        raw = (ROOT / rel).read_text(encoding="utf-8")
        row = product_box._TOP_BUY_BLOCK.search(raw)[0]
        assert row.index('class="pbox-btns"') < row.index(" data-hero-sale") < row.index('class="pbox-req"'), rel
        css = "".join(re.findall(r"<style>(.*?)</style>", row, re.S))
        phone = re.findall(r"@media\s*\(max-width:\s*560\.98px\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css)
        rules = re.findall(r"([^{}]+)\{([^{}]+)\}", "".join(phone))

        def declarations(selector):
            return {prop.strip() for target, body in rules if target.strip() == selector for prop in body.split(";")}

        layout = declarations(box)
        assert not any(prop.startswith("grid-template-columns") for prop in layout), rel
        assert {"display:flex", "flex-direction:column"} <= layout, rel
        assert "order:1" in declarations(box + " .mac-buy-note"), rel
        assert {"width:100%", "min-height:48px"} <= declarations(box + " .pbox-btns a"), rel
        assert ".pbox-offer .pbox-next,.kc-sale .pbox-next{white-space:nowrap}" in css, rel
        if joined:
            assert '@media (min-width:561px){' + box + '{display:none}}' in css, rel


def test_the_answer_comes_before_the_box():
    """Under the headline the box pushed the answer off the first phone screen on about 60 pages (review, 2026-12-22)."""
    for rel, where in product_box.TOP_BUY.items():
        raw = (ROOT / rel).read_text(encoding="utf-8")
        answer = re.search(r'<div class="(?:quick-answer|qa)"', raw)
        assert where not in ("join", "answer") or answer.start() < raw.index(product_box.TOP_BUY_MARK), rel
