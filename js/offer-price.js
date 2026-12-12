// Mirror the shared offer even when a visitor has dismissed the banner.
// Keep the original text nodes for expiry. Never change links or bundle prices.
(() => {
  const output = document.createElement('span');
  output.hidden = true;
  const offer = document.createElement('span');
  offer.setAttribute('data-sale-offer', '');
  output.append(offer);
  document.body.append(output);

  const targets = new Map();
  const selector = '[data-pbox-regular]:not([data-bundle-price]), [data-lt-price], [data-lt-btn], .pbox-price';
  const areas = new Set(document.querySelectorAll(selector));
  for (const bundle of document.querySelectorAll('[data-bundle-price]')) {
    const paragraph = bundle.closest('p');
    if (paragraph) areas.add(paragraph);
  }
  for (const element of areas) {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.parentElement.closest('[data-bundle-price]') && /\$39(?![\d.])/.test(node.data)) {
        targets.set(node, node.data);
      }
    }
  }
  function update() {
    const price = offer.textContent.match(/\$\d+\.\d\d\b/);
    for (const [node, original] of targets) {
      const text = price ? original.replace(/\$39(?![\d.])/g, price[0]) : original;
      if (node.data !== text) node.data = text;
    }
  }
  new MutationObserver(update).observe(offer, {childList: true, characterData: true, subtree: true});
})();
