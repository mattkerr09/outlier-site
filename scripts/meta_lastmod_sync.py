#!/usr/bin/env python3
"""Sync tracked pages' meta last-modified dates to their own JSON-LD dates.

Only the meta date bytes change. --check writes nothing and exits 1 if any
eligible page disagrees. Pages without both dates, or with conflicting JSON-LD
dateModified values, are left alone and listed.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# The date patterns match touch_dateline.py, applied to bytes to keep line endings.
JSONLD = re.compile(rb'("dateModified"\s*:\s*")(\d{4}-\d{2}-\d{2})(")')
META = re.compile(rb'(<meta name="last-modified" content=")(\d{4}-\d{2}-\d{2})(")')
JSONLD_BLOCK = re.compile(
    rb'<script\b[^>]*\btype\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.S | re.I,
)


def tracked_pages(root: Path) -> list[str]:
    output = subprocess.check_output([
        "git", "-C", str(root), "ls-files", "-z", "--",
        "index.html", "*/index.html", "privacy.html",
    ])
    return [name for name in output.decode("utf-8").split("\0") if name]


def sync(root: Path, check: bool = False) -> int:
    changed = current = skipped = 0
    for name in tracked_pages(root):
        path = root / name
        before = path.read_bytes()
        dates = {match[2] for block in JSONLD_BLOCK.findall(before)
                 for match in JSONLD.finditer(block)}
        reasons = []
        if not dates:
            reasons.append("no JSON-LD dateModified")
        elif len(dates) > 1:
            reasons.append("conflicting dateModified values: " +
                           ", ".join(date.decode("ascii") for date in sorted(dates)))
        if not META.search(before):
            reasons.append("no meta last-modified tag")
        if reasons:
            skipped += 1
            print(f"skipped: {name}: {'; '.join(reasons)}")
            continue

        date = next(iter(dates))
        after = META.sub(lambda match: match[1] + date + match[3], before)
        if after == before:
            current += 1
            continue
        changed += 1
        if check:
            print(f"needs sync: {name}")
        else:
            path.write_bytes(after)
            print(f"synced: {name}")

    state = "differ" if check else "synced"
    print(f"meta_lastmod_sync: {changed} pages {state}; "
          f"{current} already current; {skipped} skipped")
    return 1 if check and changed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("root", nargs="?", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    return sync(args.root, args.check)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
