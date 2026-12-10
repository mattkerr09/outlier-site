#!/usr/bin/env python3
"""Build the Mac buying guides, their catalog links, and their sitemap entries."""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from html import escape
import json
import math
from pathlib import Path
import re

from mac_pages_copy import BUYING_CHECKS, CHIP_NOTES, MAC_NOTES, RAM_NOTES, TIER_NOTES
from product_box import box, current_version, page_tag
from sitemap_lastmod_from_content import main_text, sitemap_entries

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://outlier.host"
HUB = "/macs/"
CHECKER = "/tools/can-my-mac-run-it/"
REFERENCE = "/data/mac-ram-to-model-size/"
BENCH = "/data/local-ai-benchmarks-mac-2026/"
BASELINE_CHIP = "Apple M1 Ultra"
# The Mac checker uses this capacity for the full-weight path, separately from model peak.
PLUS_FULL_RAM = 256
EXISTING_RAM = {ram: f"/will-it-run/mac-{ram}gb/" for ram in (8, 16, 24)}
# These capacities have one model each, with the same tier list and memory mode
# as another size on that Mac. The individual Mac guides cover them.
RAM_ON_MAC_GUIDE = {18, 192, 512}
AIR_PAIRS = {"m3-macbook-air-13": "m3-macbook-air-15", "m4-air-13": "m4-air-15"}
MAC_ROUTES = {
    "m3-macbook-air-13": "m3-macbook-air",
    "m3-macbook-air-15": "m3-macbook-air",
    "m4-air-13": "m4-macbook-air",
    "m4-air-15": "m4-macbook-air",
    "m4-ultra-mac-studio": "m3-ultra-mac-studio",
}
MAC_SETUP = {
    "m1-ultra-mac-studio": ("/run/run-plus-on-m1-ultra-mac-studio/", "Set up Plus on the M1 Ultra Studio"),
    "m4-air-13": ("/run/run-lite-on-m4-air-13/", "Set up Lite on the M4 Air"),
    "m4-pro-macbook-pro": ("/run/run-compact-on-m4-pro-macbook-pro/", "Set up Core on the M4 Pro MacBook Pro"),
    "m3-max-macbook-pro": ("/run/run-vision-on-m3-max-macbook-pro/", "Set up Vision on the M3 Max MacBook Pro"),
}
TIER_SETUP = {
    "lite": MAC_SETUP["m4-air-13"],
    "compact": MAC_SETUP["m4-pro-macbook-pro"],
    "vision38": MAC_SETUP["m3-max-macbook-pro"],
    "plus": ("/run/run-397b-on-64gb-mac-studio/", "How Plus runs on a 64 GB Mac Studio"),
}
SOURCES = {
    "Mac": "By Mac",
    "Tier": "By Outlier model",
    "Chip": "By Apple chip",
    "RAM": "By unified memory",
}
INDEX_LINKS = {
    "/will-it-run/": ("<h2>Limits</h2>", ("Mac", "RAM")),
    "/run/": ('<div class="cta-band">', ("Mac", "Tier", "Chip")),
    REFERENCE: ('<div class="cta">', ("Tier", "Chip", "RAM")),
}
SECTION_TITLE = "Pages by Mac, chip and RAM"
SHELL = ROOT / "will-it-run/mac-16gb/index.html"
BANDWIDTH_LINKS = re.compile(r"(?ms)^ *<!-- chip-bandwidth:start -->\n.*?^ *<!-- chip-bandwidth:end -->\n\n")


@dataclass(frozen=True)
class Mac:
    slug: str
    name: str
    chip: str
    bandwidth: str
    ram: tuple[int, ...]
    year: str
    sold_new: bool
    cooling: str
    chassis: str

    @property
    def path(self):
        return f"{HUB}{MAC_ROUTES.get(self.slug, self.slug)}/"


@dataclass(frozen=True)
class Tier:
    key: str
    name: str
    model: str
    minimum: int
    peak: str
    disk: str
    speed: str
    measured_date: str

    @property
    def path(self):
        return f"{HUB}outlier-{self.name.removeprefix('Outlier ').lower().replace(' ', '-').replace('.', '-')}/"

    @property
    def floor(self):
        return max(self.minimum, math.ceil(float(self.peak)))

    @property
    def short_name(self):
        return self.name.removeprefix("Outlier ")


@dataclass(frozen=True)
class Page:
    series: str
    path: str
    title: str
    description: str
    label: str
    lead: str
    body: str


