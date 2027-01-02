"""December 27 home. Run offline, including the actual offer and click handlers."""
from collections import Counter
from pathlib import Path
import hashlib
import re
from urllib.parse import parse_qs, urlsplit

import apply_offer
from nav_cta_contrast_gate import contrast
from offer_source import at_ms, current
from test_help_pages_1120 import Node, Page, mail_recipients
from test_home_link_slots import check as check_slots
from test_thank_you_sale_lines import run_node
from windows_switch import RECORD, live_installer_url, render as render_windows

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "index.html").read_text()
CSS = (ROOT / "css/outlier-home.css").read_text()
HOME = Page(HTML).root
END = 1801457999000  # 2027-02-01 04:59:59 UTC, the checkout cutoff
SALE = "Only $16.99 until January 31. Then $39."


def elements(root):
    for child in root.children:
        if isinstance(child, Node):
            yield child
            yield from elements(child)


def tagged(attr, root=HOME):
    return [node for node in elements(root) if attr in node.attrs]


def one(tag, attr, value, root=HOME):
    match, = [n for n in root.find(tag) if value in n.attrs.get(attr, "").split()]
    return match


def inline(marker):
    script, = [s.children[0] for s in HOME.find("script") if "src" not in s.attrs and marker in s.children[0]]
    return script


def test_order_and_product_evidence():
    assert HOME.find("h1")[0].text() == "Fight data centers. Run AI on the computer you already own."
    assert one("header", "class", "opening").find("p")[0].text() == (
        "No usage caps. Your chats and files stay on your own computer. Free on Mac and Windows. Pro is one payment."
    )
    # One full reply in the first screen, with the longer example in the work section.
    sheet = one("div", "id", "demos")
    # 29 December (Matthew: "Use the actual app"): the recorded run itself; test_home_hero_film_1229.py compares every word with its record.
    question, answer = sheet.find("blockquote")
    assert question.text() == "Before I sign, what should I ask? Four short questions."
    assert len(answer.find("li")) == 4
    assert "The answer is from Outlier Nano on an M1 Ultra Mac, web search off." in sheet.text()
    main, = HOME.find("main")
    hero, *sections = [n for n in main.find("section") if n.parent is main]
    assert hero is one("section", "class", "hero") and hero.attrs.get("id") is None
    assert [n.attrs.get("id") for n in sections[:7]] == [
        "local", "why", "app", "pricing", "why-pay", "models", "faq"]
    why = one("section", "id", "why")
    assert why.find("h2")[0].text() == "Turn off the Wi-Fi and it keeps answering."
    assert "24-second Core answer" in why.text()
    assert why.find("figure")[0].text() == "22 checks 0 connections left the Mac"
    project = one("section", "id", "app")
    assert "23 of 50 real bugs" in project.text()
    assert "This measures Core separately from the app’s coding agent." in project.text()
    assert "return rooms" in project.find("pre")[0].text()
    shot, = project.find("img")
    assert shot.attrs["alt"] and shot.attrs["src"] == shot.parent.attrs["href"]
    assert shot.attrs["src"] == "/shots/home-core-meeting-rooms.webp"
    one("a", "href", "/data/outlier-tier-benchmarks-2026-08/#swe-bench", HOME.find("footer")[0])
    rows = one("table", "class", "memory").find("tbody")[0].find("tr")
    models = {tr.find("th")[0].text(): [td.text() for td in tr.find("td")] for tr in rows}
    assert models["Quick"] == ["Pro", "24 GB", "15.61 GB"]
    assert models["Vision 3.8"] == ["Pro", "24 GB", "16.05 GB"]
    comparison = one("section", "id", "compare")
    assert not comparison.find("table")
    assert "LM Studio and Ollama" in one("a", "href", "/vs/", comparison).text()
    for removed in ("Test scores on home page", "Unknown", "15.5 GB", "outlier-first-launch", "matt@outlier.host"):
        assert removed not in HTML
    assert "with your order number within 30 days" in one("section", "id", "faq").text()
    assert "Qwen and Gemma" in HOME.find("footer")[0].text()


