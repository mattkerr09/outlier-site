#!/usr/bin/env python3
"""Check the top landers. Pass --diff-proof to compare with the parent job's starting revision."""
from html import unescape
from pathlib import Path
import argparse
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

import top_download
from windows_switch import ARTICLE_EDITS, ARTICLE_REQ, RECORD, live_installer_url
from product_box import OS_REQ, REFUND, STYLE, TAX, WINDOWS_LINE
from test_due_107_139_151_1207 import TITLES as PINNED_TITLES, schema
from test_first_screen_box_1206 import PRICE, Page, check_answer_links

ROOT = Path(__file__).resolve().parents[1]
BASE = "c1f14a379b7857e3a89a586b68b15cf5d6349f8d"
PAGES = (
    "learn/does-chatgpt-use-a-data-center",
    "learn/is-local-ai-safe",
    "learn/can-ai-run-without-internet",
    "vs/local-ai-vs-claude-code",
    "vs/4-bit-vs-8-bit-quantization",
    "vs/m1-vs-m4-for-local-ai",
    "vs/apple-intelligence-vs-local-ai",
    "vs/mac-vs-nvidia-gpu-local-ai",
    "vs/gguf-vs-mlx-model-formats",
    "best/local-ai-for-mac",
    "how-to/run-qwen-locally-mac",
    "how-to/run-ai-on-16gb-mac",
)
NEW_BOXES = {"learn/is-local-ai-safe", "vs/gguf-vs-mlx-model-formats"}
TITLE = re.compile(r"<title>([^<]*)</title>")
DESCRIPTION = re.compile(r'<meta name="description" content="([^"]*)">')
OG_TITLE = re.compile(r'<meta property="og:title" content="([^"]*)">')
TWITTER_TITLE = re.compile(r'<meta name="twitter:title" content="([^"]*)">')
HEADLINE = re.compile(r'"headline"\s*:\s*"((?:[^"\\]|\\.)*)"')
BODY_START = re.compile(r"<body\b[^>]*>")
INLINE_BOX_STYLES = STYLE.split("\n", 1)[1].removesuffix("</style>\n")


def read_page(path):
    return (ROOT / path / "index.html").read_bytes().decode("utf-8")


def field_match(path, head, pattern):
    matches = list(pattern.finditer(head))
    assert len(matches) == 1, f"{path}: expected one {pattern.pattern}"
    return matches[0]


def check_snippets(path, raw):
    head = raw.split("</head>", 1)[0]
    title = unescape(field_match(path, head, TITLE)[1])
    description = unescape(field_match(path, head, DESCRIPTION)[1])
    assert 0 < len(title) <= 60, f"{path}: title length {len(title)}"
    assert 120 <= len(description) <= 155, f"{path}: description length {len(description)}"
    pinned = PINNED_TITLES.get(f"{path}/index.html")
    if pinned is not None:
        assert title == pinned, f"{path}: title differs from the 1207 reversion"
    for pattern in (OG_TITLE, TWITTER_TITLE):
        assert unescape(field_match(path, head, pattern)[1]) == title, f"{path}: social title differs"
    assert [article["headline"] for article in schema(head, "Article")] == [title], (
        f"{path}: Article headline differs"
    )


def check_box(path, raw):
    page = Page(path, raw)
    start, end = page.answer_box()
    assert sum(attrs.get("data-pbox") == "answer" for _, _, attrs in page.boxes) == 1, path
    assert set(INLINE_BOX_STYLES.splitlines()) <= page.pbox_styles, f"{path}: styles missing"
    download, buy = check_answer_links(page, start, end)
    expected_src = path.replace("/", "-") + "-box-answer"
    download_query = parse_qs(urlsplit(download).query)
    buy_query = parse_qs(urlsplit(buy).query)
    assert download_query.get("src") == buy_query.get("src") == [expected_src], path
    box = raw[start:end]
    windows = live_installer_url(ROOT / RECORD)
    live = f"{path}/index.html" in ARTICLE_EDITS and windows
    if live:
        assert 'data-windows-download' in box and '>Download for Windows</a>' in box, path
    # With Windows on, the Download strip above the answer offers it, so the box names its Mac button too.
    label = "Download for Mac" if live or (windows and top_download.MARK in raw) else "Download free"
    assert re.search(rf'<a class="pbox-dl" href="[^"]+" rel="nofollow"(?: aria-label="[^"]*")?>{label}</a>', box), path
    assert re.search(r'<a class="pbox-buy" [^>]*rel="nofollow"(?: aria-label="[^"]*")?>Buy Pro</a>', box), path
    requirements = ARTICLE_REQ[1] if live else f"Free to start (Nano and Lite). {OS_REQ}, Apple silicon. {WINDOWS_LINE} "
    assert (
        f'<p class="pbox-req">{requirements}{REFUND} {TAX}</p>'
    ) in box, f"{path}: box requirements differ from the standard copy"
    assert page.ctas, f"{path}: missing existing end CTA"
    cta_start, cta_end = max(page.ctas)
    price = PRICE.findall(raw[cta_start:cta_end])
    assert len(price) == 1 and price[0], f"{path}: missing end CTA price"
    amount = re.escape(price[0])
    assert re.search(
        rf'<p class="pbox-price">Outlier Pro(?:<span data-pbox-regular>{amount}</span>|{amount})</p>',
        box,
    ), f"{path}: box price differs from the end CTA"
    end_downloads = [
        parse_qs(urlsplit(href).query).get("to") for href in page.links_in(cta_start, cta_end)
        if urlsplit(href).path == "/dl/outlier"
    ]
    targets = download_query.get("to", [])
    assert len(targets) == 1 and targets in end_downloads, f"{path}: installer differs from the end CTA"
    return start


