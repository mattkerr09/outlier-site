"""Check that the home privacy box agrees with the policy for each data flow."""

from hashlib import sha256
import json
from pathlib import Path
import re

from offer_source import offer_date
from sitemap_lastmod_from_content import compute, sitemap_entries
from test_home_first_screen_1207 import hero, visible_text
from test_page_dates_not_after_last_text_change import declared_dates
from test_private_offline_guide import block
from test_web_off_claims_1121 import HOME_EGRESS


ROOT = Path(__file__).resolve().parents[1]
# 2026-12-25: the policy said the "New models worth running" form was gone; it is still on 222 pages, so its text changed that day.
# 2026-12-29: the policy now also names our own server's daily count of presses on Download and Buy, so its text changed again.
PRIVACY_DATE = "2026-12-29"
HOME_DATE = max(offer_date(), "2027-01-02")  # 2027-01-02: the why-Outlier section
# 2026-12-22: new title, description and H1 on /pricing/ (CEO order); the next price change moves the date on again.
PRICING_DATE = max(offer_date(), "2026-12-28")  # 2026-12-28: how to turn memory on, in both plan paragraphs
STAYS = ("local-work", "local-models", "local-reports")
LEAVES = (
    "app-updates", "licence", "model-downloads", "web-search",
    "web-requests", "cloud-models", "connected-tools", "agent-commands",
)
LOCAL_ONLY = re.compile(
    r"\b(?:computer(?:'s|’s) name|voice audio|usage reports|inference telemetry)\b", re.I
)
PRIVATE_IN_REQUEST = {
    "app-updates": re.compile(r"\b(?:prompts?|chats?|chat history|model state)\b", re.I),
    "model-downloads": re.compile(r"\b(?:prompts?|chats?|model output)\b", re.I),
}
PRICE = re.compile(
    r"[$€£]|\b(?:prices?|pricing|costs?|sale|discount|offer|checkout|buy|purchase|refund|free)\b",
    re.I,
)
CLOUD_DISCLOSURE = (
    "<strong>Cloud API providers (OpenAI / Anthropic / OpenAI-compatible)</strong>: "
    "only when you explicitly switch to a cloud model in the picker AND provide your own API key. "
    "Your prompts and conversation history are sent to that provider per their terms. "
    "Your API key is stored locally; we never see it."
)
CLOUD_MODES = (
    "This covers cloud models in Chat and Code. In Code, if you pick Claude or turn on Claude retries "
    "with your own key, Anthropic can get your key, task, instructions, file text and command output."
)


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def check_cloud_disclosure(row):
    # Both pages must agree literally. Check the conditions and data sent
    # against policy, allowing the product pages to omit vendor names only.
    assert all(name not in row for name in ("OpenAI", "Anthropic", "Claude"))
    assert "When you choose a cloud model with your own API key" in row
    assert "the provider receives your prompts and conversation history" in row
    assert "In Code, choosing a cloud model or enabling cloud retries" in row
    assert "can send the provider your key, task, instructions, file text and command output" in row
    assert "Outlier stores the key on your computer. We never see it." in row
    policy = block(r'<li id="privacy-cloud-models">(.*?)</li>', read("privacy.html"))
    assert policy.startswith(f"{CLOUD_DISCLOSURE} {CLOUD_MODES}")


def test_box_lists_match_privacy_policy():
    home = re.sub(r"<!--.*?-->", "", read("index.html"), flags=re.S)
    policy = re.sub(r"<!--.*?-->", "", read("privacy.html"), flags=re.S)
    box_pattern = r'<div\b[^>]*\bid="home-stays-leaves"[^>]*>(.*?)</div>'
    boxes = re.findall(box_pattern, home, re.S)
    assert len(boxes) == 1, "expected one home privacy box"
    box = boxes[0]
    assert re.search(box_pattern, block(r'<section id="why">(.*?)</section>', home), re.S)
    assert not re.search(box_pattern, hero(home), re.S)

    lists = re.findall(r"<h3\b[^>]*>(.*?)</h3>\s*<ul\b[^>]*>(.*?)</ul>", box, re.S)
    assert re.findall(r"<ul\b[^>]*>(.*?)</ul>", box, re.S) == [items for _, items in lists]
    assert [visible_text(heading) for heading, _ in lists] == [
        "Stays on your computer", "Leaves it, and when",
    ]
    for (_, items), topics in zip(lists, (STAYS, LEAVES)):
        rows = re.findall(r"<li\b([^>]*)>(.*?)</li>", items, re.S)
        assert len(rows) == len(topics)
        for (attrs, row), topic in zip(rows, topics):
            assert re.findall(r'\bdata-privacy-topic="([^"]+)"', attrs) == [topic]
            source = block(rf'<li\b[^>]*\bid="privacy-{topic}"[^>]*>(.*?)</li>', policy)
            if topic == "cloud-models":
                check_cloud_disclosure(row)
                continue
            copy = visible_text(row)
            assert copy and visible_text(source).startswith(copy), f"{topic} differs from the privacy policy"
            if topic in PRIVATE_IN_REQUEST:
                assert not PRIVATE_IN_REQUEST[topic].search(copy), f"{topic} lists private data as sent"

    assert not LOCAL_ONLY.search(visible_text(lists[1][1])), "a local-only item is listed under Leaves"
    assert re.findall(r'<a\b[^>]*\bhref="([^"]+)"', box) == ["/privacy.html"]
    assert "—" not in visible_text(box) and "–" not in visible_text(box)
    assert not PRICE.search(visible_text(box))


