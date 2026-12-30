#!/usr/bin/env python3
"""Offline checks for the O4, O9 and O10 measured answers, including pre-push.

The hook archives a commit. A temporary index and object store give it a snapshot
of the working files without changing this checkout's index, commits or hooks.
"""
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from urllib.parse import urlsplit


# Retired the O4, O9 and O10 measured-answer job's old-base scope and byte pins:
# later reviewed sitewide edits make those byte pins wrong.
ROOT = Path(__file__).resolve().parent.parent

from phone_send_top import BLOCKS

# Since 2026-12-28 the push hook asks the update-file gate too, which is only on the Mac that pushes. gates.yml runs both claim gates by itself.
where_the_hook_runs = unittest.skipUnless(os.path.exists("/Library/Developer/CommandLineTools/usr/bin/python3"), "the hook runs on the Mac that pushes")

PAGES = (
    "how-to/run-qwen-locally-mac/index.html",
    "how-to/run-ai-on-16gb-mac/index.html",
    "best/local-ai-for-mac/index.html",
)
TEST = "scripts/test_measured_answers.py"
SOURCE = "/data/local-ai-benchmarks-mac-2026/"
QUICK = re.compile(r'<div class="quick-answer">.*?</div>', re.S)
NUMBER = re.compile(r"(?<![\d.])\d+(?:[,.]\d+)*(?![\d.])")


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.skip = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.skip.append(tag)
        if tag == "a" and not self.skip:
            self.links.append([dict(attrs).get("href", ""), []])
        if tag in {"p", "td", "th", "li", "br"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()
        if tag in {"p", "td", "th", "li"}:
            self.parts.append(" ")
        if tag == "a" and self.links:
            self.links[-1][1] = "".join(self.links[-1][1])

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
            if self.links and isinstance(self.links[-1][1], list):
                self.links[-1][1].append(data)

    @property
    def text(self):
        return " ".join("".join(self.parts).split())


def visible(raw):
    page = Visible()
    page.feed(raw)
    page.close()
    return page


def git(*args, **kwargs):
    return subprocess.run(["git", *args], cwd=ROOT, check=True,
                          capture_output=True, **kwargs).stdout


def offer_snapshot():
    """Use the working offer and its pages together in temporary gate checkouts."""
    from apply_offer import assigned, pages
    return ["sale-bar.js", "scripts/offer_source.py", "js/offer-price.js", "js/year-sale.js", "js/mac-only.js",
            *(name for name in pages() if assigned(name))]


def offline_hook_home(temp):
    """Check the hook's external inputs in an isolated HOME without contacting live services.

    The real claim and FAQ gates still run on the archive. The separate hook tests
    exercise missing tools and refusals from each external service.
    """
    home = temp / "home"
    tools = home / "ops/bin"
    (tools / "ceo").mkdir(parents=True)
    (tools / "feed-gate.py").write_text(
        "from pathlib import Path\nimport sys\n"
        "assert sys.argv[1:] == ['passed', 'outlier', '--feed', 'updates/latest.json']\n"
        f"assert Path(sys.argv[4]).read_bytes() == Path({str(ROOT / 'updates/latest.json')!r}).read_bytes()\n")
    (tools / "ceo/selling-pages.py").write_text(
        "from pathlib import Path\nimport sys\n"
        "assert sys.argv[1:] == ['--before', 'outlier.host', '.']\n"
        "for page in ('index.html', 'pricing/index.html', 'download/index.html'):\n"
        f"    assert Path(page).read_bytes() == (Path({str(ROOT)!r}) / page).read_bytes()\n")
    return home


def pre_push_to_next(pages, test):
    with tempfile.TemporaryDirectory(prefix="outlier-measured-answers-") as temp:
        objects = Path(temp) / "objects"
        objects.mkdir()
        shared_objects = git("rev-parse", "--git-path", "objects", text=True).strip()
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / "index"),
                   GIT_OBJECT_DIRECTORY=str(objects),
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=str((ROOT / shared_objects).resolve()),
                   GIT_AUTHOR_NAME="Measured answer test", GIT_AUTHOR_EMAIL="test@example.invalid",
                   GIT_COMMITTER_NAME="Measured answer test", GIT_COMMITTER_EMAIL="test@example.invalid",
                   PYTHONDONTWRITEBYTECODE="1")
        git("read-tree", "HEAD", env=env)
        # The gate identifies our price from the home card. Mixing that card with
        # articles from an earlier sale makes the old price look like a rival's.
        files = {*pages, test, *offer_snapshot()}
        git("add", "--", *sorted(files), env=env)
        tree = git("write-tree", env=env, text=True).strip()
        sha = git("-c", "commit.gpgsign=false", "commit-tree", tree, "-p", "HEAD",
                  input="Measured answer hook fixture\n", env=env, text=True).strip()
        # Git's four stdin fields: local ref, local SHA, remote ref, remote SHA.
        line = f"HEAD {sha} refs/heads/next {'0' * 40}\n"
        if not (Path.home() / "ops").exists():
            env["HOME"] = str(offline_hook_home(Path(temp)))
        result = subprocess.run(["sh", "scripts/githooks/pre-push", "origin", "."],
                                cwd=ROOT, input=line, text=True, env=env)
        return result.returncode