def rows(name):
    with (ROOT / "seo" / "_data" / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def measurement_date(source):
    first = re.search(r"measured (\d{4}-\d{2}-\d{2})", source)
    if first:
        return first[1]
    if source == "FINAL_LAUNCH_NUMBERS.md":
        # Lite and Core point to this round without a date in models.csv.
        # Read the published receipt for that exact source instead of assuming a date.
        receipts = (ROOT / BENCH.strip("/") / "index.html").read_text(encoding="utf-8")
        return re.search(r"FINAL_LAUNCH_NUMBERS\.md</code>\. The M1 Ultra Mac tok/s bench ran (\d{4}-\d{2}-\d{2})", receipts)[1]
    raise ValueError(f"Missing date for M1 Ultra source: {source}")


def catalogs():
    macs = [Mac(r["slug"], r["name"], r["chip"], r["memory_bandwidth_gbs"],
                tuple(int(value) for value in r["unified_ram_gb"].split("|")),
                r["year"], r["sold_new"] == "yes", r["cooling"], r["chassis"])
            for r in rows("macs.csv")]
    tiers = [Tier(r["tier_id"], r["display_name"], r["base_model"], int(r["min_ram_gb"]),
                  r["ram_peak_gb"], r["disk_gb"], r["m1_ultra_toks"], measurement_date(r["source"]))
             for r in rows("models.csv")]
    return macs, tiers


def join(items):
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def gb(values):
    return join(f"{value} GB" for value in values)


def bandwidth(value):
    return value.replace("-", " to ") + " GB/s"


def bw_range(value):
    bounds = [float(part) for part in value.split("-")]
    return bounds[0], bounds[-1]


def a(path, label):
    return f'<a href="{escape(path)}">{escape(label)}</a>'


def p(text):
    return f"  <p>{escape(text)}</p>\n"


def h(text):
    return f"  <h2>{escape(text)}</h2>\n"


def table(caption, headings, records):
    cols = "".join(f'<th scope="col">{escape(value)}</th>' for value in headings)
    body = "\n".join(
        f'    <tr data-source-row><th scope="row">{label}</th>'
        + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
        for label, *cells in records
    )
    return (f'  <div class="table-scroll" role="region" aria-label="{escape(caption)}" tabindex="0">\n'
            f"    <table><caption>{escape(caption)}</caption>\n"
            f"    <thead><tr>{cols}</tr></thead>\n    <tbody>\n{body}\n    </tbody></table>\n  </div>\n")


def related(links):
    return h("Keep comparing") + "  <ul>\n" + "".join(
        f"    <li>{a(path, label)}</li>\n" for path, label in dict(links).items()
    ) + "  </ul>\n"


def speed(mac, tier, baseline):
    if mac.chip == BASELINE_CHIP:
        return f"Measured on M1 Ultra, {tier.measured_date}: {tier.speed} tokens/s"
    lo, hi = bw_range(mac.bandwidth)
    # Same one-decimal projection as build_mac_checker.py.
    rates = [round(float(tier.speed) * bound / baseline, 1) for bound in (lo, hi)]
    value = f"{rates[0]:g}" if rates[0] == rates[1] else f"{rates[0]:g} to {rates[1]:g}"
    return f"Bandwidth estimate: {value} tokens/s"


def estimate_source(mac, tier, baseline):
    if mac.chip == BASELINE_CHIP:
        return a(BENCH, "Outlier M1 Ultra runs")
    return (f"M1 Ultra run, {tier.measured_date}. "
            f"Scaled by {bandwidth(mac.bandwidth)} ÷ {baseline:g} GB/s.")


def fit(tier, ram):
    if ram < tier.floor:
        return "Below memory floor"
    result = "At memory floor" if ram == tier.floor else "Runs"
    if tier.key == "plus":
        result += ", SSD streaming" if ram < PLUS_FULL_RAM else ", weights fit in RAM"
    return result


def tiers_at(tiers, ram):
    return join(tier.short_name for tier in tiers if ram >= tier.floor)


def fit_explanation():
    return p("The floor is the larger of the catalog minimum and the reported peak, rounded up to a whole GB. "
             "At the floor, expect little room for other apps. Peak memory describes one run. A longer chat "
             "or other apps can raise the memory your Mac needs. Keep the download size separate. "
             "It tells you what to clear on disk before the model can even start.")


def chip_path(chip):
    return f"{HUB}chip-{chip.removeprefix('Apple ').lower().replace(' ', '-')}/"


def hardware_rows(macs, tiers):
    return [
        (a(mac.path, mac.name), escape(mac.chip), gb(mac.ram), bandwidth(mac.bandwidth),
         mac.year, "Sold new" if mac.sold_new else "Older listing",
         f"{mac.cooling.title()} cooling" if mac.cooling == "active" else "Fanless",
         tiers_at(tiers, max(mac.ram)), "Apple specifications in the Mac catalog")
        for mac in macs
    ]


def mac_page(mac, all_macs, tiers, baseline, chip_pages):
    pair = next((other for other in all_macs if other.slug == AIR_PAIRS.get(mac.slug)), None)
    name = f"MacBook Air {mac.chip.split()[-1]}" if pair else mac.name
    label = f"{name}, both screen sizes" if pair else name
    below = [tier for tier in tiers if tier.floor > max(mac.ram)]
    lead = (
        f"Yes, the {name} runs local AI. In Outlier's catalog, {gb(mac.ram[:1])} can start "
        f"{tiers_at(tiers, mac.ram[0])}, and {gb(mac.ram[-1:])} can start {tiers_at(tiers, mac.ram[-1])}."
    )
    details = MAC_NOTES[mac.slug]
    mac_data = (
        f"Apple specifications in our Mac catalog list the {mac.year} {label} with {mac.chip}, "
        f"{gb(mac.ram)} of unified memory and {bandwidth(mac.bandwidth)} of memory bandwidth. "
        + ("The catalog lists it as sold new." if mac.sold_new else
           "The catalog marks it as an older model. Check the exact configuration on a used listing.")
    )
    comparison = sorted(
        (other for other in all_macs if other.path != mac.path),
        key=lambda other: (other.chassis != mac.chassis, other.chip != mac.chip,
                           other.chip.split()[1] != mac.chip.split()[1], abs(max(other.ram) - max(mac.ram))),
    )
    guide_rows = []
    for tier in tiers:
        options = [value for value in mac.ram if value >= tier.floor]
        lower = "See options at left"
        if not options:
            other = next(other for other in comparison if max(other.ram) >= tier.floor)
            first = next(value for value in other.ram if value >= tier.floor)
            lower = f'{a(other.path, other.name)}, {first} GB'
        guide_rows.append((
            a(tier.path, tier.name), f"{tier.minimum} GB min. {tier.peak} GB peak.",
            *(fit(tier, ram) for ram in mac.ram), lower, "Apple specs + Outlier catalog"
        ))
    rates = [
        (a(tier.path, tier.name), f"{tier.disk} GB, catalog",
         speed(mac, tier, baseline) if tier not in below else "No supported configuration")
        for tier in tiers
    ]
    notes = (
        "Speed means how fast a model writes after it starts answering. The figures for this chip are Outlier's M1 "
        "Ultra measurements. Each row gives its run date. They do not compare memory options or time the wait before "
        "the first word."
        if mac.chip == BASELINE_CHIP else
        f"The estimates are the M1 Ultra measurements scaled by memory bandwidth. For the {name}, "
        f"multiply each M1 Ultra rate by {bandwidth(mac.bandwidth)} ÷ {baseline:g} GB/s. "
        "This estimates writing speed once an answer starts."
    )
    if max(mac.ram) >= next(tier.floor for tier in tiers if tier.key == "plus"):
        notes += " For Plus, this method leaves out the effect of SSD streaming or keeping all the weights in memory."
    links = [
        (HUB, SECTION_TITLE),
        (comparison[0].path, f"Compare with {comparison[0].name}"),
        (comparison[1].path, f"Compare with {comparison[1].name}"),
        (ram_path(mac.ram[-1]), f"Compare other options at {mac.ram[-1]} GB"),
        (CHECKER, "Try another Mac in the checker"),
    ]
    if mac.chip in chip_pages:
        links.insert(1, (chip_path(mac.chip), f"See the {mac.chip} chip comparison"))
    if mac.slug in MAC_SETUP:
        links.insert(1, MAC_SETUP[mac.slug])
    buying_check = BUYING_CHECKS.get(mac.slug)
    body = (
        h(f"Which {name} should you look for?") + p(mac_data) + p(details[0])
        + table(f"Outlier tiers on {label}", ["Outlier tier", "Catalog memory",
                *(f"{ram} GB" for ram in mac.ram), "What to look for", "Source"], guide_rows)
        + p(f"Fit uses the larger of the catalog minimum and the rounded-up peak. "
            f"At the floor on the {name}, try shorter prompts to leave room for other apps.") + p(details[1])
        + h("How fast it writes") + p(notes)
        + table(f"Download and writing speed for {name}", ["Outlier tier", "Download", "Writing speed"], rates)
        + f'  <p>Read the {a(BENCH, "M1 Ultra measurements")} behind the writing rates.</p>\n'
        + (h("Before you buy") + p(buying_check) if buying_check else "")
        + related(links)
    )
    article = "an" if name.startswith("iMac") else "a"
    return Page("Mac", mac.path, f"Can {article} {name} run local AI?",
                f"Check which Outlier tiers fit a {name} with {gb(mac.ram)} of memory. See what to buy and how fast each tier may write.",
                label, lead, body)


def tier_page(tier, macs, tiers, baseline):
    supported = [mac for mac in macs if max(mac.ram) >= tier.floor]
    first_config = min(ram for mac in supported for ram in mac.ram if ram >= tier.floor)
    lead = (
        f"{tier.name} needs at least {tier.minimum} GB of unified memory, according to Outlier's tier catalog. "
        f"The smallest qualifying configurations in the Mac catalog have {first_config} GB."
    )
    examples = []
    for mac in macs:
        below = [ram for ram in mac.ram if ram < tier.floor]
        exact = [ram for ram in mac.ram if ram == tier.floor]
        above = [ram for ram in mac.ram if ram > tier.floor]
        evidence = f"Apple specs + {tier.short_name} floor"
        if tier.key == "plus":
            full = [ram for ram in above if ram >= PLUS_FULL_RAM]
            above = [ram for ram in above if ram < PLUS_FULL_RAM]
            extra = [gb(full) or "None"]
        else:
            extra = []
        examples.append((a(mac.path, mac.name), gb(below) or "None", gb(exact) or "None",
                         gb(above) or "None", *extra, evidence))
    speed_note = speed(next(mac for mac in macs if mac.chip == BASELINE_CHIP), tier, baseline)
    other = next(other for other in tiers if other.key == {
        "nano": "lite", "lite": "nano", "quick": "lite", "compact": "vision38",
        "vision38": "compact", "plus": "compact",
    }[tier.key])
    links = [
        (HUB, SECTION_TITLE),
        (other.path, f"Compare memory for {other.name}"),
        (ram_path(first_config), f"See other tiers at {first_config} GB"),
        (BENCH, "Read the M1 Ultra bench results"),
        (CHECKER, "Check an exact Mac and memory amount"),
    ]
    if tier.key in TIER_SETUP:
        links.insert(1, TIER_SETUP[tier.key])
    cols = ["Mac", "Below the floor", "At the floor", "Above the floor"]
    if tier.key == "plus":
        cols[2:4] = ["At the floor, SSD", "Above the floor, SSD"]
        cols.append("Weights in memory")
    notes = TIER_NOTES[tier.key]
    body = (
        h(f"Before you download {tier.short_name}") + p(notes[0])
        + p(f"The tier catalog lists {tier.model} as the base model. Its reported peak is {tier.peak} GB "
            f"of memory and its download is {tier.disk} GB. {speed_note}.")
        + h("Check the memory on the listing")
        + fit_explanation()
        + table(f"Qualifying memory options for {tier.name}", [*cols, "Sources"], examples)
        + h("If your Mac has too little room") + p(notes[1]) + related(links)
    )
    return Page("Tier", tier.path, f"Which Macs can run {tier.name}?",
                f"See which Mac models and memory options reach the {tier.minimum} GB floor for {tier.name}, with disk size and an M1 Ultra speed measurement.",
                tier.name, lead, body)


def chip_page(chip, macs, tiers, baseline):
    ram = sorted({value for mac in macs for value in mac.ram})
    high = max(macs, key=lambda mac: max(mac.ram))
    short = chip.removeprefix("Apple ")
    lead = (
        f"{short} Macs run local AI, with {tiers_at(tiers, ram[0])} available at {ram[0]} GB in Outlier's catalog. "
        f"At {ram[-1]} GB, the supported tiers are {tiers_at(tiers, ram[-1])}."
    )
    variants = [
        (f"{value} GB", join(mac.name for mac in macs if value in mac.ram),
         tiers_at(tiers, value), join(tier.short_name for tier in tiers if tier.floor == value) or "None",
         "Apple memory options checked against Outlier tier floors")
        for value in ram
    ]
    rates = [
        (a(tier.path, tier.name), f"{tier.disk} GB in the Outlier catalog",
         speed(high, tier, baseline), estimate_source(high, tier, baseline))
        for tier in tiers if tier.floor <= max(ram)
    ]
    notes = CHIP_NOTES[chip]
    body = (
        h(f"Which Macs have the {short} chip?") + p(notes[0])
        + table(f"Macs with {short}", ["Mac", "Chip", "Memory options", "Bandwidth", "Model year",
                "Listing status", "Cooling", "Tiers at top memory", "Source"], hardware_rows(macs, tiers))
        + h("Start with the memory choice") + p(notes[1])
        + table(f"Outlier model choices on {short}", ["Unified memory", "Macs with this option",
                "Tiers that can start", "Tiers right on the floor", "Method"], variants)
        + h("What the bandwidth tells you")
        + p(f"Apple's Mac specifications give this group {bandwidth(high.bandwidth)}. The speed estimate is the "
            f"M1 Ultra measurement scaled by that bandwidth against the M1 Ultra's {baseline:g} GB/s. "
            "It shows how fast the model writes once an answer starts. The table leaves out differences "
            "due to cooling, storage or what else your Mac is doing.")
        + table(f"Projected writing rates on {short}", ["Model", "Download", "Writing speed", "Evidence"], rates)
        + related([(HUB, SECTION_TITLE), (CHECKER, "Check your Mac"),
                   (ram_path(ram[-1]), f"Compare Macs at {ram[-1]} GB"),
                   *((mac.path, mac.name) for mac in macs)])
    )
    return Page("Chip", chip_path(chip), f"Local AI on {short} Macs",
                f"Compare the {short} Macs, which Outlier models fit at each memory size, and writing speeds estimated from Apple's memory bandwidth.",
                f"{short} Macs", lead, body)


def ram_path(ram):
    if ram in EXISTING_RAM:
        return EXISTING_RAM[ram]
    if ram in RAM_ON_MAC_GUIDE:
        return {
            18: f"{HUB}m3-pro-macbook-pro/",
            192: f"{HUB}m2-ultra-mac-studio/",
            512: f"{HUB}m3-ultra-mac-studio/",
        }[ram]
    return f"{HUB}ram-{ram}gb/"


def ram_page(ram, macs, tiers, baseline):
    here = [mac for mac in macs if ram in mac.ram]
    above = [tier for tier in tiers if ram < tier.floor]
    all_sizes = sorted({value for mac in macs for value in mac.ram})
    next_ram = next((size for size in all_sizes if size > ram), None)
    prior = max(size for size in all_sizes if size < ram)
    extra = f"{join(tier.short_name for tier in above)} needs more memory." if above else (
        "Plus holds its weights in memory at this capacity." if ram >= PLUS_FULL_RAM else
        "Plus still streams experts from disk at this capacity."
    )
    lead = f"A {ram} GB Mac can start {tiers_at(tiers, ram)} under Outlier's catalog rules. {extra}"
    by_tier = []
    for tier in tiers:
        margin = ram - tier.floor
        check = f"{margin} GB above the floor" if margin >= 0 else f"{-margin} GB below the floor"
        by_tier.append((a(tier.path, tier.name), fit(tier, ram), f"{tier.minimum} GB", f"{tier.peak} GB", check,
                        f"{tier.disk} GB", "Outlier catalog. Memory minus the larger of minimum and rounded peak."))
    by_mac = []
    nano = tiers[0]
    for mac in here:
        next_on_mac = next((value for value in mac.ram if value > ram), None)
        by_mac.append((a(mac.path, mac.name), escape(mac.chip), bandwidth(mac.bandwidth),
                       speed(mac, nano, baseline), f"{next_on_mac} GB" if next_on_mac else "None listed",
                       "Apple Mac catalog. " + estimate_source(mac, nano, baseline)))
    notes = RAM_NOTES[ram]
    body = (
        h(f"What {ram} GB gives you") + p(notes[0])
        + table(f"Outlier tiers at {ram} GB of unified memory", ["Outlier tier", "Fit", "Minimum", "Reported peak",
                "Memory above or below floor", "Download", "Source and calculation"], by_tier)
        + p("The room shown is the difference from the model floor. It is not a measurement of free memory with "
            "your apps open. Compare against the disk column separately. A machine can pass the memory check "
            "and still lack space to keep the download.")
        + h(f"Which Macs came with {ram} GB?") + p(notes[1])
        + table(f"Mac configurations at {ram} GB", ["Mac", "Chip", "Memory bandwidth", f"{nano.short_name} writing speed",
                "Next memory option on this Mac", "Sources"], by_mac)
        + p("The Nano rate is an example of what changes when you keep the memory amount and switch chips. "
            "Measured means one M1 Ultra run. An estimate scales the M1 Ultra measurement by memory bandwidth. "
            "Open a Mac's guide for the other tiers and the full list of memory options.")
        + related([(HUB, SECTION_TITLE), (REFERENCE, "Read the Mac memory reference"),
                   (ram_path(prior), f"Compare {prior} GB"),
                   *(([(ram_path(next_ram), f"Compare {next_ram} GB")] if next_ram else [])),
                   *((mac.path, mac.name) for mac in here)])
    )
    return Page("RAM", ram_path(ram), f"What local AI runs in {ram} GB on a Mac?",
                f"See which Outlier models fit in {ram} GB of unified memory, which Macs offer that amount, and what the next memory step gets you.",
                f"{ram} GB of unified memory", lead, body)


def groups(pages):
    return {series: [page for page in pages if page.series == series] for series in SOURCES}


def hub_page(pages, single_chip, mac_pages):
    body = (
        h("Start with what you know about your Mac")
        + p("If you already own the Mac, open About This Mac to find the chip and memory. Search for the Mac's name "
            "below to see its memory choices and estimated writing speeds. If you are shopping, start with the tier "
            "you want. Its table shows which configurations reach the floor.")
        + p("Memory tells you which tiers you can start. Memory bandwidth helps estimate how fast they write. "
            "The Mac guides use Apple's specs and Outlier's catalog. Speed is measured on the M1 Ultra and "
            "estimated from bandwidth on the other Macs. Use the disk size separately when planning a download.")
    )
    for series, entries in groups(pages).items():
        body += h(SOURCES[series]) + "  <ul>\n"
        for page in entries:
            body += f"    <li>{a(page.path, page.label)}. {escape(page.lead)}</li>\n"
        if series == "Chip":
            for mac in single_chip:
                body += (f"    <li>{a(mac.path, mac.chip.removeprefix('Apple '))}. "
                         f"See {escape(mac_pages[mac.path].label)} for this chip's available configurations.</li>\n")
        if series == "RAM":
            for ram, path in EXISTING_RAM.items():
                body += f"    <li>{a(path, f'{ram} GB of unified memory')}. Open models that fit and speeds by chip.</li>\n"
        body += "  </ul>\n"
    body += related([(CHECKER, "Use the Mac checker"), ("/run/", "Run a model on your Mac"),
                     (REFERENCE, "Read the memory reference"), ("/will-it-run/", "Ask Will It Run about a model")])
    return Page("Hub", HUB, "Which Macs can run local AI?",
                "Find an Outlier guide by Mac, chip, memory or model. See what fits, what to look for in a listing, and how writing speed is estimated.",
                SECTION_TITLE,
                "Every Mac in this catalog can run local AI with at least one Outlier model. "
                "Look up your Mac and memory below to see what fits and how fast it may write.", body)


def plan():
    macs, tiers = catalogs()
    baseline_mac = next(mac for mac in macs if mac.chip == BASELINE_CHIP)
    baseline = bw_range(baseline_mac.bandwidth)[0]
    chips = Counter(mac.chip for mac in macs)
    chip_pages = {chip for chip, count in chips.items() if count > 1}
    # Only combine two machines while their fit and projection inputs agree.
    by_slug = {mac.slug: mac for mac in macs}
    for parent, child in AIR_PAIRS.items():
        a_mac, b_mac = by_slug[parent], by_slug[child]
        assert (a_mac.chip, a_mac.ram, a_mac.bandwidth, a_mac.year, a_mac.sold_new, a_mac.cooling) == (
            b_mac.chip, b_mac.ram, b_mac.bandwidth, b_mac.year, b_mac.sold_new, b_mac.cooling
        ), f"Review separate Air guides for {parent} and {child}"
    sizes = sorted({ram for mac in macs for ram in mac.ram})
    pages = [mac_page(mac, macs, tiers, baseline, chip_pages)
             for mac in macs if mac.slug not in AIR_PAIRS.values()]
    mac_pages = {page.path: page for page in pages}
    pages.extend(tier_page(tier, macs, tiers, baseline) for tier in tiers)
    pages.extend(chip_page(chip, [mac for mac in macs if mac.chip == chip], tiers, baseline)
                 for chip in chips if chip in chip_pages)
    pages.extend(ram_page(ram, macs, tiers, baseline)
                 for ram in sizes if ram not in EXISTING_RAM and ram not in RAM_ON_MAC_GUIDE)
    return [hub_page(pages, [mac for mac in macs if chips[mac.chip] == 1], mac_pages), *pages]


def local_path(route):
    path = ROOT / route.lstrip("/")
    return path / "index.html" if route.endswith("/") else path


def jsonld(data):
    return f'  <script type="application/ld+json">\n  {json.dumps(data)}\n  </script>\n'


def render(page, day, version):
    source = SHELL.read_text(encoding="utf-8")
    head, sale_tag = source.split("</head>", 1)[0].rstrip().rsplit("\n", 1)
    head += "\n"
    head = re.sub(r"<title>.*?</title>", f"<title>{escape(page.title)}</title>", head)
    head = re.sub(r'(<meta name="description" content=").*?(">)',
                  lambda match: match[1] + escape(page.description) + match[2], head)
    url = HOST + page.path
    head = head.replace(HOST + "/will-it-run/mac-16gb/", url)
    head += f'  <meta name="last-modified" content="{day}">\n'
    head += jsonld({
        "@context": "https://schema.org",
        "@type": "CollectionPage" if page.series == "Hub" else "Article",
        "headline": page.title, "description": page.description, "url": url,
        "author": {"@type": "Organization", "name": "Outlier"},
        "datePublished": day, "dateModified": day,
    })
    if page.path != HUB:
        head += jsonld({
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Outlier", "item": HOST + "/"},
                {"@type": "ListItem", "position": 2, "name": SECTION_TITLE, "item": HOST + HUB},
                {"@type": "ListItem", "position": 3, "name": page.label, "item": url},
            ],
        })
    header = re.search(r"<header>.*?</header>", source, re.S)[0]
    footer = re.search(r"<footer>.*?</footer>", source, re.S)[0]
    date_label = datetime.fromisoformat(day).strftime("%-d %B %Y")
    tag = page_tag(local_path(page.path).relative_to(ROOT).as_posix())
    offer = box(tag, "answer", version, src=f"{tag}-box")
    screenshot = (
        '  <div class="quick-answer">\n'
        '    <img src="/shots/outlier-pick-model.webp" alt="The model picker in the Outlier app" '
        'width="520" height="325" loading="lazy" style="max-width:100%;height:auto;">\n'
        '    <p>The model picker in Outlier. Choose a model after checking what fits your Mac.</p>\n'
        '  </div>\n'
    )
    return (
        f"{head}{sale_tag}\n</head>\n<body>\n{header}\n<article><div class=\"wrap\">\n"
        f"  <h1>{escape(page.title)}</h1>\n"
        f'  <p class="byline">Outlier · Figures as of <time datetime="{day}">{date_label}</time></p>\n'
        f'  <div class="quick-answer" id="answer">\n    <span class="qa-label">Quick answer</span>\n'
        f"    <p>{escape(page.lead)}</p>\n  </div>\n{offer}{screenshot}"
        f'{page.body}</div></article>\n{footer}\n<script src="/js/mac-only.js?v=20261123" defer></script>\n</body>\n</html>\n'
    )


