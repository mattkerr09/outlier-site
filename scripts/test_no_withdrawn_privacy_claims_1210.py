"""Keep the claims withdrawn on 2026-12-10 out of current site copy."""

from html import unescape
import json
from pathlib import Path
import re

import pytest

from test_no_stale_price_check_claim_1210 import HISTORICAL_POLICY_SENTENCE, STALE_PRICE_CHECK


ROOT = Path(__file__).resolve().parents[1]
POLICY_HISTORY = (
    # The December 10 change note quotes the old agent, licence, file-access and ledger claims.
    re.compile(r'<p class="updated">Changed 2026-12-10:.*?</p>', re.S),
    # The September 29 entry records what the app used to do when an upgrade window opened.
    re.compile(r'<p class="dim">2026-09-29:[^<]*' + re.escape(HISTORICAL_POLICY_SENTENCE)),
)
INLINE_TAGS = re.compile(r"</?(?:a|b|code|em|i|small|span|strong)\b[^>]*>", re.I)
CLAUSE = r"[^.!?;\"<>]"
TURN_ON = (
    r"(?:turn|switch|toggle|flip)s? (?:on\b|(?:the |your )?(?:it|them|one|either|"
    r"web(?: search| research)?|search|online (?:tools?|features?)|"
    r"(?:\w+ ){0,3}(?:features?|toggle|switch)) on\b)"
    r"|(?:enable|toggle)s? (?:it|them|(?:the |your )?(?:web(?: search| research)?|search|"
    r"online (?:tools?|features?)|(?:\w+ ){0,3}(?:feature|toggle|switch)s?))\b"
)
EGRESS = (
    r"(?:prompts?|words?|chats?|queries|query|requests?|data|files?|(?:online|web)[ -]tools?)"
    rf"{CLAUSE}{{0,65}}(?:go(?:es)? (?:out|online)|leav(?:e|es)|(?:is|are) sent|reach(?:es)?|"
    rf"stay(?:s)? (?:local|on (?:your|the) (?:Mac|device))|send(?:s|ing)?|travel(?:s)?)"
    rf"|(?:web search|search)\b{CLAUSE}{{0,40}}(?:send(?:s|ing)?|go(?:es)? out|"
    r"can reach|can look up|go(?:es)? online)"
)
DEVICE_NAME = r"(?:device|host|(?:Mac|computer|machine)(?:['’]s)?) ?name"
LICENCE_VENDOR = r"(?:licen[cs](?:e|ing) (?:vendor|provider|server)|Dodo|Polar|(?:the |its )vendor)"
MODEL = (
    r"(?:(?:downloaded|local|owned|open[ -]weights?) (?:models?|weights?|checkpoints?|files?)"
    r"|models? (?:files? )?(?:on (?:your|the) (?:disk|Mac)|you (?:own|downloaded))"
    r"|(?:weights?|checkpoints?|files?) (?:on (?:your|the) disk|you downloaded)"
    r"|what you['’]ve downloaded)"
)
NEVER = r"(?:can(?:not|['’]t)|(?:will|would)(?: not|n['’]t)|never|(?:do(?:es)? not|do(?:es)?n['’]t))"
MODEL_ACTION = (
    r"(?:retir(?:e|ed)|repric(?:e|ed)|deprecat(?:e|ed)|remov(?:e|ed)|chang(?:e|ed)|"
    r"tak(?:e|en) away|revok(?:e|ed)|recall(?:ed)?|alter(?:ed)?|throttl(?:e|ed)|"
    r"swapp?ed|swap|price[ -]hik(?:e|ed)|rate[ -]limit(?:ed)?)"
)