def test_lilac_sections_keep_small_text_readable():
    colors = dict(re.findall(r"--(\w+):\s*#([\da-f]{6});", CSS))
    assert colors["paper"] == "f6f4fc" and "background: var(--paper)" in CSS
    for section in ("#why", "#faq"):
        assert re.search(re.escape(section) + r"\s*\{\s*background: white;", CSS)

    def rgb(name):
        return dict(zip("rgb", bytes.fromhex(colors[name])))

    assert contrast(rgb("muted"), rgb("paper")) >= 4.5
    for color in ("deep", "purple", "ink"):
        assert contrast(rgb(color), rgb("lilac")) >= 4.5


def test_fragments_controls_and_footer():
    ids = [node.attrs["id"] for node in tagged("id")]
    assert len(ids) == len(set(ids))
    assert set("app demos hardware features download models pricing why compare benchmarks faq support bottom top main".split()) <= set(ids)
    for attr in ("aria-controls", "aria-labelledby", "for", "popovertarget"):
        for node in tagged(attr):
            assert set(node.attrs[attr].split()) <= set(ids), node.attrs
    for anchor in HOME.find("a"):
        link = anchor.attrs["href"]
        url = urlsplit(link)
        if url.scheme == "mailto" or url.netloc and url.netloc != "outlier.host" or url.path in ("/buy/outlier", "/dl/outlier"):
            continue
        target = ROOT / url.path.lstrip("/")
        if target.is_dir():
            target /= "index.html"
        assert target.is_file(), link
        if "#" in link:
            assert url.fragment and f'id="{url.fragment}"' in target.read_text(), link
    footer = {a.attrs["href"] for a in HOME.find("footer")[0].find("a")}
    assert set(("/vs/ /learn/ /best/ /how-to/ /macs/ /run/ /for/ /data/ /ai-assistants/ /developers/ "
                "/help/ /docs/ /about/ /download/ /pricing/ /terms.html /privacy.html /NOTICES.txt").split()) <= footer


def test_heat_pump_screenshot_has_a_plain_link_fallback():
    heat_pump = one("a", "class", "original", HOME.find("footer")[0])
    screenshot = one("div", "id", "nano-screen").find("img")[0]
    assert heat_pump.attrs["href"] == screenshot.attrs["src"]
    assert "popovertarget" not in heat_pump.attrs and not heat_pump.hidden
    assert re.search(r"@supports selector\(:popover-open\)\s*\{\s*footer a\.original\s*\{\s*display:\s*none", CSS)


def test_local_assets_and_original_loads_only():
    assert one("link", "rel", "preload").attrs["href"] == "/fonts/home-hanken-grotesk.woff2"
    # Browsers keep the style file for four hours, so its address carries the file's own number.
    number = hashlib.sha256((ROOT / "css/outlier-home.css").read_bytes()).hexdigest()[:8]
    sheets = [n.attrs["href"] for n in HOME.find("link") if n.attrs.get("rel") == "stylesheet"]
    bar = hashlib.sha256((ROOT / "css/topbar.css").read_bytes()).hexdigest()[:12]
    assert sheets == [f"/css/outlier-home.css?v={number}", f"/css/topbar.css?v={bar}"]
    assert CSS.count("font-display: swap") == CSS.count("@font-face") == 3
    scripts = [n.attrs for n in HOME.find("script") if "src" in n.attrs]
    assert [s["src"].split("?")[0] for s in scripts] == [
        "/js/offer-price.js", "/js/tap-safety.js",
        "https://stats.kerrandcompanyholdings.com/js/pa-xi1xnOwGkopAzD_lBWALO.js",
        "https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js", "/js/topbar.js", "/sale-bar.js", "/js/year-sale.js", "/js/scene.js",
        "https://kerr-lead-agent.kerrco.workers.dev/embed.js",
    ]
    assert scripts[5]["data-app"] == "outlier"
    version = hashlib.sha256((ROOT / "js/year-sale.js").read_bytes()).hexdigest()[:8]
    assert scripts[6]["src"] == f"/js/year-sale.js?v={version}"
    form, = HOME.find("form")
    assert form.attrs["action"] == "https://kerr-subscribe.kerrco.workers.dev/monthly"
    for pic in HOME.find("img"):
        assert int(pic.attrs["width"]) and int(pic.attrs["height"]) and "alt" in pic.attrs
    for node in elements(HOME):
        if node.tag == "script" or node.attrs.get("rel") == "canonical":
            continue
        for key in ("src", "poster", "srcset", "href" if node.tag == "link" else "background"):
            value = node.attrs.get(key)
            if value and not value.startswith("data:"):
                for source in value.split(","):
                    path = source.strip().split()[0]
                    assert path.startswith("/") and not path.startswith("//") and (ROOT / path[1:].split("?")[0]).is_file()
    styles = CSS + "".join(s.text(False) for s in HOME.find("style")) + "".join(n.attrs["style"] for n in tagged("style"))
    assert "@import" not in styles
    assert set(re.findall(r"""url\(['"]?([^'")]+)""", styles)) == {
        "/brand/grain.svg", "/fonts/home-hanken-grotesk.woff2", "/fonts/home-ibm-plex-mono.woff2",
        "/fonts/instrument-serif-italic-latin.woff2"}
    js = "\n".join(s.children[0] for s in HOME.find("script") if "src" not in s.attrs and "type" not in s.attrs)
    assert re.findall(r"""\.src\s*=\s*['"]([^'"]+)""", js) == [re.search(r"/js/mac-only\.js\?v=\w+", HTML)[0]]
    assert re.findall(r"fetch\(([^,]+),", js) == ["f.action"]
    assert set(re.findall(r"(?:https?:)?//([\w.-]+\.[a-z]+)", js)) == {"outlier.host"}


