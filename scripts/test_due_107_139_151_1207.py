#!/usr/bin/env python3
"""Check the privacy copy, title reverts, answer boxes, sale-bar space and real screens."""
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

from offer_source import current
import argparse
import hashlib
import json
import re

from honesty_claim_gate import NOTHING_UPLOADED, scan
from test_help_pages_1120 import Page

ROOT = Path(__file__).resolve().parents[1]
CAVEAT = "unless you use web search, Research or a cloud model"
TITLES = {
    "developers/index.html": "Outlier for developers: a private OpenAI-compatible API",
    "vs/m1-vs-m4-for-local-ai/index.html": "M1 vs M4 memory bandwidth for local AI (Pro and Max too)",
    "vs/apple-intelligence-vs-local-ai/index.html": "Is Apple Intelligence local? What leaves your Mac | Outlier",
    "vs/local-ai-vs-claude-code/index.html": "Local AI vs Claude Code: speed, quality, privacy | Outlier",
    "learn/is-local-ai-safe/index.html": "Is local AI safe? What to actually check (2026) | Outlier",
    "learn/does-chatgpt-use-a-data-center/index.html": "ChatGPT data centers: where they are, and AI without them",
}
BOX_PAGES = (
    "mac-vs-pc-for-local-ai", "deepseek-vs-qwen", "m1-vs-m4-for-local-ai",
    "cursor-alternatives-local-mac", "local-ai-vs-claude-code", "apple-intelligence-vs-local-ai",
)