WITHDRAWN = {
    "activation": (
        rf"key and (?:a |your )?{DEVICE_NAME}",
        rf"(?:activat(?:e|ion|ing)|licen[cs]e checks?)\b{CLAUSE}{{0,28}}"
        rf"(?:sent|sends?|shares?|uploads?|includes?|passes?)\b{CLAUSE}{{0,38}}{DEVICE_NAME}",
        rf"\b{DEVICE_NAME}\b{CLAUSE}{{0,32}}(?:go(?:es)? to|(?:sent|shared|passed|uploaded) to)"
        rf" {CLAUSE}{{0,18}}{LICENCE_VENDOR}",
        rf"\b(?:sends?|shares?|passes?|uploads?) (?:your |the |a )?{DEVICE_NAME} "
        rf"to {LICENCE_VENDOR}\b",
        rf"\b{LICENCE_VENDOR}\b{CLAUSE}{{0,24}}(?:gets?|receives?|is sent|collects?) "
        rf"{CLAUSE}{{0,38}}{DEVICE_NAME}",
        r"(?:key goes|sends? (?:it|your key|the key)) to one vendor only",
        r"(?:key goes|to the vendor) (?:to the vendor )?that issued (?:it|the key)",
    ),
    "egress requires a toggle": (
        rf"\b(?:{EGRESS}){CLAUSE}{{0,60}}\b(?:only (?:if|when|after|through|once|with)|unless)"
        rf"{CLAUSE}{{0,65}}\b(?:{TURN_ON}|(?:turned|switched|toggled) on|(?:is|are) enabled"
        r"|(?:web )?search is on\b(?! or (?:when )?you ask))",
        rf"\b(?:{EGRESS}){CLAUSE}{{0,40}}\b(?:if|when|once) you (?:{TURN_ON})",
        rf"\b(?:if|when|once) you (?:{TURN_ON}){CLAUSE}{{0,65}}\b(?:{EGRESS})",
        rf"\b(?:web search|online tools?){CLAUSE}{{0,40}}\b(?:only (?:runs?|works?|searches?)"
        rf"|(?:runs?|works?|searches?) only) (?:when|if|after|once){CLAUSE}{{0,45}}"
        rf"(?:{TURN_ON}|(?:is|are) (?:enabled|turned on))",
        rf"\bunless you (?:{TURN_ON})",
        rf"\b(?:web search|online tools?){CLAUSE}{{0,36}}\boff until you (?:{TURN_ON})",
        rf"\bonly (?:on pro and only )?(?:if|when) you (?:{TURN_ON})(?=\s*(?:[.!?\"<]|$))",
        rf"\b(?:turn|switch) (?:off (?:web )?search|(?:web )?search off){CLAUSE}{{0,24}}"
        r"\b(?:nothing (?:is sent|leaves|goes online)|no (?:requests?|searches|queries) (?:are sent|go out))",
        r"leave (?:it|them|web search) off for [^.!?<>]{0,45}without web requests",
    ),
    "web search off": (
        r"(?:agent has )?no web search, web pages or web.connected tools",
        r"look anything up with web search off|web.connected tools need it on",
        r"web search, web pages and web.connected tools if you turned web on",
        r"turning web on allows search, web pages and web.connected tools",
        r"same switch (?:covers|lets the agent open) (?:the )?web pages",
        r"with 🌐 web on, the search query \(and in agent mode the pages and web tools it uses\)",
        r"with web (?:search )?off, the agent asks before a download",
        r"(?:a|an agent|one) command that downloads(?: or installs)?(?: from the internet)? asks",
        r"one that downloads or installs from the internet asks",
        r"command that downloads or installs from the internet [“\"]asks you first",
        r"commands ask first with web off",
        r"one question per download",
        r"with those switched off there['’]s no live retrieval",
        r"web search goes out only if you turn it on",
        r"web search and (?:cloud )?connectors send requests only (?:when|if) you turn them on",
        r"web search and deep research do exist, but only on pro and only when you turn them on",
    ),
    "approved commands": (
        r"(?:the )?internet and nothing else on your Mac",
        rf"\b(?:nothing|no other (?:files?|data)) (?:else )?on your (?:Mac|computer|device)"
        rf"{CLAUSE}{{0,45}}\b(?:accessed|read|touched|reached)\b",
        rf"\b(?:approved|allowed|authori[sz]ed|agent|shell) commands?{CLAUSE}{{0,40}}"
        r"(?:only (?:reach|access|touch|contact)(?:es)?|(?:reach(?:es)?|access(?:es)?|can use) only) "
        r"(?:the )?(?:internet|web|network)\b",
        rf"\bcommands? (?:you (?:approve|allow)|with (?:your )?approval){CLAUSE}{{0,25}}"
        r"(?:only (?:reach|access|use)|(?:reach|access|use) only) (?:the )?(?:internet|web|network)\b",
        rf"\b(?:approved|allowed|authori[sz]ed|agent|shell) commands?{CLAUSE}{{0,42}}"
        r"nothing else on (?:your|the) (?:Mac|computer|device)\b",
        rf"\bcommands?{CLAUSE}{{0,55}}(?:the )?(?:internet|web|network)\b"
        rf"{CLAUSE}{{0,26}}\bnothing else on (?:your|the) (?:Mac|computer|device)",
    ),
    "font hosts": (
        r"(?:desktop app|Mac app|shipping app|bundle) never requested (?:fonts|them)",
        r"(?:shipping bundle|shipping app) contain(?:ed|s) no reference to",
    ),
    "privacy ledger": (
        r"kept by hand from the app['’]s (?:own )?network calls",
        r"test checks it against the hosts (?:in the app|the app)",
        r"privacy ledger (?:that )?lists every destination",
    ),
    "file access": (
        r"Outlier only knows what you type or attach",
        r"only files you attach, locally",
        r"only (?:reads|accesses) files you (?:mount|attach|grant access to)",
        r"no reading your filesystem outside what you",
    ),
    "logging": (
        r"(?:we|Outlier|the (?:desktop |Mac )?app) "
        r"(?:do(?:es)? not|did not|don['’]t|doesn['’]t|never) log "
        r"(?:your )?(?:prompts|(?:model )?outputs|answers|questions|which questions)",
    ),
    "downloaded models": (
        rf"\b{MODEL}\b{CLAUSE}{{0,65}}\b{NEVER} (?:ever )?(?:(?:be )?(?:\w+ly )?"
        rf"{MODEL_ACTION}(?!\s+(?:files?|data|memory))|(?:get|become) {MODEL_ACTION})\b",
        rf"\b{MODEL}\b{CLAUSE}{{0,50}}\b(?:stays? (?:exactly|unchanged|the same)|"
        r"(?:works?|runs?) (?:exactly the same|identically|offline forever)|"
        r"(?:has|have) no retirement date|(?:is|are) (?:yours forever|frozen until))\b",
        rf"\b(?:no one|nobody|no (?:server|vendor|provider)) can (?:remotely )?{MODEL_ACTION}"
        rf"{CLAUSE}{{0,60}}\b(?:{MODEL}|model|weights|checkpoint|file)\b",
        r"\b(?:never retire|can't retire)\b[^.!?\"<>]{0,65}\b(?:on (?:your|the) disk|local models?)",
        r"\b(?:local|downloaded|owned) (?:weights|models) don['’]t(?=[.\"])"
        r"|\bfrozen until you (?:choose to )?(?:change|replace|update) it\b",
        rf"\b(?:download(?:ed|ing)?|own(?:ed|ing)?)\b{CLAUSE}{{0,48}}\byours forever\b",
        r"download once, yours forever|works offline, forever|runs locally forever",
        r"(?:runs?|works?) on.device forever at no cost",
        r"what you[’']ve downloaded can[’']t be deprecated out from under you",
        r"the model you have today is byte-for-byte the model you['’]ll have in five years",
        r"they cannot be remotely altered or recalled",
        r"nothing about it can be changed, throttled, retired, or repriced remotely",
        r"if Outlier the company vanished tomorrow, your install keeps working unchanged",
        r"owned AI is a model file on your disk: it can['’]t be deprecated",
        r"the case for owning isn['’]t that it beats the cloud, it['’]s that it can['’]t be taken away",
        r"weights on your disk can['’]t be deprecated, repriced, or taken away",
        r"they can['’]t be deprecated, repriced, or quietly changed mid-project",
        r"works offline, and can['’]t be taken away",
        r"the model file you download today runs identically for as long as you keep it",
    ),
}
RULES = {name: re.compile("|".join(patterns), re.I) for name, patterns in WITHDRAWN.items()}
RULES["upgrade-window price check"] = STALE_PRICE_CHECK