def box_position(path, raw, box_start):
    # Measure the body because inline CSS and head metadata do not move the box on the page.
    body = BODY_START.search(raw, raw.index("</head>") + len("</head>"))
    body_end = raw.rindex("</body>")
    assert body and body.end() <= box_start < body_end, f"{path}: box must start inside the body"
    return len(raw[body.end():box_start].encode("utf-8")), len(raw[body.end():body_end].encode("utf-8"))


def test_snippets_and_boxes():
    for path in PAGES:
        raw = read_page(path)
        check_snippets(path, raw)
        check_box(path, raw)


def test_box_positions():
    late = []
    for path in PAGES:
        raw = read_page(path)
        start, _ = Page(path, raw).answer_box()
        offset, length = box_position(path, raw, start)
        if 5 * offset > 2 * length:
            late.append(f"/{path}/ at {offset / length:.2%}")
    assert not late, "Box begins after the first 40% of the HTML body:\n" + "\n".join(late)


def diff_proof():
    expected_paths = {f"{path}/index.html" for path in PAGES} | {"scripts/test_top_landers_1208.py"}
    changed = subprocess.check_output(["git", "diff", "--name-only", "--no-renames", "-z", BASE, "--"], cwd=ROOT)
    untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT)
    changed_paths = {path.decode("utf-8") for path in (changed + untracked).split(b"\0") if path}
    assert changed_paths == expected_paths, (
        f"Unexpected paths: {sorted(changed_paths - expected_paths)}. "
        f"Missing paths: {sorted(expected_paths - changed_paths)}."
    )

    for path in PAGES:
        before = subprocess.check_output(
            ["git", "show", f"{BASE}:{path}/index.html"], cwd=ROOT,
        ).decode("utf-8")
        after = read_page(path)
        old_head = before.split("</head>", 1)[0]
        new_head, body = after.split("</head>", 1)
        old_title = unescape(field_match(path, old_head, TITLE)[1])
        new_title = unescape(field_match(path, new_head, TITLE)[1])
        if f"{path}/index.html" in PINNED_TITLES:
            assert old_title == new_title, f"{path}: pinned title changed"
        else:
            assert old_title != new_title, f"{path}: title did not change"
        old_description = unescape(field_match(path, old_head, DESCRIPTION)[1])
        new_description = unescape(field_match(path, new_head, DESCRIPTION)[1])
        assert old_description != new_description, f"{path}: description did not change"
        for pattern in (TITLE, DESCRIPTION, OG_TITLE, TWITTER_TITLE, HEADLINE):
            old_value = field_match(path, old_head, pattern)[1]
            match = field_match(path, new_head, pattern)
            new_head = new_head[:match.start(1)] + old_value + new_head[match.end(1):]

        if path in NEW_BOXES:
            styles = INLINE_BOX_STYLES + "</style>"
            assert new_head.count(styles) == 1, f"{path}: expected one insertion of box styles"
            new_head = new_head.replace(styles, "</style>", 1)
            page = Page(path, body)
            start, end = page.answer_box()
            _, answer_end = page.quick_answers[0]
            assert body[answer_end:start] == "\n", f"{path}: expected one inserted newline"
            body = body[:answer_end] + body[end:]

        assert new_head + "</head>" + body == before, f"{path}: a change outside the snippets or new box"
        offset, length = box_position(path, after, check_box(path, after))
        print(f"/{path}/ | {old_title} -> {new_title} | {offset:,}/{length:,} body bytes ({offset / length:.2%})")
    print("Only the 12 pages and their test changed. Page changes are limited to snippets and two new boxes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diff-proof", action="store_true", help="only check the scope of the changes")
    if parser.parse_args().diff_proof:
        diff_proof()
    else:
        test_snippets_and_boxes()
        test_box_positions()
        print("All 12 top landers pass the snippet and box checks.")


if __name__ == "__main__":
    main()
