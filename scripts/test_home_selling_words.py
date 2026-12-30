"""Keep the opening intact and the measured results visible immediately after it."""
from base64 import b64encode
import csv
import json
import os
import re
import shutil
import subprocess

import pytest

from offer_source import current
from test_help_pages_1120 import Node, Page
from test_new_home_1227 import CSS, HOME, HTML, ROOT, one
from test_sales_first_screen_1217 import has_title
from test_scores_turkey_home_link_1223 import descriptions


TITLE = "Outlier: The anti-data-center AI. Runs on your own computer"
DESCRIPTION = ("AI that runs on your computer, with no data center. Private, offline, yours. "
               f"Free to start. Pro is {current().deal}.")
HEADLINE = "Fight data centers. Run AI on the computer you already own."
LEAD = "No usage caps. Your chats and files stay on your own computer. Free on Mac and Windows. Pro is one payment."
CORE = "/data/outlier-tier-benchmarks-2026-08/"
PLUS = "/data/v11-streaming-engine-benchmarks/"
PRO = "Pro on Mac can read your codebase, edit files, run your tests and search the web"
WINDOWS = "On Windows, only Nano and Lite run, even with Pro."


def test_first_screen_and_search_copy():
    assert has_title(HTML)
    assert descriptions(HTML) == [DESCRIPTION] * 4
    opening = one("header", "class", "opening")
    assert opening.find("h1")[0].text() == HEADLINE
    assert one("p", "class", "lead", opening).text() == LEAD
    buttons = one("div", "class", "hero-top-cta", opening)
    assert one("a", "data-buy", "hero", buttons).text().startswith("Buy Outlier Pro")
    assert one("p", "class", "offer", buttons).text() == current().once_line
    assert one("a", "class", "hero-download", buttons).text() == "Download for Mac"
    assert one("a", "class", "win", buttons).text() == "Download for Windows"
    assert one("button", "class", "send", buttons).text() == "Send Mac link"


def band():
    main, = HOME.find("main")
    parts = [n for n in main.children if isinstance(n, Node)]
    hero, divider, facts, local = parts[:4]
    assert hero is one("section", "class", "hero")
    wrap = one("div", "class", "wrap", hero)
    assert [n for n in wrap.children if isinstance(n, Node)] == [
        one("header", "class", "opening"), one("div", "id", "demos", hero)]
    assert divider.attrs.get("class") == "spectrum" and not divider.text()
    assert facts is one("div", "class", "facts-strip") and local is one("section", "id", "local")
    assert parts[4] is one("section", "id", "why")
    assert not facts.hidden and not facts.find("details") and not facts.find("noscript")
    return facts


def test_local_benefits_in_reading_order():
    local = one("section", "id", "local")
    title = one("h2", "id", local.attrs["aria-labelledby"], local)
    assert title.text() == "No caps. No cloud. No company in the middle."
    points = local.find("li")
    assert [(li.find("h3")[0].text(), li.find("p")[0].text()) for li in points] == [
        ("No usage caps.", "Ask Outlier's own models as much as you like. There's no message limit and no meter."),
        ("Works offline.", "Once a model is on your computer, turn off the Wi-Fi and keep going."),
        ("Private.", "Use Outlier's own models with web search and connectors off, and your chats and files stay on your computer."),
        ("Everything in one spot.", "Files, chats and projects, kept on your own disk."),
    ]
    assert local.find("p")[-1].text() == (
        "Big AI needs data centers and a monthly bill. Outlier needs the computer on your desk.")
    for li in points:
        drawing, = li.find("svg")
        assert drawing.attrs["aria-hidden"] == "true" and drawing.attrs["focusable"] == "false"
        assert int(drawing.attrs["width"]) > 0 and int(drawing.attrs["height"]) > 0


def test_learn_pages_scope_the_claim_before_the_downloads():
    for slug in ("one-app-for-all-your-ai", "ai-without-usage-limits"):
        page = (ROOT / "learn" / slug / "index.html").read_text()
        opening = page.split("</h1>", 1)[1].split('data-pbox="top"', 1)[0]
        assert Page(opening).root.text().count("Outlier's own models have no usage caps.") == 1


def proof(path):
    return Page((ROOT / path.strip("/") / "index.html").read_text()).root.find("main")[0].text()