def withdrawn_claims(path, raw):
    if path == "privacy.html":
        for passage in POLICY_HISTORY:
            raw = passage.sub("", raw, count=1)
    # Retain meta descriptions, JSON-LD and comments. Join prose split by inline tags.
    if path.endswith(".html"):
        raw = INLINE_TAGS.sub("", raw)
    copy = " ".join(unescape(raw).split())
    return [
        f"{path}: {name}: {match[0]}"
        for name, rule in RULES.items()
        for match in rule.finditer(copy)
    ]


def test_site_has_no_withdrawn_privacy_claims():
    hits = []
    for suffix in ("*.html", "*.txt"):
        for page in sorted(ROOT.rglob(suffix)):
            if page.is_file():
                hits.extend(withdrawn_claims(page.relative_to(ROOT).as_posix(),
                                             page.read_text(encoding="utf-8")))
    assert not hits, "\n".join(hits)


def test_own_your_ai_lists_automatic_improvement_as_a_cost():
    raw = (ROOT / "learn/own-your-ai/index.html").read_text(encoding="utf-8")
    cost = re.search(r"<h2>What ownership costs you</h2>\s*<p>(.*?)</p>", raw)[1]
    assert "You give up automatic improvement." in cost
    assert "an app update changes which model a tier loads" in cost


