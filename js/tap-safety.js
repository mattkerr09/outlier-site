// Runs before the deferred kit and hub. Keep the visible offer and the
// destination stable until the browser either cancels or delivers the tap.
(() => {
  const d = document;
  const actions = 'a[href*="/buy/"],a[href*="/dl/"],[data-send-mac-link],.mac-link-btn,.mac-link-line';
  let press, preview, dismissed;
  const show = () => d.outlierShowSale() && dismissed !== d.outlierSaleCode();

  function reserveSaleSpace(visible) {
    const classes = d.documentElement.classList;
    if (classes.contains('kc-sale-space') !== visible) classes.toggle('kc-sale-space', visible);
  }

  // Use the same generated offer as the page while waiting for the full
  // countdown and Copy controls. Never leave two banners on screen.
  d.outlierSale = hero => {
    const visible = show();
    if (!press) reserveSaleSpace(visible);
    if (!hero || !visible || d.querySelector('body > .kc-sale:not(.kc-sale-preview)')) {
      preview?.remove();
      preview = null;
      return;
    }
    if (!preview) {
      preview = d.createElement('div');
      preview.className = 'kc-sale kc-sale-preview';
      preview.setAttribute('role', 'region');
      preview.setAttribute('aria-label', 'Outlier sale');
      const close = d.createElement('button');
      close.type = 'button';
      close.textContent = '×';
      close.setAttribute('aria-label', 'Hide the sale bar');
      preview.append(d.createElement('span'), close);
      d.body.prepend(preview);
    }
    const label = preview.firstChild;
    const text = 'Outlier' + hero;
    if (label.textContent !== text) label.textContent = text;
  };
  d.addEventListener('click', e => {
    if (!e.target.closest?.('.kc-sale [aria-label="Hide the sale bar"]')) return;
    dismissed = d.outlierSaleCode();
    try { sessionStorage.setItem('kc-sale-hidden-' + dismissed, '1'); } catch (_) {}
    d.refreshOffer?.();
  }, true);

  // Mirror the hub's public landing-source labels before a delayed sweep.
  // Leave partner IDs, storage, and click confirmation entirely to the hub.
  d.addEventListener('readystatechange', () => {
    if (d.readyState !== 'interactive' ||
        !d.querySelector('script[src="https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js"]')) return;
    const q = new URLSearchParams(location.search);
    const sources = /^(producthunt|product_hunt|ph|hackernews|hn|reddit|twitter|x|youtube|github|betalist|indiehackers|newsletter|linkedin|facebook|instagram|tiktok|google|bing|chatgpt|claude|claude-directory|claude-connector|chatgpt-directory|perplexity|discord|meta)$/i;
    const editorial = /^(geographyrealm|usngcenter|changelog|fstoppers|searchengineland|culturedkiwi|kennettlibrary|oakpark|worcesterlibrary|bavc|entrefilmcenter)$/;
    let source = (q.get('utm_source') || '').toLowerCase();
    if (source === 'chatgpt.com') source = 'chatgpt';
    if (source === 'claude.ai') source = 'claude';
    if (!sources.test(source) && !editorial.test(source)) source = '';
    for (const key of ['ref', 'via']) {
      const value = q.get(key);
      if (sources.test(value)) source = value.toLowerCase();
    }
    if (!source) return;
    for (const a of d.querySelectorAll('a[href]')) {
      if (a.origin !== location.origin || !/^\/(buy|dl)\/outlier$/.test(a.pathname)) continue;
      const url = new URL(a.href);
      const key = a.pathname.startsWith('/dl/') ? 'ls' : 'metadata_landing_source';
      if (!url.searchParams.has(key)) {
        url.searchParams.set(key, source);
        a.href = url.href;
      }
    }
  });

  // js/offer-price.js changes nothing while d.hold is set. A label that changes under the finger can shrink away from it, and Safari
  // sends no click when the pressed text is replaced. The page catches up as soon as the press is over.
  function finish() {
    if (!press) return;
    d.hold = false;
    setTimeout(() => d.refreshOffer?.(), 0);
    press.observer?.disconnect();
    for (const restore of press.restore) restore();
    press = null;
    reserveSaleSpace(show());
  }

  function start(e) {
    finish();
    const a = e.target.closest?.(actions);
    if (!a) return;
    const state = press = { a, restore: [] };
    d.hold = true;
    setTimeout(() => { if (state === press) finish(); }, 5000);   // a press that never ends must not keep an old price
    // Hold the row even if the sale expires and its label gets shorter.
    for (const n of d.querySelectorAll('.hero-top-cta [data-buy], [data-hero-sale]')) {
      if (n.hidden) continue;
      const { minHeight, minWidth, display } = n.style;
      const rect = n.getBoundingClientRect();
      n.style.minHeight = rect.height + 'px';
      if (n.hasAttribute('data-hero-sale')) n.style.display = 'block';
      else n.style.minWidth = rect.width + 'px';
      state.restore.push(() => Object.assign(n.style, { minHeight, minWidth, display }));
    }
    if (!a.href) return;
    // A late partner sweep may still add metadata. The hub decorates again
    // on click, after this observer disconnects.
    const href = a.href;
    state.observer = new MutationObserver(() => {
      if (a.href === href) return;
      const old = new URL(href);
      const next = new URL(a.href, location.href);
      if (old.origin !== next.origin || old.pathname !== next.pathname ||
          old.searchParams.get('to') !== next.searchParams.get('to')) {
        state.cancelled = true;
        return;
      }
      a.href = href;
    });
    state.observer.observe(a, { attributes: true, attributeFilter: ['href'] });
  }

  addEventListener('pointerdown', start, true);
  addEventListener('touchstart', e => { if (!window.PointerEvent) start(e); }, true);
  for (const name of ['pointercancel', 'touchcancel']) {
    addEventListener(name, () => { if (press) press.cancelled = true; }, true);
  }
  // A scroll or a release outside the target can end without a click.
  for (const name of ['pointerup', 'touchend', 'pointercancel', 'touchcancel']) {
    addEventListener(name, () => {
      const state = press;
      setTimeout(() => { if (state === press) finish(); }, 800);
    }, true);
  }

  // A microtask can run between two native event listeners. Wait for the
  // next task, or pagehide on an immediate same-tab navigation.
  const pending = new Set();
  addEventListener('pagehide', () => { for (const run of pending) run(); finish(); });
  function afterDispatch(action) {
    const run = () => { if (pending.delete(run)) action(); };
    pending.add(run);
    setTimeout(run, 0);
  }
  d.afterOutlierClick = (e, action) => {
    if (!e.isTrusted || e.defaultPrevented) return;
    afterDispatch(() => { if (!e.defaultPrevented) action(); });
  };
  d.onOutlierSend = (button, action) => {
    button.addEventListener('click', e => d.afterOutlierClick(e, action));
  };
  addEventListener('click', e => {
    const a = e.target.closest?.(actions);
    if (!a) return;
    // A price change never stops a press: checkout charges the right one. Only a cancelled press, or one
    // that began elsewhere, is dropped.
    const wrong = press && (press.cancelled || press.a !== a);
    finish();
    if (wrong || e.defaultPrevented) {
      e.preventDefault();
      e.stopImmediatePropagation();
      return;
    }
    if (!a.href || !e.isTrusted) return;
    // The shared hub stamps during capture, even on a later cancellation.
    // Never leave its confirmation on a reusable or copied link.
    const before = a.href;
    if (new URL(before).searchParams.has('ct')) return;
    afterDispatch(() => {
      if (!a.href || a.href === before) return;
      const url = new URL(a.href);
      if (url.searchParams.get('ct') !== '1') return;
      url.searchParams.delete('ct');
      a.href = e.defaultPrevented ? before : url.href;
    });
  }, true);
})();