def test_pricing_box_matches_home_and_privacy_policy():
    pricing = read("pricing/index.html")
    pattern = r'<div id="pricing-stays-leaves" class="nosub">(.*?)</div>'
    box = block(pattern, pricing)
    home_box = block(r'<div id="home-stays-leaves" class="nosub">(.*?)</div>', read("index.html"))
    assert visible_text(box) == visible_text(home_box)
    lists = re.findall(r"<h3\b[^>]*>(.*?)</h3>\s*<ul\b[^>]*>(.*?)</ul>", box, re.S)
    assert [visible_text(heading) for heading, _ in lists] == [
        "Stays on your computer", "Leaves it, and when",
    ]
    policy = read("privacy.html")
    for (_, items), topics in zip(lists, (STAYS, LEAVES)):
        rows = re.findall(r'<li data-privacy-topic="([^"]+)">(.*?)</li>', items, re.S)
        assert tuple(topic for topic, _ in rows) == topics
        for topic, row in rows:
            source = block(rf'<li\b[^>]*\bid="privacy-{topic}"[^>]*>(.*?)</li>', policy)
            if topic == "cloud-models":
                check_cloud_disclosure(row)
            else:
                assert visible_text(source).startswith(visible_text(row)), topic
    assert re.findall(r'<a\b[^>]*\bhref="([^"]+)"', box) == ["/privacy.html"]
    assert len(re.findall(pattern, pricing, re.S)) == 1
    assert (pricing.index("<h2>Pro: the Outlier Lifetime Licence</h2>")
            < pricing.index('id="pricing-stays-leaves"') < pricing.index("<h2>Pricing FAQ</h2>"))


def assert_offer_sitemap_date(path, effective):
    # A late write keeps the offer's effective day on the page. The sitemap
    # records the actual main-text edit, which can be later.
    url = "https://outlier.host" + path
    edited = compute(ROOT, [url])[url].date.isoformat()
    assert sitemap_entries(read("sitemap.xml"))[url] == edited >= effective, path


def test_pricing_box_datelines():
    pricing = read("pricing/index.html")
    assert sorted(declared_dates(pricing)) == [
        ("JSON-LD dateModified", PRICING_DATE), ("meta last-modified", PRICING_DATE), ("visible", PRICING_DATE),
    ]
    assert_offer_sitemap_date("/pricing/", PRICING_DATE)


def test_policy_restores_cloud_disclosure():
    row = block(r'<li id="privacy-cloud-models">(.*?)</li>', read("privacy.html"))
    assert row.startswith(f"{CLOUD_DISCLOSURE} {CLOUD_MODES}")
    assert "set to block direct connections" not in row


def test_box_includes_cloud_disclosure():
    box = block(r'<div id="home-stays-leaves"[^>]*>(.*?)</div>', read("index.html"))
    row = block(r'<li data-privacy-topic="cloud-models">(.*?)</li>', box)
    check_cloud_disclosure(row)


def test_home_lead_and_jsonld_disclose_same_egress():
    home = read("index.html")
    why = block(r'<section id="why">(.*?)</section>', home)
    lead = block(r'<p class="lead">(.*?)</p>', why)
    schemas = [json.loads(raw) for raw in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', home, re.S,
    )]
    descriptions = [schema["description"] for schema in schemas
                    if schema["@type"] in ("Organization", "SoftwareApplication")]
    assert len(descriptions) == 2
    assert all(HOME_EGRESS in text for text in [visible_text(lead), *descriptions])


