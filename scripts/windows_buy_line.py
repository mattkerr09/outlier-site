#!/usr/bin/env python3
"""Say beside every Buy button what the models need and what Pro runs on Windows. Run from the site root.

    python3 scripts/windows_buy_line.py --write | --check

Windows has Nano and Lite only, even with Pro (gguf_pins.py in the app pins no other Windows download). A buyer must read
that before paying (CEO, 2026-12-22). A buyer whose laptop was too small paid and asked for a refund, so memory and
download size stand there too. The shared line and the pricing table use the same figures from models.csv.
The /macs/ pages say it in their own text.
"""
import argparse
import csv
import math
import re
from pathlib import Path
from typing import NamedTuple

from tier_count_gate import NEXT_BUILD


class Model(NamedTuple):
    name: str
    memory: int
    disk: float


def read_models(path: Path) -> dict[str, Model]:
    with path.open(encoding="utf-8", newline="") as source:
        return {row["tier_id"]: Model(row["display_name"].removeprefix("Outlier "),
                                     int(row["min_ram_gb"]), float(row["disk_gb"]))
                for row in csv.DictReader(source) if NEXT_BUILD not in row["source"]}


MODELS = read_models(Path(__file__).resolve().parents[1] / "seo/_data/models.csv")


def memory_needs(*tiers: str) -> str:
    """Only combine models in a single claim while their minimums agree."""
    models = [MODELS[tier] for tier in tiers]
    # The short prose uses "Vision". The table includes the full version from display_name.
    names = [model.name.split()[0] for model in models]
    if len(models) > 1 and len({model.memory for model in models}) == 1:
        return f'{", ".join(names[:-1])} and {names[-1]} need {models[0].memory} GB'
    return " and ".join(f"{name} needs {model.memory} GB" for name, model in zip(names, models))


def mac_requirements() -> str:
    sizes = [MODELS[tier].disk for tier in ("quick", "compact")]
    size = f"{math.floor(min(sizes))} to {math.ceil(max(sizes))}"
    return f'On Mac, {memory_needs("quick", "compact")} of memory; each is a {size} GB download.'


LINE = "On Windows, only Nano and Lite run, even with Pro."
NEEDS = mac_requirements()
BUY_LINES = f"{NEEDS} {LINE}"
SAYS = re.compile(r"even with Pro|Windows: Nano and Lite only|on Windows it offers Nano and Lite|Runs Nano and Lite on Windows")
BUY = re.compile(r'<a\b[^>]*href="[^"]*/buy/outlier[^"]*"', re.I)
BOX = re.compile(r'<div class="(?:pbox|cta|cta-band|pbox-after)"[^>]*>.*?</div>', re.S)
# Match only the generated sentence, including separate minima and the older
# Quick recommendation. Today's numbers cannot identify yesterday's copy.
MAC_LINE = re.compile(
    r"On Mac, (?:"
    r"[^\s<>]+ and [^\s<>]+ need \d+ GB of memory|"
    r"[^\s<>]+ needs \d+ GB and [^\s<>]+ needs \d+ GB of memory|"
    r"Quick needs \d+ GB of memory \(\d+ GB is better\) and Core \d+ GB"
    r"); each is a \d+ to \d+ GB download\."
)
# The 404 price and the /vs/ introduction also carry this sentence outside a box.
STANDALONE = re.compile(r'<p class="price">.*?</p>|<p>[^<]*For Windows, you need [^<]*</p>', re.S)


def refresh(block: str) -> str:
    """Keep the last copy in place. An earlier writer could also put one above Buy on pricing."""
    matches = list(MAC_LINE.finditer(block))
    if not matches:
        return block
    *extras, last = matches
    block = block[:last.start()] + NEEDS + block[last.end():]
    for extra in reversed(extras):
        block = block[:extra.start()] + block[extra.end():].lstrip(" ")
    return block


def add(text: str, needs: bool = True) -> str:
    def one(match):
        box = match[0]
        if not BUY.search(box):
            return box
        if not SAYS.search(box):
            box = box.replace("Refund window:", f"{LINE} Refund window:", 1)
        if needs:
            box = refresh(box)
            if NEEDS not in box:
                at = LINE if LINE in box and 'class="pro-fit"' not in box else "Refund window:"
                box = box.replace(at, f"{NEEDS} {at}", 1)
        return box
    if needs and BUY.search(text):
        text = STANDALONE.sub(lambda m: refresh(m[0]), text)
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


def stale_requirements(text: str) -> bool:
    """A current line alone is insufficient if the old line survived beside it."""
    boxes = (box for box in BOX.findall(text) if BUY.search(box))
    return (any(MAC_LINE.findall(box) != [NEEDS] for box in boxes)
            or any(refresh(p) != p for p in STANDALONE.findall(text)))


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
        needs = page.parts[0] != "macs"
        if args.write and (new := add(text, needs)) != text:
            page.write_text(new, encoding="utf-8")
            text = new
        missing = silent(text)
        if missing:
            print(f"{page}: {missing} Buy button(s) without the Windows line")
        stale = needs and stale_requirements(text)
        if stale:
            print(f"{page}: missing, stale or duplicate Mac requirements")
        bad += bool(missing or stale)
    print(f"windows_buy_line: {seen} pages with Buy, {bad} with incorrect requirements")
    return bool(bad or not seen)


if __name__ == "__main__":
    raise SystemExit(main())