def test_each_number_links_to_its_own_measurement():
    facts = band()
    mmlu, human, plus = facts.find("li")
    data = json.loads((ROOT / CORE.strip("/") / "dataset.json").read_text())
    with (ROOT / "seo/_data/models.csv").open() as source:
        tiers = {row["tier_id"]: row for row in csv.DictReader(source)}
    assert "M1 Ultra, 64 GB" in data["hardware"]
    assert tiers["compact"]["params"].startswith("27B ")
    scores = proof(CORE)
    for item, name, score, count, field, unit in (
        (mmlu, "MMLU", "89.5%", "179/200", "accuracy_pct", "correct"),
        (human, "HumanEval", "95.1%", "156/164", "pass_at_1_pct", "passed"),
    ):
        run = data[name.lower()]
        core = run["results"]["core"]
        assert score == f"{core[field]}%" and count == f"{core[unit]}/{core['n']}"
        assert f"Core 27B {score} {count}" in scores
        assert [(a.text(), a.attrs.get("href")) for a in item.find("a")] == [(f"{score} {name}", CORE)]
        for phrase in ("Core 27B", count, run["date"], "M1 Ultra, build " + run["build"]):
            assert phrase in item.text()
    assert "first try" in human.text()

    tier = tiers["plus"]
    assert tier["params"].startswith("397B ") and tier["min_ram_gb"] == "64"
    assert [(a.text(), a.attrs.get("href")) for a in plus.find("a")] == [("397B Plus on a 64 GB Mac", PLUS)]
    assert "64 GB Mac with an M1 Ultra" in facts.find("ul")[0].attrs.get("aria-label", "")
    assert "M1 Ultra, build 1.11.593 (K=40), 2026-06-24" in plus.text()
    measured = proof(PLUS)
    assert "Plus 397B runs at 2.0 tok/s at the shipped K=40 setting" in measured
    assert "M1 Ultra with 64 GB" in measured
    assert "79 s TTFT" in tier["source"] and "79 s to the first token" in measured
    assert f'{tier["m1_ultra_toks"]} tokens per second.' in plus.text()
    for phrase in ("2026-06-24", "1.11.593", "K=40"):
        assert phrase in tier["source"] and phrase in measured and phrase in plus.text()


def test_pro_tools_and_limits_have_visible_evidence():
    facts = band()
    assert PRO in facts.text() and WINDOWS in facts.text()
    links = {a.text(): a.attrs["href"] for a in facts.find("a")}
    assert links["Pro on Mac"] == "/pricing/"
    assert links["search the web"] == "/privacy.html#privacy-web-search"
    assert links["only Nano and Lite"] == "#windows"
    windows = one("details", "id", "windows")
    assert [row.text() for row in windows.find("tbody")[0].find("tr")] == [
        "Free Windows Nano and Lite", "Pro Windows Nano and Lite"]
    assert links["no usage cap"] == "/about/"
    assert links["notarized by Apple"] == "/download/"
    plans = proof("/pricing/")
    assert "The coding agent reads your codebase, edits files and runs your tests." in plans
    assert WINDOWS in plans and "On Windows, Pro adds web search" in plans
    assert "Local chat has no usage cap" in facts.text() and "no usage caps" in proof("/about/")
    assert "The Mac app is notarized by Apple" in facts.text()
    assert "The app is signed and notarized." in proof("/download/")


# Use the page's device switch, local typefaces, scene and New Year banner.
# The CSP blocks all other loads, including analytics. No server or clicks.
PROBE = r"""<script>
window.addEventListener('load', async () => {
  await document.fonts.ready;
  const get = s => document.querySelector(s);
  const rect = e => e.getBoundingClientRect();
  const visible = e => e.checkVisibility({visibilityProperty:true, opacityProperty:true})
    && rect(e).height > 0 && rect(e).width > 0 && rect(e).left >= 0 && rect(e).right <= innerWidth;
  // The picture's soft edges run past the column, so only its place counts here.
  const shown = e => e.checkVisibility({visibilityProperty:true, opacityProperty:true}) && rect(e).height > 0 && rect(e).width > 0;
  const text = e => e.innerText.replace(/\s+/g,' ').trim();
  const facts = get('.facts-strip'), scene = get('#demos'), hero = get('.hero'), local = get('#local');
  const controls = [...get('.hero-top-cta').querySelectorAll('a, button, p')].filter(visible);
  const opening = [get('h1'), get('.opening .lead'), ...controls];
  const rows = [...facts.querySelectorAll('li')];
  const positions = () => [...opening, scene, get('.s-pic')].map(rect);
  const result = {
    width:innerWidth, device:document.documentElement.dataset.device,
    title:document.title, description:get('meta[name=description]').content,
    opening:opening.map(text),
    inView:opening.every(e => visible(e) && rect(e).top >= 0 && rect(e).bottom <= innerHeight),
    scene:visible(scene) && shown(get('.s-pic')) && visible(get('.s-cap'))
      && rect(get('.s-cap')).top < innerHeight && rect(scene).bottom <= rect(hero).bottom,
    after:rect(facts).top === rect(get('.spectrum')).bottom && rect(facts).top >= rect(hero).bottom
      && rect(facts).bottom <= rect(local).top && rect(local).bottom <= rect(get('#why')).top,
    pointsFit:[...local.querySelectorAll('h2, h3, p, svg')].every(e => visible(e)
      && e.scrollWidth <= e.clientWidth + 1),
    words:text(facts),
    fits:[...facts.querySelectorAll('a')].every(visible)
      && [facts, ...facts.querySelectorAll('p, li, li a, small')].every(e => visible(e)
        && e.scrollWidth <= e.clientWidth + 1 && e.scrollHeight <= e.clientHeight + 1),
    stacked:rows.every((e,i) => !i || rect(rows[i-1]).bottom <= rect(e).top),
    across:rows.every((e,i) => !i || rect(rows[i-1]).right <= rect(e).left),
    overflow:document.documentElement.scrollWidth - innerWidth
  };
  const before = JSON.stringify(positions());
  facts.remove();
  result.stable = before === JSON.stringify(positions());
  const report = document.createElement('script');
  report.id = 'selling-words';
  report.type = 'application/json';
  report.textContent = JSON.stringify(result);
  document.body.appendChild(report);
});
</script>"""


