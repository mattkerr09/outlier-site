"""Shared first-paint markup for the pages carrying an Outlier offer."""
import re

# The sale window test checks the windows against sale-bar.js. A sale ends when checkout stops taking its code: now < end
# (kit PORT-2026-12-16-last-second.md, 20 Dec update), the same edge as sale-bar.js, js/offer-price.js and the static writer.
SALE_CLOCK = '''  <script>
  (function () {
      var sales = [["HOLIDAY", Date.UTC(2026, 11, 6, 8, 16, 44), Date.UTC(2026, 11, 25, 4, 59, 59)],
                   ["NEWYEAR27", Date.UTC(2026, 11, 25, 5, 0, 0), Date.UTC(2027, 1, 1, 4, 59, 59)]];
      document.outlierSaleCode = function () {
        var now = Date.now();
        var sale = sales.find(function (s) { return s[1] <= now && now < s[2]; });
        return sale ? sale[0] : "";
      };
      document.outlierShowSale = function () {
        var code = document.outlierSaleCode();
        if (!code) return false;
        var prefix = code === "HOLIDAY" ? "kc-sale-hidden-Holiday sale $" : "kc-sale-hidden-New Year sale $";
        try { return !Object.keys(sessionStorage).some(function (key) { return key.startsWith(prefix); }); }
        catch (e) { return true; }
      };
'''
SALE_SPACE_SCRIPT = SALE_CLOCK + '''      // Plain fallbacks: the tap-safety script replaces both when it loads. A blocked or old browser still
      // gets the Send buttons wired and the Buy and Download events recorded.
      document.onOutlierSend = function (b, f) { b.addEventListener("click", f); };
      document.afterOutlierClick = function (e, f) { if (e.isTrusted && !e.defaultPrevented) f(); };
      if (document.outlierShowSale()) document.documentElement.classList.add("kc-sale-space");
  })();
  </script>
'''

# Guides without the tap helper use the same clock before paint. No new
# download, price writer, preview or change to their link handlers.
RESERVE_ONLY = SALE_CLOCK + '''      if (!document.outlierShowSale()) return;
      document.documentElement.classList.add("kc-sale-space");
      document.addEventListener("click", function (event) {
        if (event.target.closest('.kc-sale [aria-label="Hide the sale bar"]'))
          document.documentElement.classList.remove("kc-sale-space");
      });
  })();
  </script>
'''
SALE_SPACE_CSS = '''    /* Keep the hero in place when the sale bar arrives. The space is reserved only while the inline
       script in <head> says the sale bar script will show the bar (a sale is on and the bar was not closed). */
    html.kc-sale-space body { position: relative; --sale-bar-space: 44px; padding-top: var(--sale-bar-space); }
    html.kc-sale-space body > .kc-sale { position: absolute !important; inset: 0 0 auto; min-height: var(--sale-bar-space); }
    .kc-sale-preview { display: grid; place-items: center; background: #111827; color: white;
      text-align: center; padding: 9px 44px 9px 14px; font: 15px/1.45 system-ui, sans-serif; }
    .kc-sale-preview button { position: absolute; right: 8px; padding: 8px; background: transparent;
      border: 0; color: white; cursor: pointer; font-size: 18px; }
    @media (max-width: 1220px) { html.kc-sale-space body { --sale-bar-space: 64px; } }
    @media (max-width: 650px) { html.kc-sale-space body { --sale-bar-space: 86px; } }
    @media (max-width: 480px) { html.kc-sale-space body { --sale-bar-space: 108px; } }
    @media (max-width: 365px) { html.kc-sale-space body { --sale-bar-space: 130px; } }
    @media (max-width: 310px) { html.kc-sale-space body { --sale-bar-space: 152px; } }
'''

BLOCK = ("<!-- Outlier tap space -->\n" + SALE_SPACE_SCRIPT + "  <style>\n" + SALE_SPACE_CSS +
         '  </style>\n  <script src="/js/tap-safety.js"></script>\n<!-- End Outlier tap space -->\n')


def reserve_only(text):
    """Keep the sale strip out of the flow on pages without the tap helper."""
    return re.sub(r'(<meta name="viewport"[^>]*>\n)', r'\1' + RESERVE_ONLY, text.replace(RESERVE_ONLY, ""), count=1)


def add_space(text):
    text = text.replace(RESERVE_ONLY, "")
    text = re.sub(r"<!-- Outlier tap space -->.*?<!-- End Outlier tap space -->\n", "", text, flags=re.S)
    # Older article templates attach the share action directly on click.
    if "document.querySelectorAll('[data-send-mac-link]')" in text:
        text = text.replace("b.addEventListener('click', function () {\n    var url = kcCarry(",
                            "document.onOutlierSend(b, function () {\n    var url = kcCarry(")
    return re.sub(r'(<meta name="viewport"[^>]*>\n)', r'\1' + BLOCK, text, count=1)


def wants_space(name):
    """The tap-space block belongs on the offer pages the tap job covered. The Mac guides, data pages,
    legal pages and the 404 page were not part of it and the 404 page loads no sale bar, so a reserved
    gap or a stand-in banner there would be wrong. A later job can opt them in after a touch test."""
    return not (name in {"privacy.html", "terms.html", "404.html"} or name.startswith(("macs/", "data/")))

