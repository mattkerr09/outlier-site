#!/usr/bin/env python3
"""Build the per-chip memory bandwidth guides and their catalog links."""
from collections import defaultdict
from datetime import datetime, timezone
import re

from build_mac_checker import PLUS_FULL_RAM, WORKING_SET_GB
from build_mac_pages import (
    BANDWIDTH_LINKS, BASELINE_CHIP, BENCH, CHECKER, HOST, HUB, INDEX_LINKS, ROOT, SECTION_TITLE,
    Page, a, bandwidth, bandwidth_anchor, bw_range, catalogs, chip_path,
    fit_label, gb, h, join, local_path, p, related, render_revision, speed, table, update_sitemap,
)
from chip_bandwidth_copy import METHOD_NOTES, NOTES, READING_NOTES
from product_box import current_version
from sitemap_lastmod_from_content import main_text, sitemap_entries

TITLE = "Memory bandwidth by chip"
COMPARISON = "/vs/m1-vs-m4-for-local-ai/"
VARIANTS = ("", "Pro", "Max", "Ultra")


def generation(chip):
    return chip.split()[0]


def variant(chip):
    return chip.partition(" ")[2]


def chip_order(chip):
    return int(generation(chip)[1:]), VARIANTS.index(variant(chip))


def guide_path(chip):
    return f"{HUB}{chip.lower().replace(' ', '-')}-memory-bandwidth/"


def comparisons(chip, groups):
    family = [other for other in groups if generation(other) == generation(chip)]
    index = family.index(chip)
    older, grade = chip_order(chip)
    peers = [(other, "Same family") for other in family[max(0, index - 1):index + 2] if other != chip]
    if older > 1:
        previous = f"M{older - 1} {VARIANTS[grade]}".rstrip()
        if previous in groups:
            peers.append((previous, "Previous generation"))
    else:
        following = f"M2 {VARIANTS[grade]}".rstrip()
        if following in groups:
            peers.append((following, "Next generation"))
    return [
        (a(guide_path(other), other), bandwidth(groups[other][0].bandwidth), relation)
        for other, relation in peers
    ]


def rate_rows(mac, tiers, baseline, capacities):
    for tier in tiers:
        if tier.status(capacities[-1]) == "no":
            rate = "No supported configuration"
            evidence = "None"
        else:
            rate = speed(mac, tier, baseline)
            evidence = a(BENCH, tier.measured_date)
        labels = []
        for ram in capacities:
            fit = tier.fit(ram)
            memory = fit.memory if tier.key == "plus" or fit.memory == "ssd" else None
            labels.append(fit_label(fit.status, memory).replace("\n", "<br>"))
        yield a(tier.path, tier.name), f"{tier.floor} GB", rate, evidence, *labels


def bandwidth_page(chip, macs, groups, tiers, baseline):
    answer, comparison, use = NOTES[chip]
    question, first, second = READING_NOTES[chip]
    mac = macs[0]
    capacities = sorted({ram for item in macs for ram in item.ram})
    measured = mac.chip == BASELINE_CHIP
    value = bandwidth(mac.bandwidth)
    title = f"{chip} memory bandwidth and local AI speed"
    description = (
        f"{chip} memory bandwidth in our Mac catalog is {value}. Compare RAM options, nearby chips, "
        f"and {'measured' if measured else 'estimated'} Outlier writing speeds."
    )
    lead = f"Outlier's Mac catalog puts {chip} memory bandwidth at {value}. {answer}"
    if measured:
        method = (
            "Tokens are the small pieces of text a model writes. The rates here count the tokens written "
            "each second after the answer starts. Time spent reading a prompt comes before that."
        )
    else:
        method = (
            f"Each estimate scales the linked M1 Ultra test by the ratio of {value} to {baseline:g} GB/s. "
            "It applies once the model starts writing."
        )
    fit = (f"For models that run in RAM, the fit check allows {WORKING_SET_GB:g} GB beyond the download size. "
           "Swap means some of the work spills onto the SSD.")
    method_text = p(method) + p(fit)
    if chip in METHOD_NOTES:
        method_text = p(METHOD_NOTES[chip].format(bandwidth=value, baseline=baseline, working_set=WORKING_SET_GB))
    family = generation(chip)
    links = [
        (chip_path(f"Apple {family}"), f"Local AI on {family} Macs"),
        (HUB, SECTION_TITLE),
        (CHECKER, "Check the RAM in your Mac"),
        (BENCH, "Read the M1 Ultra benchmark notes"),
    ]
    if chip == "M4 Pro":
        links.insert(0, (chip_path(mac.chip), "Local AI on M4 Pro Macs"))
    if chip == "M1":
        links.append((COMPARISON, "How the base M1 bandwidth was estimated"))
    plus = next(tier for tier in tiers if tier.key == "plus")
    if plus.status(capacities[-1]) != "no":
        storage = p(f"Plus runs from the SSD on supported Macs below {PLUS_FULL_RAM} GB. "
                    "That can change the writing speed.")
    else:
        storage = ""
    body = (
        h(f"Where {chip} sits in the lineup")
        + p(comparison)
        + table("Bandwidth figures from the Outlier Mac catalog", ["Chip", "Bandwidth", "Compared with " + chip],
                comparisons(chip, groups))
        + h(f"Macs with {chip} and their RAM options")
        + p(use)
        + table("Unified memory options in the Outlier Mac catalog", ["Mac guide", "Memory options"],
                [(a(item.path, item.name), gb(item.ram)) for item in macs])
        + h(f"Outlier writing speeds on {chip}")
        + method_text + storage
        + table("Writing speeds by Outlier model", ["Outlier model", "Catalog minimum", "Writing speed",
                "M1 Ultra test date", *(f"{ram} GB" for ram in capacities)], rate_rows(mac, tiers, baseline, capacities))
        + h(question) + p(first) + p(second)
        + related(links)
    )
    return Page("Bandwidth", guide_path(chip), title, description, f"{chip} memory bandwidth", lead, body)


