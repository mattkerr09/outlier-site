#!/usr/bin/env python3
"""Check product-box output on both sides of the sale deadline."""
import hashlib
import os
import pathlib
import re
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

from windows_buy_line import BUY_LINES as WINDOWS_LINE

ROOT = pathlib.Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "scripts/product_box.py"
BEFORE = "2026-12-03T07:58:00Z"
DEADLINE = "2026-12-03T07:59:00Z"
AFTER = "2026-12-03T08:30:00Z"
FORBIDDEN = ("data-pbox-founding", "data-pbox-regular", "Black Friday", "16.99", "34.99",
             "/founding", "data-pbox-script")
REGULAR_SPAN = re.compile(r"<span data-pbox-regular>([^<]*)</span>")

# SHA-256 of the exact UTF-8 fragments from product_box.py, in fragments() order.
# The original snapshots include the lead paragraph where box() now emits it.
BASE_HASHES = (
    "08d3bc289ae0fb3cbb2e0d3bf43c8bb79dabcb8d5dfdde837bbd4f0ce5f23d65",  # box answer
    "f68a33f48c3e9f68d8afa7af4a5029211ce99dccb65e82ffe0ecd83905c6697a",  # box answer with src override
    "ee4c6f07c64dc12997a17adeeb930dadbf21d8b16763720ab97e82a662e58d3a",  # box end
    "c8a8cc6c566d2aaef7b98d2d1699936344475c44cb72937e6cdc016fc0ded6b9",  # end_box with requirements
    "f874d79765e1aeb85c90866a93dd84110edf9743eb757c2131782d028aa68271",  # end_box without requirements
    "4d6ee9cfb811b1e0ddf8311515a3ca0637e2082d9f9e7c2e7616db528649c879",  # STD_PRICE_NEW
    "5da4e996bd5a869cb3bc1a39025fdae87b014729d1f185c18f4cd018f3e35a66",  # HOME_NEW
    "1f0136568f1beea5f8211224b1e3fcbafce43dde978299d82d581099c9358c90",  # STYLE
    "d5a3206affaaf3ca163e3f4cd2034cc2db1eb23f339c53afa28b653e5ed95397",  # SCRIPT
    "e8251c265919afbb3f64a24459ecfab5c9af095b52a1efeaee7f2993475813d4",  # launch_line
    "a0ee422070de013a26a7208ae32cd852437c4c2f2dfd9eeaba19ac2e2a986065",  # launch_line bundle
    "40f79b6dcf554f1fb8de19d598f0a08352be833fa7cc7a350b881823213dcdef",  # price_spans bundle
    "2d1cf115e16223ab34fe8fcc43fc9d562ff05c16b5d28a79459af34ebdbb7547",  # insert both
    "c21b5e59444715a36003dfebd8349915f3bee2d7559c04f2c1cd716a36097d96",  # insert answer only
    "c53186c3b91200202808679f70757e0f354e7a270ddd8c40dd8b3a72adeba730",  # insert end only
    "21d75f7af93b1793e8b575a71fa004b702817f1a472f2ab63b06f52db7d40bf2",  # insert_end under Download
    "c549ab611777ece0a3b5fb9fd9c8ee9d3557f5a35ca94357179ffd5cf63a75ff",  # insert_end under small print
    "995831c15c1f5e81eff4bd3cb3a3c533540f23426e59cbb2917213b40e39f446",  # insert_end under CTA block
    "9bee167e0177d18920615bd0a0bc7ea147e1d7429826570d43007fdc19d33240",  # std_cta with inline closing body
    "a0df59954cd1eac484412b85556f6a7a3116a979789d7173f0bb46c4e8a40b00",  # homepage replacement
)


def load(clock):
    with patch.dict(os.environ, {"OUTLIER_SITE_NOW": clock}):
        return runpy.run_path(str(GENERATOR))


