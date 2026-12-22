#!/usr/bin/env python3
"""Check the Download and Buy box on the GGUF vs MLX page."""
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from windows_buy_line import LINE as WINDOWS_LINE
from windows_switch import ARTICLE_REQ, RECORD, live_installer_url

ROOT = Path(__file__).resolve().parents[1]
PAGE = "vs/gguf-vs-mlx-model-formats/index.html"
PATTERN = "vs/m1-vs-m4-for-local-ai/index.html"
SOURCE = "vs-gguf-vs-mlx-model-formats-box-answer"
DOWNLOAD = "https://outlier.host/dl/outlier?src="
BUY = "https://outlier.host/buy/outlier?src="
FIXED_LINES = ("pbox-price", "pbox-req")
BANNED_WORDING = re.compile(
    r"\b(?:was|now|sav(?:e[ds]?|ings?)|count[\s-]*down|only\s+today|hurry)\b|%\s*off\b|!",
    re.IGNORECASE,
)
CROSSED_OUT = re.compile(r"<(?:s|del|strike)\b|\bline-through\b", re.IGNORECASE)


class Page(HTMLParser):
    def __init__(self, path, raw):
        super().__init__()
        self.path = path
        self.raw = raw
        self.line_starts = [0, *(match.end() for match in re.finditer("\n", raw))]
        self.divs = []
        self.answers = []
        self.boxes = []
        self.first_h2 = None
        self.links = []
        self.paragraphs = []
        self.feed(raw)
        self.close()
        assert not self.divs, f"{path}: unclosed div"

    def source_offset(self):
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "div":
            if attrs.get("data-pbox") == "top":
                # The Download strip above the quick answer (top_download) is not a product box under it.
                classes = ["download-strip"]
            self.divs.append((self.source_offset(), classes))
        elif tag == "h2" and self.first_h2 is None:
            self.first_h2 = self.source_offset()
        elif tag == "a":
            self.links.append((self.source_offset(), attrs.get("href") or ""))
        elif tag == "p":
            self.paragraphs.append((self.source_offset(), classes))

    def handle_startendtag(self, tag, attrs):
        assert tag != "div", f"{self.path}: self-closing div"
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag):
        if tag != "div":
            return
        assert self.divs, f"{self.path}: unexpected closing div"
        start, classes = self.divs.pop()
        end = self.raw.index(">", self.source_offset()) + 1
        if "quick-answer" in classes:
            self.answers.append((start, end))
        if "pbox" in classes:
            self.boxes.append((start, end))

    def fixed_line(self, start, end, class_name):
        positions = [pos for pos, classes in self.paragraphs
                     if start < pos < end and class_name in classes]
        assert len(positions) == 1, f"{self.path}: expected one {class_name} paragraph in the box"
        pos = positions[0]
        line_start = self.raw.rfind("\n", 0, pos) + 1
        line_end = self.raw.index("\n", pos) + 1
        return self.raw[line_start:line_end].encode("utf-8")


def check_pages(page, pattern):
    assert len(pattern.boxes) == 1, f"{pattern.path}: expected one pattern box"
    assert len(page.boxes) == 1, f"{page.path}: expected one product box"
    assert len(page.answers) == 1, f"{page.path}: expected one quick answer"
    start, end = page.boxes[0]
    _, answer_end = page.answers[0]
    assert page.first_h2 is not None and answer_end <= start < end <= page.first_h2, (
        "The box must be after the quick answer and before the first h2"
    )
    assert not page.raw[answer_end:start].strip(), "The box must immediately follow the quick answer"

    links = [href for pos, href in page.links if start < pos < end]
    windows = live_installer_url(ROOT / RECORD)
    if windows:
        assert len(links) == 3
        assert links.pop(1) == f"{DOWNLOAD}{SOURCE}-windows&to={windows}"
    assert len(links) == 2, "Expected the Mac and Buy links"
    download, buy = links
    assert download.startswith(DOWNLOAD), "Wrong Download href"
    assert buy.startswith(BUY), "Wrong Buy href"
    for href in links:
        assert parse_qs(urlsplit(href).query, keep_blank_values=True).get("src") == [SOURCE], href

    targets = parse_qs(urlsplit(download).query, keep_blank_values=True).get("to", [])
    assert len(targets) == 1, "Expected one Download target"
    target = targets[0]
    url = urlsplit(target)
    assert url.scheme == "https" and url.netloc and url.path.endswith(".dmg"), "Expected a Mac installer URL"
    assert any(
        href == target or target in parse_qs(urlsplit(href).query).get("to", [])
        for pos, href in page.links if not start < pos < end
    ), "Download target must match an installer link elsewhere on the page"

    pattern_start, pattern_end = pattern.boxes[0]
    for class_name in FIXED_LINES:
        expected = pattern.fixed_line(pattern_start, pattern_end, class_name)
        if windows and class_name == "pbox-req":
            expected = expected.replace(ARTICLE_REQ[0].encode(), ARTICLE_REQ[1].encode())
            # The article wording already says "even with Pro", so this box does not repeat the standard box's Windows line.
            assert b"even with Pro" in ARTICLE_REQ[1].encode()
            expected = expected.replace(WINDOWS_LINE.encode() + b" ", b"")
        assert page.fixed_line(start, end, class_name) == expected, (
            f"{class_name} line differs from the pattern"
        )

    box = re.sub(r"<!--.*?-->", "", page.raw[start:end], flags=re.DOTALL)
    text_with_breaks = re.sub(r"</?(?:br|div|p)\b[^>]*>", " ", box, flags=re.IGNORECASE)
    visible_text = unescape(re.sub(r"<[^>]+>", "", text_with_breaks))
    assert not BANNED_WORDING.search(visible_text), "Banned wording in the box"
    assert not CROSSED_OUT.search(unescape(box)), "Crossed-out wording in the box"


def main():
    page, pattern = (Page(path, (ROOT / path).read_bytes().decode("utf-8")) for path in (PAGE, PATTERN))
    check_pages(page, pattern)
    print("First-screen box checks passed")


if __name__ == "__main__":
    main()
