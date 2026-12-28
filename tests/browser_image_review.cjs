// Run by test_tuldok_project_image_review on its own disposable HTML files.
'use strict';
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const {pathToFileURL} = require('node:url');
const {waitForDebugger} = require('./browser_startup.cjs');
const {cdpSession} = require('./browser_cdp_session.cjs');
const page = path.resolve(process.argv[2]);
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tu-image-pairs-'));
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(predicate) {
  for (let i = 0; i < 200; i++) {
    if (await predicate()) return;
    await sleep(50);
  }
  throw Error('Timed out waiting for ' + predicate);
}
async function main() {
  const errors = [];
  const browser = spawn(process.env.BROWSER, ['--headless', '--disable-gpu', '--no-sandbox', '--no-first-run',
    '--disable-background-networking', '--remote-debugging-port=0', '--user-data-dir=' + dir, 'about:blank'],
    {stdio:'ignore', env:{...process.env, XDG_CONFIG_HOME:dir, XDG_CACHE_HOME:dir}});
  let session;
  try {
    const port = await waitForDebugger(browser, path.join(dir, 'DevToolsActivePort'));
    const target = (await (await fetch('http://127.0.0.1:' + port + '/json')).json()).find(x => x.type === 'page');
    const socket = new WebSocket(target.webSocketDebuggerUrl);
    await once(socket, 'open');
    session = cdpSession(socket, {onEvent: ({method,params}) => {
      if (method === 'Runtime.exceptionThrown') errors.push(params.exceptionDetails);
      if (method === 'Log.entryAdded' && params.entry.level === 'error') errors.push(params.entry.text);
      if (method === 'Network.requestWillBeSent' && /^(https?|wss?):/.test(params.request.url)) errors.push(params.request.url);
    }});
    const {send} = session;
    const evaluate = async expression => {
      const result = await send('Runtime.evaluate', {expression, awaitPromise:true, returnByValue:true});
      if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
      return result.result.value;
    };
    for (const name of ['Page','Network','Runtime','Log']) await send(name+'.enable');
    await send('Network.emulateNetworkConditions', {offline:true, latency:0, downloadThroughput:0, uploadThroughput:0});
    await send('Browser.setDownloadBehavior', {behavior:'allow', downloadPath:path.dirname(page)});
    await send('Page.navigate', {url:pathToFileURL(page).href});
    await until(() => evaluate('document.querySelector("#jump")?.options.length > 0'));
    await evaluate('Promise.all(Array.from(document.images,i=>i.decode())).then(()=>true)');
    const count = await evaluate('document.querySelector("#jump").options.length');
    for (const [width,height,scheme] of [[1360,900,'light'], [390,844,'dark']]) {
      await send('Emulation.setDeviceMetricsOverride', {width,height,deviceScaleFactor:1,mobile:false});
      await send('Emulation.setEmulatedMedia', {features:[{name:'prefers-color-scheme',value:scheme}]});
      assert.ok(await evaluate('document.documentElement.scrollWidth <= innerWidth'));
      assert.ok(await evaluate('Array.from(document.images).every(i=>i.clientWidth>0 && i.clientHeight>0)'));
      if (process.env.TULDOK_QA_OUTPUT_ROOT) {
        fs.mkdirSync(process.env.TULDOK_QA_OUTPUT_ROOT, {recursive:true});
        const shot = await send('Page.captureScreenshot', {format:'png', captureBeyondViewport:false});
        fs.writeFileSync(path.join(process.env.TULDOK_QA_OUTPUT_ROOT, 'review-'+count+'-'+width+'.png'),
                         Buffer.from(shot.data, 'base64'));
      }
    }
    const press = async id => {
      await evaluate('document.getElementById(' + JSON.stringify(id) + ').focus()');
      for (const type of ['keyDown','keyUp']) {
        await send('Input.dispatchKeyEvent', {type, key:'Enter',code:'Enter',windowsVirtualKeyCode:13,
          text:type === 'keyDown' ? '\r' : undefined});
      }
    };
    const settings = () => evaluate('JSON.parse(document.querySelector("#links").value)');
    assert.deepEqual(await settings(), {});
    await press('expand');
    assert.equal(await evaluate('document.querySelector("#expand").ariaPressed'), 'true');
    assert.ok(await evaluate('document.images[0].clientWidth >= 768 && document.documentElement.scrollWidth <= innerWidth'));
    await press('expand');
    await press('same');
    assert.equal((await settings()).image_links.length, 1);
    await press('pending');
    assert.deepEqual(await settings(), {});
    if (count > 1) {
      await press('different');
      await press('next');
      assert.match(await evaluate('document.querySelector("#comparison").textContent'), /Rank 2/);
    }
    await press('same');
    if (count === 4) {
      await press('next');
      assert.equal(await evaluate('document.querySelector("#different").ariaPressed'), 'true');
      await press('next');
      assert.equal(await evaluate('document.querySelector("#same").ariaPressed'), 'true');
      assert.equal((await settings()).image_links.length, 1);
    }
    await press('save');
    await until(() => fs.existsSync(path.join(path.dirname(page),'image-review.json')));
    assert.deepEqual(errors, []);
  } finally {
    session?.close();
    if (browser.exitCode === null && browser.signalCode === null) {
      const ended = once(browser,'exit');
      browser.kill('SIGTERM');
      await ended;
    }
    fs.rmSync(dir, {recursive:true,force:true});
  }
}
main().catch(error => {console.error(error); process.exitCode=1;});
