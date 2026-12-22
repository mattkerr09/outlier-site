#!/usr/bin/env python3
"""Give every page footer one text link to /pricing/ and one to /download/.

Run it to add missing links (safe to run again), or with --check to list pages that need them.
A sitemap page with no <footer> gets them in its bottom <div class="foot"> row; other pages without
a <footer> are left alone. Most generators copy their footer from a page this script has edited.
_seo_build/templates/_base.html carries the row itself, and the /will-it-run/ generator outside
this repo needs the same links.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOOTER = re.compile(r"<footer\b.*?</footer>", re.S)
ANCHOR = re.compile(r"<a\b[^>]*>.*?</a>", re.S)
LINKS = (("pricing", "Pricing"), ("download", "Download"))
FOOT = re.compile(r'<div class="foot">.*?</div>', re.S)
PLAIN = '<footer><div class="wrap">Outlier · Local AI for Mac</div></footer>'


def target(name: str) -> re.Pattern:
    return re.compile(rf'<a\b[^>]*\bhref="(?:https://outlier\.host)?/{name}/?(?:[?#][^"]*)?"')


def link(name: str, label: str) -> str:
    # RULES 112: the nav already says "Pricing" and leads to another place, so the footer's link has its own name.
    return f'<a href="/{name}/" aria-label="{label}, in the footer">{label}</a>'


def add(footer: str) -> str:
    # A link already labelled "Download" but aimed elsewhere would make two of the same name.
    footer = re.sub(r'<a href="[^"]*">Download</a>', link("download", "Download"), footer)
    new = [link(name, label) for name, label in LINKS if not target(name).search(footer)]
    if not new:
        return footer
    if footer == PLAIN:
        return footer.replace("</div>", "".join(f" · {a}" for a in new) + "</div>")
    home = footer.find('<div class="foot-links">')
    if home != -1:
        first = ANCHOR.search(footer, home)
        gap = footer[footer.index(">", home) + 1:first.start()]
    else:
        # The main link group is the first <span> that opens with a link.
        span = re.search(r"<span>\s*(?=<a\b)", footer)
        if span is None:
            raise ValueError("unknown footer shape")
        first = ANCHOR.search(footer, span.end())
        group = footer[first.end():footer.index("</span>", first.end())]
        second = ANCHOR.search(group)
        gap = group[:second.start()] if second else " · "
    return footer[:first.start()] + "".join(a + gap for a in new) + footer[first.start():]


def add_row(foot: str) -> str:
    """The bottom row of a page with no <footer>: join a one-line row, else add a line first."""
    new = " · ".join(link(name, label) for name, label in LINKS if not target(name).search(foot))
    if not new:
        return foot
    if foot.startswith('<div class="foot"><p>'):
        return foot.replace("<p>", f"<p>{new} · ", 1)
    return foot.replace("<p>", f"<p>{new}</p>\n<p>", 1)


def indexable(root: Path = ROOT):
    """The files behind the URLs in sitemap.xml."""
    locs = re.findall(r"<loc>https://outlier\.host/([^<]*)</loc>", (root / "sitemap.xml").read_text(encoding="utf-8"))
    return [root / (loc + "index.html" if loc == "" or loc.endswith("/") else loc) for loc in locs]


def pages(root: Path = ROOT):
    for path in sorted(root.rglob("*.html")):
        rel = path.relative_to(root)
        if not any(part.startswith((".", "_")) or part == "node_modules" for part in rel.parts):
            yield path


def main(argv: list[str]) -> int:
    check = "--check" in argv
    changed = []
    listed = set(indexable())
    for path in pages():
        text = path.read_bytes().decode("utf-8")
        out = FOOTER.sub(lambda m: add(m[0]), text)
        if path in listed and not FOOTER.search(text):
            out = FOOT.sub(lambda m: add_row(m[0]), text)
        if out != text:
            changed.append(path.relative_to(ROOT).as_posix())
            if not check:
                path.write_bytes(out.encode("utf-8"))
    for name in changed:
        print(name)
    print(f"{len(changed)} page(s) {'need footer links' if check else 'updated'}")
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
