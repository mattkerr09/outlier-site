#!/usr/bin/env python3
"""Say beside every Buy button what the models need and what Pro runs on Windows. Run from the site root.

    python3 scripts/windows_buy_line.py --write | --check

Windows has Nano and Lite only, even with Pro (gguf_pins.py in the app pins no other Windows download). A buyer must read
that before paying (CEO, 2026-12-22). A buyer whose laptop was too small paid and asked for a refund, so memory and
download size stand there too (ops launch/ORG/CONFUSED-BUYERS.md; numbers: TIER_CATALOG in the app's server.py); the /macs/ pages say it in their own text. The sentence goes into the box's own small print, so no box changes its layout.
"""
import argparse
import re
from pathlib import Path

LINE = "On Windows, only Nano and Lite run, even with Pro."
NEEDS = "On Mac, Quick needs 16 GB of memory (24 GB is better) and Core 24 GB; each is a 15 to 16 GB download."
BUY_LINES = f"{NEEDS} {LINE}"
SAYS = re.compile(r"even with Pro|Windows: Nano and Lite only|on Windows it offers Nano and Lite|Runs Nano and Lite on Windows")
BUY = re.compile(r'<a\b[^>]*href="[^"]*/buy/outlier[^"]*"', re.I)
BOX = re.compile(r'<div class="(?:pbox|cta|cta-band|pbox-after)"[^>]*>.*?</div>', re.S)


def add(text: str, needs: bool = True) -> str:
    def one(match):
        box = match[0]
        if not BUY.search(box):
            return box
        if not SAYS.search(box):
            box = box.replace("Refund window:", f"{LINE} Refund window:", 1)
        if needs and NEEDS not in box:
            at = LINE if LINE in box else "Refund window:"
            box = box.replace(at, f"{NEEDS} {at}", 1)
        return box
    return BOX.sub(one, text)


def section(text: str, at: int) -> str:
    start = max(text.rfind("<section", 0, at), text.rfind("<header", 0, at), text.rfind('<div class="wrap"', 0, at), 0)
    ends = [i for i in (text.find("</section>", at), text.find("</header>", at)) if i > 0]
    return text[start:min(ends, default=len(text))]


def silent(text: str) -> int:
    """Buy buttons with no such line in their own box; a button outside every box needs it in its own page section."""
    boxes = [(m.start(), m.end()) for m in BOX.finditer(text)]
    count = 0
    for buy in BUY.finditer(text):
        box = next((text[a:b] for a, b in boxes if a <= buy.start() < b), None)
        count += not SAYS.search(box if box is not None else section(text, buy.start()))
    return count


def pages(root: Path):
    return [p for p in sorted(root.rglob("*.html")) if not {"node_modules", ".git"} & set(p.parts)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    bad = seen = 0
    for page in pages(Path(".")):
        text = page.read_text(encoding="utf-8")
        if not BUY.search(text):
            continue
        seen += 1
        if args.write and (new := add(text, page.parts[0] != "macs")) != text:
            page.write_text(new, encoding="utf-8")
            text = new
        if missing := silent(text):
            bad += 1
            print(f"{page}: {missing} Buy button(s) without the Windows line")
    print(f"windows_buy_line: {seen} pages with Buy, {bad} silent on Windows")
    return bool(bad or not seen)


if __name__ == "__main__":
    raise SystemExit(main())