def fragments(generator):
    box = generator["box"]
    end_box = generator["end_box"]
    launch_line = generator["launch_line"]
    price_spans = generator["price_spans"]
    rel, tag, version = "learn/example/index.html", "learn-example", "1.2.3"
    article = ('<html><head></head><body>\n<article><div class="wrap">\n'
               '<div class="quick-answer">Answer</div>\n</div></article>\n</body></html>\n')
    download = '<a class="cta" href="/dl/outlier?src=learn-example">Download free</a>'
    small_print = '<p style="font-size:0.8rem;">Requirements</p>'
    download_block = '<div class="cta"><a href="/dl/outlier">Download free</a></div>'
    bare_page = "<html><head></head><body>\n{}\n</body></html>"
    std_block = (f'<div class="cta-band"><p>{generator["STD_PRICE_OLD"]}</p>'
                 f'{download}{generator["STD_SEE_OLD"]}</div>')
    bundle = "Black Friday sale: $34.99 once through December 2. Then $79"
    home = '<html><body>\n<p>' + generator["HOME_OLD"] + '</p>\n</body></html>'
    named = {
        "box answer": box(tag, "answer", version),
        "box answer with src override": box(tag, "answer", version, src="pricing-page"),
        "box end": box(tag, "end", version),
        "end_box with requirements": end_box(tag, version),
        "end_box without requirements": end_box(tag, version, requirements=False),
        "STD_PRICE_NEW": generator["STD_PRICE_NEW"],
        "HOME_NEW": generator["HOME_NEW"],
        "STYLE": generator["STYLE"],
        "SCRIPT": generator["SCRIPT"],
        "launch_line": launch_line(),
        "launch_line bundle": launch_line("$34.99", "$79"),
        "price_spans bundle": price_spans("$79 once", bundle),
        "insert both": generator["insert"](article, rel, version, False),
        "insert answer only": generator["insert"](article, rel, version, False, answer_only=True),
        "insert end only": generator["insert"](article, rel, version, True),
        "insert_end under Download": generator["insert_end"](bare_page.format(download), rel, version),
        "insert_end under small print": generator["insert_end"](
            bare_page.format(download + "\n" + small_print), rel, version),
        "insert_end under CTA block": generator["insert_end"](
            bare_page.format(download_block), rel, version),
        "std_cta with inline closing body": generator["std_cta"](f"<body>{std_block}</body>", rel),
        "homepage replacement": generator["_script_only"](home.replace(generator["HOME_OLD"], generator["HOME_NEW"])),
    }
    # RULES 112 (17 Dec 2026): the buttons carry an aria-label naming their place in the box. A label is a name, not wording: the
    # fragments are hashed without it, so every word, link and price carrier stays pinned to the original snapshots.
    # CEO 2026-12-22: each Buy box gained one sentence about Windows. Take out exactly it; every other byte stays pinned.
    return {name: re.sub(r' aria-label="[^"]*"', "", fragment).replace(WINDOWS_LINE + " ", "") for name, fragment in named.items()}


def check_fragments():
    strip_html = runpy.run_path(str(ROOT / "scripts/founding_offer_strip.py"))["strip_html"]
    before, deadline, after = (load(clock) for clock in (BEFORE, DEADLINE, AFTER))
    assert not before["AFTER_SALE"]
    assert deadline["AFTER_SALE"] and after["AFTER_SALE"]
    before_fragments, after_fragments = fragments(before), fragments(after)
    assert fragments(deadline) == after_fragments
    assert len(BASE_HASHES) == len(before_fragments)

    for (name, old), base_hash in zip(before_fragments.items(), BASE_HASHES):
        assert hashlib.sha256(old.encode("utf-8")).hexdigest() == base_hash, name
        new = after_fragments[name]
        # At the December 3 deadline the list amount still applies. Every
        # product box now keeps exactly its price carrier for future offers.
        line = '<p class="pbox-price">Outlier Pro<span data-pbox-regular>: $39 once</span></p>'
        assert new.count(line) == old.count('<p class="pbox-price">'), name
        assert not any(token in new.replace(line, "") for token in FORBIDDEN), name
        if name.startswith("launch_line"):
            # Check the sale line in the hidden element that contains it on a page.
            old = f"<span data-pbox-founding hidden>{old}</span>"
        stripped = strip_html(old)
        if '<p class="pbox-price">' not in stripped:
            # Other legacy fragments still drop the wrapper after the sale.
            stripped = REGULAR_SPAN.sub(r"\1", stripped)
        assert stripped == new, f"{name}: stripped {stripped!r}, generated {new!r}"
        print(f"ok   {name}")


def check_cli():
    env = {**os.environ, "OUTLIER_SITE_NOW": BEFORE}
    env.pop("ARMS_REGISTRY", None)
    with tempfile.TemporaryDirectory() as directory:
        registry = pathlib.Path(directory) / "arms"
        registry.touch()
        modes = (
            ((), 0, None),
            (("--seo",), 0, None),
            (("--bare",), 0, None),
            (("--std-cta",), 0, None),
            (("--answer",), 2, None),
            (("--answer",), 0, registry),
            (("--answer", "--prefix", "learn,vs"), 0, registry),
        )
        for mode, expected, arms in modes:
            mode_env = {**env, "ARMS_REGISTRY": str(arms)} if arms else env
            result = subprocess.run([sys.executable, str(GENERATOR), "--check", *mode], cwd=ROOT, env=mode_env,
                                    capture_output=True, text=True, timeout=30)
            label = " ".join(("--check", *mode))
            if "--answer" in mode:
                label += " with registry" if arms else " without registry"
            assert result.returncode == expected, f"{label}: exit {result.returncode}\n{result.stdout}{result.stderr}"
            print(f"ok   {label}: exit {result.returncode}")


if __name__ == "__main__":
    check_fragments()
    check_cli()