def render_revision(page, today, version, old):
    current = render(page, today, version)
    if old is None:
        return current
    published = re.search(r'"datePublished": "(\d{4}-\d{2}-\d{2})"', old)
    if published is None:
        raise ValueError(f"Refusing to overwrite a page without a publication date: {page.path}")
    modified = today
    if main_text(old) == main_text(current):
        modified = re.search(r'"dateModified": "(\d{4}-\d{2}-\d{2})"', old)[1]
        if modified != today:
            current = render(page, modified, version)
    return current.replace(f'"datePublished": "{modified}"', published[0], 1)


def bandwidth_anchor(route):
    heading = "By unified memory" if route == HUB else "Keep comparing"
    return h(heading)


def update_index(page, raw, pages, day):
    marker, series = INDEX_LINKS[page]
    indent = "    "
    block = (
        f'{indent}<!-- mac-pages:start -->\n'
        f'{indent}<h2>{SECTION_TITLE}</h2>\n'
        f'{indent}<p>Open the {a(HUB, "Mac guides")} to see which Outlier models fit and how fast they may write.</p>\n'
        + "".join(
            f'{indent}<details><summary>{SOURCES[series_name]}</summary><p>\n{indent}  '
            + f"\n{indent}  ".join(a(item.path, item.label) + (" ·" if i < len(entries) - 1 else "")
                                      for i, item in enumerate(entries))
            + f"\n{indent}</p></details>\n"
            for series_name, entries in groups(pages).items() if series_name in series
        )
        + f'{indent}<!-- mac-pages:end -->\n'
    )
    pattern = r"(?ms)^    <!-- mac-pages:start -->.*?^    <!-- mac-pages:end -->\n"
    if re.search(pattern, raw):
        new = re.sub(pattern, lambda _: block, raw)
    else:
        # Both prose indexes start their next block on an indented line.
        # /run/ places the link block in the card section's wrapper.
        anchor = "    " + marker
        if page == "/run/":
            anchor = "  </div>\n</section>\n\n<div class=\"wrap\">"
        if raw.count(anchor) != 1:
            raise ValueError(f"Expected one section marker in {page}")
        new = raw.replace(anchor, "\n" + block + "\n" + anchor, 1)
    if main_text(raw) == main_text(new):
        return new
    new = re.sub(r'(<meta name="last-modified" content=")[^"]+', rf'\g<1>{day}', new)
    if re.search(r'"dateModified"\s*:', new):
        new = re.sub(r'("dateModified"\s*:\s*")[^"]+', rf'\g<1>{day}', new, count=1)
    else:
        new = new.replace('"@type":"CollectionPage",',
                          f'"@type":"CollectionPage","dateModified":"{day}",', 1)
    if "Last updated " in new:
        new = re.sub(r"(Last updated )\d{4}-\d{2}-\d{2}", rf"\g<1>{day}", new, count=1)
    else:
        new = new.replace("</h1>\n", f"</h1>\n    <p>Last updated {day}</p>\n", 1)
    return new


