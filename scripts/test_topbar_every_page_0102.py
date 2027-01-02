"""Owner, 2 January 2027: Download, Buy and the price are always at the top of the screen, on every page."""
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
JS = (ROOT / "js/topbar.js").read_text()
# The buyer has just paid (thank-you), a visitor never sees it (redirects), or Google reads it (one line of proof).
WITHOUT = {"thank-you.html", "thank-you/index.html", "thanks/index.html", "ig/index.html", "tt/index.html", "yt/index.html"}


def pages():
    names = subprocess.run(["git", "ls-files", "*.html"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    return [n for n in names if n and not n.startswith(("scripts/", "_seo_build/", "google"))]


def test_every_page_has_the_bar_and_a_header_for_it():
    names = pages()
    assert len(names) >= 320 and WITHOUT <= set(names)
    bad = []
    for name in names:
        raw = (ROOT / name).read_text(errors="replace")
        head, body = raw.split("</head>", 1)
        bar = head.count("/css/topbar.css?v=") == 1 and head.count("/js/topbar.js?v=") == 1
        if name in WITHOUT:
            if "data-topbar" in head:
                bad.append((name, "must not have the bar"))
        elif not bar or not re.search(r"<(?:header|nav)(?: class=\"masthead\"| aria-label=\"Main\")?>", body[:6000]):
            bad.append((name, "no bar" if not bar else "no header"))
    assert not bad, bad[:8]


def test_the_template_for_new_pages_has_the_bar():
    assert (ROOT / "_seo_build/templates/_base.html").read_text().count("data-topbar") == 2


def test_the_file_decides_which_computer_a_download_is_for():
    """ "window" and "windsurf" in a page name once sent Windows visitors to the Mac file."""
    assert "/win/i" not in JS and JS.count(r"/\.exe\b/i") == 2


def test_buy_in_the_bar_always_says_where_it_was_pressed():
    assert 'href += (href.indexOf("?") < 0 ? "?" : "&") + "src=" + page + "-topbar"' in JS
