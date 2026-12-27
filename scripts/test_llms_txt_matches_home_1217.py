"""The one "Is Outlier free? What does it cost?" block in llms.txt must say what the home page says.

ChatGPT quoted a stale "$24.50, normally $49" for this product. An answer engine reads llms.txt and the home page
and repeats whichever one is wrong, so the two must agree on the one-time price, on which models are free, and on
what a Mac needs. The price is the dated statement offer_source.dated_prices writes (CEO, 22 Dec 2026: both sales, each with its
last day, so a copy read weeks later is still right). Its first price is the home page's. Outside it the block stays plain: no
other dollar figure and no sale, "was", "normally" or "save" wording that a reader could quote as a second price.

Run it on a copy to see it fail:   python3 scripts/test_llms_txt_matches_home_1217.py <site-root>
Under pytest the same checks run on the repo and on deliberately altered copies in a temp dir (never on the repo files).
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from apply_offer import LLMS_PRICES  # noqa: E402
HEADING = "## Is Outlier free? What does it cost?"
MONEY = r"\$\d+(?:\.\d\d)?"
PLAIN_ONLY = re.compile(
    r"%\s*off|\bwas\b|\bnormally\b|\busually\b|\bsale\b|\bsave[sd]?\b|\bsavings?\b|\bdiscount|\bregular price\b"
    r"|\blist price\b|\bcrossed\b|<s>|<del>|~~", re.I)


def llms_block(llms: str) -> tuple[str, list[str]]:
    """The text under the free/cost heading, and any problem finding it."""
    starts = [m.start() for m in re.finditer(r"^" + re.escape(HEADING) + r"\s*$", llms, re.M)]
    if len(starts) != 1:
        return "", [f"llms.txt must hold exactly one '{HEADING}' block, found {len(starts)}"]
    rest = llms[starts[0] + len(HEADING):]
    nxt = re.search(r"^## ", rest, re.M)
    return (rest[:nxt.start()] if nxt else rest).strip("\n"), []


def home_facts(home: str) -> dict:
    hero_price = re.search(
        r'<p class="hero-price">Free to download\. Pro is <span data-pbox-regular>(' + MONEY + r') once</span>, '
        r'with a 30-day refund\.</p>', home)
    free = re.search(r'<li class="pc-y">([A-Z][a-z]+) \(4B\) and ([A-Z][a-z]+) \(9B\), offline</li>', home)
    if "8K of context per chat" not in home:
        free = None
    trust = re.search(r'<p class="trust">[^<]*M1 or newer · macOS (\d+)\+', home)
    return {"price": hero_price and hero_price.group(1), "free": free and " and ".join(free.groups()),
            "macos": trust and trust.group(1), "no_account": bool(re.search(r"no account", home, re.I))}


# The price the home page shows today. apply_offer.py moves it on 2026-12-25, so the tests below read it
# instead of typing a figure that would stop being in the files and fail with nothing wrong.
CUR = home_facts((ROOT / "index.html").read_text(encoding="utf-8"))["price"]


STATEMENT = f"(?P<all>{LLMS_PRICES})"


def first_price(match) -> str:
    return re.search(MONEY, match["all"]).group(0)


def problems(llms: str, home: str, min_macos: str) -> list[str]:
    block, bad = llms_block(llms)
    if bad:
        return bad
    out: list[str] = []
    facts = home_facts(home)
    for key, label in (("price", "hero price line"), ("free", "'free models and 8K context' line"),
                       ("macos", "trust line (M1 or newer, macOS N+)")):
        if not facts[key]:
            out.append(f"home page: cannot find the {label}; if the first screen changed, update this test with it")
    if not facts["no_account"]:
        out.append("home page no longer says there is no account")

    price = re.search(r"^On Mac, Pro adds every model, for one payment\. " + STATEMENT + "$", block, re.M)
    free = re.search(r"^([A-Z][a-z]+ and [A-Z][a-z]+) are free\. No account\.", block, re.M)
    macos = re.search(r"^On Mac it needs Apple silicon \(M1 or newer\) and macOS (\d+) or later\.$", block, re.M)
    if not price:
        out.append("llms.txt block: the 'On Mac, Pro adds every model, for one payment.' line with its dated price is missing or changed")
    if not free:
        out.append("llms.txt block: the 'Nano and Lite are free. No account.' line is missing or changed")
    if not macos:
        out.append("llms.txt block: the Mac requirement line (Apple silicon (M1 or newer) and macOS N or later) is missing")

    if price and facts["price"] and first_price(price) != facts["price"]:
        out.append(f"price differs: llms.txt says {first_price(price)}, the home page says {facts['price']} once")
    if free and facts["free"] and free.group(1) != facts["free"]:
        out.append(f"free tier differs: llms.txt says {free.group(1)} are free, the home page says {facts['free']}")
    if macos and facts["macos"] and macos.group(1) != facts["macos"]:
        out.append(f"macOS floor differs: llms.txt says {macos.group(1)}, the home page says {facts['macos']}")
    if macos and macos.group(1) != min_macos.split(".")[0]:
        out.append(f"macOS floor {macos.group(1)} in llms.txt differs from data/binary-requirements.json ({min_macos})")

    rest = block.replace(price["all"], "", 1) if price else block
    figures = re.findall(MONEY, rest)
    if figures:
        out.append(f"llms.txt block must hold no dollar figure outside its one price statement, found {figures}")
    for m in PLAIN_ONLY.finditer(rest):
        out.append(f"llms.txt block must stay plain, but it says {m.group(0)!r}")

    pricing = llms.split("\n## Pricing", 1)[1].split("\n## ", 1)[0] if "\n## Pricing" in llms else ""
    pro = re.search(STATEMENT + " Activates on up to 3 Macs", pricing)
    if not pro:
        out.append("llms.txt Pricing section: the dated price and 'Activates on up to 3 Macs' is missing")
    elif price and pro["all"] != price["all"]:
        out.append("llms.txt Pricing gives another price statement than the free/cost block")
    elif facts["price"] and first_price(pro) != facts["price"]:
        out.append(f"price differs: llms.txt Pricing says {first_price(pro)}, the home page says {facts['price']}")
    return out


def check_tree(root: Path) -> list[str]:
    min_macos = json.loads((root / "data" / "binary-requirements.json").read_text(encoding="utf-8"))["min_macos"]
    return problems((root / "llms.txt").read_text(encoding="utf-8"),
                    (root / "index.html").read_text(encoding="utf-8"), min_macos)


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else ROOT
    found = check_tree(root)
    for line in found:
        print("FAIL:", line)
    print("llms.txt matches the home page" if not found else f"{len(found)} problem(s)")
    return 1 if found else 0


# ---- pytest: the live repo, then the same check on altered copies in a temp dir ----

def _copy(tmp: Path, **edit: tuple[str, str]) -> Path:
    for name in ("llms.txt", "index.html", "data/binary-requirements.json"):
        text = (ROOT / name).read_text(encoding="utf-8")
        if name in edit:
            old, new = edit[name]
            assert text.count(old) >= 1, f"{name}: the text to alter is not there: {old!r}"
            text = text.replace(old, new)
        target = tmp / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return tmp


def test_repo_llms_txt_matches_home():
    assert check_tree(ROOT) == []


def test_unaltered_copy_passes(tmp_path):
    assert check_tree(_copy(tmp_path)) == []


def test_other_price_in_llms_fails(tmp_path):
    root = _copy(tmp_path, **{"llms.txt": (CUR, "$7.77")})
    assert any("price differs" in p for p in check_tree(root))


def test_other_price_on_home_fails(tmp_path):
    old = f'<p class="hero-price">Free to download. Pro is <span data-pbox-regular>{CUR} once</span>'
    root = _copy(tmp_path, **{"index.html": (old, old.replace(CUR, "$7.77"))})
    assert any("price differs" in p for p in check_tree(root))


def test_pricing_section_price_must_agree(tmp_path):
    PRICING = re.search(STATEMENT + " Activates", (ROOT / "llms.txt").read_text(encoding="utf-8")).group(0)
    root = _copy(tmp_path, **{"llms.txt": (PRICING, PRICING.replace(CUR, "$7.77"))})
    assert any("Pricing" in p for p in check_tree(root))


def test_free_tier_change_fails(tmp_path):
    root = _copy(tmp_path, **{"llms.txt": ("Nano and Lite are free. No account.", "Nano and Quick are free. No account.")})
    assert any("free tier differs" in p for p in check_tree(root))


def test_mac_floor_change_fails(tmp_path):
    root = _copy(tmp_path, **{"llms.txt": ("and macOS 15 or later.", "and macOS 14 or later.")})
    assert any("macOS floor" in p for p in check_tree(root))


def test_sale_or_was_wording_fails(tmp_path):
    line = "Holiday sale: 50" + "% off Outlier with code HOLIDAY at checkout, so it costs $19.50.\n"  # the very wording the block must not carry
    root = _copy(tmp_path, **{"llms.txt": ("On Mac it needs Apple silicon", line + "On Mac it needs Apple silicon")})
    found = check_tree(root)
    assert any("plain" in p for p in found) and any("no dollar figure" in p for p in found)


def test_missing_or_double_block_fails(tmp_path):
    gone = _copy(tmp_path / "a", **{"llms.txt": (HEADING, "## Something else")})
    assert any("exactly one" in p for p in check_tree(gone))
    twice = _copy(tmp_path / "b", **{"llms.txt": ("## Does Outlier use a data center?", HEADING + "\nx\n\n## Does Outlier use a data center?")})
    assert any("exactly one" in p for p in check_tree(twice))


def test_command_line_exit_codes(tmp_path):
    good = _copy(tmp_path / "good")
    bad = _copy(tmp_path / "bad", **{"llms.txt": (CUR, "$7.77")})
    assert main(["x", str(good)]) == 0
    assert main(["x", str(bad)]) == 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