# CEO, 2026-12-29: on these eight pages the answer's first words stand right under the headline, above the Download strip.
# There, and only there, that paragraph is part of the answer: it is counted on its own (at most 50 words), and
# what comes before it keeps the old limit of 70. On every other page a paragraph above the Quick answer still counts.
ANSWER_FIRST = {"best/local-ai-for-mac", "vs/lm-studio-alternative", "vs/outlier-vs-ollama", "how-to/run-llama-locally-mac",
                "best/free-local-ai-mac", "best/local-llm-mac-one-time", "how-to/run-ai-on-16gb-mac", "vs/ollama-vs-lm-studio"}
LEAD = re.compile(r"<!-- /phone-send-top -->\n<p>(.*?)</p>", re.S)


def lead_of(raw):
    """The paragraph under the headline on one of the eight pages, or None."""
    page = re.search(r'<link rel="canonical" href="https://outlier\.host/([^"]*?)/?"', raw)
    if not page or page.group(1) not in ANSWER_FIRST:
        return None
    leads = list(LEAD.finditer(raw))
    assert len(leads) == 1, "expected one answer paragraph under the headline"
    assert len(visible(leads[0].group(1)).text.split()) <= 50, "the paragraph under the headline is too long"
    return leads[0]


def check_answer(raw, required_sources=()):
    matches = list(QUICK.finditer(raw))
    assert len(matches) == 1, "expected one quick answer"
    quick = matches[0]
    assert raw.index("<h1") < quick.start() < quick.end() < raw.index("<h2"), \
        "quick answer must precede the first h2"
    assert quick.end() < raw.index('data-pbox="answer"'), "answer must precede the product box"
    # The Download strip above the answer (data-pbox="top") is product chrome, not prose a reader must get through.
    before_answer = re.sub(r'<div class="pbox" data-pbox="top">.*?</div>', "",
                           raw[raw.index("<article>"):quick.start()], flags=re.S)
    lead = lead_of(raw)
    lead_text = visible(lead.group(1)).text + " " if lead else ""
    if lead:
        before_answer = before_answer.replace(lead.group(1), "", 1)
    # The phone order of 2026-12-22: a hidden Send button only a phone sees (scripts/phone_send_top.py), not prose either.
    before_answer = BLOCKS.sub("", before_answer)
    assert len(visible(before_answer).text.split()) < 70, \
        "too much prose before the answer"
    paragraphs = re.findall(r"<p>(.*?)</p>", quick.group(), re.S)
    assert len(paragraphs) == 1, "expected one short answer paragraph"
    answer = visible(paragraphs[0])
    assert 2 <= len(re.split(r"(?<=[.!?])\s+(?=[A-Z])", answer.text)) <= 4, \
        "expected two to four sentences"
    assert not re.search(r"[\u2013\u2014()]", lead_text + answer.text), "use plain punctuation"
    for source in required_sources:
        assert source in [href for href, _label in answer.links], f"missing data link: {source}"
    sources = []
    for href, label in answer.links:
        url = urlsplit(href)
        assert not url.query and not url.fragment, "answer links must have no tracking or fragments"
        assert url.hostname in {None, "outlier.host"}, "answer links must stay on this site"
        target = ROOT / url.path.lstrip("/") / "index.html"
        assert target.is_file(), f"missing linked page: {href}"
        if url.path.startswith("/data/"):
            assert label.strip(), "data link must have visible text"
            sources.append(visible(target.read_text(encoding="utf-8")).text)
    assert sources, "missing data link"
    figures = NUMBER.findall(answer.text)
    assert figures, "answer has no number"
    figures += NUMBER.findall(lead_text)
    sourced = {number for source in sources for number in NUMBER.findall(source)}
    for figure in figures:
        assert figure in sourced, f"unsourced number: {figure}"
    assert "M1 Ultra with 64 GB" in answer.text, "measurement must name its Mac"
    return quick, answer


