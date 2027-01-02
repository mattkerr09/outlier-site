"""Compare all site HTML with a local Git revision, including untracked pages.

Run python3 scripts/compare_inner_pages.py REVISION from the checkout.
The entire body (including whitespace), titles, metadata, scripts, forms,
links and structured data are pinned. Only the theme resources, decorative
mark, theme color and the standard first-paint reservation may differ.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
from html.parser import HTMLParser
import io
from pathlib import Path
import re
import subprocess

from tap_space import RESERVE_ONLY

ROOT = Path(__file__).resolve().parents[1]
SHEET = '<link rel="stylesheet" href="/css/outlier-inner.css?v=d8454778">'
PRELOAD = '<link rel="preload" as="font" type="font/woff2" href="/fonts/hanken-grotesk-latin.woff2" crossorigin>'
REDIRECT_SHEET = '<noscript>' + SHEET[:-1] + ' referrerpolicy="no-referrer"></noscript>'
LOGO = re.compile(r'<img src="(?:https://outlier\.host)?/logo\.png" alt="([^"]*)" class="nav-logo" width="26" height="26">')


class Inventory(HTMLParser):
    """Count actual tags, not markup quoted inside scripts or comments."""

    def __init__(self, raw):
        super().__init__()
        self.counts = Counter()
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "href" in attrs:
            self.counts["links"] += 1
            for action in ("buy", "dl"):
                if f"/{action}/" in attrs["href"]:
                    self.counts[action] += 1
        elif tag == "script" and attrs.get("type") == "application/ld+json":
            self.counts["schema"] += 1
        elif tag in ("table", "pre"):
            self.counts[tag] += 1


def content(html: str) -> str:
    head, end, body = html.partition("</head>")
    if not end:
        return html
    # The only inline styles removed are in the head. Leave script bodies
    # (including JSON-LD) and text inside title tags completely intact.
    head = re.sub(r'(?m)^[ \t]*<style\b[^>]*>.*?</style>[ \t]*\n?', '', head, flags=re.S)
    head = head.replace(RESERVE_ONLY, '')
    for tag in (SHEET, PRELOAD, REDIRECT_SHEET):
        head = re.sub(r'(?m)^[ \t]*' + re.escape(tag) + r'[ \t]*\n?', '', head)
    head = head.replace('<meta name="theme-color" content="#07060b">',
                        '<meta name="theme-color" content="#4b1aa6">')
    body = LOGO.sub(r'<img src="/brand/outlier-mark-white.svg" alt="\1" class="nav-logo" width="38" height="38">', body)
    return head + end + body


def git(*args, data=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=data)


def original_pages(revision):
    tree = git("rev-parse", "--verify", "--end-of-options", revision + "^{tree}").strip()
    names = git("ls-tree", "-rz", "--name-only", tree, "--", ".").split(b"\0")
    paths = [p for p in names if p.endswith(b".html")]
    data = b"".join(tree + b":" + p + b"\n" for p in paths)
    stream = io.BytesIO(git("cat-file", "--batch", data=data))
    for name in paths:
        _, kind, size = stream.readline().split()
        if kind != b"blob":
            raise ValueError(name)
        yield name.decode(), stream.read(int(size))
        stream.read(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    args = parser.parse_args()
    pages = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if ".git" not in p.parts}
    problems = []
    checked = changed = saved = compressed = 0
    counts = Counter()
    for name, before in original_pages(args.revision):
        if name not in pages:
            problems.append("missing: " + name)
            continue
        pages.remove(name)
        checked += 1
        after = (ROOT / name).read_bytes()
        if before == after:
            continue
        changed += 1
        counts.update(Inventory(after.decode()).counts)
        if content(before.decode()) != content(after.decode()):
            problems.append("content or markup changed: " + name)
        delta = len(before) - len(after)
        gz_delta = len(gzip.compress(before)) - len(gzip.compress(after))
        if delta < 0 or gz_delta < 0:
            problems.append("HTML grew: " + name)
        saved += delta
        compressed += gz_delta
    problems.extend("new: " + name for name in sorted(pages))
    if problems or not checked:
        raise SystemExit("\n".join(problems) or "No HTML files found")
    print(f"PASS: {checked} HTML files compared, {changed} restyled. Text, headings, metadata, links and JSON-LD match.")
    print(f"Restyled pages: {counts['links']:,} links ({counts['buy']} /buy/, {counts['dl']} /dl/), "
          f"{counts['schema']} JSON-LD blocks, {counts['table']} tables, {counts['pre']} preformatted blocks.")
    print(f"HTML alone saved {saved:,} bytes ({compressed:,} gzipped per file, summed).")


if __name__ == "__main__":
    main()
