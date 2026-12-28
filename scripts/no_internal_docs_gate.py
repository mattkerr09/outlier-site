#!/usr/bin/env python3
"""Check for internal coordination notes in the site and tracked text.

The Pages workflow publishes the site's files and excludes build tools and
tests. Reject unresolved source notes even on new, untracked HTML pages.
Check published HTML, CSS and JavaScript comments, plus the full text
of published JSON, TXT and XML files. Keep the older whole-file check as well.

    python3 scripts/no_internal_docs_gate.py .
"""
from __future__ import annotations

import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

#: Phrases that only appear in inter-session coordination, never in marketing copy.
MARKERS = [
    r"\bstand down\b", r"\bCEO session\b", r"\bsocket session\b",
    # NOT a generic outlier-\w+ pattern: that matched "outlier-vs" (a real dataset
    # path) and "Outlier-Ai" (the HuggingFace org) on the first run. A gate that
    # cries wolf gets switched off, so session ids are listed explicitly.
    r"\boutlier-(?:fa|41|b8|c5|4b)\b", r"^X-Actor:", r"\bListAgents\b",
    r"\bmisrout", r"\bScheduleWakeup\b", r"\bStop hook\b", r"~/ops/",
    r"\bClaude session\b", r"\bthis repo belongs to\b",
]
#: Extensions covered by the original whole-file check.
TEXTY = (".md", ".txt", ".json", ".yml", ".yaml", ".py")
#: Exemptions for the original whole-file check only.
ALLOWED = {"README.md", "NOTICES.txt", "llms.txt", "robots.txt",
           # a detector must contain the patterns it detects
           "scripts/no_internal_docs_gate.py"}

SOURCE_NOTE = re.compile(r"<!--\s*SOURCE\s*:", re.I)
COMMENT_MARKERS = re.compile(
    r"\b(?:RULES\s+\d+|CEO|work\s+order|fix\s+\d+)\b"
    r"|\(Matthew\)|\bMatthew:|\bMatthew\s+confirmed\b"
    r"|\bMatthew(?:[,\s(]+(?:\d{1,4}[-/]\d{1,2}(?:[-/]\d{1,4})?"
    r"|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}\b|['\"“‘])"
    r"|['’]s\s+(?:feedback|ruling|(?:sale\s+)?order)\b)"
    r"|\b(?:Article\s+Studio|Quality\s+Desk|Conversion\s+Desk|Growth\s+Guard|Merge\s+Desk"
    r"|Ad\s+Studio|Saban|Listings\s+and\s+Outreach|Opus|Sonnet|Codex)\b"
    r"|\bthe\s+(?-i:[A-Z][\w-]*(?:\s+[A-Z][\w-]*)*)\s+chat\b"
    r"|(?<![\w-])(?:launch/|ops/|~/|/Users/|codex/jobs\b)"
    r"|\b(?:HANDOFF|SITE-BLUEPRINT|MATTHEW-SAID)\b"
    r"|\bRe-read and re-dated every\b",
    re.IGNORECASE,
)

CSS_TOKENS = re.compile(
    r"""(?P<comment>/\*.*?(?:\*/|\Z))|'(?:\\[\s\S]|[^'\\])*'|"(?:\\[\s\S]|[^"\\])*"|\\[\s\S]""",
    re.DOTALL,
)
JS_TOKENS = re.compile(
    r"""(?P<comment>/\*.*?(?:\*/|\Z)|//[^\r\n\u2028\u2029]*)"""
    r"""|'(?:\\[\s\S]|[^'\\])*'|"(?:\\[\s\S]|[^"\\])*"|[\w$]+|=>|\+\+|--|[^\s]""",
    re.DOTALL,
)
JS_REGEX = re.compile(r"/(?:\\[^\r\n]|\[(?:\\[^\r\n]|[^\]\\\r\n])*\]|[^/\[\\\r\n])+/[a-zA-Z]*")
TEMPLATE_TOKEN = re.compile(r"\\[\s\S]|\x60|\$\{")
REGEX_PREFIXES = set("= ( [ { , ; : ? ! ~ & | ^ + - * % < > => /".split()) | {
    "return", "throw", "case", "delete", "typeof", "void", "yield", "await", "in", "of", "instanceof",
}
CONTROL_HEADS = {"if", "while", "for", "with", "switch", "catch"}


def javascript_comments(text, start=0, interpolation=False):
    # Skip strings and regular expressions, but scan code inside template substitutions.
    cursor = start
    previous = "="
    parens = []
    braces = 0
    while match := JS_TOKENS.search(text, cursor):
        token = match.group()
        cursor = match.end()
        if match.group("comment"):
            yield match.start() + 2, token[2:]
            continue
        if token == "`":
            while part := TEMPLATE_TOKEN.search(text, cursor):
                cursor = part.end()
                if part.group() == "`":
                    break
                if part.group() == "${":
                    cursor = yield from javascript_comments(text, cursor, interpolation=True)
            else:
                cursor = len(text)
        elif token == "/" and previous in REGEX_PREFIXES:
            if literal := JS_REGEX.match(text, match.start()):
                cursor = literal.end()
                token = "literal"
        elif token == "(":
            parens.append(previous in CONTROL_HEADS)
        elif token == ")" and parens:
            if parens.pop():
                token = ";"
        elif token == "{":
            braces += 1
        elif token == "}":
            if interpolation and not braces:
                return cursor
            braces -= 1
        previous = token
    return len(text)


def css_comments(text):
    for match in CSS_TOKENS.finditer(text):
        if match.group("comment"):
            yield match.start() + 2, match.group()[2:]