def test_scheduled_price_in_html_and_no_script_fallback():
    assert apply_offer.render(HTML, current(), "index.html") == HTML
    assert at_ms(END - 1).line == SALE and at_ms(END).once == "$39 once"
    for now in (END - 1, END, END + 1000):
        offer = at_ms(now)
        raw = apply_offer.render(HTML, offer, "index.html")
        page = Page(raw).root
        assert len(tagged("data-hero-sale", page)) == 4
        for section in (one("div", "class", "hero-top-cta", page),
                        one("section", "id", "pricing", page), one("section", "id", "why-pay", page), one("section", "id", "bottom", page)):
            line, = tagged("data-hero-sale", section)
            first = section.attrs.get("class") == "cta-row hero-top-cta"
            assert line.text() == (offer.once_line if first else offer.line) and line.hidden == (now >= END)
            siblings = [n for n in line.parent.children if isinstance(n, Node)]
            fallback = siblings[siblings.index(line) + 1]
            assert offer.once in fallback.text()
        label, = tagged("data-sale-offer", page)
        assert label.text() == offer.hero and label.hidden == (now >= END)
        assert tagged("data-lt-btn", page)[0].text() == "Buy Outlier Pro"
        assert offer.deal in one("meta", "name", "description", page).attrs["content"]
        assert f'"price": "{offer.price[1:]}"' in raw
        if now >= END:
            assert "$16.99" not in raw and "January 31" not in raw
    assert "[data-sale-offer], [data-hero-sale]:not([hidden]) + :is(.hero-price, .offer, .price) { display: none }" in CSS


