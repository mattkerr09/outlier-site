#!/usr/bin/env python3
"""Add the lead to the first product box on each page. --check writes nothing."""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
import os
from pathlib import Path
import subprocess
import sys

from product_box import LEAD, ROOT, live_arms


class ProductBoxes(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.first: tuple[int, int] | None = None
        self.has_lead = False
        self.div_depth = 0
        self.box_depth: int | None = None
        self.paragraph: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            self.div_depth += 1
            if ("class", "pbox") in attrs and ("data-pbox", "topbuy") not in attrs:  # the small Buy box has no lead
                if self.first is None:
                    line, column = self.getpos()
                    self.first = line, column + len(self.get_starttag_text())
                if self.box_depth is None:
                    self.box_depth = self.div_depth
        if tag == "p" and self.box_depth is not None:
            self.paragraph = []

    def handle_data(self, data):
        if self.paragraph is not None and not self.has_lead:
            self.paragraph.append(data)
            self.has_lead = "AI without the data center" in "".join(self.paragraph)

    def handle_endtag(self, tag):
        if tag == "p":
            self.paragraph = None
        if tag == "div":
            if self.div_depth == self.box_depth:
                self.box_depth = None
                self.paragraph = None
            self.div_depth -= 1


def main(argv: list[str], root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    registry = os.environ.get("ARMS_REGISTRY")
    if not registry or not Path(registry).is_file():
        print("pbox_lead needs ARMS_REGISTRY=<the experiment registry>: a page inside a running test must be skipped",
              file=sys.stderr)
        return 2

    arms = set()
    for path in live_arms():
        rel = path.lstrip("/")
        arms.add(rel + "index.html" if not rel or rel.endswith("/") else rel)

    paths = subprocess.check_output([
        "git", "-C", str(root), "ls-files", "-coz", "--exclude-standard", "--", "*.html", ":(exclude)_seo_build",
    ])
    changed = existing = skipped_arms = home = 0
    for name in sorted(set(paths.split(b"\0")) - {b""}):
        rel = os.fsdecode(name)
        path = root / rel
        if not path.is_file():
            continue
        if rel == "index.html":
            home += 1
            continue
        source = path.read_bytes().decode("utf-8")
        if '<div class="pbox"' not in source:
            continue
        if rel in arms:
            skipped_arms += 1
            continue

        boxes = ProductBoxes()
        boxes.feed(source)
        boxes.close()
        if boxes.first is None:
            continue
        if boxes.has_lead:
            existing += 1
            continue

        line, column = boxes.first
        at = sum(len(row) + 1 for row in source.split("\n", line - 1)[:-1]) + column
        # Use the box's line ending when its opening tag is on a line of its own.
        lead = LEAD
        for newline in ("\r\n", "\n"):
            if source.startswith(newline, at):
                at += len(newline)
                lead += newline
                break
        changed += 1
        print(f"{'would update' if args.check else 'updated'}: {rel}")
        if not args.check:
            path.write_bytes((source[:at] + lead + source[at:]).encode("utf-8"))

    print(f"pbox_lead: {changed} pages {'would change' if args.check else 'updated'}; "
          f"{existing} already led; {skipped_arms} ARMS pages skipped; {home} home page skipped")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
