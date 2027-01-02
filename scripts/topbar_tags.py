"""The top bar's two lines, for the page generators: building a page again keeps its bar, stamped with the files' own numbers."""
import hashlib
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINES = re.compile(r"<(?:link [^>]*data-topbar>|script [^>]*data-topbar[^>]*></script>)\r?\n")
SALE_BAR = re.compile(r'<script\b[^>]*src="[^"]*sale-bar\.js')


def stamp(name):
    return f"/{name}?v={hashlib.sha256((ROOT / name).read_bytes()).hexdigest()[:12]}"


def with_topbar(page):
    """Put the lines right before the sale bar, or at the end of <head>."""
    page = LINES.sub("", page)
    block = (f'<link rel="stylesheet" href="{stamp("css/topbar.css")}" data-topbar>\n'
             f'<script src="{stamp("js/topbar.js")}" defer data-topbar></script>\n')
    end = page.index("</head>")
    found = SALE_BAR.search(page, 0, end)
    at = found.start() if found else end
    return page[:at] + block + page[at:]