def test_cached_page_refreshes_at_checkout_cutoff_and_after_a_press():
    # Feed the actual price writer the text nodes it selects on this page.
    writer = (ROOT / "js/offer-price.js").read_text()
    nodes = {}
    for selector in re.findall(r"all\('([^']+)'", writer):
        attrs = re.findall(r"\[(data-[\w-]+)\]", selector)
        matches = [n for n in elements(HOME) if any(key in n.attrs for key in attrs)]
        if selector.startswith("meta"):
            matches = [n for n in HOME.find("meta") if "$" in n.attrs.get("content", "")]
            matches += [n for n in HOME.find("script") if n.attrs.get("type") == "application/ld+json"]
        nodes[selector] = [
            dict(tagName=n.tag.upper(), textContent=n.text(False), hidden=n.hidden,
                 content=n.attrs.get("content"), firstChild=dict(data=n.children[0] if n.children else ""))
            for n in matches
        ]
    result = run_node(r"""
const {nodes, writer, end} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let now = end - 1, timer, delay;
const doc = {querySelectorAll: s => nodes[s], querySelector: () => null, addEventListener() {}};
for (const n of Object.values(nodes).flat()) {
  Object.defineProperty(n.firstChild, 'textContent', {get(){return this.data}, set(v){this.data=v}});
}
require('vm').runInNewContext(writer, {
  document:doc, Date:{now:()=>now}, clearTimeout(){}, addEventListener(){},
  setTimeout(f,ms){timer=f;delay=ms}
});
function state() {
  const group = key => nodes[Object.keys(nodes).find(s => s.includes(key))];
  return [group('data-hero-sale').map(n=>[n.hidden,n.textContent]),
          group('data-lt-price').map(n=>n.firstChild.data.match(/\$[\d.]+/)?.[0] ?? n.firstChild.data)];
}
const before=state();
now=end;
doc.hold=true;
timer();
const held=state();
doc.hold=false;
doc.refreshOffer();
doc.refreshOffer();
process.stdout.write(JSON.stringify([delay,before,held,state()]));
""", {"writer": writer, "end": END, "nodes": nodes})
    delay, before, held, after = result
    assert delay == 1
    assert before == held == [[[False, ", only $16.99 until January 31"]] + [[False, SALE]] * 4,
                              ["$16.99", "$16.99", "Buy Outlier Pro", "$16.99", "$16.99", "$16.99"]]
    assert after == [[[True, ""]] * 5, ["$39", "$39", "Buy Outlier Pro", "$39", "$39", "$39"]]


def test_each_action_once():
    check_slots(HTML, live_installer_url(ROOT / RECORD))
    links = [a.attrs for a in HOME.find("a")]

    def source(a):
        return parse_qs(urlsplit(a["href"]).query)["src"][0]

    buys = {"hero": "hero", "hero-card": "card", "lifetime": "pricing", "hardware": "hardware",
            "models": "models", "compare": "compare", "bottom": "final"}
    assert Counter(a.get("data-buy") for a in links if "/buy/outlier" in a["href"]) == Counter(buys.keys())
    for node in tagged("data-buy"):
        a = node.attrs
        assert source(a) == "home-" + buys[a["data-buy"]]
        assert ("data-lt-btn" in a) == (a["data-buy"] == "lifetime")
    assert Counter(source(a) for a in links if "/dl/outlier" in a["href"]) == Counter(
        "home-" + s for s in "nav top pricing hardware hardware-windows models benchmarks compare final footer".split())
    for where in (one("div", "class", "hero-top-cta"), one("section", "id", "bottom")):
        button, = tagged("data-send-mac-link", where)
        assert button.tag == "button" and "data-kc-cta" in button.attrs
        fallback, = where.find("noscript")
        assert fallback.find("a")[0].attrs["href"].startswith("mailto:?subject=")
    assert len(tagged("data-send-mac-link")) == 2
    one("button", "type", "submit", one("form", "id", "monthly-form"))
    for capture in tagged("popover"):
        actions = [b.attrs.get("popovertargetaction", "toggle") for b in HOME.find("button")
                   if b.attrs.get("popovertarget") == capture.attrs["id"]]
        assert actions == ["toggle", "hide"]


