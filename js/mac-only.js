/* Give visitors on other devices a way to send themselves the Mac link without blocking downloads.
   Plausible events: "Download non-Mac" with platform and page, and "Send Mac Link" with platform and from, set to "phone-button" or "mac-only-note". */
/* "Buy Click" on every page and device, as the home page has always sent it; its own buttons carry data-buy and are left to it. */
document.addEventListener('click', function (e) {
  var a = e.target.closest && e.target.closest('a');
  if (!a || !/\/buy\//.test(a.href) || a.hasAttribute('data-buy')) return;
  var send = function () {
    var src = /[?&]src=([^&]+)/.exec(a.href);
    if (window.plausible) { try { window.plausible('Buy Click', { props: { placement: src ? src[1] : 'page' } }); } catch (err) {} }
  };
  if (document.afterOutlierClick) document.afterOutlierClick(e, send);
  else if (e.isTrusted) setTimeout(function () { if (!e.defaultPrevented) send(); }, 0);
}, true);
/* A Buy press on a page that shows the 27% price, $28.47, tells checkout so (sb=27). A page still showing an
   older price anywhere ("$19.50 until December 24. Then $28.47." too) sends nothing, so nobody is charged more than they were shown. */
document.addEventListener('click', function (e) {
  try {
    var a = e.target.closest && e.target.closest('a[href*="/buy/outlier"]');
    if (!a) return;
    var u = new URL(a.href, location.href);
    if (!/^(outlier\.host|kerr-affiliate-hub\.kerrco\.workers\.dev)$/.test(u.hostname) || u.pathname !== '/buy/outlier') return;
    var words = (document.body.innerText || '').replace(/\s+/g, ' ');
    if (!/\$28\.47\b/.test(words) || /\b33\s?% off|\b50\s?% off(?: Outlier)?,? only|\$(?:26\.13|19\.50)\b/i.test(words)) return;
    if (u.searchParams.get('sb') !== '27') { u.searchParams.set('sb', '27'); a.href = u.toString(); }
  } catch (err) {}
}, true);
(function () {
  var ua = navigator.userAgent || '';
  var plat = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '';
  var touch = (navigator.maxTouchPoints || 0) > 1;
  var kind = /iPhone|iPod/.test(ua) ? 'iPhone'
    : (/iPad/.test(ua) || (/Macintosh/.test(ua) && touch)) ? 'iPad'
    : /Android/.test(ua) ? 'Android'
    : /CrOS/.test(ua) ? 'ChromeOS'
    : /Win/i.test(plat) || /Windows/.test(ua) ? 'Windows'
    : /Linux/i.test(plat) || /Linux|X11/.test(ua) ? 'Linux'
    : null;
  if (!kind) return;                                   // a Mac, or not sure: show nothing
  var phone = kind === 'iPhone' || kind === 'iPad' || kind === 'Android';
  // Whether the page offers Windows its own installer (read before the top strip goes, which carries one such button).
  var winLink = document.querySelector('a[data-windows-download]');
  var win = !!winLink;
  // A phone or tablet can install neither, so it gets no Download strip (the strip's own inline script removes it
  // before it paints; this is the same removal for a page whose inline script did not run). The email button then
  // sits under the answer box's Download, where it always was.
  // The top pages keep a phone version instead: the strip's own script swapped its Download buttons for a "Send the Mac link
  // to yourself" link (a[data-phone-send]); a strip that was not swapped goes, as on every other page.
  if (phone) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-pbox="top"]'), function (e) {
      if (e.querySelector && e.querySelector('a[data-phone-send]')) return;
      if (e.parentNode) e.parentNode.removeChild(e);
    });
  }
  // An attributed hub URL ends in &ls=... or &ct=1, after the installer.
  var mac = 'a[href$=".dmg"], a[href*=".dmg&"]';
  var links = document.querySelectorAll(mac);
  if (!links.length) return;
  // What the note says the app runs on: the Mac, and Windows too wherever the page offers a Windows installer.
  var RUNS = win ? 'Outlier runs on Apple Silicon Macs (macOS 15+) and Windows PCs (10 22H2 or 11, 64-bit with AVX2).'
    : kind === 'Windows' ? 'Outlier runs on Apple Silicon Macs (macOS 15+) and Windows PCs (10 22H2 or 11, 64-bit with AVX2).'
    : 'Outlier runs on Apple Silicon Macs (macOS 15+).';
  // What a computer's note offers next: the Windows download, or the Mac link by email.
  // Under a page's only Download, a Mac one, the Windows way is a button of its own: a PC visitor sees it beside "Download for Mac".
  function nextStep(note, asButton) {
    if (kind === 'Windows') {
      var get = document.createElement('a');
      get.className = asButton ? 'mac-link-btn mac-win-btn' : 'mac-link-line';
      get.href = '/download/';
      get.textContent = asButton ? 'Get Outlier for Windows' : 'Get Outlier for Windows.';
      if (asButton) note.appendChild(get);
      note.appendChild(document.createTextNode(RUNS + (asButton ? '' : ' ')));
      if (!asButton) note.appendChild(get);
      return;
    }
    note.appendChild(document.createTextNode(RUNS + ' Not at your Mac? '));
    var send = document.createElement('button');
    send.type = 'button';
    send.className = 'mac-link-line';
    send.textContent = 'Send yourself the Mac link.';
    send.addEventListener('click', function (e) { after(e, sendLink); });
    note.appendChild(send);
  }

  // Legacy pages without the offer loader also use this helper.
  var after = document.afterOutlierClick || function (e, fn) {
    if (e.isTrusted) setTimeout(function () { if (!e.defaultPrevented) fn(); }, 0);
  };
  var TEXT = 'Outlier for Mac is free to start. Open this on your Mac to download it.';
  var SUBJECT = 'Outlier for Mac: download link';
  // passive: something the page did by itself, so it must not count as the visitor doing something.
  function track(name, props, passive) {
    var options = { props: props };
    if (passive) options.interactive = false;
    if (window.plausible) { try { window.plausible(name, options); } catch (e) {} }
  }
  // A click on a Mac installer from a device that is not a Mac is counted, whether or not the note below is shown.
  function watchMacClicks() {
    document.addEventListener('click', function (e) {
      var a = e.target && e.target.closest ? e.target.closest(mac) : null;
      if (a && a.href) after(e, function () {
        track('Download non-Mac', { platform: kind, page: location.pathname });
      });
    }, true);
  }
  // On a page that offers Windows its own installer, a Windows visitor's Download buttons name Windows and get that file, and
  // the short requirement line beside them names Windows too. The address is the one on the page's own Windows button, so a
  // page without one, or a site with the Windows release switched off, is left alone. Links are read as addresses, not text:
  // on a tagged visit (?utm_source=...) js/tap-safety.js has already re-encoded them.
  function offerWindows() {
    var exe = new URL(winLink.href, location.href).searchParams.get('to');
    if (!/\.exe$/.test(exe || '')) return;
    function button(s) { return s.replace(/\bfor (Mac|macOS)\b/, 'for Windows').replace(/\s*\(\d+ MB\)/, ''); }
    function caption(s) {
      return s.replace(/macOS 15\+(?:, Apple silicon)?\. (?=(?:On Windows, [^.]*\. )?Refund window)/, 'Windows 10 22H2 or 11, 64-bit with AVX2. ')
        .replace(/M1 or newer · macOS 15\+(?: \(free update\))?(?: · \d+ MB)?/, 'Windows 10 22H2 or 11 · 64-bit with AVX2')
        .replace(/(AVX2\.) Intel Macs are not supported\./, '$1')
        .replace(/An M1 or newer Mac on macOS 15\+\. Memory each model needs: .*/, 'Windows 10 22H2 or Windows 11 on a 64-bit x86 processor with AVX2. Runs Nano and Lite.');
    }
    function reword(node, words) {
      if (node.nodeType === 3) { var s = words(node.nodeValue); if (s !== node.nodeValue) node.nodeValue = s; }
      else Array.prototype.forEach.call(node.childNodes, function (n) { reword(n, words); });
    }
    Array.prototype.forEach.call(links, function (a) {
      var row = a.parentNode, beside = Array.prototype.slice.call(row.children);
      var own = beside.filter(function (e) { return e.hasAttribute('data-windows-download'); })[0];
      if (own) {                                       // both buttons are here: Windows first, the Mac one stays
        if (beside.indexOf(own) > beside.indexOf(a)) {
          row.insertBefore(own, a);
          row.insertBefore(document.createTextNode(' '), a);
        }
        return;
      }
      var url = new URL(a.href, location.href), tag = url.searchParams.get('src');
      if (!/\.dmg$/.test(url.searchParams.get('to') || '')) return;   // not a counted installer link: its label stays true
      url.searchParams.set('to', exe);
      if (tag) url.searchParams.set('src', tag.slice(0, 52).replace(/-+$/, '') + '-windows');
      a.setAttribute('href', url.href);
      a.setAttribute('data-windows-download', '');
      var name = a.getAttribute('aria-label');
      if (name) a.setAttribute('aria-label', button(name));
      reword(a, button);
    });
    Array.prototype.forEach.call(document.querySelectorAll('p, .payterms-sub'), function (p) { reword(p, caption); });
    // The version is the one in the installer's own address: Windows and Mac are released on different days.
    var version = /\/(v\d+(?:\.\d+)+)\//.exec(exe);
    if (version) Array.prototype.forEach.call(document.querySelectorAll('.nav-ver, .trust'), function (e) {
      reword(e, function (s) { return s.replace(/^(\s*)v\d+(?:\.\d+)+/, '$1' + version[1]); });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.pc-platform, .pc-n'), function (e) {
      // The card's label no longer says these four need a Mac, so their own line does.
      reword(e, function (s) { return s.replace(/^For Mac$/, 'For Windows').replace(/( and Plus are Pro)$/, '$1 on Mac'); });
    });
  }
  if (kind === 'Windows' && win) { offerWindows(); watchMacClicks(); return; }
  function macUrl() {
    var url = 'https://outlier.host/?utm_source=phone-share&utm_medium=share';
    if (typeof window.kcCarry === 'function') { try { url = window.kcCarry(url); } catch (e) {} }
    return url;
  }
  function mailto(url) {
    location.href = 'mailto:?subject=' + encodeURIComponent(SUBJECT) + '&body=' + encodeURIComponent(TEXT + '\n\n' + url);
  }
  function emailLink() {                               // the phone button says "Email", so it always opens an email
    track('Send Mac Link', { from: 'phone-button', platform: kind });
    mailto(macUrl());
  }
  function sendLink(from) {
    var url = macUrl();
    track('Send Mac Link', { from: from || 'mac-only-note', platform: kind });
    if (navigator.share) {
      navigator.share({ title: 'Outlier for Mac', text: TEXT, url: url }).catch(function () {});
    } else {
      mailto(url);
    }
  }

  // The phone strip's link is a plain mailto: until a real tap turns it into the share sheet (mail, Messages, AirDrop, Notes), and
  // counts the tap as "Send Mac Link" with from=phone-strip: the measure of that strip.
  Array.prototype.forEach.call(document.querySelectorAll('a[data-phone-send]'), function (a) {
    a.addEventListener('click', function (e) {
      if (!e.isTrusted) return;
      e.preventDefault();
      sendLink('phone-strip');
    });
  });

  var css = document.createElement('style');
  css.textContent =
    '.mac-only-note{margin:.6rem 0 0;font-size:.9rem;line-height:1.45;color:var(--text-mid,#5b5b66);}' +
    '.mac-only-note .mac-link-line{font:inherit;color:var(--text,inherit);background:none;border:0;padding:0;' +
    'text-decoration:underline;text-underline-offset:2px;cursor:pointer;}' +
    // The phone button: full width and outlined in the page's own text colour, so it reads as a button on light and dark
    // pages alike; 44 px tall (Apple's minimum tap target). As a flex item (the home hero's .cta-bar) it takes a row.
    // The outline is the text colour at 45% (a full-strength white line out-shouted Buy Pro's faint border at 375 on
    // the dark home, 23 Nov); a browser without color-mix() keeps the full-strength line declared first.
    '.mac-only-phone{flex:1 0 100%;width:100%;margin:.75rem 0 0;}' +
    '.mac-only-phone .mac-link-btn{display:block;width:100%;min-height:44px;margin:0;padding:.65rem 1rem;' +
    'font:inherit;font-size:.95rem;font-weight:600;line-height:1.3;text-align:center;color:var(--text,inherit);' +
    'background:transparent;border:1.5px solid currentColor;border-color:color-mix(in srgb,currentColor 45%,transparent);' +
    'border-radius:10px;cursor:pointer;}' +
    '.mac-only-phone .mac-link-btn:focus-visible{outline:2px solid currentColor;outline-offset:2px;}' +
    '.mac-only-note a.mac-win-btn{display:table;box-sizing:border-box;min-height:44px;margin:0 0 .5rem;padding:.65rem 1.1rem;font-weight:600;' +
    'line-height:1.3;text-decoration:none;color:var(--text,inherit);border:1.5px solid currentColor;border-radius:10px;}' +
    '.mac-only-note a.mac-win-btn:focus-visible{outline:2px solid currentColor;outline-offset:2px;}' +
    '.mac-only-phone .mac-only-req{display:block;margin:.45rem 0 0;font-size:.85rem;}' +
    '.mac-buy-note{flex:0 0 auto;width:100%;}' +         // a price tier is a column: a 100% basis there is a tall blank gap
    '.mac-buy-note a.mac-link-line{font-weight:600;}' +
    'html.not-mac .phone-link{display:none !important;}';           // the pages' own phone line: one way, not two
  document.head.appendChild(css);
  document.documentElement.classList.add('not-mac');

  // Where the note goes, so it sits right under Download and Buy (23 Nov; before, it went after the nearest <div>, which
  // for an article's lone a.cta is the whole page wrapper, so the note landed below everything):
  // - the Download link sits in a row of buttons (.cta-row, p.pbox-btns, a list item): after that row (a list: after it);
  // - otherwise (a card like div.cta or div.cta-band, a tier, a page wrapper): inside it, right after the last link that
  //   follows Download with nothing between (Buy), or after Download itself.
  var ROWS = ['.cta-row', '.pbox-btns', 'p', 'li'];
  function anchorOf(a) {
    var p = a.parentNode;
    if (p && p.matches && ROWS.some(function (s) { return p.matches(s); })) return p.matches('li') ? p.parentNode : p;
    var last = a;
    while (last.nextElementSibling && /^a$/i.test(last.nextElementSibling.tagName)) last = last.nextElementSibling;
    return last;
  }

  var done = [];
  Array.prototype.forEach.call(links, function (a) {
    if (a.closest('nav, header, footer')) return;     // a note in the nav or footer would break their layout
    var box = anchorOf(a);
    if (!box || !box.parentNode || done.indexOf(box) !== -1) return;
    done.push(box);
    var note = document.createElement('p');
    note.setAttribute('role', 'note');
    var b = document.createElement('button');
    b.type = 'button';
    if (phone) {
      note.className = 'mac-only-note mac-only-phone';
      b.className = 'mac-link-btn';
      b.setAttribute('data-kc-cta', '');               // the shared "Ask a question" pill steps aside from it
      b.textContent = 'Email yourself the Mac download link';
      b.addEventListener('click', function (e) { after(e, emailLink); });
      note.appendChild(b);
      var req = document.createElement('span');
      req.className = 'mac-only-req';
      req.textContent = RUNS;
      note.appendChild(req);
    } else {
      note.className = 'mac-only-note';
      nextStep(note, true);
      if (kind === 'Windows' && a.firstChild && a.firstChild.nodeType === 3) {     // the Mac file says so beside the Windows button
        a.firstChild.nodeValue = a.firstChild.nodeValue.replace(/Download free(?! for)/, 'Download for Mac');
        var said = a.getAttribute('aria-label');
        if (said) a.setAttribute('aria-label', said.replace(/Download free(?! for)/, 'Download for Mac'));
      }
    }
    box.parentNode.insertBefore(note, box.nextSibling);
  });

  function buyNote() {
    var note = document.createElement('p');
    note.setAttribute('role', 'note');
    note.className = 'mac-only-note mac-buy-note';
    nextStep(note);
    return note;
  }

  // Keep Buy native: the first tap goes to checkout. Guidance sits below the button row, never between Buy and Download, and
  // only where no Download note already says the same thing. The home price card and tiers stay as they are.
  function showBuyNotes() {
    Array.prototype.forEach.call(document.querySelectorAll('a[href*="/buy/outlier"]'), function (a) {
      if (!a.href || !a.parentNode) return;
      if (location.pathname === '/' && a.closest('.price-card, .tier')) return;
      var strip = a.closest('[data-pbox="top"]');
      if (strip && strip.querySelector('a[data-phone-send]')) return;   // the strip's own button already sends the Mac link
      var box = anchorOf(a);
      if (done.indexOf(box) !== -1) return;
      done.push(box);
      box.parentNode.insertBefore(buyNote(), box.nextSibling);
      track('Buy note shown', { platform: kind, page: location.pathname }, true);
    });
  }

  showBuyNotes();
  watchMacClicks();
})();
