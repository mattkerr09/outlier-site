// Run the actual deferred scripts in parser-created DOMs. Keep the hub pending
// until after the first inspection. A blocked bar never gets a mount call.
(async () => {
  // Dec 27: the new home page's Buy button says only "Buy Outlier Pro"; its price is the [data-lt-price] right above it
  // (test_home_says_the_price_early.py). Exactly that button has no price of its own to compare. Every other element must.
  const priced = n => !(n.hasAttribute('data-lt-btn') && n.textContent === 'Buy Outlier Pro');
  const [pages, times, script, bar] = inputs;
  const install = Function('document','Date','setTimeout','clearTimeout','addEventListener',script);
  const runBar = Function('window','Date',bar);
  const parser = new DOMParser();
  for (const [name, html] of Object.entries(pages)) {
    const doc = parser.parseFromString(html,'text/html');
    const all = s => Array.from(doc.querySelectorAll(s));
    const products = all('[data-pro],[data-pbox-regular]:not([data-bundle-price]),[data-lt-price],[data-lt-btn]').filter(priced);
    const links = () => all('a').map(a=>a.getAttribute('href')).join('|');
    const original = links();
    const listeners = {};
    let now, timer, deadline, tick;
    const clock = {now:()=>now, UTC:Date.UTC};
    function check(ok, reason) {
      if (!ok) throw Error(name+' '+new Date(now).toISOString()+' '+reason);
    }
    function inspect([price, hero, bundle, line]) {
      check(products.length && products.every(n => String(n.textContent.match(/\$\d+(?:\.\d+)?/g)) === price),'product '+products.map(n=>n.outerHTML)+' due '+deadline+' now '+now);
      for (const n of all('[data-sale-offer]')) check(n.hidden === !hero && n.textContent === hero,'hero');
      for (const n of all('[data-hero-sale]')) check(n.hidden === !hero && n.textContent === line,'sale line');
      for (const n of all('[data-bundle-price]')) check(n.textContent === bundle,'bundle');
      for (const n of all('.kc-sale')) check(hero && n.textContent.includes(price+' until '),'banner');
      const metadata = all('meta[content],script').map(n=>n.content||n.textContent).join(' ');
      for (const amount of metadata.match(/\$(?:39\b|19\.50|26\.13|79\b|53\.50|71\.69)/g)||[])
        check(amount===price || amount===bundle.split(' ')[0], 'metadata '+amount);
      if (name==='index.html') check(metadata.includes('"price": "'+price.slice(1)+'"'),'paid schema');
      check(links()===original,'link changed');
    }
    function start() {
      install(doc,clock,(fn,delay)=>{
        check(!timer,'overlapping timers');
        timer=fn; deadline=now+delay; return 1;
      },()=>{ timer=null },(event,fn)=>{listeners[event]=fn});
    }
    // Check a cold restore after a price change and a second load of the
    // already-current DOM. Neither a second write nor a link change is needed.
    const cached = parser.parseFromString(html,'text/html');
    const jan = '2026-12-25T05:00:00Z';
    const noop = ()=>{};
    const restore = ()=>install(cached,{now:()=>Date.parse(jan)},noop,noop,noop);
    restore();
    const snapshot = new MutationObserver(noop);
    snapshot.observe(cached,{attributes:true,subtree:true,characterData:true,childList:true});
    restore();
    now=Date.parse(jan);
    check(!snapshot.takeRecords().length,'unexpected hydration write');
    snapshot.disconnect();
    check([...cached.querySelectorAll('[data-pro],[data-pbox-regular]:not([data-bundle-price]),[data-lt-price],[data-lt-btn]')].filter(priced)
      .every(n=>n.textContent.includes(times[jan][0])),'cached page');
    // The original HTML is left in place. No network, no hub, no banner.
    const entries = Object.entries(times);
    now = Date.parse(entries[0][0]);
    start();
    for (const [iso, expected] of entries) {
      now=Date.parse(iso);
      if (timer && now>=deadline) {
        const fn=timer;
        timer=null; fn();
      }
      inspect(expected);
      await Promise.resolve();
    }
    // History and tab restores can jump in either direction without a timer.
    for (const [iso, expected] of entries) {
      now=Date.parse(iso);
      doc.dispatchEvent(new Event('visibilitychange'));
      inspect(expected);
    }
    now=Date.parse(entries[2][0]);
    listeners.pageshow();
    inspect(entries[2][1]);
    // An outdated script can arrive after the correction. It cannot leave
    // a conflicting price on the page at the next paint.
    const stale=doc.createElement('div');
    stale.className='kc-sale';
    stale.textContent='Outlier, $39 until December 31';
    doc.body.prepend(stale);
    for (const n of all('[data-sale-offer]')) { n.textContent=''; n.hidden=true; }
    await Promise.resolve();
    inspect(entries[2][1]);
    check(!stale.parentNode,'stale bar');
    // Release the deferred queue. Use the actual kit in this DOM, including
    // its 30-second refresh. Inspect between the boundary timer and that tick.
    const tag=doc.createElement('script');
    tag.src='/sale-bar.js'; tag.dataset.app='outlier'; doc.head.append(tag);
    runBar({document:doc,setInterval(fn){tick=fn;return 1},clearInterval(){tick=null}},clock);
    await Promise.resolve();
    check(doc.querySelector('.kc-sale'),'late banner did not mount');
    for (const [iso, expected] of entries.slice(3)) {
      now=Date.parse(iso);
      if (timer && now>=deadline) {
        const fn=timer;
        timer=null; fn();
      }
      inspect(expected);
      if(tick) tick();
      await Promise.resolve();
      inspect(expected);
    }
  }
  document.body.textContent='PASS '+Object.keys(pages).length+' pages';
})().catch(e=>{document.body.textContent='FAIL '+e.stack});
