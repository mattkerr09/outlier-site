#!/usr/bin/env python3
"""Check the generated pricing and download pages and repeated privacy copy."""
import re
import subprocess
import sys
from pathlib import Path

from test_due_107_139_151_1207 import schema
from test_help_pages_1120 import Node, Page
from typed_url_pages import TURKEY_LINE

ROOT = Path(__file__).resolve().parents[1]
PRICING = "pricing/index.html"
SALE_PAGES = (PRICING, "download/index.html")
CAVEAT_PAGES = ("index.html", "for/index.html", "for/lawyers/index.html")
QUESTION = "Can I pay from Turkey?"
ANSWER = "Paying from Turkey? Use a Visa or Mastercard with international online purchases turned on."
CAVEAT = (
    "Your words go online only through features you use, such as web search and Research, "
    "or a cloud model you pick with your own API key."
)


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def elements(node):
    return [child for child in node.children if isinstance(child, Node)]


def test_turkey_in_buy_box():
    page = Page(read(PRICING))
    boxes = [node for node in page.root.find("div") if node.attrs.get("data-pbox") == "answer"]
    assert len(boxes) == 1 and not boxes[0].hidden, "expected one visible main buy box"
    box = boxes[0]
    paragraphs = box.find("p")
    buy_rows = [i for i, node in enumerate(paragraphs) if any(
        "pbox-buy" in link.attrs.get("class", "").split() and not link.hidden for link in node.find("a")
    )]
    assert len(buy_rows) == 1, "expected one main buy button"
    requirements = paragraphs[buy_rows[0] + 1:buy_rows[0] + 2]
    assert requirements and "pbox-req" in requirements[0].attrs.get("class", "").split(), (
        "expected small print under the main buy button"
    )
    small_print = requirements[0].text()
    assert "macOS 15" in small_print and "30 days, no questions asked" in small_print
    # 23 Dec 2026 (CEO): the sentence is hidden for everyone except a visitor whose clock is on Turkey's time zone.
    spans = [node for node in requirements[0].find("span") if "data-turkey" in node.attrs]
    assert len(spans) == 1 and spans[0].hidden, "expected one hidden Turkey sentence"
    assert f"<span data-turkey hidden>{ANSWER}</span>" in TURKEY_LINE and ANSWER not in small_print
    raw = read(PRICING)
    assert raw.count(TURKEY_LINE) == 1 and raw.count("data-turkey") == 2


def test_turkey_faq():
    raw = read(PRICING)
    article, = Page(raw).root.find("article")
    questions = [node for node in article.find("h3") if node.text() == QUESTION]
    assert len(questions) == 1, "expected one visible Turkey FAQ question"
    question, = questions
    siblings = elements(question.parent)
    index = siblings.index(question)
    assert any(node.tag == "h2" and node.text() == "Pricing FAQ" for node in siblings[:index])
    answers = siblings[index + 1:index + 2]
    assert answers and answers[0].tag == "p" and answers[0].text() == ANSWER, (
        "expected the visible Turkey FAQ answer beneath its question"
    )
    faq, = schema(raw, "FAQPage")
    entries = [entry for entry in faq["mainEntity"] if entry.get("name") == QUESTION]
    assert entries == [{"@type": "Question", "name": QUESTION,
                        "acceptedAnswer": {"@type": "Answer", "text": ANSWER}}], (
        "Turkey FAQ in JSON-LD differs from the visible question and answer"
    )


def sale_space(raw):
    head = raw.split("</head>", 1)[0]
    scripts = re.findall(r"<script\b[^>]*>.*?</script>", head, re.S)
    css = re.findall(r"<style\b[^>]*>(.*?)</style>", head, re.S)
    return ([script for script in scripts if "kc-sale-space" in script],
            [line for style in css for line in style.splitlines() if "html.kc-sale-space" in line])


def test_sale_space_matches_home():
    scripts, rules = sale_space(read("index.html"))
    assert len(scripts) == 1 and rules, "home: missing sale space script or CSS"
    # 22 Dec 2026: on phones the home bar is two short lines (the offer and the time left), so the home page alone reserves
    # less room there. Exactly these two extra lines; everything else must still match.
    home_phone = ["      html.kc-sale-space body{--sale-bar-space:62px;}",
                  "    @media (max-width:340px){html.kc-sale-space body{--sale-bar-space:84px;}}"]
    assert rules[-2:] == home_phone, "home: the phone sale bar reservation changed"
    mismatches = [path for path in SALE_PAGES if sale_space(read(path)) != (scripts, rules[:-2])]
    assert not mismatches, f"sale space script or CSS differs from home: {mismatches}"


def test_generator_check():
    result = subprocess.run([sys.executable, "scripts/typed_url_pages.py", "--check"],
                            cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr


def visible_sections(page):
    body, = page.root.find("body")
    for section in body.find("section"):
        headings = section.find("h1") + section.find("h2")
        label = next((heading.text() for heading in headings if heading.text()), section.attrs.get("class", ""))
        yield label, section.text()

    for article in body.find("article"):
        # The lawyers page uses h2 headings within an article instead of section tags.
        wrap = next(node for node in elements(article) if node.attrs.get("class") == "wrap")
        label, parts = "Introduction", []
        for node in elements(wrap):
            if node.tag == "h2" and node.text():
                yield label, " ".join(parts)
                label, parts = node.text(), []
            parts.append(node.text())
        yield label, " ".join(parts)


def test_no_repeated_caveat():
    repeats = [f"{path} / {label}" for path in CAVEAT_PAGES
               for label, content in visible_sections(Page(read(path))) if content.count(CAVEAT) > 1]
    assert not repeats, f"long privacy caveat repeated in: {', '.join(repeats)}"


def main():
    checks = (test_turkey_in_buy_box, test_turkey_faq, test_sale_space_matches_home,
              test_generator_check, test_no_repeated_caveat)
    failures = 0
    for check in checks:
        try:
            check()
        except AssertionError as exc:
            print(f"FAIL {check.__name__}: {exc}")
            failures += 1
    print(f"Pricing, sale space and privacy copy: {len(checks) - failures}/{len(checks)} checks passed")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
