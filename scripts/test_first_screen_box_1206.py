#!/usr/bin/env python3
"""Check the download and buy boxes under the quick answers."""
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PATTERN_PAGES = (
    "learn/does-chatgpt-use-a-data-center/index.html",
    "learn/what-is-127-0-0-1-8766/index.html",
    "vs/local-ai-vs-claude-code/index.html",
)
NEW_PAGES = (
    "vs/mac-vs-pc-for-local-ai/index.html",
    "vs/deepseek-vs-qwen/index.html",
)
SOURCE = "cd-20261206-outlier-first"
DOWNLOAD = "https://outlier.host/dl/outlier?src="
BUY = "https://outlier.host/buy/outlier?src="
PRICE = re.compile(r"<span data-pbox-regular>([^<]*)</span>")
BANNED_WORDING = re.compile(
    r"\b(?:was|now|save|saves|saving|savings|count[\s-]*down|only\s+today|hurry)\b|%\s*off\b|!",
    re.IGNORECASE,
)
CROSSED_OUT = re.compile(r"<(?:s|del|strike)\b|\bline-through\b", re.IGNORECASE)


class Page(HTMLParser):
    def __init__(self, path, raw):
        super().__init__()
        self.path = path
        self.raw = raw
        self.line_starts = [0, *(match.end() for match in re.finditer("\n", self.raw))]
        self.open_divs = []
        self.quick_answers = []
        self.boxes = []
        self.ctas = []
        self.links = []
        self.first_h2 = None
        self.in_style = False
        self.pbox_styles = set()
        self.feed(self.raw)
        self.close()
        assert not self.open_divs, f"{path}: unclosed div"

    def source_offset(self):
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            self.open_divs.append((self.source_offset(), dict(attrs)))
        elif tag == "h2" and self.first_h2 is None:
            self.first_h2 = self.source_offset()
        elif tag == "a":
            href = next((value for name, value in attrs if name == "href"), "")
            self.links.append((self.source_offset(), href or ""))
        elif tag == "style":
            # The phone's top Buy box carries its own styles; a page without that box doesn't need them (2026-12-31).
            self.in_style = not any(attrs.get("data-pbox") == "topbuy" for _, attrs in self.open_divs)

    def handle_startendtag(self, tag, attrs):
        assert tag != "div", f"{self.path}: self-closing div"
        super().handle_startendtag(tag, attrs)

    def handle_data(self, data):
        if self.in_style:
            css = re.sub(r"/\*.*?\*/", "", data, flags=re.DOTALL)
            rules = (line.strip() for line in css.splitlines())
            self.pbox_styles.update(rule for rule in rules if rule.startswith(".pbox"))

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if tag != "div":
            return
        assert self.open_divs, f"{self.path}: unexpected closing div"
        start, attrs = self.open_divs.pop()
        end = self.raw.index(">", self.source_offset()) + 1
        classes = (attrs.get("class") or "").split()
        if "quick-answer" in classes:
            self.quick_answers.append((start, end))
        if "pbox" in classes:
            self.boxes.append((start, end, attrs))
        if "cta" in classes:
            self.ctas.append((start, end))

    def answer_box(self):
        assert len(self.quick_answers) == 1, f"{self.path}: expected one quick answer"
        assert self.first_h2 is not None, f"{self.path}: missing first h2"
        _, answer_end = self.quick_answers[0]
        boxes = [(start, end, attrs) for start, end, attrs in self.boxes
                 if answer_end <= start < end <= self.first_h2]
        # The phone's Buy row joins this box from above (2026-12-22) and is hidden on a computer; the two are one box to a reader.
        if len(boxes) == 2 and boxes[0][2].get("data-pbox") == "topbuy" and not self.raw[answer_end:boxes[0][0]].strip():
            answer_end = boxes.pop(0)[1]
        assert len(boxes) == 1, f"{self.path}: expected one box between the answer and first h2"
        start, end, attrs = boxes[0]
        assert attrs.get("data-pbox") == "answer", f"{self.path}: missing answer box marker"
        assert "hidden" not in attrs, f"{self.path}: answer box is hidden"
        assert not self.raw[answer_end:start].strip(), f"{self.path}: box must follow the answer"
        return start, end

    def links_in(self, start, end):
        return [href for offset, href in self.links if start < offset < end]


def box_markup(page, start, end):
    return re.sub(r"<!--.*?-->", "", page.raw[start:end], flags=re.DOTALL)


def check_answer_links(page, start, end):
    links = page.links_in(start, end)
    if "data-windows-download" in page.raw[start:end]:
        release = json.loads((ROOT / "data/windows_release.json").read_bytes())
        expected = page.path.removesuffix("/index.html").replace("/", "-") + "-box-answer-windows"
        assert len(links) == 3 and links[1].startswith(DOWNLOAD)
        assert parse_qs(urlsplit(links.pop(1)).query) == {
            "src": [expected], "to": [release["installer_url"]]
        }
    assert len(links) == 2, f"{page.path}: expected two links in the box"
    download, buy = links
    assert download.startswith(DOWNLOAD), f"{page.path}: wrong Download link"
    assert buy.startswith(BUY), f"{page.path}: wrong Buy link"
    return links


