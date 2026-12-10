#!/usr/bin/env python3
"""Stamp sale bar tags from the script's SHA-256. Run from the site root."""

import argparse
import hashlib
from pathlib import Path
import re


SALE_BAR_TAG_PATTERN = r'<script src="/sale-bar\.js(?:\?v=[0-9a-f]{8})?" data-app="outlier" defer></script>'


def sale_bar_tag(source: Path) -> str:
    version = hashlib.sha256(source.read_bytes()).hexdigest()[:8]
    return f'<script src="/sale-bar.js?v={version}" data-app="outlier" defer></script>'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="report stale or invalid tags without writing")
    mode.add_argument("--write", action="store_true", help="stamp sale bar tags (default)")
    args = parser.parse_args()

    tag = sale_bar_tag(Path("sale-bar.js")).encode("ascii")
    old_tag = re.compile(SALE_BAR_TAG_PATTERN.encode("ascii"))
    failed = False
    changed = 0
    for page in sorted(Path(".").rglob("*.html")):
        if ".git" in page.parts or not page.is_file():
            continue
        raw = page.read_bytes()
        if args.check:
            references = raw.lower().count(b"sale-bar.js")
            if references and (references != 1 or raw.count(tag) != 1):
                print(page)
                failed = True
        else:
            stamped = old_tag.sub(tag, raw)
            if stamped != raw:
                page.write_bytes(stamped)
                changed += 1
    if not args.check:
        print(f"Stamped {changed} HTML files.")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
