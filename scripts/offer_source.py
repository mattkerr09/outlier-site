"""Read the shipped sale bar, including its exact cent rounding and the last-second end edge."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
# The kit has no bundle SKU. This is the after-sale bundle price in cents, as the shared Buy page charges it:
# a $97 cart less $28 with ALLTHREE (worker.js BUNDLE_STANDARD_CENTS = 9700 - 2800).
BUNDLE_CAP = 6900
# Crisp lists at $19 (Dodo 1900, the hub's BUNDLE_LIST_CENTS and the kit master). The site's own sale-bar.js still carries
# 2900 for Crisp, and any edit to that served file retags every page, so the bundle total takes Crisp's price from here.
CRISP_LIST_CENTS = 1900

# Use the exported API so changes to the kit's maths also reach the static pages.
READ = """
const kit = require('./sale-bar.js');
const list = kit.APPS.outlier[1];
const rows = kit.SALES.map(({starts, ends, bp, endsShort, name}) => {
  const state = kit.state(starts,'outlier');
  const total = [kit.APPS.outlier[1], @CRISP@, kit.APPS.checkengine[1]].reduce(
    (sum,list) => sum + kit.priceWith(list,bp), 0);
  if (!state || state.name !== name || !endsShort || state.ends !== ends ||
      kit.offer(starts,'outlier') !== state.pct+' off, '+state.price+' until '+endsShort)
    throw Error('Unexpected Outlier sale');
  return [starts,ends,name,parseInt(state.pct),kit.priceWith(list,bp),state.price,endsShort,total];
});
console.log(JSON.stringify([list,rows]));
"""
LIST, SALES = json.loads(subprocess.check_output(["node", "-e", READ.replace("@CRISP@", str(CRISP_LIST_CENTS))], cwd=ROOT))
if not isinstance(LIST, int) or LIST <= 0:
    raise ValueError("Missing Outlier list price")
previous = -1
for start, end, name, percent, cents, price, short, total in SALES:
    if not (previous < start <= end and 0 < cents < LIST and total > cents
            and price == f"${cents/100:.2f}" and 0 < percent <= 100):
        raise ValueError(f"Invalid or overlapping sale: {name}")
    previous = end


@dataclass(frozen=True)
class Offer:
    name: str
    percent: int
    cents: int
    price: str
    until: str
    bundle: str

    @property
    def hero(self):
        return f", {self.percent}% off, {self.price} {self.until}" if self.name else ""

    @property
    def once(self):
        return self.price + " once"


def end_edge(end):
    """A sale ends at xx:59:59.000 and runs through that whole second, as the sale bar does."""
    return end + 1000


def money(cents):
    return f"${cents / 100:.2f}" if cents % 100 else f"${cents // 100}"


STANDARD = Offer("", 0, LIST, money(LIST), "", money(BUNDLE_CAP) + " once")


def at_ms(now):
    for start, end, name, pct, cents, price, short, total in SALES:
        if start <= now < end_edge(end):
            bundle = f"${total / 100:.2f} once through {short}" if total < BUNDLE_CAP else STANDARD.bundle
            return Offer(name, pct, cents, price, "until " + short, bundle)
    return STANDARD


def offer_at(when: datetime):
    if when.tzinfo is None:
        raise ValueError("Use UTC or an explicit offset")
    delta = when - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return at_ms((delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000)


def offer_date(when: datetime | None = None):
    """Latest scheduled price edit for pages with prices in their main text."""
    now = (when or datetime.now(timezone.utc)).timestamp() * 1000
    days = [datetime.fromtimestamp(t / 1000, timezone.utc).date().isoformat()
            for start, end, *_ in SALES for t in (start, end_edge(end)) if t <= now]
    return max(["2026-12-16", *days])  # Static price rollout


def current():
    return offer_at(datetime.now(timezone.utc))


# Restrict schema and social copy to the audited Outlier phrases, even in FAQs
# quoting other prices. The same expressions run in Python and in the browser.
COPY = (r'(Lifetime Licence (?:at |\()|paying me |Outlier is (?:a one-time )?|'
        r'Outlier Pro is a one-time purchase: |lifetime Pro is a one-time |Free to start\. Pro is |Plus tiers for |The (?=\$[\d.]+ lifetime licence))'
        r'\$\d+(?:\.\d\d)?')
PAID = r'("name":\s*"Outlier Lifetime Licence",\s*"price":\s*")\d+(?:\.\d\d)?'
BUNDLE = r'(the bundle is )\$\d+(?:\.\d\d)? once(?: through [A-Za-z]+ \d+)?'


def javascript():
    def values(o):
        return [o.price, o.hero, o.bundle]

    rows = [[start, end_edge(end), *values(at_ms(start))] for start, end, *_ in SALES]
    template = (ROOT / "scripts/offer-price.template.js").read_text()
    for key, value in (("ROWS", json.dumps(rows, separators=(",", ":"))),
                       ("DEFAULT", json.dumps(values(STANDARD))), ("COPY", COPY),
                       ("PAID", PAID), ("BUNDLE", BUNDLE)):
        template = template.replace("@" + key + "@", value)
    return "\n".join(line.strip() for line in template.splitlines() if line.strip()) + "\n"
