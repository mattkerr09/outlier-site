// apply_offer.py
(()=>{
  let m,d=document,T='textContent',
  go=()=>{
    if(d.hold)return;
    let t=Date.now(),rows=@ROWS@,
    [,,p,h,b,v,q]=rows.find(([s,e])=>s<=t&&t<e)||@DEFAULT@;
    clearTimeout(m);
    let x=rows.flat().find(x=>x>t);
    if(x)m=setTimeout(go,Math.min(x-t,2e9));
    let all=(s,f)=>d.querySelectorAll(s).forEach(f),
    set=(n,k,v)=>{if(n[k]!==v)n[k]=v};
    all('[data-pbox-regular]:not([data-bundle-price]),[data-lt-price],[data-lt-btn],[data-pro]',n=>{
      let a=n.firstChild;
      a?.data&&set(a,T,a.data.replace(/\$\d+(\.\d\d)?/,()=>p))
    });
    all('[data-sale-offer],[data-hero-sale]',n=>{set(n,T,n.tagName=='P'?h&&'O'+h.slice(3)+`. Then ${q}.`:h);set(n,'hidden',!h)});
    all('[data-bundle-price]',n=>set(n,T,b));
    all('meta[content*="$"],script[type="application/ld+json"]',n=>{
      let k=n.content?'content':T,s=n[k];
      for(let [r,y] of [[/@COPY@/g,p],[/@PAID@/g,p.slice(1)+'"'+(v&&', "priceValidUntil": "'+v+'"')],[/@DATED@/g,h.replace(/.*(?= until)/,'')],[/@BUNDLE@/g,b],[/@FREE_PRO@/g,(h.slice(2)||p).replace(/ until|$/,' once$&')]])s=s.replace(r,(_,x)=>x+y);
      set(n,k,s)
    });
    all('body>.kc-sale',n=>h&&n[T].includes(p+' until ')||n.remove());
    d.outlierSale?.(h)
  };
  d.refreshOffer=go;
  go();
  for(let e of['load','pageshow'])addEventListener(e,go);
  let w=n=>n&&new MutationObserver(go).observe(n,{childList:1});
  w(d.querySelector('[data-sale-offer]'));
  d.addEventListener('visibilitychange',go);
  w(d.body)
})();
