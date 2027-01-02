"""Pin the December 10 search fixes and the related links that lead to them."""
import csv
from pathlib import Path
from offer_source import offer_date
import re
from urllib.parse import urljoin, urlsplit

import pytest

from serp_length_gate import DESC_MAX, TITLE_MAX
from test_due_107_139_151_1207 import schema
from test_help_pages_1120 import Node, Page, SITE, sitemap_urls

ROOT = Path(__file__).resolve().parents[1]
UPDATED = "2026-12-10"
FOOTER = "Cloud models and online tools send requests when you use them."
RAM_PAGE = "how-to/how-much-ram-for-local-ai"
ANE_PAGE = "learn/apple-neural-engine-llm"
FREE_PRIVACY = "Your words go online only through features you use, such as a cloud model you pick with your own API key."
PRO_PRIVACY = (
    "Your words go online only through features you use, such as web search and Research, "
    "or a cloud model you pick with your own API key."
)
ABSOLUTE_PRIVACY = re.compile(
    r"\b(?:nothing(?: you (?:type|write|paste))?(?: ever)? (?:leaves|leaving)"
    r"|no data(?: ever)? (?:leaves|leaving)|never leaves?"
    r"|stays? on (?:your|the) (?:Mac|device|machine)"
    r"|(?:fully|completely) private|no uploads?|cloud privacy questions don't apply)\b",
    re.IGNORECASE,
)

ANSWERS = {
    "learn/run-ai-without-gpu": "Yes. A small AI model can run on a CPU alone.",
    "vs/unified-memory-vs-vram": "On a Mac, the CPU and GPU share unified memory with the apps you have open.",
    ANE_PAGE: (
        "No, the Neural Engine did not help at full model depth in my M1 Ultra test."
    ),
    "learn/ai-without-usage-limits": (
        "Run a local AI model on your Mac to chat without a cloud message allowance or a fee for each reply."
    ),
    "how-to/free-up-disk-space-for-ai-models": (
        "To free up disk space in Outlier, remove model downloads you no longer use from the model manager."
    ),
    "how-to/move-from-chatgpt-to-local-ai": (
        "To switch from ChatGPT to local AI on your Mac, install a local model and try it on work you already do."
    ),
    "vs/outlier-vs-continue-dev": "Continue.dev works inside your editor with a model you set up.",
    "vs/outlier-vs-qwen-chat": "Outlier runs downloaded Qwen models on your own computer, and they chat offline after setup.",
    RAM_PAGE: (
        "On a Mac with 8 GB of unified memory, only Nano fits. "
        "At 12 GB, Lite also fits, and 16 GB is a comfortable start for small local AI models."
    ),
    "vs/outlier-vs-cline": "Cline can work from your editor with a model you choose, including a local model.",
    "vs/outlier-vs-poe": "Poe gives you access to several hosted AI models and charges for use in compute points.",
}

# The existing answers on the pages that carry the new links.
SOURCE_ANSWERS = {
    "vs/mac-vs-pc-for-local-ai": "A PC with a discrete GPU is usually faster.",
    "vs/macbook-air-vs-pro-local-ai": "Does the MacBook Air throttle on local AI?",
    "vs/apple-intelligence-vs-local-ai": "Apple Intelligence is Apple's built-in AI",
    "learn/can-ai-run-without-internet": "Yes: AI can run with no internet",
    "learn/is-chatgpt-worth-the-money": "For most people who use AI daily, $20/month on ChatGPT Plus is reasonable",
    "how-to/install-local-ai-on-mac": "You need a Mac with Apple silicon",
    "how-to/run-qwen-locally-mac": "To run Qwen locally on your Apple silicon MacBook, install Outlier",
    "vs/outlier-vs-chatgpt": "ChatGPT: cloud, account required, usage caps",
    "vs/local-ai-vs-claude-code": "Local AI keeps your code private",
    "vs/outlier-vs-sourcegraph-cody": "Sourcegraph Cody is a cloud coding assistant inside VS Code",
    "vs/outlier-vs-tabnine": "Outlier vs Tabnine: Outlier is a one-time",
    "vs/deepseek-vs-qwen": "Which should you use? Qwen, if you want a model on your own Mac",
    "learn/what-is-local-ai": "Local AI is AI that runs entirely on your own device",
}