@pytest.mark.parametrize(("slug", "question", "claim"), [
    ("own-your-ai", "Don't I lose out on model improvements?",
     "an app update can change which model a tier loads."),
    ("when-ai-models-get-retired", "Doesn't sticking with an old model mean falling behind?",
     "Automatic updates are on by default, and from Outlier 1.11.1004 you can turn them off in Settings."),
])
def test_model_update_faq_matches_visible_answer(slug, question, claim):
    raw = (ROOT / "learn" / slug / "index.html").read_text(encoding="utf-8")
    body_answer = re.search(rf"<h3>{re.escape(question)}</h3>\s*<p>(.*?)</p>", raw)[1]
    schemas = [json.loads(source) for source in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
    faq = next(schema for schema in schemas if schema["@type"] == "FAQPage")
    answer = next(item["acceptedAnswer"]["text"] for item in faq["mainEntity"] if item["name"] == question)
    assert answer == unescape(body_answer)
    assert claim in answer


@pytest.mark.parametrize(("category", "copy"), [
    ("activation", "The key and a <em>device name</em> go to the vendor that issued it."),
    ("activation", "Your device name is sent to the licence provider."),
    ("activation", "Dodo receives the key plus your Mac&rsquo;s name at activation."),
    ("activation", "Activation uploads your computer's name along with your key."),
    ("egress requires a toggle",
     "Your words go online only through features you turn on, such as web search."),
    ("egress requires a toggle", "Your queries are sent only after the web toggle is enabled."),
    ("egress requires a toggle", "Turn off web search and nothing is sent by that feature."),
    ("egress requires a toggle", "Web search sends your query when you turn it on."),
    ("web search off", "The agent has no web search, web pages or web-connected tools."),
    ("approved commands", "The command can reach the internet and nothing else on your Mac."),
    ("approved commands", "Approved commands can access only the internet."),
    ("approved commands", "A command you allow can only reach the web."),
    ("approved commands", "An authorised command can reach the web and touch nothing else on your computer."),
    ("font hosts", "The shipping bundle contains no reference to those hosts."),
    ("privacy ledger", "It is kept by hand from the app&rsquo;s own network calls."),
    ("file access", "Outlier only reads files you mount, attach or grant access to."),
    ("logging", "We do not log your prompts, model outputs, or which questions you ask."),
    ("downloaded models", "After the download, the model runs locally forever."),
    ("downloaded models", "A downloaded model can’t be retired or repriced mid-project."),
    ("downloaded models", "Local weights will never be taken away."),
    ("downloaded models", "An owned checkpoint stays exactly the same until you replace it."),
    ("upgrade-window price check", "Opening an upgrade window checks whether the sale is on."),
    ("upgrade-window price check", "The upgrade dialog fetches the current price."),
    ("upgrade-window price check", "Outlier looks up whether the sale is on while its upgrade popup is open."),
    ("upgrade-window price check", "The upgrade prompt asks if the offer is still available."),
])
def test_restored_claim_is_flagged(category, copy):
    sources = (
        ("page.html", f"<p>{copy}</p>"),
        ("page.html", f'<meta name="description" content="{copy}">'),
        ("page.html", f'<meta property="og:description" content="{copy}">'),
        ("page.html", f'<script type="application/ld+json">{{"description": "{copy}"}}</script>'),
        ("page.txt", copy.replace("<em>", "").replace("</em>", "")),
    )
    for path, source in sources:
        assert any(f": {category}: " in hit for hit in withdrawn_claims(path, source)), source


def test_only_policy_can_quote_its_change_note():
    note = '<p class="updated">Changed 2026-12-10: We removed “the model runs locally forever”.</p>'
    assert not withdrawn_claims("privacy.html", note)
    assert withdrawn_claims("other.html", note)
    assert withdrawn_claims("privacy.html", note + "<p>The model runs locally forever.</p>")


def test_only_policy_can_keep_the_dated_upgrade_window_history():
    history = f'<p class="dim">2026-09-29: {HISTORICAL_POLICY_SENTENCE}</p>'
    assert not withdrawn_claims("privacy.html", history)
    assert withdrawn_claims("other.html", history)
    assert withdrawn_claims("privacy.html", f"<p>{HISTORICAL_POLICY_SENTENCE}</p>")
    assert withdrawn_claims("privacy.html", history + "<p>The upgrade window checks the price.</p>")


@pytest.mark.parametrize("copy", [
    "Web search is off by default.",
    "Search words go to search sites when web search is on or you ask for a search directly.",
    "Research runs only with web search on.",
    "Cloud models and online tools send requests when you use them.",
    "A downloaded model file works offline as long as you keep it and have an app and Mac that can run it.",
    "Dodo gets your key and a label with Mac and a short install ID at activation.",
    "An agent command you approve can reach the internet and can send the inputs you give it.",
    "Until 3 December 2026, Outlier went online for the price when you opened an upgrade window.",
])
def test_current_claim_is_allowed(copy):
    assert not withdrawn_claims("page.html", copy)