def plan():
    macs, tiers = catalogs()
    groups = defaultdict(list)
    for mac in macs:
        groups[mac.chip.removeprefix("Apple ")].append(mac)
    groups = {chip: groups[chip] for chip in sorted(groups, key=chip_order)}
    for chip, entries in groups.items():
        if len({entry.bandwidth for entry in entries}) != 1:
            raise ValueError(f"Review the bandwidth variants for {chip}")
    baseline = bw_range(groups[BASELINE_CHIP.removeprefix("Apple ")][0].bandwidth)[0]
    return {chip: bandwidth_page(chip, macs, groups, tiers, baseline) for chip, macs in groups.items()}


def index_groups(pages):
    families = defaultdict(list)
    for chip, page in pages.items():
        families[generation(chip)].append(page)
    editions = {chip_path(f"Apple {family}"): [group] for family, group in families.items()}
    editions[chip_path("Apple M4 Pro")] = [families["M4"]]
    return {
        **editions,
        **dict.fromkeys((HUB, COMPARISON, *INDEX_LINKS), list(families.values())),
    }


def update_links(route, raw, groups, day):
    indent = "  "
    if route in INDEX_LINKS:
        indent = "    "
        anchor = f"{indent}<!-- mac-pages:end -->\n"
    elif route == COMPARISON:
        indent = "    "
        anchor = f"{indent}<h2>What each configuration actually fits</h2>\n"
    else:
        anchor = bandwidth_anchor(route)
    block = (
        f"{indent}<!-- chip-bandwidth:start -->\n"
        f"{indent}<h2>{TITLE}</h2>\n"
        + "".join(f"{indent}<p>{join(a(page.path, page.label.removesuffix(' memory bandwidth')) for page in group)}</p>\n"
                  for group in groups)
        + f"{indent}<!-- chip-bandwidth:end -->\n\n"
    )
    if BANDWIDTH_LINKS.search(raw):
        updated = BANDWIDTH_LINKS.sub(lambda _: block, raw, count=1)
    else:
        if raw.count(anchor) != 1:
            raise ValueError(f"Expected one link section anchor in {route}")
        if route in INDEX_LINKS:
            updated = raw.replace(anchor, anchor + "\n" + block, 1)
        else:
            updated = raw.replace(anchor, block + anchor, 1)
    if main_text(raw) == main_text(updated):
        return updated
    updated = re.sub(r'(<meta name="last-modified" content=")\d{4}-\d{2}-\d{2}', rf"\g<1>{day}", updated, count=1)
    updated = re.sub(r'("dateModified"\s*:\s*")\d{4}-\d{2}-\d{2}', rf"\g<1>{day}", updated, count=1)
    if route == COMPARISON or route in INDEX_LINKS:
        return re.sub(r'(<span class="updated-pill">(?:Last updated|Updated) )\d{4}-\d{2}-\d{2}',
                      rf"\g<1>{day}", updated, count=1)
    date_label = datetime.fromisoformat(day).strftime("%-d %B %Y")
    return re.sub(r'<time datetime="[^"]+">[^<]+</time>',
                  f'<time datetime="{day}">{date_label}</time>', updated, count=1)


def extend_llms(raw, pages):
    heading = f"### {TITLE}\n"
    section = heading + "".join(f"- [{page.label}]({HOST}{page.path})\n" for page in pages)
    if heading in raw:
        pattern = rf"(?ms)^{re.escape(heading)}.*?(?=\n#{{2,3}} |\Z)"
        return re.sub(pattern, lambda _: section, raw, count=1)
    start = raw.index(f"## {SECTION_TITLE}\n")
    end = raw.index("\n## ", start) + 1
    return raw[:end] + section + "\n" + raw[end:]


def build():
    pages = plan()
    day = datetime.now(timezone.utc).date().isoformat()
    version = current_version()
    sitemap = ROOT / "sitemap.xml"
    llms = ROOT / "llms.txt"
    original_map = sitemap.read_text(encoding="utf-8")
    output = {
        sitemap: update_sitemap(original_map, pages.values(), day),
        llms: extend_llms(llms.read_text(encoding="utf-8"), pages.values()),
    }
    for route, group in index_groups(pages).items():
        path = local_path(route)
        output[path] = update_links(route, path.read_text(encoding="utf-8"), group, day)
    for page in pages.values():
        path = local_path(page.path)
        old = path.read_text(encoding="utf-8") if path.exists() else None
        output[path] = render_revision(page, day, version, old)
    changed = 0
    for path, content in output.items():
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        changed += 1
    print(f"{len(pages)} chip bandwidth guides. Sitemap: {len(sitemap_entries(original_map))} "
          f"to {len(sitemap_entries(output[sitemap]))} URLs. {changed} files written.")


if __name__ == "__main__":
    build()
