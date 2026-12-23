"""CEO sales and AI-answer to-do (2026-12-16): what it is, who it is for, the price and what happens after paying are all
in words on the home page's first screen and on /ai-assistants/, the title leads with the data-center angle (Matthew's order,
16 Dec evening), Download is the big first button, the funding goal sits by Buy, three job chips are counted, a real screenshot sits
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
            and title == "Outlier: The anti-data-center AI. Runs on your own computer" and len(title) <= 60)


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
    match = re.search(r'<figure class="hero-shot[^"]*">\s*<video width="1040" height="888" autoplay muted loop playsinline'
                      r' poster="/shots/outlier-core-loop-poster\.webp" aria-label="([^"]+)"><source src="/shots/outlier-core-loop\.mp4" type="video/mp4">'
                      r'<img src="/shots/outlier-core-chat\.webp" width="520" height="444" alt="\1"></video>\s*<script>.*?prefers-reduced-motion.*?</script>'
                      r'\s*<figcaption>([^<]+)<a href="/shots/outlier-core-chat-full\.webp">', h, re.S)
    # CEO, 2026-12-22: a strong model giving a full answer, one plain line under it, no test notes.
    return bool(match and "Outlier Core" in match[1] and "Outlier Core" in match[2] and "virtual" not in (match[1] + match[2]).lower()
                and all((ROOT / "shots" / name).is_file() for name in ("outlier-core-chat.webp", "outlier-core-chat-full.webp",
                                                               "outlier-core-loop.mp4", "outlier-core-loop-poster.webp")))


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


def test_title_leads_with_the_data_center_angle_everywhere():
    assert has_title(HOME)
    assert not has_title(HOME.replace("<title>Outlier: The anti-data-center AI.", "<title>Outlier: Private local AI.", 1))
    assert not has_title(HOME.replace('"name": "Outlier: The anti-data-center AI.', '"name": "Outlier: Local AI.', 1))
    assert "Windows" not in re.search(r"<title>(.*?)</title>", HOME)[1]       # it names no platform, so the Windows switch leaves it alone


def test_first_screen_says_who_and_what_happens_after_paying():
    assert has_who(HOME) and has_after_pay(HOME)
    assert not has_who(HOME.replace('<p class="hero-who">', '<p class="x">'))
    assert not has_after_pay(HOME.replace("Settings, then License", "Settings"))


def test_real_screenshot_is_beside_the_headline_and_honestly_captioned():
    assert has_shot(HOME)
    assert not has_shot(HOME.replace("Outlier Core writes the code", "A test on a virtual machine writes the code"))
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
    assert re.search(r"<title>(.*?)</title>", off)[1] == re.search(r"<title>(.*?)</title>", HOME)[1]    # the title is the same switched off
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


FUND = "Every purchase funds the next update. Our goal: frontier-level AI on your own computer."


def row(page=HOME):
    return re.search(r'<div class="cta-row hero-top-cta">(.*?)</div>', hero(page), re.S)[1]


def has_download_first(page):
    anchors = re.findall(r"<a\b([^>]*)>(.*?)</a>", re.sub(r'<nav class="hero-jobs".*?</nav>', "", row(page), flags=re.S), re.S)
    labels = [re.sub(r"<[^>]+>", "", label).strip() for _, label in anchors]
    return bool(len(anchors) == 2 and labels[0] == "Download for Mac" and labels[1].startswith("Buy Outlier Pro")
                and 'class="btn btn-primary hero-download"' in anchors[0][0] and 'class="btn btn-ghost" data-buy="hero"' in anchors[1][0]
                and re.search(r"\.hero-download\{[^}]*font-size:1\.2rem", page))


def test_download_is_first_and_big_and_buy_is_second():
    assert has_download_first(HOME)
    row_html = row()
    cut = row_html.index('<p class="hero-fund">')       # the two buttons come before the funding line
    swapped = HOME.replace(row_html, "".join(reversed(re.findall(r"(\s*<a\b.*?</a>)", row_html[:cut], re.S))) + row_html[cut:], 1)
    assert swapped != HOME
    assert not has_download_first(swapped)
    assert not has_download_first(HOME.replace("hero-download{padding:1.05rem 2.1rem;font-size:1.2rem", "hero-download{padding:1.05rem 2.1rem;font-size:1rem", 1))


def has_fund(page):
    h = hero(page)
    # 22 Dec 2026 (CEO): one line that only Windows visitors see may sit between Buy and the funding line.
    near_buy = re.search(r'data-buy="hero".*?</a>\s*'
                         r'(?:<p class="hero-fund" data-win-pro hidden>[^<]*</p>\s*<script>[^<]*</script>\s*)?'
                         r'<p class="hero-fund">' + re.escape(FUND) + r"</p>", row(page), re.S)
    sub = re.search(r'<p class="sub[^"]*">(.*?)</p>', h, re.S)
    plain = re.sub(r"\s+", " ", FUND)
    return bool(near_buy and sub and plain in sub[1] and re.search(r"\.hero-after,\.hero-who,\.hero-fund\{", page))


def test_the_funding_goal_sits_by_buy_and_in_the_support_line_and_stays_a_goal():
    assert has_fund(HOME)
    assert not has_fund(HOME.replace('<p class="hero-fund">', '<p class="x">', 1))
    assert not has_fund(HOME.replace(FUND + "</p>\n", "</p>\n", 1))
    # A goal only: no date, no number, no named AI, no "as good as" promise (the home FAQ gives measured scores).
    assert not re.search(r"\d|Claude|ChatGPT|GPT|Gemini|as good as|matches|parity", FUND)
    # CEO 2026-12-22, ops launch/ORG/putoff/outlier.md: the home page no longer says this; it gives the measured scores.
    assert "fixed 23 of 50 real bugs in a blind SWE-bench sample" in HOME


def test_the_owner_second_app_line_is_left_out_while_a_better_public_offer_runs():
    assert not re.search(r"25% off your (2nd|second)|second app", hero())            # the hub's owner offer is per payment and yields to a better public one


JOBS = (("private-ai-on-my-mac", "/best/private-ai-no-cloud/", "Private AI on my Mac"),
        ("no-data-centers", "/learn/fighting-data-centers/", "No data centers"),
        ("coding-offline", "/run/offline-ai-coding-apple-silicon/", "Coding offline"))


def has_jobs(page):
    nav = re.search(r'<nav class="hero-jobs" aria-label="[^"]+">(.*?)</nav>', hero(page), re.S)
    found = re.findall(r'<a class="hero-job" data-job="([^"]+)" href="([^"]+)">([^<]+)</a>', nav[1]) if nav else []
    return bool(tuple(found) == JOBS and all((ROOT / path.strip("/") / "index.html").is_file() for _, path, _ in found)
                and re.search(r"closest\?\.\('[^']*\[data-job\]'\)", page)
                and "'Job Click'" in page and re.search(r"\.hero-job\{[^}]*min-height:44px", page)
                and re.search(r"\.hero-jobs\{display:flex;flex-wrap:wrap;", page))


def test_three_job_chips_go_to_their_own_pages_and_are_counted():
    assert has_jobs(HOME)
    assert not has_jobs(HOME.replace('data-job="no-data-centers"', 'data-job="x"', 1))
    assert not has_jobs(HOME.replace('href="/run/offline-ai-coding-apple-silicon/"', 'href="/run/nowhere/"', 1))
    assert not has_jobs(HOME.replace("'Job Click'", "'Download'", 1))
    # Opus review 16 Dec: dropping [data-job] from the click selector made chip clicks uncounted and the old check still passed.
    assert not has_jobs(HOME.replace(', [data-job]\')', '\')', 1))
    assert not has_jobs(HOME.replace("min-height:44px;padding:.45rem 1rem", "min-height:30px;padding:.45rem 1rem", 1))
    assert not has_jobs(HOME.replace(".hero-jobs{display:flex;flex-wrap:wrap;", ".hero-jobs{", 1))


def test_the_job_chips_follow_the_scores_on_a_computer_and_the_funding_line_on_a_phone():
    h = hero()
    assert h.index('class="hero-fund"') < h.index('class="hero-jobs"') < h.index('class="hero-after"') < h.index('class="hero-who"')
    # 21 Dec 2026 (CEO, from launch/ORG/AUDIT/2026-12-21-opus-sales-drop.md): the price line and the price card come before the detail lines, as on 2 December.
    assert h.index('class="hero-jobs"') < h.index('class="hero-price"') < h.index("data-price-card") < h.index('class="hero-details"')
    # 23 Dec 2026 (CEO): the scores moved up beside the price card, so on a computer the chips follow them.
    assert "hero-jobs" not in row()
    assert ".hero-intro > .hero-proof{order:1;" in HOME and ".hero-intro > .hero-jobs{order:2;" in HOME
    assert ".hero-top-cta > p,.hero-intro > .hero-jobs{order:1;flex:none;}" in HOME


def test_no_new_copy_uses_a_banned_phrase():
    new = " ".join([FUND] + [label for _, _, label in JOBS] + [re.search(r"<h1\b[^>]*>(.*?)</h1>", hero())[1], re.search(r"<title>(.*?)</title>", HOME)[1]])
    assert not [b for b in BANNED if b in new.lower()]
