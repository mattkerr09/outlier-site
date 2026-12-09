#!/usr/bin/env python3
"""Add rel tokens to /dl/ and /buy/ counting links.

    python3 scripts/hub_nofollow.py [--check]

WHY (CEO, 2026-09-29). The hub counted ~600 downloads and ~600 buys an hour from robots.
Every page carries hub links with their own src tag (about a thousand distinct URLs), the
hub's robots.txt said nothing, and the links said nothing either, so crawlers walked them.
The hub now disallows /dl/ and /buy/ and answers them with X-Robots-Tag: noindex, nofollow
(its 2e81ea33); this is the site's half.

First-party links use nofollow. Links to the worker use nofollow and noopener.
Existing rel tokens are kept. --check writes nothing.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
HUB = "https://kerr-affiliate-hub.kerrco.workers.dev"
FIRST_PARTY = "https://outlier.host"

_TAG_RE = re.compile(r'<a\b[^>]*\shref="(?:' + re.escape(HUB) + "|" + re.escape(FIRST_PARTY)
                     + r')/(?:dl|buy)/[^"]*"[^>]*>', re.S)
_HREF_RE = re.compile(r'\shref="([^"]*)"')
_REL_RE = re.compile(r'\srel="([^"]*)"')


def _fix(tag: str) -> str:
    href = _HREF_RE.search(tag)
    required = ("nofollow", "noopener") if href[1].startswith(HUB + "/") else ("nofollow",)
    rel = _REL_RE.search(tag)
    if rel:
        tokens = rel.group(1).split()
        missing = [token for token in required if token not in tokens]
        if not missing:
            return tag
        return tag[:rel.start(1)] + " ".join(tokens + missing) + tag[rel.end(1):]
    return tag[:href.end()] + ' rel="' + ' '.join(required) + '"' + tag[href.end():]


def add_nofollow(text: str) -> tuple[str, int]:
    """Return the HTML with the required rel tokens, and the number of changed links."""
    changed = 0

    def _sub(m: re.Match) -> str:
        nonlocal changed
        new = _fix(m.group(0))
        if new != m.group(0):
            changed += 1
        return new
    return _TAG_RE.sub(_sub, text), changed


def targets() -> list[pathlib.Path]:
    out = [p for p in ROOT.rglob("*.html") if ".git" not in p.parts and "node_modules" not in p.parts]
    return sorted(out)


def main(argv: list[str]) -> int:
    check = "--check" in argv
    files = tags = 0
    for p in targets():
        s = p.read_text(encoding="utf-8")
        new, n = add_nofollow(s)
        if n:
            files += 1
            tags += n
            if not check:
                p.write_text(new, encoding="utf-8")
    print(f"  {tags} hub link(s) in {files} file(s) {'would get' if check else 'now carry'} the required rel tokens")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
