"""December 28 (CEO): the answers buyers look for are back on the home page, below the first screen. Run offline.

Each rival price was read on that maker's own page on the date under the table. Read the pages again before moving it.
"""
import json
import re

from offer_source import current
from test_help_pages_1120 import Node
from test_new_home_1227 import HOME, HTML, one, tagged
from windows_buy_line import MODELS

WHY = one("section", "id", "why-pay")
APP = one("section", "id", "app")
FAQ = one("section", "id", "faq")
NEW = " ".join([WHY.text(), one("div", "class", "does").text(), one("dl", "class", "jobs").text(), FAQ.text()])
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"


def test_the_answers_sit_below_the_first_screen():
    main, = HOME.find("main")
    parts = [n for n in main.children if isinstance(n, Node)]
    hero, facts = (next(i for i, n in enumerate(parts) if name in n.attrs.get("class", "").split())
                   for name in ("hero", "facts-strip"))
    assert hero < facts < parts.index(APP) < parts.index(WHY)
    assert WHY.find("h2")[0].text().replace("\xa0", " ") == "Why pay when LM Studio and Ollama are free?"
    # The four reasons of the November page. Nothing here may send a buyer away.
    for reason in ("No account.", "No cloud to sell you.", "One payment, then it’s yours.", "Sized to your computer."):
        assert reason in WHY.text(), reason
    for away in ("may not need to", "start there", "for free too"):
        assert away not in WHY.text(), away
    # 1.11.1041: the agent asks before each change; a plan to approve comes only after /plan.
    assert HOME.text().count("Type /plan to approve its plan first.") == 2
    assert "Once you approve" not in HOME.text() and "reject its plan" not in HOME.text()
    assert ("Outlier is an offline alternative to ChatGPT and Claude for work you want to keep on your own computer."
            in APP.text())


def test_the_plan_table_names_its_sources_and_its_day():
    rows = one("table", "class", "plans").find("tbody")[0].find("tr")
    plans = {r.find("th")[0].text(): [c.text() for c in r.find("td")] for r in rows}
    ours = plans.pop("Outlier Pro")
    assert "One payment" in ours[0] and (current().line or current().once) in ours[0]
    assert {name: cells[0] for name, cells in plans.items()} == {
        "ChatGPT Plus": "$20 a month", "Claude Pro": "$20 a month",
        "LM Studio Bionic+": "$20 a month", "Ollama Pro": "$20 a month"}
    for name in ("LM Studio Bionic+", "Ollama Pro"):
        assert "Local models are free." in plans[name][1], name
    source, = tagged("data-claims-checked", WHY)
    assert source.attrs["data-claims-checked"] == "2026-12-28" and "December 28, 2026" in source.text()
    assert {a.attrs["href"] for a in source.find("a")} == {
        "https://chatgpt.com/pricing", "https://claude.com/pricing", "https://lmstudio.ai/pricing", "https://ollama.com/pricing"}


def test_each_skill_says_which_plan_and_computer_has_it():
    skills = {li.find("h3")[0].text(): li.find("small")[0].text() for li in one("ul", "class", "skills").find("li")}
    assert skills == {
        "Agent": "Pro on Mac", "Deep research": "Pro, with web search on", "Memory": "Pro on Mac or Windows",
        "Reading images": f'Pro on a Mac with {MODELS["vision38"].memory} GB',
        "Code": f'Pro on a Mac with {MODELS["compact"].memory} GB'}


def test_every_model_has_a_job_and_the_details_are_one_press_away():
    names = [dt.text() for dt in one("dl", "class", "jobs").find("dt")]
    assert names == [r.find("th")[0].text() for r in one("table", "class", "memory").find("tbody")[0].find("tr")]
    one("a", "href", "/tools/can-my-mac-run-it/", one("section", "id", "models"))
    assert "On Windows, choose Nano or Lite." in one("section", "id", "models").text()


def test_the_new_questions_answer_mac_and_windows_without_a_price_or_a_date():
    data, = (d for d in map(json.loads, re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', HTML, re.S))
             if d.get("@type") == "FAQPage")
    answers = {q["name"]: q["acceptedAnswer"]["text"] for q in data["mainEntity"]}
    assert list(answers)[:3] == ["What’s free?", "What computer do I need?", "Is it as good as the cloud AIs?"]
    computer = answers["What computer do I need?"]
    assert "On Mac:" in computer and "On Windows:" in computer and "even with Pro" in computer
    for tier, words in (("nano", "Nano needs {} GB"), ("lite", "Lite needs {} GB"), ("plus", "Plus needs {} GB")):
        assert words.format(MODELS[tier].memory) in computer
    honest = answers["Is it as good as the cloud AIs?"]
    assert "often yes" in honest and "For the hardest work, no." in honest
    whole = " ".join(answers.values())
    assert "$" not in whole and not re.search(rf"\b(?:{MONTHS})\b|\b20\d\d\b", whole)


def test_claims_that_are_gone_stay_gone():
    page = HOME.text()
    for gone in ("$16.99", "Black Friday", "in testing", "92.6", "never on our servers", "othing is uploaded", "best memory"):
        assert gone not in page, gone
    for word in ("better than", "summar", "long file", "long document", " was $", " save "):
        assert word not in NEW.lower(), word
    assert not {n.tag for n in tagged("class")} & {"s", "del", "strike"} and "line-through" not in HTML
