// The one way to press a Buy button in a test (M-125): a browser with no route to the internet.
//   const { launchSealed } = require('…/sealed.cjs');
//   const browser = await launchSealed(playwright.webkit, { local: ['127.0.0.1:' + port] });   // your own test server, if you have one
// Everything goes to a proxy that isn't there, except the test servers named in `local`. It is proved before you get the browser.
// Page rules (page.route) may still answer requests, but they are never the seal: a Cmd-click opens a tab they don't cover.
const DEAD = 'http://127.0.0.1:9';
const CANARIES = ['https://example.com/', 'http://example.com/'];

function bypass(local, name) {
  for (const l of local) if (!/^127\.0\.0\.1:\d+$/.test(l)) throw new Error(`sealed: only a test server on this computer may be reached, as 127.0.0.1:<port>, not "${l}"`);
  // Chromium takes the last rule that fits: without <-loopback> first, Playwright adds it last and the test server is cut off too.
  // Firefox and Safari's engine know only whole hosts here, so there it is this computer with every port, and nothing else.
  return (name === 'chromium' ? ['<-loopback>', ...local] : ['127.0.0.1']).join(',');
}

async function reached(browser, url, ms = 8000) {
  const context = await browser.newContext({ serviceWorkers: 'block' });
  const page = await context.newPage();
  try { await page.goto(url, { timeout: ms, waitUntil: 'commit' }); return true; }
  catch (e) {
    // A slow answer is no proof of a seal; only a refused connection is.
    if (/Timeout/i.test(String(e))) throw new Error(`sealed: no answer about ${url}, so nothing is proved`);
    return false;
  } finally { await context.close(); }
}

async function prove(browser, outside = CANARIES) {
  for (const url of outside) if (await reached(browser, url)) throw new Error(`sealed: ${url} could be reached. Nothing was pressed.`);
}

/** For playwright.config: `use: { proxy: sealedProxy('webkit', ['127.0.0.1:5173']) }` in every project, and
    `globalSetup: require.resolve('…/sealed.cjs')`, which proves each project's seal before the first test. */
function sealedProxy(name, local = []) {
  const list = local.length ? bypass(local, name) : '';
  return { server: DEAD, ...(list ? { bypass: list } : {}) };
}

async function setup(config) {
  const playwright = require(require.resolve('playwright', { paths: [config.rootDir || process.cwd(), __dirname] }));
  for (const project of config.projects) {
    const { browserName = 'chromium', proxy, launchOptions = {} } = project.use;
    if (proxy?.server !== DEAD || launchOptions.proxy) throw new Error(`sealed: project "${project.name}" has a way out`);
    const browser = await playwright[browserName].launch({ ...launchOptions, headless: true, proxy });
    try { await prove(browser); } finally { await browser.close(); }
    console.log(`sealed: ${project.name || browserName}, no route to the internet`);
  }
}

async function launchSealed(type, { local = [], outside = CANARIES, ...options } = {}) {
  if (options.proxy) throw new Error('sealed: the proxy is the seal, leave it out');
  const args = (options.args || []).filter((a) => /proxy|host-resolver/i.test(a));
  if (args.length) throw new Error(`sealed: these would change the route: ${args}`);
  const browser = await type.launch({ headless: true, ...options, proxy: sealedProxy(type.name(), local) });
  try { await prove(browser, outside); } catch (e) { await browser.close(); throw e; }
  const open = browser.newContext.bind(browser);      // a context can bring its own proxy, which would be a way out
  browser.newContext = (o = {}) => { if (o.proxy) throw new Error('sealed: a context may not have its own proxy'); return open(o); };
  console.log(`sealed: ${type.name()}, no route to the internet`);
  return browser;
}

module.exports = Object.assign(setup, { launchSealed, sealedProxy, DEAD });
