"""The desktop app's offer check stopped when the offer ended."""

import json
import re

import pytest

from test_home_first_screen_1207 import visible_text
from test_home_stays_leaves_box_1210 import ROOT, read
from test_private_offline_guide import block


UPGRADE_WINDOW = r"upgrade[ -](?:window|pop[ -]?up|dialog|prompt|screen)"
PRICE_ACTION = r"(?:fetch(?:es)?|checks?|requests?|looks? up|shows?) (?:the |current |sale )+price"
OFFER_ACTION = (
    r"(?:checks?|asks?|looks? up|queries|query|finds? out|verif(?:y|ies)) "
    r"[^.!?\"<>]{0,35}(?:if|whether) the (?:offer|sale) is (?:still )?(?:on|active|available)"
)
STALE_PRICE_CHECK = re.compile(
    rf"\b(?:{UPGRADE_WINDOW}[^.!?\"<>]{{0,90}}(?:{PRICE_ACTION}|{OFFER_ACTION})"
    rf"|{PRICE_ACTION} (?:in|when|while) [^.!?\"<>]{{0,25}}{UPGRADE_WINDOW}"
    rf"|{OFFER_ACTION} (?:in|when|while) [^.!?\"<>]{{0,55}}{UPGRADE_WINDOW}"
    rf"|price (?:lookup|checks?|requests?|shown) (?:when|while) [^.!?\"<>]{{0,25}}{UPGRADE_WINDOW}"
    rf"|price in (?:an?|the) {UPGRADE_WINDOW}"
    r"|upgrade-window price and Pro licence checks"
    r"|update and price checks"
    r"|price (?:request (?:names|sends)|and licence checks)"
    r"|check for updates, to show the price)\b",
    re.I,
)
HISTORICAL_POLICY_SENTENCE = (
    "Added three things the app already did: the price check when you open an upgrade window, "
    "the daily license re-check, and the services you connect yourself "
    "(an MCP server, a Google Custom Search key, a Gist import)."
)
FAQ_QUESTION = "Do I need an internet connection?"
# CEO 2026-12-22, ops launch/ORG/putoff/outlier.md
# The history sentence left the home FAQ; privacy.html keeps it.
CORRECTED_FAQ = "It checks for updates on its own without sending anything you wrote."


def test_site_has_no_stale_price_check_claim():
    hits = []
    for page in sorted(set(ROOT.rglob("*.html")) | set(ROOT.rglob("*.txt"))):
        path = page.relative_to(ROOT).as_posix()
        raw = page.read_text(encoding="utf-8")
        # Keep JSON-LD and attributes in the scan, and join words split by inline markup.
        if page.suffix == ".html":
            raw = re.sub(r"</?(?:a|b|code|em|span|strong)\b[^>]*>", "", raw)
        if path == "privacy.html":
            raw = raw.replace(HISTORICAL_POLICY_SENTENCE, "", 1)
        copy = re.sub(r"\s+", " ", raw)
        hits.extend(f"{path}: {match[0]}" for match in STALE_PRICE_CHECK.finditer(copy))
    assert not hits, "\n".join(["Stale app price checks:", *hits])


@pytest.mark.parametrize("copy", [
    "Opening an upgrade window checks whether the sale is on.",
    "The upgrade dialog asks the server if the offer is still available.",
    "Outlier looks up whether the sale is on while its upgrade popup is open.",
])
def test_restored_offer_status_claim_is_flagged(copy):
    assert STALE_PRICE_CHECK.search(copy), copy


def test_home_faq_and_llms_describe_the_ended_check():
    home = read("index.html")
    answer = block(rf"<summary>{re.escape(FAQ_QUESTION)}</summary>\s*<div class=\"body\">(.*?)</div>", home)
    assert CORRECTED_FAQ in visible_text(answer)

    schemas = [json.loads(raw) for raw in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', home, re.S,
    )]
    answers = [question["acceptedAnswer"]["text"]
               for schema in schemas if schema["@type"] == "FAQPage"
               for question in schema["mainEntity"] if question["name"] == FAQ_QUESTION]
    assert answers == [visible_text(answer)]

    llms = read("llms.txt")
    llms_answer = block(rf"(?m)^### {re.escape(FAQ_QUESTION)}\n([^\n]+)", llms)
    assert CORRECTED_FAQ in llms_answer
    assert "- Two checks can run on their own: the app update check" in llms
