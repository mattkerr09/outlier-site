#!/usr/bin/env python3
"""No yellow, amber or gold on outlier.host (Matthew, 2 January 2027: "I also hate this yellow color on the website.")."""
import colorsys
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
#: sale-bar.js colours only the discount-code pill, which shows when a sale has a code; no sale has one today.
EXEMPT = {"sale-bar.js"}
SKIP = {".git", "node_modules", "scripts", "tests"}


def is_yellow(hex6: str) -> bool:
    red, green, blue = (int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, sat, val = colorsys.rgb_to_hsv(red, green, blue)
    return 18 <= hue * 360 <= 65 and sat > 0.3 and val > 0.6


def found() -> list[str]:
    out = []
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if path.suffix not in {".css", ".html", ".js", ".svg"} or rel.parts[0] in SKIP or rel.name in EXEMPT:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for match in re.finditer(r"#([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?\b", line):
                if is_yellow(match.group(1)):
                    out.append(f"{rel}:{number} {match.group(0)}")
    return out


def test_the_check_knows_the_old_yellow():
    assert all(map(is_yellow, ("ffc774", "ffd899", "ffbf5e", "fbbf24", "ffb894"))) and not is_yellow("d9c8ff")


def test_no_yellow_on_the_site():
    assert not found(), "yellow is back: " + ", ".join(found()[:10])


if __name__ == "__main__":
    test_the_check_knows_the_old_yellow()
    test_no_yellow_on_the_site()
    print("no yellow")
