"""Owner, 2 January 2027: "Never say Ollama or LM Studio's free. Just say why we're better than them."

Fails when a sentence, table row, table column, schema string or llms.txt line that
names Ollama or LM Studio also says free, $0 or no cost. A "free" that is Outlier's
passes only when that sentence names Outlier as the free one.

    python3 scripts/test_rivals_never_called_free_0102.py               # check the site
    python3 scripts/test_rivals_never_called_free_0102.py --self-check  # prove it can fail
"""
import html
import json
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
        # Column header, row label and cell read as one thing, whichever of them names the rival.
        for r in rows[1:]:
            for i, head in enumerate(rows[0][1:], 1):
                if i < len(r) and (RIVAL.search(head) or RIVAL.search(r[0])):
                    out.append(head + " | " + r[0] + " | " + r[i])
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


# "Both are free to run locally": a sentence that names nobody still means the rivals.
ALL_FREE = re.compile(
    r"\b(?:both|all(?: of (?:them|these))?(?: (?:two|three|four|five))?)\b[^.!?]{0,20}?"
    r"\b(?:are|stay|remain|run)\s+(?:\w+\s+){0,2}?free\b", re.I)
# A "price to run it on your own computer" column beside a rival says free or hints that it costs money.
LOCAL_PRICE = re.compile(r"\b(?:price|cost)\b.*\b(?:locally|on (?:your|a|the) (?:mac|pc|computer)|local models)\b", re.I)


def _sentences(s):
    return [x for x in re.split(r"(?<=[.!?])\s+", _plain(s)) if x]


def _says_free(s):
    return FREE.search(s.replace("Cody Free", "Cody")) and FREE.search(OURS.sub(" ", s)) and "Nano" not in s


# A paragraph may call another app free, unless it says "two more free" or "also free" after a rival.
OTHER_APP = re.compile(r"\b(?:jan|msty|gpt4all|enchanted)\b", re.I)
AS_WELL = re.compile(r"\b(?:more|also|too|as well)\b", re.I)


def in_context(text):
    """What only reads as a rival being free with its heading, question or table around it."""
    # "Both are free" straight after Nano and Lite is about ours.
    ours = " ".join(p for p in (_plain(x) for x in re.findall(r"<(?:p|li)\b[^>]*>(.*?)</(?:p|li)>", text, flags=re.S))
                    if "Nano" in p and "Lite" in p)
    found = [u for u in units(text)
             if ALL_FREE.search(u) and not OURS.search(u) and "Nano" not in u and u not in ours]
    for table in re.findall(r"<table.*?</table>", text, flags=re.S):
        rows = [[_plain(c) for c in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", r, flags=re.S)]
                for r in re.findall(r"<tr\b.*?</tr>", table, flags=re.S)]
        if rows and any(RIVAL.search(r[0]) for r in rows[1:] if r):
            found += ["price column beside a rival: " + h for h in rows[0] if LOCAL_PRICE.search(h)]
    body = re.sub(r"<!--.*?-->|<script.*?</script>|<style.*?</style>|<table.*?</table>", "\n", text, flags=re.S)
    heads = []  # (level, text) of the headings we are under
    for tag, inner in re.findall(r"<(h[1-6]|p|li)\b[^>]*>(.*?)</\1>", body, flags=re.S):
        if tag.startswith("h"):  # h1 is the page title, not a section: it would cover the whole page
            heads = [h for h in heads if h[0] < int(tag[1])] + [(int(tag[1]), _plain(inner))]
        elif any(RIVAL.search(h) for level, h in heads if level > 1):
            found += [s for s in _sentences(inner)
                      if _says_free(s) and (not OTHER_APP.search(s) or AS_WELL.search(s))]
    for block in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", text, flags=re.S):
        stack = [json.loads(block)]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack += node
            elif isinstance(node, dict):
                stack += node.values()
                if node.get("@type") == "Question" and RIVAL.search(node.get("name", "")):
                    found += [s for s in _sentences(node.get("acceptedAnswer", {}).get("text", "")) if _says_free(s)]
    return found


def published():
    names = subprocess.check_output(["git", "ls-files", "*.html", "*.txt", "*.md", "*.json", "*.js", "*.xml"],
                                    cwd=ROOT, text=True).split("\n")
    # scripts/ and seo/ are never served as pages.
    return [n for n in names if n and not n.startswith(("scripts/", "seo/", "_seo_build/"))]


def test_no_page_calls_a_rival_free():
    found = [f"{n}: {u[:220]}" for n in published() for t in [(ROOT / n).read_text(errors="replace")]
             for u in bad(t) + pointing_back(t) + in_context(t)]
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


def test_self_check_in_context():
    for s in (  # the old page texts of 2 January that the first version of this test let through
              "<h2>LM Studio: GGUF chat GUI</h2><p><strong>What it is:</strong> a free, proprietary desktop app.</p>",
              "<table><tr><th></th><th>Ollama</th><th>Outlier</th></tr>"
              "<tr><td>Free to use</td><td>Yes</td><td>Yes (base tier)</td></tr></table>",
              "<li>Both are free to run locally, both run GGUF models on llama.cpp.</li>",
              "<h3>Is Ollama better than Outlier for anything?</h3><p>Yes. It is cross-platform, open source, "
              "free to run locally, and has a much larger model catalog.</p>",
              '<script type="application/ld+json">{"@type": "Question", "name": "Is Ollama better than Outlier for '
              'anything?", "acceptedAnswer": {"text": "Yes. It is open source, free to run locally."}}</script>',
              "<h3>Path B: LM Studio (a GUI)</h3><p>Jan and GPT4All are two more free, open-source GUIs.</p>",
              "<table><thead><tr><th>App</th><th>Price to run models on your Mac</th></tr></thead><tbody>"
              "<tr><td>LM Studio</td><td>Optional hosted plans</td></tr>"
              "<tr><td>Jan</td><td>Free and open source</td></tr></tbody></table>"):
        assert bad(s) or in_context(s), s
    for s in ("<h2>Ollama</h2><p>Outlier's Nano and Lite are free.</p>",
              "<h2>Ollama</h2><p>It runs models locally.</p><h2>Outlier</h2><p>Free to start.</p>",
              "<h2>LM Studio alternatives</h2><p>Jan is free and open source.</p>",
              "<p>Outlier's Nano and Lite run on 16 GB. Both are free.</p>",
              "<table><tr><th>App</th><th>Price</th></tr><tr><td>Ollama</td>"
              "<td>Paid plans are for cloud models only</td></tr></table>"):
        assert not (bad(s) or in_context(s)), s


def test_self_check_points_back():
    assert pointing_back("<p>Use Ollama for scripts. It is free on your Mac.</p>")
    assert not pointing_back("<p>Use Ollama for scripts. It is a command line.</p>")


if __name__ == "__main__":
    test_self_check()
    test_self_check_points_back()
    test_self_check_in_context()
    if "--self-check" not in sys.argv:
        test_no_page_calls_a_rival_free()
    print("ok")
