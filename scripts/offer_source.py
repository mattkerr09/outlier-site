"""Read the shipped sale bar, including its exact cent rounding and end edge."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
# Sale price until January 31, then the regular price: one fixed price each, for the app (the kit's FIXED and APPS) and for the
# three-app bundle (the kit's BUNDLE). No percent and no code: the checkout's own price is the price on the page.

# Use the exported API so changes to the kit's maths also reach the static pages.
READ = """
const kit = require('./sale-bar.js');
const list = kit.APPS.outlier[1];
const rows = kit.SALES.map(({starts, ends, bp, endsShort, name}) => {
  const state = kit.state(starts,'outlier');
  if (!state || state.name !== name || !endsShort || state.ends !== ends || state.pct || state.code ||
      kit.offer(starts,'outlier') !== 'Only '+state.price+' until '+endsShort)
    throw Error('Unexpected Outlier sale');
  return [starts,ends,name,kit.FIXED.outlier,state.price,endsShort,kit.BUNDLE.sale];
});
console.log(JSON.stringify([list,rows,kit.BUNDLE.after]));
"""
LIST, SALES, BUNDLE_CAP = json.loads(subprocess.check_output(["node", "-e", READ], cwd=ROOT))
if not isinstance(LIST, int) or LIST <= 0:
    raise ValueError("Missing Outlier list price")
previous = -1
for start, end, name, cents, price, short, total in SALES:
    if not (previous < start <= end and 0 < cents < LIST and cents < total < BUNDLE_CAP and price == f"${cents/100:.2f}"):
        raise ValueError(f"Invalid or overlapping sale: {name}")
    previous = end


@dataclass(frozen=True)
class Offer:
    name: str
    cents: int
    price: str
    until: str
    bundle: str
    valid: str = ""          # the sale's last day in New York, for priceValidUntil
    then: str = ""           # the price the moment this sale ends

    @property
    def hero(self):
        return f", only {self.price} {self.until}" if self.name else ""

    @property
    def line(self):
        """The offer line by itself, with the next price: "Only $16.99 until January 31. Then $39."
        Only beside a price, never in a button, a title, a description or search markup."""
        return f"Only {self.price} {self.until}. Then {self.then}." if self.name else ""

    @property
    def once_line(self):
        """The line in the home page's first screen: "Only $16.99 once until January 31. Then $39."."""
        return f"Only {self.once} {self.until}. Then {self.then}." if self.name else ""

    @property
    def schema(self):
        """The price in search markup, with the sale's last day."""
        return self.price[1:] + '"' + (self.valid and f', "priceValidUntil": "{self.valid}"')

    @property
    def deal(self):
        """The offer inside a sentence: "only $16.99 once until January 31", or "$39 once"."""
        return f"only {self.once} {self.until}" if self.name else self.once

    @property
    def once(self):
        return self.price + " once"


def end_edge(end):
    """A sale ends at xx:59:59.000, when checkout stops taking the code, as the sale bar does."""
    return end


def last_day(end):
    """The last New York day of a sale. Five hours back is right in winter and names the same day in summer."""
    return datetime.fromtimestamp(end / 1000 - 5 * 3600, timezone.utc).date().isoformat()


def money(cents):
    return f"${cents / 100:.2f}" if cents % 100 else f"${cents // 100}"


STANDARD = Offer("", LIST, money(LIST), "", money(BUNDLE_CAP) + " once")


def at_ms(now):
    for start, end, name, cents, price, short, total in SALES:
        if start <= now < end_edge(end):
            return Offer(name, cents, price, "until " + short, f"${total / 100:.2f} once through {short}", last_day(end),
                         money(LIST))
    return STANDARD


def offer_at(when: datetime):
    if when.tzinfo is None:
        raise ValueError("Use UTC or an explicit offset")
    delta = when - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return at_ms((delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000)


def dated_prices(when: datetime):
    """The price now with its last day, and the price after it: "Only $16.99 until January 31, 2027. Then $39." An assistant
    can read llms.txt weeks late. With no sale: "It costs $39."."""
    offer = offer_at(when)
    return f"Only {offer.price} {offer.until}, {offer.valid[:4]}. Then {offer.then}." if offer.name else f"It costs {offer.price}."


def offer_date(when: datetime | None = None):
    """Latest scheduled price edit for pages with prices in their main text."""
    now = (when or datetime.now(timezone.utc)).timestamp() * 1000
    days = [datetime.fromtimestamp(t / 1000, timezone.utc).date().isoformat()
            for start, end, *_ in SALES for t in (start, end_edge(end)) if t <= now]
    return max(["2026-12-30", *days])  # The day the sale price changed


def current():
    return offer_at(datetime.now(timezone.utc))


# Restrict schema and social copy to the audited Outlier phrases, even in FAQs
# quoting other prices. The same expressions run in Python and in the browser.
# Group 1 is the text to keep. The other groups are only there to save bytes in js/offer-price.js.
COPY = (r'(Lifetime Licence (at |\()|Outlier is (a Mac app for )?|'
        r'Pro is a one-time (purchase: )?|Plus tiers for |The (?=\$[\d.]+ lifetime licence))'
        r'\$\d+(\.\d\d)?')
PAID = (r'("name":\s*"Outlier Lifetime Licence",\s*"price":\s*")[\d.]+"'
        r'(,\s*"priceValidUntil":\s*"[\d-]+")?')
# CEO, 21 Dec 2026: a sale price with no end reads as the regular price. These two descriptions and the home offer say when
# it ends, and lose the date by themselves when no sale runs. FAQ answers are left out: they must match the visible text.
DATED = r'((Plus tiers|Mac app) for \$[\d.]+ once)( until \w+ \d+)?'
# The home page's description, which Google, Bing and ChatGPT read (CEO, 23 Dec 2026): "Pro is 50% off, only $19.50 once until
# December 24.", and "Pro is $39 once." when no sale runs.
FREE_PRO = r'(Free to start\. Pro is ).*? once( until \w+ \d+)?'
BUNDLE = r'(the bundle is )\$[\d.]+ once( through \w+ \d+)?'


def javascript():
    def values(o):
        return [o.price, o.hero, o.bundle, o.valid, o.then]

    rows = [[start, end_edge(end), *values(at_ms(start))] for start, end, *_ in SALES]
    template = (ROOT / "scripts/offer-price.template.js").read_text()
    for key, value in (("ROWS", json.dumps(rows, separators=(",", ":"))),
                       ("DEFAULT", "[,," + json.dumps(values(STANDARD)[:-1], separators=(",", ":"))[1:]), ("COPY", COPY),
                       ("PAID", PAID), ("DATED", DATED), ("BUNDLE", BUNDLE), ("FREE_PRO", FREE_PRO)):
        template = template.replace("@" + key + "@", value)
    # The note stays on its own line. After that a line end is only needed where no bracket, comma or semicolon ends the line.
    note, code = "\n".join(line.strip() for line in template.splitlines() if line.strip()).split("\n", 1)
    return note + "\n" + re.sub(r"(?<=[{,;(])\n|\n(?=[})])", "", code) + "\n"
