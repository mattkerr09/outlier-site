// apply_offer.py
(()=>{
let m,d=document,T='textContent',
go=()=>{
if(d.hold)return;
let t=Date.now(),rows=[[1796545004000,1798174799000,"$19.50",", 50% off, only $19.50 until December 24","$48.50 once through December 24","2026-12-24"],[1798174800000,1801457999000,"$26.13",", 33% off, only $26.13 until January 31","$64.99 once through January 31","2027-01-31"]],
[,,p,h,b,v]=rows.find(([s,e])=>s<=t&&t<e)||[,,"$39","","$69 once",""];
clearTimeout(m);
let x=rows.flat().find(x=>x>t);
if(x)m=setTimeout(go,Math.min(x-t,2e9));
let all=(s,f)=>d.querySelectorAll(s).forEach(f),
set=(n,k,v)=>{if(n[k]!==v)n[k]=v};
all('[data-pbox-regular]:not([data-bundle-price]),[data-lt-price],[data-lt-btn],[data-pro]',n=>{
let a=n.firstChild;
a?.data&&set(a,T,a.data.replace(/\$\d+(\.\d\d)?/,()=>p))
});
all('[data-sale-offer],[data-hero-sale]',n=>{set(n,T,n.tagName=='P'?h.slice(2):h);set(n,'hidden',!h)});
all('[data-bundle-price]',n=>set(n,T,b));
all('meta[content*="$"],script[type="application/ld+json"]',n=>{
let k=n.content?'content':T,s=n[k];
for(let [r,y] of [[/(Lifetime Licence (at |\()|Outlier is (a Mac app for )?|Pro is a one-time (purchase: )?|Plus tiers for |The (?=\$[\d.]+ lifetime licence))\$\d+(\.\d\d)?/g,p],[/("name":\s*"Outlier Lifetime Licence",\s*"price":\s*")[\d.]+"(,\s*"priceValidUntil":\s*"[\d-]+")?/g,p.slice(1)+'"'+(v&&', "priceValidUntil": "'+v+'"')],[/((Plus tiers|Mac app) for \$[\d.]+ once)( until \w+ \d+)?/g,h.replace(/.*(?= until)/,'')],[/(the bundle is )\$[\d.]+ once( through \w+ \d+)?/g,b],[/(Free to start\. Pro is ).*? once( until \w+ \d+)?/g,(h.slice(2)||p).replace(/ until|$/,' once$&')]])s=s.replace(r,(_,x)=>x+y);
set(n,k,s)
});
all('body>.kc-sale',n=>h&&n[T].includes(p+' until ')||n.remove());
d.outlierSale?.(h)
};
d.refreshOffer=go;
go();
for(let e of['load','pageshow'])addEventListener(e,go);
let w=n=>n&&new MutationObserver(go).observe(n,{childList:true});
w(d.querySelector('[data-sale-offer]'));
d.addEventListener('visibilitychange',go);
w(d.body)
})();