# Mark the anchor text so a sentence with the wrong link fails.
RELATED = {
    "vs/mac-vs-pc-for-local-ai": (
        ("learn/run-ai-without-gpu",
         "See what you can <a>run without a separate GPU</a> before buying a card."),
        ("vs/unified-memory-vs-vram",
         "Compare <a>unified memory and dedicated VRAM</a> if the model size is driving your purchase."),
    ),
    "vs/macbook-air-vs-pro-local-ai": (
        ("learn/run-ai-without-gpu",
         "Find out <a>how a Mac runs models without a graphics card</a> using the GPU already in the chip."),
        ("vs/unified-memory-vs-vram",
         "Read <a>what unified memory shares with your apps</a> before choosing how much to buy."),
        ("learn/apple-neural-engine-llm",
         "See <a>where Core ML ran a language model</a> when I checked whether it used the Neural Engine."),
    ),
    "vs/apple-intelligence-vs-local-ai": (
        ("learn/apple-neural-engine-llm",
         "My <a>Apple Neural Engine test</a> shows when Core ML switched a language model graph to the CPU."),
    ),
    "learn/can-ai-run-without-internet": (
        ("learn/ai-without-usage-limits",
         "Find out <a>which usage limits go away</a> when you do the work offline."),
        ("how-to/move-from-chatgpt-to-local-ai",
         "Use the <a>guide to switching from ChatGPT</a> to test which jobs you can move offline."),
        ("how-to/how-much-ram-for-local-ai",
         "Check <a>how much RAM you need</a> for the model you want to download."),
    ),
    "learn/is-chatgpt-worth-the-money": (
        ("learn/ai-without-usage-limits",
         "See <a>how local AI works without a message cap</a> if limits are what make you consider paying."),
        ("vs/outlier-vs-poe",
         "If you want several hosted models, <a>compare Poe and Outlier</a> to see how points differ from local use."),
    ),
    "how-to/install-local-ai-on-mac": (
        ("how-to/free-up-disk-space-for-ai-models",
         "If the download will not fit, <a>clear space by removing an unused AI model</a>."),
    ),
    "how-to/run-qwen-locally-mac": (
        ("how-to/free-up-disk-space-for-ai-models",
         "Before downloading another Qwen model, see <a>how to clear old model files off your Mac</a>."),
        ("vs/outlier-vs-qwen-chat",
         "Check <a>how Qwen Chat differs from a local Qwen download</a> if you use both."),
    ),
    "vs/outlier-vs-chatgpt": (
        ("how-to/move-from-chatgpt-to-local-ai",
         "Follow the <a>steps to move from ChatGPT to local AI</a> when you are ready to try the switch."),
        ("vs/outlier-vs-poe",
         "See <a>how Poe compares with local AI</a> if you use assistants from more than one company."),
    ),
    "vs/local-ai-vs-claude-code": (
        ("vs/outlier-vs-continue-dev",
         "If your old setup used Continue, see <a>what you need to keep running Continue.dev</a> after the hosted hub closed."),
        ("vs/outlier-vs-cline",
         "To keep the agent in your editor, see <a>how Cline works with a local model</a>."),
    ),
    "vs/outlier-vs-sourcegraph-cody": (
        ("vs/outlier-vs-cline",
         "If you used Cody Free or Pro, see <a>how Cline works with a local model</a>."),
    ),
    "vs/outlier-vs-tabnine": (
        ("vs/outlier-vs-cline",
         "For another editor agent, <a>compare Cline with Outlier</a> and see who runs the model."),
    ),
    "vs/deepseek-vs-qwen": (
        ("vs/outlier-vs-qwen-chat",
         "See <a>which Qwen models run in the browser and which run on a Mac</a> before you choose where to try Qwen."),
    ),
    "learn/what-is-local-ai": (
        ("how-to/how-much-ram-for-local-ai",
         "Check <a>how much Mac RAM local AI needs</a> to pick a model your Mac can run."),
    ),
}

