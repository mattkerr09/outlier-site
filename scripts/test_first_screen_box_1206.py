#!/usr/bin/env python3
"""Check the download and buy boxes under the quick answers."""
from html import unescape
from html.parser import HTMLParser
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
PRICE = re.compile(r"<span data-pbox-regular>([^<]*)</span>")
BANNED_WORDING = re.compile(
    r"\b(?:was|now|save|saves|saving|savings|count[\s-]*down|only\s+today|hurry)\b|%\s*off\b|!",
    re.IGNORECASE,
)
CROSSED_OUT = re.compile(r"<(?:s|del|strike)\b|\bline-through\b", re.IGNORECASE)


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.raw = (ROOT / path).read_text(encoding="utf-8")
        self.line_starts = [0, *(match.end() for match in re.finditer("\n", self.raw))]
        self.open_divs = []
        self.quick_answers = []
        self.boxes = []
        self.links = []
        self.first_h2 = None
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
            self.links.append((self.source_offset(), dict(attrs).get("href") or ""))

    def handle_endtag(self, tag):
        if tag != "div":
            return
        assert self.open_divs, f"{self.path}: unexpected closing div"
        start, attrs = self.open_divs.pop()
        end = self.raw.index(">", self.source_offset()) + 1
        classes = (attrs.get("class") or "").split()
        if "quick-answer" in classes:
            self.quick_answers.append((start, end))
        if "pbox" in classes:
            self.boxes.append((start, end, attrs.get("data-pbox")))

    def answer_box(self):
        assert len(self.quick_answers) == 1, f"{self.path}: expected one quick answer"
        assert self.first_h2 is not None, f"{self.path}: missing first h2"
        _, answer_end = self.quick_answers[0]
        boxes = [(start, end, kind) for start, end, kind in self.boxes
                 if answer_end <= start < end <= self.first_h2]
        assert len(boxes) == 1, f"{self.path}: expected one box between the answer and first h2"
        start, end, kind = boxes[0]
        assert kind == "answer", f"{self.path}: missing answer box marker"
        assert not self.raw[answer_end:start].strip(), f"{self.path}: box must follow the answer"
        return start, end


def check_new_box(page, expected_price):
    start, end = page.answer_box()
    box = page.raw[start:end]
    assert PRICE.findall(box) == expected_price, f"{page.path}: price differs from the pattern"
    visible_text = unescape(re.sub(r"<!--.*?-->|<[^>]+>", "", box, flags=re.DOTALL))
    assert not BANNED_WORDING.search(visible_text), f"{page.path}: banned wording in the box"
    assert not CROSSED_OUT.search(box), f"{page.path}: crossed-out wording in the box"

    links = [href for offset, href in page.links if start < offset < end]
    assert len(links) == 2, f"{page.path}: expected two links in the box"
    download, buy = links
    assert download.startswith("https://outlier.host/dl/outlier?src="), page.path
    assert buy.startswith("https://outlier.host/buy/outlier?src="), page.path
    for href in links:
        query = parse_qs(urlsplit(href).query, keep_blank_values=True)
        assert query.get("src") == [SOURCE], f"{page.path}: wrong source tag in {href}"

    targets = parse_qs(urlsplit(download).query, keep_blank_values=True).get("to", [])
    assert len(targets) == 1, f"{page.path}: expected one download target"
    target = targets[0]
    url = urlsplit(target)
    assert url.scheme == "https" and url.netloc and url.path.endswith(".dmg"), page.path
    assert any(
        href == target or target in parse_qs(urlsplit(href).query).get("to", [])
        for offset, href in page.links if offset < start or offset >= end
    ), f"{page.path}: download target differs from the existing installer URL"


def main():
    reference = Page(PATTERN_PAGES[0])
    start, end = reference.answer_box()
    expected_price = PRICE.findall(reference.raw[start:end])
    assert len(expected_price) == 1, f"{reference.path}: expected one regular price span"
    for path in PATTERN_PAGES[1:]:
        Page(path).answer_box()
    for path in NEW_PAGES:
        check_new_box(Page(path), expected_price)
    print("First-screen boxes passed on all five pages")


if __name__ == "__main__":
    main()
