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
PRIVACY_DATE = "2026-12-16"
WINDOWS_DATE = offer_date()
PRICING_DATE = offer_date()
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
    assert row == f"{CLOUD_DISCLOSURE} {CLOUD_MODES}"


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
    note = block(r'<p class="updated">(Changed 2026-12-10: .*?)</p>', read("privacy.html"))
    assert visible_text(note) == " ".join((
        "Changed 2026-12-10:",
        "We removed the promise that Outlier only reads files you mount, attach or grant access to. We "
        "also removed two claims about the agent with web search off. One said it has no web search, "
        "web pages or web-connected tools. The other said an approved command can reach the internet "
        "and nothing else on your Mac. The Privacy Ledger entry now points to the list in Settings. We "
        "removed the claims that we keep it by hand from the app’s network calls and that a test checks "
        "it against the hosts in the app’s code. The font section now says the Mac app uses fonts from "
        "the app or your computer. We removed the claims that the app never requested fonts from the "
        "three hosts listed there and that the shipping app contained no reference to them.",
        "We now say that keeping local chats on your Mac also depends on leaving optional online tools "
        "off, and that sharing can send answers from local models. We removed the word “forever” from "
        "the model download section. We added local crash and bug report details and the Help & "
        "Diagnostics report code. The old wording said we did not log prompts, answers or questions. We "
        "now say usage counts stay on your Mac and the app sends no usage reports or inference "
        "telemetry.",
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


def test_original_flowcard_precedes_box():
    home = (ROOT / "index.html").read_bytes()
    card = re.search(
        rb'^<section id="why">\n  <div class="wrap split">\n.*?'
        rb'(^    <div class="flowcard reveal d1">\n.*?^    </div>\n)'
        rb'  </div>\n  <div id="home-stays-leaves" class="nosub">',
        home, re.M | re.S,
    )
    assert card, "expected the original split card immediately above the separate privacy box"
    # Includes indentation and line endings from ace4e8383:index.html.
    assert sha256(card[1]).hexdigest() == "4807cef48600d84313156aa5029db86d119fe6edb67845ea8f0d2b99dadb9c70"


def test_hero_and_datelines():
    home = read("index.html")
    markup = hero(home)
    title = block(r"<h1\b[^>]*>(.*?)</h1>", markup)
    # 14 Dec (CEO): windows_switch.py rewrites the second line once data/windows_release.json is live.
    from windows_switch import RECORD, live_installer_url
    second = ("Private and offline on Mac and Windows." if live_installer_url(ROOT / RECORD)
              else "Private and offline, on your Mac.")
    assert [visible_text(line) for line in title.split("<br>")] == ["AI without the data center.", second]
    details = block(r'<div class="hero-details">(.*?)</div>', markup)
    assert re.findall(r"<p>(.*?)</p>", details, re.S)[1] == (
        'Chats work with the Wi-Fi off. <a href="/data/outlier-tier-benchmarks-2026-08/#home-sample">'
        'On 18 Aug 2026, 0 of 21 socket samples left the Mac.</a>'
    )

    for path, raw, date in (("/", home, WINDOWS_DATE), ("/privacy.html", read("privacy.html"), PRIVACY_DATE)):
        assert sorted(declared_dates(raw)) == sorted([
            ("visible", date), ("JSON-LD dateModified", date), ("meta last-modified", date),
        ]), path
    assert_offer_sitemap_date("/", WINDOWS_DATE)
    assert sitemap_entries(read("sitemap.xml"))["https://outlier.host/privacy.html"] == PRIVACY_DATE
