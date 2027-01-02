"""Owner, 2 January 2027: "Never say Ollama or LM Studio's free. Just say why we're better than them."

Fails when a sentence, table row, table column, schema string or llms.txt line that
names Ollama or LM Studio also says free, $0 or no cost. A "free" that is Outlier's
passes only when that sentence names Outlier as the free one.

    python3 scripts/test_rivals_never_called_free_0102.py               # check the site
    python3 scripts/test_rivals_never_called_free_0102.py --self-check  # prove it can fail
"""
import html
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RIVAL = re.compile(r"ollama|lm[\s\-]*studio|bionic", re.I)
# "Free Download Manager", "Wi-Fi free" and the like would need a reason to sit beside a rival.
FREE = re.compile(
    r"\bfree\b|\$0(?![.,]?[1-9])|no[- ]cost|costs? (?:you )?nothing|no charge|"
    r"without paying|zero (?:cost|price|dollars)", re.I)
_GAP = r"(?:(?!ollama|lm[\s\-]*studio|bionic)[^.!?|]){0,60}?"
OURS = re.compile(
    r"\bOutlier(?:['’]s)?\b" + _GAP + r"\bfree\b|\bfree\b" + _GAP + r"\b(?:in|from|with) Outlier\b", re.I)


def _plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def units(text):
    """Every sentence and table row a reader, a crawler or an assistant gets."""
    text = re.sub(r"<!--.*?-->|<style.*?</style>|<script(?![^>]*ld\+json).*?</script>", "\n", text, flags=re.S)
    out = []
    for table in re.findall(r"<table.*?</table>", text, flags=re.S):
        rows = [[_plain(c) for c in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", r, flags=re.S)]
                for r in re.findall(r"<tr\b.*?</tr>", table, flags=re.S)]
        if not rows:
            continue
        for r in rows:
            out.append(" | ".join(r))
        for i, head in enumerate(rows[0]):
            if RIVAL.search(head):
                out.extend(head + " | " + r[i] for r in rows[1:] if i < len(r))
    text = re.sub(r"<table.*?</table>", "\n", text, flags=re.S)
    text = re.sub(r'<meta\b[^>]*\bcontent="([^"]*)"[^>]*>', r"\n\1\n", text)
    text = re.sub(r"</(p|li|h[1-6]|div|title|summary|caption|figcaption)>", "\n", text)
    text = text.replace('",', '"\n')
    for line in text.replace("·", "\n").split("\n"):
        out.extend(re.split(r"(?<=[.!?])\s+", _plain(line)))
    return [u for u in out if u]


def bad(text):
    found = []
    for u in units(text):
        if RIVAL.search(u) and FREE.search(u):
            rest = u.replace("Cody Free", "Cody")  # another maker's plan name
            if "|" not in rest:
                rest = OURS.sub(" ", rest)
            if FREE.search(rest):
                found.append(u)
    return found


# "Ollama is a runner. It is free." The second sentence names nobody, so the paragraph is read too.
POINTS_BACK = re.compile(r"^(?:it(?:['’]s)?|its|both|all (?:three|four)|they)\b", re.I)


def pointing_back(text):
    found = []
    for m in re.findall(r"<(?:p|li)\b[^>]*>.*?</(?:p|li)>", text, flags=re.S):
        u = _plain(m)
        if RIVAL.search(u):
            found += [s for s in re.split(r"(?<=[.!?])\s+", u)
                      if POINTS_BACK.search(s) and FREE.search(s) and not OURS.search(s) and "Nano" not in s]
    return found


def published():
    names = subprocess.check_output(["git", "ls-files", "*.html", "*.txt", "*.md", "*.json", "*.js", "*.xml"],
                                    cwd=ROOT, text=True).split("\n")
    # scripts/ and seo/ are never served as pages.
    return [n for n in names if n and not n.startswith(("scripts/", "seo/", "_seo_build/"))]


def test_no_page_calls_a_rival_free():
    found = [f"{n}: {u[:220]}" for n in published() for t in [(ROOT / n).read_text(errors="replace")]
             for u in bad(t) + pointing_back(t)]
    assert not found, "\n" + "\n".join(found)


def test_self_check():
    for s in ("<p>Ollama is free.</p>", "<p>LM Studio costs nothing to run.</p>",
              '<meta name="description" content="Free options: Ollama and Outlier.">',
              "<tr><td>LM Studio</td><td>$0</td></tr>",
              "<table><tr><th></th><th>Ollama</th></tr><tr><td>Price</td><td>Free</td></tr></table>",
              '{"text": "Outlier and LM Studio are free to start."}',
              "- LM Studio and Ollama: the apps are free."):
        assert bad(s), s
    for s in ("<p>Outlier's Nano and Lite are free, unlike the setup in Ollama.</p>",
              "<p>Nano and Lite are free in Outlier. Ollama is a command-line runner.</p>",
              "<p>Ollama Pro is a cloud plan.</p>", "<tr><td>Ollama</td><td>Optional cloud plans</td></tr>"):
        assert not bad(s), s


def test_self_check_points_back():
    assert pointing_back("<p>Use Ollama for scripts. It is free on your Mac.</p>")
    assert not pointing_back("<p>Use Ollama for scripts. It is a command line.</p>")


if __name__ == "__main__":
    test_self_check()
    test_self_check_points_back()
    if "--self-check" not in sys.argv:
        test_no_page_calls_a_rival_free()
    print("ok")