def test_policy_has_dated_change_note():
    note = block(r'<p class="updated">(Updated 2026-12-10: .*?)</p>', read("privacy.html"))
    assert visible_text(note) == " ".join((
        # 2026-12-22: the two "we removed the claims" paragraphs became one sentence (owner's wording pass).
        "Updated 2026-12-10: we made this page more exact about what goes online and when.",
        "The old licence text said activation sent a device name and the key went to one vendor only. "
        "Before 1.11.1018, the activation label used the computer’s host name. Since 1.11.1018, the Mac "
        "label starts with “outlier · Mac · ” followed by the first eight characters of the install ID, "
        "or “unknown” if there is no install ID. The label leaves out your computer’s name. We explain "
        "what licence checks and seat releases send, when Outlier retries a release and what Polar "
        "receives. Some older Polar keys have no seat ID. We explain when Outlier can try Dodo after "
        "Polar. Automatic updates are on by default. We explain when they run, how to control them in "
        "Settings, and when the app can fall back to outlier.host or download an update in the "
        "background. The app could also check the price online from the licence offer in Settings. "
        "The online price check stopped on 3 December 2026.",
        "We added what model downloads and imports send, including Hugging Face tokens for imports, and "
        "when voice, document and search tools can download models. We explain direct web searches, the "
        "sites Research can use, and what Google Custom Search sends. We explain that sites can see "
        "your IP address and the links Outlier opens, which can contain words. We list which tools can "
        "load link previews without a click. We added that Open-Meteo gets a place name and location "
        "for weather and that YouTube gets the video ID for transcripts.",
        "We added what goes to cloud providers in Chat and Code, including what Claude gets through "
        "Outlier’s engine and when retries can run. We explain what the Mac chat window puts in a cloud "
        "request. We explain what tools, sign-in services and connector package servers can receive. "
        "GitHub gets the Gist ID when you import a chat. A shared Gist includes the chat title and can "
        "include saved memory if you choose. We explain what online agent commands can send and that "
        "Outlier asks first when it recognises an internet command with web search off. We added how "
        "Send Mac Link uses your share menu or an email draft, how referral details can go with the "
        "link, and when the tap is counted. The app you choose to send the link handles the address.",
    ))


def test_proof_lists_current_background_checks():
    proof = block(r'<div class="proof-foot">(.*?)</div>', read("index.html"))
    assert "The app’s own few checks (updates, licence) are listed on the privacy page." in visible_text(proof)


def test_box_headings_use_matching_classes():
    box = block(r'<div id="home-stays-leaves"[^>]*>(.*?)</div>', read("index.html"))
    assert re.findall(r'<h3 class="([^"]+)">', box) == ["nosub-lead", "nosub-lead"]


def test_connection_check_precedes_box():
    why = block(r'<section id="why">(.*?)</section>', read("index.html"))
    opening, disclosure = why.split('<div id="home-stays-leaves" class="nosub">')
    assert visible_text(opening).startswith(
        "Turn off the Wi-Fi and it keeps answering. We checked the AI engine’s connections "
        "during a 24-second Core answer on November 4, 2026. Every connection we saw stayed on the Mac."
    )
    assert "22 checks 0 connections left the Mac" in visible_text(opening)
    # Keep the original measured command, socket list, interpretation and limits intact.
    proof = block(r'(<div class="proof-head">.*?<div class="proof-foot">.*?</div>)', opening)
    assert sha256(proof.encode()).hexdigest() == "8074bbd71a1bf124d717c15dbe775aa8a9226d49f2063b769cc29a270ba34e74"
    assert 'class="proof-head"' not in disclosure


def test_hero_and_datelines():
    home = read("index.html")
    markup = hero(home)
    title = block(r"<h1\b[^>]*>(.*?)</h1>", markup)
    # 16 Dec (Matthew's order): the headline leads with the fight and names no platform, so the Windows switch leaves it alone.
    assert [visible_text(line) for line in title.split("<br>")] == [
        "Fight data centers.", "Run AI on the computer you already own."]
    # The proof is the first reason below the hero, not a second copy
    # inside an unrelated downloads disclosure.
    assert home.index('</header>', home.index('<h1>')) < home.index('<section id="why">') < home.index('id="app"')
    assert home.count('class="proof-head"') == 1

    for path, raw, date in (("/", home, HOME_DATE), ("/privacy.html", read("privacy.html"), PRIVACY_DATE)):
        assert sorted(declared_dates(raw)) == sorted([
            ("visible", date), ("JSON-LD dateModified", date), ("meta last-modified", date),
        ]), path
    assert_offer_sitemap_date("/", HOME_DATE)
    assert sitemap_entries(read("sitemap.xml"))["https://outlier.host/privacy.html"] == PRIVACY_DATE