def offline_page(agent):
    def inline_font(match):
        data = b64encode((ROOT / match[1]).read_bytes()).decode("ascii")
        return f"url('data:font/woff2;base64,{data}')"

    css = re.sub(r"url\('/(fonts/[^']+)'\)", inline_font, CSS)
    page = HTML.replace("<head>", '<head><meta http-equiv="Content-Security-Policy" '
                        'content="default-src \'none\'; script-src \'unsafe-inline\'; '
                        'style-src \'unsafe-inline\'; font-src data:; img-src data:">'
                        f'<script>Object.defineProperty(navigator,"userAgent",{{value:"{agent}"}});</script>', 1)
    page = re.sub(r'<link rel="stylesheet" href="/css/outlier-home\.css[^"]*">', lambda _: f"<style>{css}</style>", page)
    for name in ("year-sale", "scene"):
        js = (ROOT / "js" / f"{name}.js").read_text()
        page = re.sub(fr'<script src="/js/{name}\.js[^"]*"[^>]*></script>', lambda _: f"<script>{js}</script>", page)
    return page.replace("</body>", PROBE + "</body>", 1)


@pytest.mark.parametrize("width,height,agent,device", [
    (1512, 982, "Macintosh", "mac"), (1280, 900, "Windows NT 10.0", "windows"),
    (1440, 900, "Macintosh", "mac"), (1440, 900, "Windows NT 10.0", "windows"),
    (820, 1180, "iPad", "phone"), (390, 844, "iPhone", "phone"), (320, 667, "iPhone", "phone"),
])
def test_selling_words_in_headless_chrome(tmp_path, width, height, agent, device):
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        pytest.skip("Chrome Headless Shell is unavailable")
    page = tmp_path / "home.html"
    page.write_text(offline_page(agent))
    result = subprocess.run([
        chrome, "--headless", "--disable-gpu", "--mute-audio", "--disable-background-networking",
        "--disable-component-update", "--no-first-run", "--no-proxy-server",
        "--host-resolver-rules=MAP * ~NOTFOUND", "--hide-scrollbars", f"--user-data-dir={tmp_path / 'profile'}",
        f"--window-size={width},{height}", "--virtual-time-budget=3000", "--dump-dom", page.as_uri(),
    ], capture_output=True, text=True, timeout=30, check=True)
    report = re.search(r'<script id="selling-words" type="application/json">(.*?)</script>', result.stdout)
    assert report, result.stderr
    layout = json.loads(report[1])
    assert (layout["width"], layout["device"]) == (width, device)
    assert (layout["title"], layout["description"]) == (TITLE, DESCRIPTION)
    actions = ["Send Mac link"] if device == "phone" else ["Download for Windows", "Download for Mac"]
    price = current().once_line or f"Free to download. Pro is {current().once}, with a 30-day refund."
    assert layout["opening"] == [HEADLINE, LEAD, *actions, "Buy Outlier Pro", price]
    assert layout["inView"] and layout["scene"] and layout["stable"], layout
    assert layout["after"] and layout["fits"] and layout["overflow"] == 0, layout
    assert layout["pointsFit"], layout
    assert layout["stacked" if width <= 390 else "across"], layout
    assert "".join(layout["words"].split()) == "".join(band().text().split())