def test_completed_clicks_count_once_and_share_carries_the_referral():
    clicks = inline("document.afterOutlierClick(e,")
    share = inline("document.onOutlierSend(b,")
    links = []
    for a in HOME.find("a"):
        if "data-buy" in a.attrs or "data-job" in a.attrs or "/dl/outlier" in a.attrs["href"]:
            parent = a.parent
            while "id" not in parent.attrs:
                parent = parent.parent
            links.append(dict(a.attrs, section=parent.attrs["id"]))
    result = run_node(r"""
const {clicks,share,links} = JSON.parse(require('fs').readFileSync(0,'utf8'));
const events=[], shares=[], buttons=[{},{}], saved=[];
const document={
  querySelector:()=>null, querySelectorAll:s=>s==='[data-send-mac-link]'?buttons:[],
  onOutlierSend(b,f){if(b.send)throw Error('duplicate send');b.send=f},
  afterOutlierClick(e,f){if(!e.defaultPrevented)f()},
  addEventListener(name,f){if(name!=='click'||this.click)throw Error('duplicate click');this.click=f}
};
const context={document, URL, window:{plausible:(name,options)=>events.push([name,options?.props.placement])},
  localStorage:{setItem:k=>saved.push(k),getItem:()=>JSON.stringify({exp:Date.now()+10000,v:{ref:'a & b'}})},
  navigator:{share:async data=>shares.push(data.url)}};
require('vm').runInNewContext(clicks+'\n'+share,context);
for(const link of links){
  const a={href:link.href,hasAttribute:k=>k in link,getAttribute:k=>link[k],closest:()=>({id:link.section})};
  const target={closest:()=>a};
  document.click({target,defaultPrevented:true});
  document.click({target});
}
buttons.forEach(b=>b.send());
process.stdout.write(JSON.stringify([events,shares,saved]));
""", {"links": links, "clicks": clicks, "share": share})
    events, shares, saved = result
    assert saved == ["outlier_offer"] * 7
    expected = []
    for link in links:
        if "data-buy" in link:
            expected.append(["Buy Click", link["data-buy"]])
        elif "data-job" in link:
            expected.append(["Job Click", link["data-job"]])
        else:
            src = parse_qs(urlsplit(link["href"]).query)["src"][0][5:]
            expected.append(["Download", {"nav": "top", "top": "main", "footer": "top", "final": "bottom",
                                          "hardware-windows": "hardware"}.get(src, src)])
    assert events == expected + [["Send Mac Link", None]] * 2
    assert shares == ["https://outlier.host/?utm_source=phone-share&utm_medium=share&ref=a%20%26%20b"] * 2


def test_platform_choices_reuse_the_current_windows_release_and_keep_placement():
    exe, = tagged("data-windows-download", one("div", "id", "hardware"))
    choices = [a for a in HOME.find("a") if "win" in a.attrs.get("class", "").split()]
    assert len(choices) == 2 and all(a.attrs["href"] == "#windows-download" for a in choices)
    macs = [a.attrs["href"] for c in choices for a in c.parent.find("a") if ".dmg" in a.attrs["href"] and "data-entry" not in a.attrs]
    assert len(macs) == 2
    states = run_node(r"""
const {identify,installers,exe,macs} = JSON.parse(require('fs').readFileSync(0,'utf8'));
const vm = require('vm');
const results = [];
for(const [userAgent,platform,maxTouchPoints] of [
  ['Windows NT 10.0','Win32',5],['Macintosh','MacIntel',0],['Macintosh','MacIntel',5],
  ['iPhone','iPhone',5],['Android','Linux',5],['Linux','Linux',0]
]) {
  const choices=macs.map((href,i)=>{
    const a={href, classList:{contains:k=>k==='hero-download' && !i}, remove(){this.removed=true}};
    return {dataset:{},parentElement:{querySelector:()=>a,classList:{contains:k=>k==='hero-top-cta' && !i}},classList:new Set(),mac:a};
  });
  const document={documentElement:{dataset:{}},
    querySelector:s=>s==='#hardware a[href*=".exe"]'?{href:exe,rel:'nofollow'}:null,
    querySelectorAll:s=>s==='.installer.win'?choices:[]};
  vm.runInNewContext(identify+'\n'+installers,{navigator:{userAgent,platform,maxTouchPoints},document,URL});
  results.push([document.documentElement.dataset.device, choices.map(c=>[
    c.href, c.dataset.windowsDownload==='', !!c.mac.removed, c.classList.has('hero-download')
  ])]);
}
process.stdout.write(JSON.stringify(results));
""", {"identify": inline("let device ="), "installers": inline("choice.dataset.windowsDownload"),
      "exe": exe.attrs["href"], "macs": macs})
    assert [system for system, _ in states] == ["windows", "mac", "phone", "phone", "phone", "other"]
    for system, links in states:
        for slot, (href, marked, removed, primary) in zip(("top", "final"), links):
            if system != "phone":  # a Mac shows both downloads too (Matthew, 27 December)
                url = urlsplit(href)
                assert url.netloc == "outlier.host" and url.path == "/dl/outlier"
                assert parse_qs(url.query) == {"src": [f"home-{slot}-windows"], "to": [live_installer_url(ROOT / RECORD)]}
                assert marked and removed == (system == "windows" and slot == "final")
                assert not primary  # the first screen keeps both buttons, each with its own name
            else:
                assert not any((href, marked, removed, primary))


