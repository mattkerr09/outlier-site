"""The sales page keeps its claims, counted actions, real examples and FAQ in the December 27 layout."""
import json
from pathlib import Path
import re

import windows_switch

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "css/outlier-home.css").read_text(encoding="utf-8")
HOME = (ROOT / "index.html").read_text(encoding="utf-8")
AI = (ROOT / "ai-assistants/index.html").read_text(encoding="utf-8")
BANNED = ("nothing leaves", "always private", "100% private", "—", "–")


def hero(page=HOME):
    start = page.index('<section class="hero"')
    return page[start:page.index("</section>", start)]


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


def visible(part):
    """The words a person sees without opening anything: no popover, no fold-out, nothing hidden, no script."""
    for tag, attrs in (("aside", r"[^>]*\bpopover\b[^>]*"), ("div", r"[^>]*\bpopover\b[^>]*"), ("p", r"[^>]*\bhidden\b[^>]*"),
                       ("details", r"(?![^>]*\bopen\b)[^>]*"), ("noscript", "[^>]*"), ("script", "[^>]*"), ("style", "[^>]*")):
        part = re.sub(rf"<{tag}\b{attrs}>.*?</{tag}>", " ", part, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", "", re.sub(r"<!--.*?-->", " ", part, flags=re.S)).split())


def pricing(page):
    start = page.index('<section class="tier" id="pricing"')
    return page[start:page.index("</section>", start)]


# 27 Dec (Astra, CEO): both used to pass on words inside the closed Installation box, which nobody sees on the first screen.
def has_after_pay(page):
    words = visible(pricing(page))
    return "Dodo Payments emails your key. Paste it into Outlier under Settings, then License." in words


def has_who(page):
    words = visible(hero(page))
    return "Your chats and files stay on your own computer. Free on Mac and Windows. Pro is one payment." in words


def has_shot(page):
    h = hero(page)
    # The short answer is the recorded run in the film (scripts/home_hero_run.json). Only
    # the project example has a complete window with the function in view.
    return all(fragment in page for fragment in (
        'Does the "reasonable time" for repairs have a deadline?', 'Outlier Nano on an M1 Ultra Mac, web search off.',
        'href="/data/local-ai-same-answer-every-time-mac/"',
        'ran on a Mac with web search off.',
        'popover id="nano-screen"', 'src="/shots/home-nano-heat-pump.webp"',
        'id="core-screen" src="/shots/home-core-meeting-rooms.webp"',
        'def</b> <span>min_meeting_rooms</span>', 'Count peak overlaps.',
    )) and "virtual" not in h.lower()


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
    assert not has_who(HOME.replace('<p class="lead">', '<p class="lead" hidden>'))
    assert not has_after_pay(HOME.replace("Paste it into Outlier under Settings, then License.", ""))
    boxed = HOME.replace('<p class="note">Prices in USD', '<aside popover id="x"><p class="note">Prices in USD').replace("then License.</p>", "then License.</p></aside>")
    assert boxed != HOME and not has_after_pay(boxed)       # the same words in a closed box don't count
    assert "Dodo Payments emails you a license key" in hero() and "Dodo Payments emails you a license key" not in visible(hero())


def test_real_examples_follow_the_headline_and_are_honestly_captioned():
    assert has_shot(HOME)
    assert not has_shot(HOME.replace("ran on a Mac with web search off.", "ran on a virtual machine."))
    assert not has_shot(HOME.replace("on an M1 Ultra Mac", "on an unspecified Mac"))
    assert not has_shot(HOME.replace('popover id="nano-screen"', 'popover id="missing"'))
    assert hero().index("hero-top-cta") < hero().index('id="demos"')
    assert HOME.index('id="demos"') < HOME.index('id="app"') < HOME.index('class="sample core"')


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
    assert "Free on Mac. Pro is one payment." in visible(off_hero) and "Free on Mac and Windows" not in visible(off_hero)
    for page in (HOME, off):
        assert len(re.findall(r'\bid="windows"', page)) == 1
    assert re.search(r'<div id="windows" data-win-notify', off) and '<details id="windows">' in HOME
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
    new = [re.sub(r"<[^>]+>", "", m) for m in re.findall(r'<(?:p|li) class="(?:hero-after|hero-who|what-who-price)">(.*?)</(?:p|li)>', HOME + AI, re.S)]
    new += re.findall(r"<summary>(?:How much does it cost\?|Who is it for\?)</summary>\s*<div class=\"body\">(.*?)</div>", HOME, re.S)
    assert len(new) == 5
    assert any(text.rstrip().endswith("30-day refund.") for text in new) and any("$" in text for text in new)
    for text in new:
        assert not [b for b in BANNED if b in text.lower()], text
        assert "% off" not in text and "was $" not in text


FUND = "Every purchase funds the next update. Our goal: frontier-level AI on your own computer."


def row(page=HOME):
    return re.search(r'<div class="cta-row hero-top-cta">(.*?)</div>', hero(page), re.S)[1]


def has_download_first(page, css=CSS):
    anchors = re.findall(r"<a\b([^>]*)>(.*?)</a>", re.sub(r'<nav class="hero-jobs".*?</nav>', "", row(page), flags=re.S), re.S)
    labels = [re.sub(r"<[^>]+>", "", label).strip() for _, label in anchors]
    return bool(len(anchors) == 4 and labels[:3] == ["Download for Windows", "Email the Mac link", "Download for Mac"]
                and labels[3].startswith("Buy Outlier Pro") and 'class="btn btn-primary hero-download"' in anchors[2][0]
                and 'class="btn btn-ghost" data-buy="hero"' in anchors[3][0]
                and re.search(r"\.button, \.btn-primary \{[^}]*min-height: 56px", css)
                and re.search(r":is\(\.button, \.hero-download\) \{[^}]*background: white", css))


def test_download_is_first_and_big_and_buy_is_second():
    assert has_download_first(HOME)
    row_html = row()
    cut = row_html.index('<p class="offer once"')
    swapped = HOME.replace(row_html, "".join(reversed(re.findall(r"(\s*<a\b.*?</a>)", row_html[:cut], re.S))) + row_html[cut:], 1)
    assert swapped != HOME
    assert not has_download_first(swapped)
    assert not has_download_first(HOME, CSS.replace("min-height: 56px", "min-height: 30px"))


def has_fund(page, css=CSS):
    purchase = page.split('<div class="purchase">', 1)[1].split('<div id="features">', 1)[0]
    near_price = re.search(r'<div class="price">.*?</div>\s*'
                           r'(?:<p class="hero-fund" data-win-pro hidden>[^<]*</p>\s*<script>[^<]*</script>\s*)?'
                           r'<p class="hero-fund">' + re.escape(FUND) + r'</p>\s*'
                           r'<a class="button" data-buy="lifetime"', purchase, re.S)
    style = re.search(r"\.purchase \.hero-fund\s*\{([^}]*)\}", css)
    hidden = re.search(r"\.hero-fund[^{}]*\{[^{}]*(?:display:\s*none|visibility:\s*hidden)", css)
    return bool(near_price and page.count(FUND) == 1 and style and "font-size: 15px" in style[1] and not hidden)


def test_the_funding_goal_sits_by_buy_once_and_stays_a_goal():
    assert has_fund(HOME)
    assert not has_fund(HOME.replace('<p class="hero-fund">', '<p class="x">', 1))
    assert not has_fund(HOME.replace(FUND + "</p>\n", "</p>\n", 1))
    assert not has_fund(HOME, CSS + "\n.hero-fund:not([data-win-pro]) { display: none }")
    # A goal only: no date, no number, no named AI, no "as good as" promise (the home FAQ gives measured scores).
    assert not re.search(r"\d|Claude|ChatGPT|GPT|Gemini|as good as|matches|parity", FUND)
    # CEO 2026-12-22, ops launch/ORG/putoff/outlier.md: the home page no longer says this; it gives the measured scores.
    assert "blind SWE-bench test" in HOME and "23 of 50 real bugs" in HOME


def test_the_owner_second_app_line_is_left_out_while_a_better_public_offer_runs():
    assert not re.search(r"25% off your (2nd|second)|second app", hero())            # the hub's owner offer is per payment and yields to a better public one


JOBS = (("private-ai-on-my-mac", "/best/private-ai-no-cloud/", "Private AI on my Mac"),
        ("no-data-centers", "/learn/fighting-data-centers/", "No data centers"),
        ("coding-offline", "/run/offline-ai-coding-apple-silicon/", "Coding offline"))


def has_jobs(page, css=CSS):
    nav = re.search(r'<nav class="hero-jobs" aria-label="[^"]+">(.*?)</nav>', page.split("<footer", 1)[1], re.S)
    found = re.findall(r'<a class="hero-job" data-job="([^"]+)" href="([^"]+)">([^<]+)</a>', nav[1]) if nav else []
    return bool(tuple(found) == JOBS and all((ROOT / path.strip("/") / "index.html").is_file() for _, path, _ in found)
                and re.search(r"closest\?\.\('[^']*\[data-job\]'\)", page)
                and "'Job Click'" in page and re.search(r"\.hero-job, footer \.original \{[^}]*min-height: 44px", css)
                and re.search(r"\.hero-jobs \{ display: flex; flex-wrap: wrap;", css))


def test_three_job_chips_go_to_their_own_pages_and_are_counted():
    assert has_jobs(HOME)
    assert not has_jobs(HOME.replace('data-job="no-data-centers"', 'data-job="x"', 1))
    assert not has_jobs(HOME.replace('href="/run/offline-ai-coding-apple-silicon/"', 'href="/run/nowhere/"', 1))
    assert not has_jobs(HOME.replace("'Job Click'", "'Download'", 1))
    # Opus review 16 Dec: dropping [data-job] from the click selector made chip clicks uncounted and the old check still passed.
    assert not has_jobs(HOME.replace(', [data-job]\')', '\')', 1))
    assert not has_jobs(HOME, CSS.replace("min-height: 44px", "min-height: 30px"))
    assert not has_jobs(HOME, CSS.replace(".hero-jobs { display: flex; flex-wrap: wrap;", ".hero-jobs {", 1))


def test_job_links_stay_together_in_footer():
    assert "hero-jobs" not in hero() and "hero-jobs" not in row()
    assert HOME.index('class="samples"') < HOME.index("<footer") < HOME.index('class="hero-jobs"')
    assert HOME.split("<footer")[1].count("data-job=") == 3


def test_no_new_copy_uses_a_banned_phrase():
    new = " ".join([FUND] + [label for _, _, label in JOBS] + [re.search(r"<h1\b[^>]*>(.*?)</h1>", hero())[1], re.search(r"<title>(.*?)</title>", HOME)[1]])
    assert not [b for b in BANNED if b in new.lower()]