def update_sitemap(raw, pages, day):
    registered = sitemap_entries(raw)
    additions = [
        f"  <url>\n    <loc>{HOST}{page.path}</loc>\n    <lastmod>{day}</lastmod>\n  </url>\n"
        for page in pages if HOST + page.path not in registered
    ]
    return raw.replace("</urlset>", "".join(additions) + "</urlset>", 1)


def update_llms(raw, pages):
    section = f"## {SECTION_TITLE}\n" + "".join(
        f"- [{page.label}]({HOST}{page.path})\n" for page in pages
    )
    pattern = rf"(?ms)^## {SECTION_TITLE}\n.*?(?=\n#{{2,3}} |\Z)"
    if re.search(pattern, raw):
        return re.sub(pattern, lambda _: section, raw)
    return raw.replace("## More guides\n", section + "\n## More guides\n", 1)


def build():
    pages = plan()
    today = datetime.now(timezone.utc).date().isoformat()
    version = current_version()
    sitemap = ROOT / "sitemap.xml"
    llms = ROOT / "llms.txt"
    original_map = sitemap.read_text(encoding="utf-8")
    output = {
        sitemap: update_sitemap(original_map, pages, today),
        llms: update_llms(llms.read_text(encoding="utf-8"), pages),
    }
    for index in INDEX_LINKS:
        path = local_path(index)
        output[path] = update_index(index, path.read_text(encoding="utf-8"), pages, today)
    for page in pages:
        path = local_path(page.path)
        old = path.read_text(encoding="utf-8") if path.exists() else None
        if old is not None and (block := BANDWIDTH_LINKS.search(old)):
            anchor = bandwidth_anchor(page.path)
            page = replace(page, body=page.body.replace(anchor, block[0] + anchor, 1))
        output[path] = render_revision(page, today, version, old)
    changed = 0
    for path, content in output.items():
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        changed += 1
    counts = Counter(page.series for page in pages)
    print(f"{len(pages)} guides: " + ", ".join(f"{series} {counts[series]}" for series in (*SOURCES, "Hub")))
    print(f"Sitemap: {len(sitemap_entries(original_map))} to {len(sitemap_entries(output[sitemap]))} URLs. "
          f"{changed} files written.")


if __name__ == "__main__":
    build()