def test_windows_section_downloads_keep_their_own_tags():
    installer, = tagged("data-windows-download", one("div", "id", "hardware"))
    entries = [a.attrs for a in tagged("data-entry") if "installer" in a.attrs.get("class", "").split()]
    states = run_node(r"""
const {script,clicks,exe,links} = JSON.parse(require('fs').readFileSync(0,'utf8'));
const entries=links.map(attrs=>({...attrs,dataset:{},textContent:'Download for Mac',
  getAttribute(k){return this[k]},setAttribute(k,v){this[k]=v},hasAttribute(k){return k in this}}));
const events=[];
const document={documentElement:{dataset:{device:'windows'}},
  querySelector:s=>s==='#hardware a[href*=".exe"]'?{href:exe,rel:'nofollow'}:null,
  querySelectorAll:s=>s==='.actions .installer[data-entry]'?entries:[],
  addEventListener(name,f){this.click=f},afterOutlierClick(e,f){f()}};
require('vm').runInNewContext(script+'\n'+clicks,{document,URL,window:{plausible:(name,opts)=>events.push([name,opts.props.placement])}});
entries.forEach(a=>document.click({target:{closest:()=>a}}));
process.stdout.write(JSON.stringify([document.documentElement.dataset,entries,events]));
""", {"script": inline("choice.dataset.windowsDownload"), "clicks": inline("document.afterOutlierClick(e,"),
      "exe": installer.attrs["href"], "links": entries})
    device, downloads, events = states
    assert device == {"device": "windows", "windowsLive": ""}
    assert len(downloads) == 4
    for choice, source in zip(downloads, ("models", "compare", "pricing", "benchmarks")):
        assert parse_qs(urlsplit(choice["href"]).query) == {
            "src": [f"home-{source}-windows"], "to": [live_installer_url(ROOT / RECORD)]}
        assert choice["dataset"]["windowsDownload"] == ""
        assert choice["textContent"] == "Download for Windows" and choice["aria-label"].startswith("Download for Windows,")
    assert events == [["Download", source] for source in ("models", "compare", "pricing", "benchmarks")]


def test_windows_off_fragment_offers_the_windows_link():
    off = render_windows(HTML, "index.html", None)
    assert render_windows(off, "index.html", live_installer_url(ROOT / RECORD)) == HTML
    home = Page(off).root
    destination = one("div", "id", "windows-download", home)
    assert len([a for a in home.find("a") if a.attrs.get("href") == "#windows-download"]) == 2
    assert not tagged("data-windows-download", destination)
    note = one("p", "class", "windows-unavailable", destination)
    assert note.text().startswith("The Outlier download for Windows is currently unavailable.")
    link, = note.find("a")
    assert link.text() == "Send me the link"
    url = urlsplit(link.attrs["href"])
    assert (url.scheme, url.path) == ("mailto", "support@outlier.host")
    assert "Windows" in parse_qs(url.query)["body"][0]
    assert "#windows-download:target .direct-links { display: flex }" in CSS
    assert '#windows-download:target #hardware a[href*=".dmg"]' in CSS
    assert "#hardware [data-windows-download] ~ .windows-unavailable { display: none }" in CSS


