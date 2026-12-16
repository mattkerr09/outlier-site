"""CEO sales and AI-answer to-do (2026-12-16): what it is, who it is for, the price and what happens after paying are all
in words on the home page's first screen and on /ai-assistants/, the title says "private local AI", a real screenshot sits
beside the headline on a desktop, and the FAQ answers the two questions a buyer types into ChatGPT, Claude or Gemini.
Every check has a control that fails when its fix is removed."""
import json
from pathlib import Path
import re

import windows_switch

ROOT = Path(__file__).resolve().parents[1]
HOME = (ROOT / "index.html").read_text(encoding="utf-8")
AI = (ROOT / "ai-assistants/index.html").read_text(encoding="utf-8")
BANNED = ("nothing leaves", "always private", "100% private", "—", "–")


def hero(page=HOME):
    start = page.index('<section class="hero"')
    return page[start:page.index("<!-- ============ STAT BAND", start)]    # the demo inside the hero has its own <section>


def faq_jsonld(page=HOME):
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        data = json.loads(block)
        for item in data if isinstance(data, list) else [data]:
            if item.get("@type") == "FAQPage":
                return {q["name"]: q["acceptedAnswer"]["text"] for q in item["mainEntity"]}
    return {}


def has_title(page):
    title = re.search(r"<title>(.*?)</title>", page).group(1)
    name = re.search(r'"@type": "WebPage".*?"name": "(.*?)"', page, re.S).group(1)
    social = re.findall(r'<meta (?:property="og:title"|name="twitter:title") content="([^"]+)">', page)
    return (title == name and len(social) == 2 and set(social) == {title}
            and "private local ai" in title.lower() and len(title) <= 60)


def has_after_pay(page):
    h = hero(page)
    return bool(re.search(r'<p class="hero-after">[^<]*Dodo Payments emails you a license key[^<]*Settings, then License[^<]*</p>', h)
                and h.index("hero-after") > h.index("hero-top-cta"))


def has_who(page):
    h = hero(page)
    return bool(re.search(r'<p class="hero-who">[^<]*Mac or Windows PC[^<]*</p>', h)
                and h.index("hero-top-cta") < h.index('class="hero-who"') < h.index('class="hero-details"'))


def has_shot(page):
    h = hero(page)
    match = re.search(r'<figure class="hero-shot[^"]*">\s*<img src="/shots/outlier-pick-model\.webp" width="520" height="325"'
                      r'[^>]*alt="([^"]+)">\s*<figcaption>([^<]+)</figcaption>', h)
    return bool(match and "virtual machine" in match[2] and "virtual machine" in match[1].lower()
                and (ROOT / "shots/outlier-pick-model.webp").is_file())


def has_faq(page):
    answers = faq_jsonld(page)
    cost, who = answers.get("How much does it cost?", ""), answers.get("Who is it for?", "")
    visible = page[page.index('id="faq"'):]
    return bool("30-day refund" in cost and "free to download" in cost.lower() and "Apple Silicon" in who
                and "<summary>How much does it cost?</summary>" in visible
                and "<summary>Who is it for?</summary>" in visible
                and re.search(r"<summary>How much does it cost\?</summary>\s*<div class=\"body\">[^<]*<span data-pbox-regular> of \$\d", visible))


def has_ai_line(page):
    return bool(re.search(r'<p class="what-who-price">[^<]*private local AI[^<]*developers[^<]*'
                          r'<span data-pbox-regular>\$\d+(?:\.\d\d)? once</span>, with a 30-day refund\.</p>', page)
                and re.search(r"\.what-who-price\s*\{", page))


def test_title_says_private_local_ai_everywhere():
    assert has_title(HOME)
    assert not has_title(HOME.replace("<title>Outlier: Private local AI", "<title>Outlier: AI without the data center", 1))


def test_first_screen_says_who_and_what_happens_after_paying():
    assert has_who(HOME) and has_after_pay(HOME)
    assert not has_who(HOME.replace('<p class="hero-who">', '<p class="x">'))
    assert not has_after_pay(HOME.replace("Settings, then License", "Settings"))


def test_real_screenshot_is_beside_the_headline_and_honestly_captioned():
    assert has_shot(HOME)
    assert not has_shot(HOME.replace("clean macOS virtual machine", "Mac"))
    phone = re.search(r"@media \(max-width:560px\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", HOME)[1]
    assert ".hero .wrap > .hero-shot{order:1;}" in phone
    assert not re.search(r"\.hero-shot\{order:1;\}", phone.replace(".hero .wrap > .hero-shot{order:1;}", ""))
    grid = r"\.hero \.wrap > \.hero-shot\{grid-column:2;grid-row:2;"
    assert re.search(grid, HOME) and not re.search(grid, HOME.replace("> .hero-shot{grid-column:2;grid-row:2;", "> .hero-shot{grid-column:1;grid-row:2;"))


def test_faq_has_cost_and_who_in_the_page_and_in_the_schema():
    assert has_faq(HOME)
    assert not has_faq(HOME.replace("<summary>Who is it for?</summary>", "<summary>Who?</summary>"))
    assert not has_faq(HOME.replace('"name": "How much does it cost?"', '"name": "Cost?"'))


def test_ai_assistants_opens_with_what_who_and_price():
    assert has_ai_line(AI)
    assert AI.index('class="what-who-price"') < AI.index('data-pbox="top"')
    assert not has_ai_line(AI.replace("with a 30-day refund", "with a refund"))
    assert not has_ai_line(AI.replace("<span data-pbox-regular>$", "<span>$", 1))


def test_windows_lines_follow_the_windows_switch():
    off = windows_switch.render(HOME, "index.html", None)
    assert "AI without the data center, local on your Mac" in off
    off_hero = hero(off)
    assert "Windows" not in re.search(r'<p class="hero-who">(.*?)</p>', off_hero)[1]
    assert "Windows" not in re.search(r"<summary>Who is it for\?</summary>\s*<div class=\"body\">(.*?)</div>", off, re.S)[1]
    assert "Windows" not in faq_jsonld(off)["Who is it for?"]
    assert "Windows PC" in re.search(r'<p class="hero-who">(.*?)</p>', hero(HOME))[1]
    assert "Windows" not in re.search(r'<p class="hero-who">(.*?)</p>', hero(HOME.replace("or Windows PC", "or PC")))[1]


def test_no_page_claims_a_coding_assistant_on_windows():
    pattern = r"coding assistant on (?:their own |a |their )?(?:Mac or Windows|Windows)"
    assert not re.findall(pattern, HOME + AI), re.findall(pattern, HOME + AI)
    assert re.findall(pattern, HOME.replace("a coding assistant on a Mac,", "a coding assistant on a Mac or Windows PC,"))


def test_new_copy_has_no_banned_phrases():
    new = [re.sub(r"<[^>]+>", "", m) for m in re.findall(r'<p class="(?:hero-after|hero-who|what-who-price)">(.*?)</p>', HOME + AI, re.S)]
    new += re.findall(r"<summary>(?:How much does it cost\?|Who is it for\?)</summary>\s*<div class=\"body\">(.*?)</div>", HOME, re.S)
    assert len(new) == 5
    assert any(text.rstrip().endswith("30-day refund.") for text in new) and any("$" in text for text in new)
    for text in new:
        assert not [b for b in BANNED if b in text.lower()], text
        assert "% off" not in text and "was $" not in text
