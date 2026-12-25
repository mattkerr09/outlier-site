"""A Buy press tells checkout "27%" only when the page says 27% (Matthew, 25 Dec 2026; ops launch/ORG/NEW-YEAR-27.md)."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = r"""
const fs = require('fs'), src = fs.readFileSync(process.argv[1], 'utf8');
const part = src.split("(function () {\n")[0];   // the Buy listener, which stands before the rest of the script
const press = (words, href) => {
  let go; const a = { href, hasAttribute: () => true };
  const document = { body: { innerText: words }, addEventListener: (_, f) => { go = f; } };
  new Function('document', 'location', 'URL', part)(document, { href: 'https://outlier.host/' }, URL);
  go({ target: { closest: () => a } });
  return a.href;
};
process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(([w, h]) => press(w, h))));
"""
BUY = "https://outlier.host/buy/outlier?src=top"
NEW = "27% off, only $28.47\n until January 31"


def press(*cases):
    out = subprocess.run(["node", "-e", RUN, str(ROOT / "js/mac-only.js"), json.dumps(cases)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_only_a_page_that_says_27_sends_it():
    new, once, bar, rival, stuck, old, both, plain, tonight = press([NEW, BUY], ["Pro is $28.47 once", BUY], ["27% off Outlier, only $28.47 until January 31", BUY],
                                                     [NEW + " Batch takes 50% off both directions.", BUY], [NEW + " 50% off Outlier, only", BUY], ["33% off, only $26.13", BUY], [NEW + " $26.13", BUY], ["$39 once", BUY],
                                           ["50% off, only $19.50 until December 24. Then $28.47.", BUY])
    assert [new, once, bar, rival] == [BUY + "&sb=27"] * 4
    assert [stuck, old, both, plain, tonight] == [BUY] * 5


def test_a_second_press_and_other_shops():
    others = ["https://www.microsoft.com/en-us/microsoft-365/buy/compare", "https://kerr-affiliate-hub.kerrco.workers.dev/buy/bundle"]
    assert press([NEW, BUY + "&sb=27"], *[[NEW, o] for o in others]) == [BUY + "&sb=27", *others]


def test_every_page_that_sells_outlier_has_the_script():
    pages = [p for p in ROOT.rglob("*.html") if not any(part.startswith(("_", ".")) for part in p.relative_to(ROOT).parts)]
    selling = [p for p in pages if re.search(r'href="https://outlier\.host/buy/', p.read_text(encoding="utf-8"))]
    assert len(selling) > 250
    assert not [str(p) for p in selling if "/js/mac-only.js?v=" not in p.read_text(encoding="utf-8")]