class Tags(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.tags = {}
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.setdefault(tag, []).append(dict(attrs))

    def get(self, tag):
        return self.tags.get(tag, [])


def read(root, rel):
    return re.sub(r"<!--.*?-->", "", (root / rel).read_text(encoding="utf-8"), flags=re.S)


def schema(raw, kind):
    objects = [json.loads(block) for block in
               re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
    return [obj for obj in objects if isinstance(obj, dict) and obj.get("@type") == kind]


def test_upload_claims(root=ROOT):
    hits, pages, errors = scan(root)
    bad = [(rel, field) for rel, field, sentence in hits if NOTHING_UPLOADED.search(sentence)]
    assert pages >= 20 and not errors, f"incomplete scan: {pages} pages, {errors}"
    assert not bad, f"{len(bad)} unscoped upload claims: {bad}"


# 18 Dec (CEO, Matthew's order): the home page's four descriptions and the line under the h1 carry the approved promise.
# The cloud-model caveat moved lower, to the Private by default lead, and is still required there, in view of the reader.
# 23 Dec 2026 (CEO): the descriptions end with the price, read from the sale source. The visible line keeps "Paid once".
DESCRIPTION = ("AI that runs on your computer, with no data center. Private, offline, yours. Free to start. "
               f"Pro is {current().deal}.")
PROMISE = "AI that runs on your computer, with no data center. Private, offline, yours. Paid once, no subscription."


def test_cloud_caveats(root=ROOT):
    checks = (
        ("index.html", "WebPage", r'<p class="lead">(Outlier runs the model on your computer.*?)</p>'),
        ("for/index.html", "CollectionPage", r"<p>(Local AI for your work\..*?)</p>"),
        ("for/lawyers/index.html", "Article", None),
    )
    missing = []
    checked = 0
    for rel, kind, visible in checks:
        raw = read(root, rel)
        assert "unless you use web search or Research" not in raw, f"{rel}: old caveat"
        meta = {a.get("name") or a.get("property"): a.get("content", "") for a in Tags(raw).get("meta")}
        fields = {key: meta.get(key, "") for key in ("description", "og:description")}
        fields[f"{kind} description"] = schema(raw, kind)[0]["description"]
        if visible:
            fields["twitter:description"] = meta.get("twitter:description", "")
            fields["body"] = "".join(re.findall(visible, raw, re.S))
        checked += len(fields)
        if rel == "index.html":
            # The descriptions are the approved promise, word for word; the caveat is required in the body.
            missing.extend(f"{rel} {field}" for field, value in fields.items()
                           if (value != DESCRIPTION if field != "body" else CAVEAT not in value))
            assert f'<p class="future-line reveal d2 in">{PROMISE}</p>' in raw, f"{rel}: line under the h1"
            continue
        missing.extend(f"{rel} {field}" for field, value in fields.items() if CAVEAT not in value)
    assert checked == 13 and not missing, f"missing cloud model caveats: {missing}"


def test_titles(root=ROOT):
    for rel, title in TITLES.items():
        raw = read(root, rel)
        assert [unescape(text) for text in re.findall(r"<title>(.*?)</title>", raw)] == [title], rel
        meta = {a.get("name") or a.get("property"): a.get("content") for a in Tags(raw).get("meta")}
        assert meta["og:title"] == meta["twitter:title"] == title, f"{rel}: social titles"
        if rel != "developers/index.html":
            assert [obj["headline"] for obj in schema(raw, "Article")] == [title], f"{rel}: headline"


def test_answer_boxes(root=ROOT):
    for slug in BOX_PAGES:
        rel = f"vs/{slug}/index.html"
        boxes = [a for a in Tags(read(root, rel)).get("div") if a.get("data-pbox") == "answer"]
        assert len(boxes) == 1, f"{rel}: expected one answer box, found {len(boxes)}"
        assert "hidden" not in boxes[0] and "pbox" in boxes[0].get("class", "").split(), rel


def sale_windows(js):
    """The (code, start, end) windows in sale-bar.js's SALES, as Date.UTC argument strings."""
    return [(code, re.sub(r"\s+", "", start), re.sub(r"\s+", "", end)) for code, start, end in re.findall(
        r'code:\s*"([A-Z0-9]+)".*?starts:\s*Date\.UTC\(([^)]*)\),\s*ends:\s*Date\.UTC\(([^)]*)\)', js, re.S)]


def test_sale_bar_space(root=ROOT):
    js = (root / "sale-bar.js").read_text(encoding="utf-8")
    want = sale_windows(js)
    for rel in ("index.html", "pricing/index.html", "download/index.html"):
        check_sale_bar_space(root, rel, js, want)


def check_sale_bar_space(root, rel, js, want):
    raw = read(root, rel)
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", raw, re.S))
    reserve = re.search(r"html\.kc-sale-space body\s*\{[^}]*padding-top:\s*var\(--sale-bar-space\);[^}]*}", css)
    assert reserve and re.search(r"--sale-bar-space:\s*[1-9]\d*px;", reserve[0]), rel
    assert not re.search(r"(?m)^\s*body\s*\{[^}]*--sale-bar-space", css), f"{rel}: space reserved with no sale"
    bar = re.search(r"html\.kc-sale-space body\s*>\s*\.kc-sale\s*\{([^}]+)}", css)
    assert bar and "position: absolute !important;" in bar[1], rel
    assert "min-height: var(--sale-bar-space);" in bar[1], rel
    tags = Tags(raw)
    version = hashlib.sha256((root / "sale-bar.js").read_bytes()).hexdigest()[:8]
    sale_src = f"/sale-bar.js?v={version}"
    assert [a.get("src") for a in tags.get("script") if "sale-bar.js" in (a.get("src") or "")] == [sale_src], rel
    assert raw.count("sale-bar.js") == 1, f"{rel}: expected one sale-bar.js reference"
    static = re.sub(r"<script\b.*?</script>", "", raw, flags=re.S)
    assert not re.search(r"\b(?:HOLIDAY|NEWYEAR(?:27)?)\b", static), f"{rel}: static sale code"
    inline = [body for attrs, body in re.findall(r"<script(\s[^>]*)?>(.*?)</script>", raw, re.S)
              if "kc-sale-space" in body]
    assert len(inline) == 1, f"{rel}: one inline script sets kc-sale-space"
    head = raw[:raw.index("</head>")]
    assert inline[0] in head and head.index(inline[0]) < head.index("<style"), f"{rel}: set before the CSS"
    got = [(c, re.sub(r"\s+", "", s), re.sub(r"\s+", "", e)) for c, s, e in re.findall(
        r'\["([A-Z0-9]+)",\s*Date\.UTC\(([^)]*)\),\s*Date\.UTC\(([^)]*)\)\]', inline[0])]
    assert want and got == want, f"{rel}: inline sale windows {got} differ from sale-bar.js {want}"
    assert '"kc-sale-hidden-New Year sale $"' in inline[0] and 'key.startsWith(prefix)' in inline[0], rel
    assert '"kc-sale-hidden-" + id' in js and 'st.name + " " + st.price' in js, rel


def test_real_screens(root=ROOT):
    raw = read(root, "index.html")
    # Dec 27: the blue setup screens show the old app. Core's full window
    # accompanies its answer. The cropped Nano capture opens from the footer.
    assert not re.search(r"/shots/outlier-(first-launch|pick-model-card|first-download)", raw)
    page = Page(raw).root
    project, = [f for f in page.find("figure") if f.attrs.get("id") == "coding"]
    core, = project.find("img")
    assert core.attrs == {
        "id": "core-screen", "src": "/shots/home-core-meeting-rooms.webp", "width": "1600", "height": "1000",
        "loading": "lazy", "decoding": "async",
        "alt": "Outlier Core on Mac shows its three steps beside the Python function it wrote to find the fewest meeting rooms needed.",
    }
    assert core.parent.tag == "a" and core.parent.attrs["href"] == core.attrs["src"]
    assert project.find("figcaption")[0].text().startswith("Outlier Core ran on a Mac with web search off.")
    footer, = page.find("footer")
    button, = [b for b in footer.find("button") if b.attrs.get("popovertarget") == "nano-screen"
               and "popovertargetaction" not in b.attrs]
    assert button.text() == "See Nano explain a heat pump"
    capture, = [d for d in footer.find("div") if d.attrs.get("id") == "nano-screen" and "popover" in d.attrs]
    nano, = capture.find("img")
    assert nano.attrs == {
        "src": "/shots/home-nano-heat-pump.webp", "width": "1044", "height": "769", "loading": "lazy",
        "alt": "Outlier Nano explaining in three sentences how a heat pump warms a home in winter and cools it in summer.",
    }
    for image in (core, nano):
        assert (root / image.attrs["src"].lstrip("/")).is_file(), image.attrs["src"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=ROOT)
    args = parser.parse_args()
    checks = (test_upload_claims, test_cloud_caveats, test_titles,
              test_answer_boxes, test_sale_bar_space, test_real_screens)
    failures = 0
    for check in checks:
        try:
            check(args.root)
        except AssertionError as exc:
            print(f"FAIL {check.__name__}: {exc}")
            failures += 1
    print(f"Due 107 and 151: {len(checks) - failures}/{len(checks)} checks passed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