# Visible anchor sources verified with git show c2d1aa3ae:<path>.
BASE_INBOUND_PAGES = {
    "/learn/where-chatgpt-conversations-go": (
        "how-to/cancel-ai-subscriptions/index.html",
        "how-to/move-from-chatgpt-to-local-ai/index.html",
        "how-to/stop-chatgpt-training-on-your-data/index.html",
        "how-to/use-ai-for-meeting-notes-offline/index.html",
        "how-to/use-ai-in-incognito-mac/index.html",
        "learn/ai-privacy-policies-explained/index.html",
        "learn/ai-tools-that-train-on-your-data/index.html",
        "learn/does-chatgpt-use-a-data-center/index.html",
        "learn/index.html",
    ),
    "/learn/ai-subscription-stacking": (
        "how-to/cancel-ai-subscriptions/index.html",
        "how-to/move-from-chatgpt-to-local-ai/index.html",
        "learn/ai-subscriptions-time-bomb/index.html",
        "learn/index.html",
        "learn/is-chatgpt-worth-the-money/index.html",
        "learn/own-your-ai/index.html",
        "learn/when-ai-models-get-retired/index.html",
    ),
}


@pytest.fixture(scope="module")
def sitemap():
    return set(sitemap_urls((ROOT / "sitemap.xml").read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def tier_minimums():
    with (ROOT / "seo/_data/models.csv").open(encoding="utf-8", newline="") as file:
        return {
            row["display_name"].removeprefix("Outlier "): int(row["min_ram_gb"])
            for row in csv.DictReader(file)
        }


@pytest.fixture(scope="module")
def inbound_pages():
    sources = {target: set() for target in BASE_INBOUND_PAGES}
    host = urlsplit(SITE).netloc
    for path in ROOT.rglob("*.html"):
        relative_path = path.relative_to(ROOT).as_posix()
        source_url = f"{SITE}/{relative_path.removesuffix('index.html')}"
        source_path = urlsplit(source_url).path.rstrip("/")
        for href in Page(path.read_text(encoding="utf-8")).links:
            url = urlsplit(urljoin(source_url, href))
            target = url.path.rstrip("/")
            if url.netloc == host and target in sources and target != source_path:
                sources[target].add(relative_path)
    return sources


@pytest.mark.parametrize("slug, expected", {**ANSWERS, **SOURCE_ANSWERS}.items())
def test_revised_page(slug, expected, sitemap):
    raw = (ROOT / slug / "index.html").read_text(encoding="utf-8")
    page = Page(raw)
    article = page.root.find("article")[0]
    quick_answer = next(node for node in article.find("div") if node.attrs.get("class") == "quick-answer")
    opening = quick_answer.text().removeprefix("Quick answer").strip()
    assert opening.startswith(expected), f"/{slug}/: first answer differs"
    assert raw.index('class="quick-answer"') < raw.index("<h2", raw.index("<article"))

    updated = [span.text() for span in article.find("span") if span.attrs.get("class") == "updated-pill"]
    structured = schema(raw, "Article")
    assert len(updated) == len(structured) == 1
    visible_date = re.fullmatch(r"(?:Last )?[Uu]pdated (\d{4}-\d{2}-\d{2})", updated[0])
    assert visible_date and visible_date[1] == structured[0]["dateModified"]
    assert FOOTER in page.root.find("footer")[0].text()

    head = page.root.find("head")[0]
    title, = head.find("title")
    description, = [node.attrs["content"] for node in head.find("meta") if node.attrs.get("name") == "description"]
    assert 0 < len(title.text(visible=False)) <= TITLE_MAX
    assert 0 < len(description.strip()) <= DESC_MAX
    assert len(sitemap) >= 300, "the sitemap fell below the 300-URL floor"
    assert f"{SITE}/{slug}" in sitemap
    assert not page.noindex

    if slug in ANSWERS:
        # 2026-12-17: the qwen-chat claims re-read (read 2026-12-16) moved its dateline to the day that edit landed
        # 2026-12-22: the Cline page gained the Replit notice (cline.bot, read 2026-12-22), so its dateline is that day
        moved = {"vs/outlier-vs-qwen-chat": "2026-12-17", "vs/outlier-vs-cline": "2026-12-22",
                 # 2026-12-22: the page now says our separate test script, not the app's agent, ran the SWE-bench model
                 "vs/outlier-vs-continue-dev": "2026-12-22",
                 # 2026-12-22: the page gained the steps for bringing chats in from ChatGPT and Claude (import-steps-1222)
                 # 2026-12-28: its row on long documents now says "Questions about a short PDF" (what the app does today)
                 "how-to/move-from-chatgpt-to-local-ai": "2027-01-02",  # 1.11.1048: the import is under Privacy and backups
                 # 2026-12-22: Core's withdrawn 20.7 came out of this page
                 "learn/run-ai-without-gpu": "2026-12-22",
                 # 2027-01-02: two table cells no longer call rivals free (owner)
                 "learn/ai-without-usage-limits": "2027-01-02"}
        # 2026-12-25: these two show the price only in the shared Buy box, so a new sale leaves their dateline alone
        # (apply_offer.py redates a page only when it writes a sale line there). The price switch showed it: both kept
        # 2026-12-22 while this rule asked for the sale's first day.
        own_date = {"how-to/move-from-chatgpt-to-local-ai", "learn/run-ai-without-gpu"}
        date = moved[slug] if slug in own_date else max(offer_date(), moved[slug]) if slug in moved else offer_date() if slug in {
            "learn/ai-without-usage-limits",
            "vs/outlier-vs-continue-dev",
            "vs/outlier-vs-poe",
        } else "2026-12-16" if slug in {"vs/unified-memory-vs-vram", "learn/run-ai-without-gpu"} else UPDATED
        # 2026-12-27: Vision's download is 16.05 GB (mlx-community/Qwen3.8-27B-4bit, 16,054,541,349 bytes of weights), not 15.5, on these three
        # Only Qwen Chat also quotes the price in its article. The other two changed only in shared boxes.
        if slug in {"vs/unified-memory-vs-vram", "how-to/free-up-disk-space-for-ai-models"}:
            date = "2026-12-27"
        elif slug == "vs/outlier-vs-qwen-chat":
            date = max(offer_date(), "2026-12-27")
        assert visible_date[1] == date
        assert [node.attrs["content"] for node in head.find("meta")
                if node.attrs.get("name") == "last-modified"] == [date]
        assert "By Matthew Kerr" in article.text()
        assert structured[0]["description"] == description
        for faq in schema(raw, "FAQPage"):
            for entry in faq["mainEntity"]:
                question = next(node for node in article.find("h3") if node.text() == entry["name"])
                answer, = question.parent.find("p")
                assert answer.text() == entry["acceptedAnswer"]["text"]


@pytest.mark.parametrize("source, links", RELATED.items())
def test_related_link_sentences(source, links, sitemap):
    raw = (ROOT / source / "index.html").read_text(encoding="utf-8")
    related = next(node for node in Page(raw).root.find("div") if node.attrs.get("class") == "related")
    for target, sentence in links:
        href = f"{SITE}/{target}/"
        assert href.rstrip("/") in sitemap
        expected = Page(sentence.replace("<a>", f'<a href="{href}">')).root
        assert expected.text() in related.text(), f"/{source}/: missing related sentence for /{target}/"
        assert not ABSOLUTE_PRIVACY.search(expected.text())
        anchor_text = expected.find("a")[0].text()
        assert [link.text() for link in related.find("a") if link.attrs.get("href") == href] == [anchor_text]


@pytest.mark.parametrize("target, base_sources", BASE_INBOUND_PAGES.items(), ids=BASE_INBOUND_PAGES)
def test_restored_inbound_links(target, base_sources, inbound_pages):
    sources = inbound_pages[target]
    assert len(sources) >= len(base_sources), f"{target}: {len(sources)} inbound pages, expected at least {len(base_sources)}"
    assert "how-to/move-from-chatgpt-to-local-ai/index.html" in sources, f"{target}: missing link from the switching guide"


@pytest.mark.parametrize("slug", ANSWERS)
def test_titles_match_article_heading(slug):
    raw = (ROOT / slug / "index.html").read_text(encoding="utf-8")
    page = Page(raw)
    heading, = page.root.find("h1")
    head, = page.root.find("head")
    title, = head.find("title")
    og, = [node.attrs["content"] for node in head.find("meta") if node.attrs.get("property") == "og:title"]
    twitter, = [node.attrs["content"] for node in head.find("meta") if node.attrs.get("name") == "twitter:title"]
    article, = schema(raw, "Article")
    assert title.text(visible=False) == og == twitter == heading.text() == article["headline"]


@pytest.mark.parametrize("slug", ("vs/outlier-vs-qwen-chat", "vs/outlier-vs-poe"))
def test_comparison_data_uploads_match_the_tier(slug):
    page = Page((ROOT / slug / "index.html").read_text(encoding="utf-8"))
    row, = [row for row in page.root.find("tr")
            if row.find("td") and row.find("td")[0].text() == "Data uploaded"]
    # 2026-12-22: the Qwen page puts Outlier's two columns before Qwen Chat's
    free, pro = row.find("td")[1:3] if slug == "vs/outlier-vs-qwen-chat" else row.find("td")[-2:]
    assert free.text() == FREE_PRIVACY
    assert pro.text() == PRO_PRIVACY


def test_ane_measurement_and_publication_dates_match():
    raw = (ROOT / ANE_PAGE / "index.html").read_text(encoding="utf-8")
    article, = schema(raw, "Article")
    # The original article in cacff8559 gives these dates in its receipts and Article schema.
    assert article["datePublished"] == "2026-07-23"
    page = Page(raw)
    for class_name in ("byline", "quick-answer", "receipts"):
        node, = [node for node in page.root.find("span" if class_name == "byline" else "div")
                 if node.attrs.get("class") == class_name]
        assert re.findall(r"\b(measured|published) (\d{4}-\d{2}-\d{2})", node.text()) == [
            ("measured", "2026-06-22"),
            ("published", article["datePublished"]),
        ], class_name


def test_unlimited_cloud_faq_answers_the_question():
    raw = (ROOT / "learn/ai-without-usage-limits/index.html").read_text(encoding="utf-8")
    question = "Is there any truly unlimited cloud AI plan?"
    heading, = [node for node in Page(raw).root.find("h3") if node.text() == question]
    visible, = heading.parent.find("p")
    faq, = schema(raw, "FAQPage")
    entry, = [item for item in faq["mainEntity"] if item["name"] == question]
    expected = (
        "It depends on the plan. Cloud plans differ and can change, so read the terms of the exact plan. "
        "Even a plan sold as unlimited can slow or cap your use under fair-use rules or rate limits. "
        "A local model has no provider allowance. How much it can do depends on your Mac's memory and speed."
    )
    assert visible.text() == entry["acceptedAnswer"]["text"] == expected


def test_cody_drops_the_continue_recommendation():
    raw = (ROOT / "vs/outlier-vs-sourcegraph-cody/index.html").read_text(encoding="utf-8")
    article, = Page(raw).root.find("article")
    assert "see what happened to Continue.dev" not in article.text()


@pytest.mark.parametrize("surface", ("visible", "JSON-LD"))
def test_eight_gb_faq_identifies_which_tiers_fit(surface, tier_minimums):
    raw = (ROOT / RAM_PAGE / "index.html").read_text(encoding="utf-8")
    question = "Can I run local AI on 8 GB?"
    if surface == "visible":
        heading, = [node for node in Page(raw).root.find("h3") if node.text() == question]
        answer, = heading.parent.find("p")
        text = answer.text()
    else:
        faq, = schema(raw, "FAQPage")
        entry, = [item for item in faq["mainEntity"] if item["name"] == question]
        text = entry["acceptedAnswer"]["text"]

    sentences = text.split(". ")
    lite_minimum = tier_minimums["Lite"]
    assert any(f"Lite needs at least {lite_minimum} GB" in sentence for sentence in sentences)
    for sentence in sentences:
        if "Lite" in sentence:
            assert all(int(gb) >= lite_minimum for gb in re.findall(r"\b(\d+)\s*GB\b", sentence))
    nano, = [tier for tier, minimum in tier_minimums.items() if minimum <= 8]
    assert f"{nano} is the only Outlier tier that fits" in text


@pytest.mark.parametrize("slug", ANSWERS)
def test_no_absolute_privacy_claims(slug):
    page = Page((ROOT / slug / "index.html").read_text(encoding="utf-8"))
    texts = [page.root.text()]
    texts.extend(node.text(visible=False) for node in page.root.find("script")
                 if node.attrs.get("type") == "application/ld+json")
    texts.extend(node.attrs["content"] for node in page.root.find("meta")
                 if "description" in (node.attrs.get("name") or node.attrs.get("property") or ""))
    for text in texts:
        match = ABSOLUTE_PRIVACY.search(text)
        assert match is None, f"/{slug}/: {match.group() if match else ''}"


def test_rule_of_thumb_lists_tiers_by_mac_memory(tier_minimums):
    page = Page((ROOT / RAM_PAGE / "index.html").read_text(encoding="utf-8"))
    heading, = [node for node in page.root.find("h2") if node.text() == "The rule of thumb"]
    siblings = [node for node in heading.parent.children if isinstance(node, Node)]
    section = []
    for node in siblings[siblings.index(heading) + 1:]:
        if node.tag == "h2":
            break
        section.append(node)
    tables = [node for node in section if node.tag == "table"]
    assert len(tables) == 1, "The rule of thumb needs a RAM table"
    rows = [row.find("td") for row in tables[0].find("tr") if row.find("td")]
    memory_sizes = ("8 GB", "16 GB", "24 GB", "32 GB", "64 GB or more")
    assert [memory.text() for memory, _ in rows] == list(memory_sizes)
    for memory, tiers in rows:
        mac_ram = int(memory.text().split()[0])
        assert set(tiers.text().split(", ")) == {
            tier for tier, minimum in tier_minimums.items() if minimum <= mac_ram
        }
    assert any("the model and the app need room in memory" in node.text() for node in section)


def test_cline_provider_list_and_dated_counts():
    article, = Page((ROOT / "vs/outlier-vs-cline/index.html").read_text(encoding="utf-8")).root.find("article")
    paragraphs = article.find("p")
    assert any("2026-11-24" in p.text() and "72,000 stars" in p.text()
               and "6.03 million installs" in p.text()
               and "https://github.com/cline/cline" in [link.attrs.get("href") for link in p.find("a")]
               for p in paragraphs)
    providers = "Anthropic, OpenAI, Google, OpenRouter, Bedrock, Vertex, Groq"
    assert any(providers in p.text() and "Ollama and LM Studio" in p.text() for p in paragraphs)


def test_poe_dated_point_renewals_and_savings():
    article, = Page((ROOT / "vs/outlier-vs-poe/index.html").read_text(encoding="utf-8")).root.find("article")
    assert any("checked 2026-12-04" in p.text()
               and "the cheapest paid plan renews points daily" in p.text()
               and "Higher paid plans renew points monthly" in p.text()
               and "https://poe.com/subscription_plans" in [link.attrs.get("href") for link in p.find("a")]
               for p in article.find("p"))
    assert "17% saving against monthly billing" in article.text()