def check_new_box(page, expected_price, expected_styles):
    start, end = page.answer_box()
    box = box_markup(page, start, end)
    assert PRICE.findall(box) == expected_price, f"{page.path}: price differs from the pattern"
    text_with_breaks = re.sub(r"</?(?:br|div|p)\b[^>]*>", " ", box, flags=re.IGNORECASE)
    visible_text = unescape(re.sub(r"<[^>]+>", "", text_with_breaks))
    assert not BANNED_WORDING.search(visible_text), f"{page.path}: banned wording in the box"
    assert not CROSSED_OUT.search(box), f"{page.path}: crossed-out wording in the box"

    links = check_answer_links(page, start, end)
    download = links[0]
    for href in links:
        query = parse_qs(urlsplit(href).query, keep_blank_values=True)
        assert query.get("src") == [SOURCE], f"{page.path}: wrong source tag in {href}"

    targets = parse_qs(urlsplit(download).query, keep_blank_values=True).get("to", [])
    assert len(targets) == 1, f"{page.path}: expected one download target"
    target = targets[0]
    url = urlsplit(target)
    assert url.scheme == "https" and url.netloc and url.path.endswith(".dmg"), page.path
    assert page.ctas, f"{page.path}: missing end box"
    end_links = page.links_in(*max(page.ctas))
    assert any(href.startswith(BUY) for href in end_links), f"{page.path}: missing end box Buy link"
    assert any(
        href == target or (
            href.startswith(DOWNLOAD) and target in parse_qs(urlsplit(href).query).get("to", [])
        )
        for href in end_links
    ), f"{page.path}: download target differs from the existing installer URL"
    assert expected_styles <= page.pbox_styles, f"{page.path}: missing copied box styles"


def check_pages(pages):
    reference = Page(PATTERN_PAGES[0], pages[PATTERN_PAGES[0]])
    start, end = reference.answer_box()
    check_answer_links(reference, start, end)
    expected_price = PRICE.findall(box_markup(reference, start, end))
    assert len(expected_price) == 1, f"{reference.path}: expected one regular price span"
    assert reference.pbox_styles, f"{reference.path}: missing reference box styles"
    for path in PATTERN_PAGES[1:]:
        page = Page(path, pages[path])
        check_answer_links(page, *page.answer_box())
    for path in NEW_PAGES:
        check_new_box(Page(path, pages[path]), expected_price, reference.pbox_styles)


def regression_cases():
    styles = ".pbox{padding:1rem}\n.pbox .pbox-btns{display:flex}"
    price = "<span data-pbox-regular>: $1 once</span>"
    box_start = '<div class="pbox" data-pbox="answer">'
    download_start = '<a class="pbox-dl"'
    target = "&amp;to=https://example.test/fixture.dmg"
    button_row = (
        f'<p class="pbox-btns">{download_start} href="{DOWNLOAD}{SOURCE}{target}">Download</a> '
        f'<a class="pbox-buy" href="{BUY}{SOURCE}">Buy</a></p>'
    )
    bottom_buy = f'<a href="{BUY}fixture-end">Buy</a>'
    fixture = f"""<style>
{styles}
</style>
<div class="quick-answer">Answer</div>
{box_start}
<p class="pbox-price">Outlier Pro{price}</p>
{button_row}
</div>
<h2>More</h2>
<div class="cta">
<a href="{DOWNLOAD}fixture-end{target}">Download</a> {bottom_buy}
</div>"""
    pages = dict.fromkeys(PATTERN_PAGES + NEW_PAGES, fixture)
    mac, deepseek = NEW_PAGES
    return pages, (
        (1, mac, download_start, f'{download_start} href="#"'),
        (2, mac, box_start, box_start[:-1] + " hidden>"),
        (3, mac, price, f"<!--{price}-->: $2 once"),
        (4, mac, box_start, box_start + "<p>only<br>today</p>"),
        (5, mac, box_start, box_start + "<div/>"),
        (6, PATTERN_PAGES[1], button_row, ""),
        (7, mac, bottom_buy, ""),
        (8, deepseek, styles, ""),
    )


def check_regression(check, pages, case):
    finding, path, before, after = case
    assert pages[path].count(before) == 1, f"finding {finding}: invalid fixture"
    mutated = {**pages, path: pages[path].replace(before, after, 1)}
    try:
        check(mutated)
    except AssertionError:
        return
    raise AssertionError(f"finding {finding}: accepted the broken fixture")


def main():
    pages = {path: (ROOT / path).read_text(encoding="utf-8") for path in PATTERN_PAGES + NEW_PAGES}
    check_pages(pages)
    pages, cases = regression_cases()
    check_pages(pages)
    top_buy = '<div class="pbox" data-pbox="topbuy"><style>\n.pbox[data-pbox="topbuy"]{display:flex}\n</style></div>\n'
    answer = '<div class="pbox" data-pbox="answer">'
    sample = PATTERN_PAGES[0]
    check_pages({**pages, sample: pages[sample].replace(answer, top_buy + answer, 1)})
    for case in cases:
        check_regression(check_pages, pages, case)
    print("First-screen boxes passed on all five pages and all eight regression cases")


if __name__ == "__main__":
    main()
