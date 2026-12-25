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
SHOTS = (
    ("outlier-first-launch.webp", "920", "611",
     "First launch: the Outlier window says Ready", "Open it"),
    ("outlier-pick-model-card.webp", "520", "253",
     "First launch: Outlier suggests Outlier Nano, a 2.4 GB download", "Pick a model"),
    ("outlier-first-download.webp", "520", "337",
     "Outlier downloading its AI model once, with a progress bar and time left", "Download once"),
)
CAPTION = (
    # CEO, 2026-12-22: one plain line on what the pictures show, no test notes.
    "Real screens from the app: open it, pick a model, download it once."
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
        r'code:\s*"([A-Z]+)".*?starts:\s*Date\.UTC\(([^)]*)\),\s*ends:\s*Date\.UTC\(([^)]*)\)', js, re.S)]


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
        r'\["([A-Z]+)",\s*Date\.UTC\(([^)]*)\),\s*Date\.UTC\(([^)]*)\)\]', inline[0])]
    assert want and got == want, f"{rel}: inline sale windows {got} differ from sale-bar.js {want}"
    assert '"kc-sale-hidden-"' in inline[0] and "hiddenKey" in js and '"kc-sale-hidden-" + code' in js, rel


def test_real_screens(root=ROOT):
    raw = read(root, "index.html")
    row = re.search(
        r"<figcaption>Interface illustration\..*?</figcaption>\s*</figure>\s*"
        r'<figure class="real-screens">(.*?)</figure>', raw, re.S,
    )
    assert row, "home: real screens must follow the illustrated hero figure"
    assert f"<figcaption>{CAPTION}</figcaption>" in row[1]
    images = Tags(row[1]).get("img")
    assert len(images) == len(SHOTS), "home: expected three real screens"
    assert re.findall(r"<span>([^<]+)</span>", row[1]) == [shot[-1] for shot in SHOTS]
    for attrs, (file, width, height, alt, _) in zip(images, SHOTS):
        path = f"shots/{file}"
        assert (root / path).is_file(), f"missing {path}"
        # RULES 112: the first-launch screen (920 px wide) also names a 460 px copy, so the engine sees screen size hints.
        hints = ({"srcset": "/shots/outlier-first-launch-460.webp 460w, /shots/outlier-first-launch.webp 920w",
                  "sizes": "(max-width: 920px) 100vw, 920px"} if file == "outlier-first-launch.webp" else {})
        assert attrs == {"src": f"/{path}", "width": width, "height": height,
                         "alt": alt, "loading": "lazy", "decoding": "async", **hints}, path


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
