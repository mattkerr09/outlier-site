"""Quick needs 15.61 GB plus 1.5 GB free to load. A 16 GB peak is not a Mac minimum."""
from html import unescape
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MODEL = r"\b(?:Quick(?! answer\b)|Gemma[- ]4[- ]26B(?:-a4b(?:-it)?)?)\b"
SMALL = r"(?<![\d.])1[68]\s*GB\b(?! (?:download|file|peak|on disk))"
LOAD = r"(?:(?:will|can) )?(?:loads?|runs?|opens?|fits?|works?)\b"
# Match the relationship, since a valid answer often mentions Lite on 16 GB
# and Quick on 24 GB together, or lists a 16 GB peak beside a 24 GB minimum.
CLAIMS = [
    # Short labels, tables, and prose in either order.
    rf"{MODEL}(?: tier| model| 26B| \([^)]{{1,45}}\))?(?:['’]s)?[,:]?"
    rf"(?: (?:needs?|wants?|requires?|minimum(?: is)?|{LOAD}(?: fully in memory| with swap)?"
    rf"(?: at| on| from| with| in)?))? (?:at least |an? |the |only )?{SMALL}",
    rf"(?:{MODEL}|26B MoE model at 15\.61GB).{{0,85}}?{SMALL} (?:min(?:imum)?|(?:RAM )?floor|\(24 GB)",
    rf"{MODEL}.{{0,75}}?\b(?:minimum(?: is)?|needs?|requires?|wants?):? (?:at least )?{SMALL}",
    rf"{SMALL} (?:(?:minimum |is enough |is the minimum )?for {MODEL}|as (?:Quick['’]s|Gemma['’]s) minimum|as the minimum for the 4-bit 26B)",
    rf"{SMALL}(?: Mac\w*(?: Air| Pro| mini)?| Air| of (?:RAM|memory))? {LOAD} (?:the )?(?:26B )?{MODEL}",
    rf"{SMALL}(?: Mac\w*)?[,.:]? (?:Nano, Lite,? (?:and )?)?{MODEL} {LOAD}",
    rf"{SMALL} (?:Macs? )?(?:{LOAD} )?Nano, Lite,? (?:and )?Quick\b",
    rf"{MODEL} (?:will |can )?loads? (?:with swap|at this size|there|but expect)",
    r"Quick loads, but expect it to swap|expect swap if you load Quick|Quick starts swapping",
    # Disk / RAM rows, chart labels and the ordered list on the home page.
    rf"15\.61\s*GB(?: download)?(?: ·|,)? {SMALL}|6, 12, 16, 24|Quick 81(?:\.0)?% at {SMALL}",
    rf"{MODEL} (?:26B MoE / 4B active |tight |fits ){SMALL}|{SMALL}.{{0,140}}{MODEL} is tight at 0 GB",
    rf"{MODEL}[^.]*\. (?:Its measured minimum is|In Outlier, it needs) (?:the same )?{SMALL}",
]
STALE = re.compile("|".join(CLAIMS), re.I)


def json_text(value, name=""):
    if isinstance(value, dict):
        model = value.get("name", value.get("id", value.get("base_model", name)))
        for key, item in value.items():
            if key in ("min", "min_ram_gb", "minimum") and item in (16, 18, "16", "18"):
                yield f"{model} needs {item} GB"
            if key == "fit" and isinstance(item, dict):
                for ram in ("16", "18"):
                    if item.get(ram, {}).get("quick", {}).get("v") in ("yes", "partial", "tight"):
                        yield f"Quick runs on {ram} GB"
            yield from json_text(item, key)
    elif isinstance(value, list):
        for item in value:
            yield from json_text(item)
    elif isinstance(value, str):
        yield value


def plain(block):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", block)).split())


def fit_claims(raw):
    """On Mac guides the verdict, capacity or tier may live in a column heading."""
    def cells(row):
        return [plain(x) for x in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.S | re.I)]

    for table in re.findall(r"<table\b[^>]*>(.*?)</table>", raw, re.S | re.I):
        if "Quick" not in table:
            continue
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S | re.I)
        if not rows:
            continue
        headers = cells(rows[0])
        for row in rows[1:]:
            fields = cells(row)
            for heading, cell in zip(headers, fields):
                if heading.startswith(("Loads", "Runs")):
                    if "Quick" in cell:
                        yield f"Quick runs on {fields[0]}"
                    elif "Qualifying memory options for Outlier Quick" in table:
                        for ram in re.findall(SMALL, cell):
                            yield f"Quick runs on {ram}"
                elif fields[0] == "Outlier Quick" and cell.startswith(("Loads", "Runs")):
                    yield f"Quick runs on {heading}"


def copy_blocks(raw, suffix):
    if suffix == ".json":
        yield from json_text(json.loads(raw))
        return
    if suffix == ".html":
        raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
        scripts = r'<script[^>]*type\s*=\s*["\']application/(?:ld\+)?json["\'][^>]*>(.*?)</script>'
        for data in re.findall(scripts, raw, re.S | re.I):
            if "{{" in data:  # Unrendered JSON-LD in the SEO template
                yield data
            else:
                yield from json_text(json.loads(data))
        raw = re.sub(r"<(style|script)\b[^>]*>.*?</\1>", "", raw, flags=re.S | re.I)
        yield from re.findall(r'(?:aria-label|content|alt)="([^"]*)"', raw)
        yield from fit_claims(raw)
    # Preserve table rows and paragraphs, not source line breaks or inline tags.
    yield from re.split(r"\n\s*\n|</?(?:tr|p|li|h[1-6]|section|div|table)\b[^>]*>", raw, flags=re.I)


def stale_claim(raw, suffix):
    for block in copy_blocks(raw, suffix):
        if match := STALE.search(plain(block)):
            return match[0]


def test_quick_needs_24():
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "*.html", "*.txt", "*.json"], cwd=ROOT, text=True
    ).strip("\0").split("\0")
    failures = []
    for name in files:
        path = ROOT / name
        if claim := stale_claim(path.read_text(encoding="utf-8"), path.suffix):
            failures.append(f"{name}: {claim}")
    assert not failures, f"{len(failures)} files still offer Quick below 24 GB:\n" + "\n".join(failures)
