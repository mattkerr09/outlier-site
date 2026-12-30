"""A Buy press carries no sale mark: the checkout's own price is the sale price."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
def test_no_press_carries_a_sale_mark():
    script = (ROOT / "js/mac-only.js").read_text(encoding="utf-8")
    assert "sb=27" not in script and "searchParams.set('sb'" not in script and '"sb"' not in script and "'sb'" not in script
    marked = [str(p) for p in ROOT.rglob("*.html") if "/buy/" in p.read_text(encoding="utf-8")
              and re.search(r"/buy/[a-z]+\?[^\"']*\bsb=", p.read_text(encoding="utf-8"))]
    assert not marked


def test_every_page_that_sells_outlier_has_the_script():
    pages = [p for p in ROOT.rglob("*.html") if not any(part.startswith(("_", ".")) for part in p.relative_to(ROOT).parts)]
    selling = [p for p in pages if re.search(r'href="https://outlier\.host/buy/', p.read_text(encoding="utf-8"))]
    assert len(selling) > 250
    assert not [str(p) for p in selling if "/js/mac-only.js?v=" not in p.read_text(encoding="utf-8")]