def test_memory_picker_uses_the_no_script_table():
    models = one("section", "id", "models")
    picker = one("div", "id", "picker", models)
    table = one("table", "class", "memory", models)
    assert picker.hidden and not table.hidden
    radios = picker.find("input")
    assert all(r.attrs["type"] == "radio" and r.attrs["name"] == "ram" for r in radios)
    sizes = [int(r.attrs["value"]) for r in radios]
    assert sizes == [8, 16, 24, 64]
    default, = [size for size, r in zip(sizes, radios) if "checked" in r.attrs]
    rows = table.find("tbody")[0].find("tr")
    assert len(rows) == 6 and not any(row.hidden for row in rows)
    cells = [[cell.text() for cell in row.find("th") + row.find("td")] for row in rows]
    states = run_node(r"""
const {source, cells, sizes, start} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const output = {}, radio = {value: String(start)};
const picker = {
  hidden:true, querySelector:s=>({':checked':radio,output})[s],
  addEventListener(event,fn){ if (event==='change') this.change=fn }
};
const rows = cells.map(row=>({
  cells:row.map(textContent=>({textContent})),
  classList:{ toggle(name,on){ if (name==='fits') this.fit=on } }
}));
const document = {
  getElementById:id=>id==='picker' && picker,
  querySelectorAll:s=>s==='.memory tbody tr' && rows
};
require('vm').runInNewContext(source, {document});
function state() {
  return [picker.hidden, output.textContent, rows.filter(r=>r.classList.fit).map(r=>r.cells[0].textContent)];
}
const states = [state()];
for (const size of sizes) {
  radio.value = String(size);
  picker.change();
  states.push(state());
}
process.stdout.write(JSON.stringify(states));
""", {"source": inline("function showFit()"), "cells": cells, "sizes": sizes + [8], "start": default})
    names = ["Nano", "Lite", "Quick", "Core", "Vision 3.8", "Plus"]
    for state, count in zip(states, (2, 1, 2, 5, 6, 1)):
        assert state == [False, " · ".join(names[:count]), names[:count]]
    assert len(states) == 6 and default == 16


def first_read(node):
    # Count even the inactive platform controls and regular price fallbacks.
    # Only closed content, markup and alternative attribution slots are omitted.
    if not isinstance(node, Node):
        return node
    if node.tag in ("head", "style", "script", "template") or "popover" in node.attrs or node.attrs.get("aria-hidden") == "true" or "data-entry" in node.attrs:
        return ""
    if node.attrs.get("class") == "s-said":      # the words in the film, only for screen readers and search engines
        return ""
    if node.tag == "details":
        assert "open" not in node.attrs
        return node.find("summary")[0].text()
    return " ".join(first_read(child) for child in node.children)


def test_short_page_with_no_sale_strip():
    faq = one("section", "id", "faq")
    # 28 December (CEO): the answers buyers look for came back below the first screen, so 9 questions and a higher limit.
    assert len(faq.find("details")) == 9
    # 29 December (CEO): Matthew's section on what Outlier does came in, so the limit is 1,700; the footer stays open.
    count = len(first_read(HOME).split())
    assert 0 < count <= 1700, count
    # The flat look was dropped on 27 December: the page has light, layers and one switch that works.
    # 28 December (Matthew): a moving scene; it can be paused. Since 29 December it is a film of the real app over a finished picture:
    # with less motion only the picture stands there.
    assert "@media (prefers-reduced-motion: reduce) { #demos :is(video, .s-pause) { display: none } }" in CSS
    assert "prefers-reduced-motion: reduce" in (ROOT / "js/scene.js").read_text()
    assert 'class="s-pause" aria-pressed="false"' in (ROOT / "index.html").read_text()
    assert "html.outlier.kc-sale-space body { padding-top: 0 }" in HTML
    assert "html.outlier body > .kc-sale { display: none !important }" in HTML
    assert "About Outlier and the downloads" not in HOME.text()
    assert "How do the free options compare?" not in HOME.text()
    for section in ("why", "app", "models", "pricing"):
        links = one("section", "id", section).find("a")
        assert not any(a.attrs["href"].startswith(("/learn/", "/data/", "/best/", "/vs/")) for a in links)
        assert [a.attrs["data-buy"] for a in links if "data-buy" in a.attrs] == (
            ["lifetime"] if section == "pricing" else [])


def test_support_recipients_match_terms_and_help():
    # A share link starts a blank draft for the visitor. It has no support recipient.
    for path in ("index.html", "help/index.html", "pricing/index.html", "terms.html"):
        page = Page((ROOT / path).read_text())
        assert mail_recipients(page) == {"support@outlier.host"}, path
    help_page = (ROOT / "help/index.html").read_text()
    assert "matt@outlier.host" not in help_page
    article, = Page(help_page).root.find("article")
    assert "support@outlier.host" in article.text()