class PageComments(HTMLParser):
    CDATA_CONTENT_ELEMENTS = ("script", "style", "textarea", "title", "xmp", "iframe", "noembed", "noframes")

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.comments = []
        self.raw = None
        self.feed(text)
        self.close()

    def handle_comment(self, data):
        self.comments.append((self.getpos()[0], data))

    def handle_starttag(self, tag, attrs):
        if tag in self.CDATA_CONTENT_ELEMENTS:
            self.raw = tag
        if tag == "script":
            kind = (dict(attrs).get("type") or "").strip().lower().split(";")[0]
            if kind and kind != "module" and not kind.endswith(("javascript", "ecmascript", "jscript", "livescript")):
                self.raw = "data"

    def handle_endtag(self, tag):
        if tag in self.CDATA_CONTENT_ELEMENTS:
            self.raw = None

    def handle_data(self, data):
        if self.raw == "script":
            comments = javascript_comments(data)
        elif self.raw == "style":
            comments = css_comments(data)
        else:
            return
        for offset, comment in comments:
            self.comments.append((self.getpos()[0] + data.count("\n", 0, offset), comment))


def content_regions(path, text):
    suffix = Path(path).suffix.lower()
    if suffix == ".html":
        yield from PageComments(text).comments
    elif suffix in (".js", ".css"):
        comments = javascript_comments(text) if suffix == ".js" else css_comments(text)
        for offset, comment in comments:
            yield 1 + text.count("\n", 0, offset), comment
    else:
        yield 1, text


MIN_FILES = 5
SITE_SUFFIXES = {".html", ".css", ".js", ".json", ".txt", ".xml"}
# Match the rsync exclusions in .github/workflows/pages.yml.
BUILD_DIRS = {".git", ".github", "scripts", "_seo_build", "_site"}
EXCLUDED_NAMES = {".gitignore", "README.md", ".DS_Store"}
# These public references use a model name that also serves as an internal label.
PUBLIC_REFERENCES = {
    "data/outlier-vs-claude-54-prompt-benchmark/dataset.json": ("Claude Opus 4.7",),
    "sitemap.xml": ("https://outlier.host/vs/outlier-core-27b-vs-claude-opus/",
                    "https://outlier.host/learn/claude-code-codex-outlier/"),
}


def repo_files(root: Path) -> list[str]:
    if (root / ".git").exists():
        out = subprocess.run(["git", "ls-files", "-z", "--"], cwd=root,
                             capture_output=True, text=True, check=True)
        # A draft can be checked before git add. Keep the legacy text scan tracked-only.
        drafts = subprocess.run(["git", "ls-files", "-z", "--others", "--exclude-standard",
                                 "--", ":(icase)*.html"], cwd=root,
                                capture_output=True, text=True, check=True)
        return [f for f in (out.stdout + drafts.stdout).split("\0") if f]
    # A git archive has the tracked files on disk without Git metadata.
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def published_text(name: str) -> bool:
    path = Path(name)
    return (
        path.suffix.lower() in SITE_SUFFIXES
        and not BUILD_DIRS.intersection(path.parts[:-1])
        and "/seo/_data/" not in f"/{name}"
        and not any(part in EXCLUDED_NAMES or part.endswith(".bak") or ".bak_" in part
                    for part in path.parts)
    )


def main(root_arg: str = ".") -> int:
    root = Path(root_arg)
    legacy = re.compile("|".join(MARKERS), re.I | re.M)
    if not legacy.search("handoff: the other worker should stand down"):
        print("FAIL: detector does not flag known internal text. Instrument broken.")
        return 1

    files = [f for f in repo_files(root)
             if not any(part.startswith(".env") for part in Path(f).parts)]
    legacy_files = {f for f in files if f.lower().endswith(TEXTY)}
    site_files = {f for f in files if published_text(f)}
    print(f"Tracked text files: {len(legacy_files)}")
    print(f"Published comment and text files: {len(site_files)}")
    if min(len(legacy_files), len(site_files)) < MIN_FILES:
        print(f"FAIL: expected at least {MIN_FILES} files in each scan.")
        return 1

    bad = set()
    for name in sorted(legacy_files | site_files):
        try:
            text = (root / name).read_text(encoding="utf-8", errors="ignore")
        except OSError as error:
            print(f"FAIL: {name}: {error.strerror}")
            return 1
        if name in legacy_files:
            hits = sorted({m.group().strip() for m in legacy.finditer(text)})
            if hits and name in ALLOWED:
                print(f"  [allow] {name}: {', '.join(hits[:4])}")
            elif hits:
                bad.update((name, 1 + text.count("\n", 0, m.start()), m.group().strip())
                           for m in legacy.finditer(text))
        if name in site_files:
            if name.lower().endswith(".html"):
                bad.update((name, 1 + text.count("\n", 0, m.start()), "unresolved SOURCE: note")
                           for m in SOURCE_NOTE.finditer(text))
            for reference in PUBLIC_REFERENCES.get(name, ()):
                text = text.replace(reference, " ")
            for first_line, region in content_regions(name, text):
                for pattern in (COMMENT_MARKERS, legacy):
                    bad.update((name, first_line + region.count("\n", 0, m.start()), " ".join(m.group().split()))
                               for m in pattern.finditer(region))

    for name, line, marker in sorted(bad):
        print(f"  {name}:{line}: {marker}")
    if bad:
        print(f"FAIL: {len(bad)} internal markers in {len({name for name, _, _ in bad})} files.")
        return 1

    print("PASS: no internal coordination text in the checked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