class MeasuredAnswers(unittest.TestCase):
    def test_the_paragraph_under_the_headline_is_short_on_all_eight_pages(self):
        for page in sorted(ANSWER_FIRST):
            with self.subTest(page=page):
                lead = lead_of((ROOT / page / "index.html").read_text(encoding="utf-8"))
                self.assertIsNotNone(lead)
                self.assertNotRegex(visible(lead.group(1)).text, r"[\u2013\u2014]")

    def test_the_paragraph_under_the_headline_keeps_the_answer_rules(self):
        raw = (ROOT / "best/local-ai-for-mac/index.html").read_text(encoding="utf-8")
        check_answer(raw)
        lead = lead_of(raw)
        for planted, why in ((" It writes 987.6 words a second.", "unsourced number"), (" Fast \u2014 and free.", "plain punctuation"), (" It is free (really).", "plain punctuation")):
            with self.subTest(planted=planted), self.assertRaisesRegex(AssertionError, why):
                check_answer(raw[:lead.end(1)] + planted + raw[lead.end(1):])

    def test_answers_and_controls(self):
        for rel in PAGES:
            with self.subTest(page=rel):
                raw = (ROOT / rel).read_text(encoding="utf-8")
                quick, answer = check_answer(raw)
                self.assertIn(SOURCE, [href for href, _label in answer.links])
                if "16gb" in rel:
                    facts = (("Nano 4B", "~4 GB"), ("Lite 9B", "~7 GB"))
                else:
                    facts = (("Nano 4B", "82.3"),)  # models.csv, 1.11.1025, 2026-12-22
                source = (ROOT / SOURCE.lstrip("/") / "index.html").read_text()
                for model, figure in facts:
                    self.assertIn(model, answer.text)
                    self.assertIn(figure, answer.text)
                    row = re.search(r"<tr><td>" + re.escape(model) + r"</td>.*?</tr>", source, re.S)
                    self.assertIsNotNone(row)
                    self.assertIn(figure, visible(row.group()).text)
                invented = quick.group().replace("</p>", " Invented result: 987654.321 tok/s.</p>")
                self.assertNotIn("987654.321", source)
                with self.assertRaisesRegex(AssertionError, "unsourced number: 987654.321"):
                    check_answer(raw[:quick.start()] + invented + raw[quick.end():])
                missing = quick.group().replace(f'<a href="{SOURCE}">Mac benchmarks</a>', "Mac benchmarks")
                self.assertNotEqual(missing, quick.group(), "missing-link plant did not land")
                with self.assertRaisesRegex(AssertionError, "missing data link"):
                    check_answer(raw[:quick.start()] + missing + raw[quick.end():])
                print(f"{rel}: sourced answer passes; invented figure and missing data link fail", flush=True)

    @where_the_hook_runs
    def test_pre_push_to_next(self):
        self.assertEqual(pre_push_to_next(PAGES, TEST), 0, "pre-push returned nonzero")


if __name__ == "__main__":
    unittest.main(verbosity=2)
