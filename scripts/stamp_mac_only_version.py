#!/usr/bin/env python3
"""Stamp existing direct and Windows-switch Mac helper loads. Run from the site root."""
import argparse
from hashlib import sha256
from pathlib import Path
import re


SOURCE = Path("js/mac-only.js")
URL = re.compile(r"/js/mac-only\.js(?:\?v=[0-9a-f]{8})?")


def version(source: Path) -> str:
    return sha256(source.read_bytes()).hexdigest()[:8]


def mac_only_tag(source: Path) -> str:
    """The one exact tag a page may carry; page tests take out this tag and no other link with a query."""
    return f'<script src="/js/mac-only.js?v={version(source)}" defer></script>'


def stamp(text: str, digest: str) -> str:
    match = URL.search(text)
    if not match or text.lower().count("mac-only.js") != 1:
        raise ValueError("expected exactly one Mac helper load")
    url = match[0]
    if f'<script src="{url}" defer></script>' not in text and f"script.src = '{url}';" not in text:
        raise ValueError("unrecognized Mac helper load")
    return text.replace(url, f"/js/mac-only.js?v={digest}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="report stale or invalid loads without writing")
    mode.add_argument("--write", action="store_true", help="stamp existing loads (default)")
    args = parser.parse_args()
    digest = version(SOURCE)
    changes = {}
    failed = False
    for page in sorted(Path(".").rglob("*.html")):
        if ".git" in page.parts or not page.is_file():
            continue
        raw = page.read_bytes()
        home = page == Path("index.html")
        if not home and b"mac-only.js" not in raw.lower():
            continue
        try:
            updated = stamp(raw.decode("utf-8"), digest).encode("utf-8")
        except ValueError as error:
            print(f"{page}: {error}")
            failed = True
            continue
        if raw != updated:
            if args.check:
                print(page)
                failed = True
            else:
                changes[page] = updated
    if failed:
        return 1
    if not args.check:
        for page, updated in changes.items():
            page.write_bytes(updated)
        print(f"Stamped {len(changes)} HTML files with {digest}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
