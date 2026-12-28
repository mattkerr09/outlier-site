const { chromium } = require('playwright');
const { launchSealed } = require('./sealed.cjs');      // an exact copy of ops/kit/sealed-buy (M-125)
const assert=require('node:assert/strict'), fs=require('node:fs'),path=require('node:path');
// Run from the site root. All requests resolve to local fixtures or are blocked.
const root=path.resolve(__dirname, '..');
(async()=>{
const browser=await launchSealed(chromium,{args:['--mute-audio']});
try {
for(const width of [375,1280]){
 const p=await browser.newPage({viewport:{width,height:width===375?667:850},serviceWorkers:'block'});
 await p.route('**/*',route=>{
  let u=new URL(route.request().url()), file=path.resolve(root,'.'+decodeURIComponent(u.pathname)+(u.pathname.endsWith('/')?'index.html':''));
  if(u.origin==='https://outlier.host' && file.startsWith(root+'/')&&/\.(html|css|js|woff2)$/.test(file)&&fs.existsSync(file))return route.fulfill({path:file});
  return route.abort();
 });
 await p.clock.install({time:new Date('2026-12-12T17:00:00Z')});
 for(const slug of ['','pricing/','download/','learn/what-is-127-0-0-1-8766/','learn/does-chatgpt-use-a-data-center/']){
  await p.goto('https://outlier.host/'+slug);
  await p.evaluate(()=>sessionStorage.clear());
  await p.reload();
  const inspect=()=>p.evaluate(()=>{let s=document.body.innerText;let a=[...document.links].filter(l=>l.href.includes('/buy/outlier'));return [s.match(/\$39(?!\d)/g)?.length||0,s.match(/\$19\.50/g)?.length||0,Math.round(a[0].getBoundingClientRect().bottom),document.documentElement.scrollWidth-innerWidth,a.map(l=>l.href)]});
  if (slug === 'pricing/' || slug === 'download/') {
    const bundles = await p.locator('[data-bundle-price]').allTextContents();
    assert.ok(bundles.length && bundles.every(text=>text.startsWith('$48.50 once')));
  }
  let before=await inspect();console.log(width,slug||'home',before.slice(0,4));
  if (!slug || slug === 'pricing/' || slug === 'download/') assert.ok(before[2] <= (width === 375 ? 667 : 850));
  assert.equal(before[0],0);assert.ok(before[1]>0);assert.ok(before[3]<=1);assert.ok(before[4].length);
  if(await p.locator('body > .kc-sale').count())await p.locator('button[aria-label="Hide the sale bar"]').click();
  await p.reload();
  let after=await inspect();assert.equal(after[0],0);assert.ok(after[1]>0);
  await p.clock.setSystemTime(new Date('2027-01-03T17:00:00Z')); await p.clock.fastForward(31000);
  assert.match(await p.locator('body').innerText(),/\$26\.13/);
  await p.clock.setSystemTime(new Date('2027-02-03T17:00:00Z')); await p.clock.fastForward(31000);let end=await inspect();assert.ok(end[0]>0);assert.equal(end[1],0);assert.deepEqual(end[4],before[4]);assert.doesNotMatch(await p.locator('body').innerText(),/\$26\.13/);
  await p.clock.setSystemTime(new Date('2026-12-12T17:00:00Z'));
 }
 await p.close();
}
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
