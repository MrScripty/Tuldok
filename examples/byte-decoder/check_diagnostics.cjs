'use strict';
// Check a script-free report with GPU acceleration disabled.
const assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const {pathToFileURL} = require('node:url');
const {waitForDebugger} = require('../../tests/browser_startup.cjs');
const {cdpSession} = require('../../tests/browser_cdp_session.cjs');

async function check() {
  const [file, shots] = process.argv.slice(2);
  assert(file && process.env.BROWSER, 'Supply an exported HTML file and set BROWSER to Chromium.');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(),'decoder-report-'));
  const child = spawn(process.env.BROWSER, ['--headless','--disable-gpu','--disable-background-networking',
    '--no-first-run','--remote-debugging-port=0','--user-data-dir='+tmp,'about:blank'], {stdio:'ignore'});
  let socket;
  try {
    const port = await waitForDebugger(child, path.join(tmp,'DevToolsActivePort'));
    const pages = await (await fetch('http://127.0.0.1:'+port+'/json')).json();
    socket = new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
    await once(socket,'open');
    const errors = [];
    const {send} = cdpSession(socket,{timeoutMs:15000,onEvent:event=>{
      if (event.method==='Runtime.exceptionThrown') errors.push(event.params.exceptionDetails.text);
      if (event.method==='Network.requestWillBeSent' && !event.params.request.url.startsWith('file:'))
        errors.push(event.params.request.url);
    }});
    for (const name of ['Page','Runtime','Network']) await send(name+'.enable');
    const run = async expression=>{
      const r = await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
      assert(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));
      return r.result.value;
    };
    const key = async (key,code,n)=>{
      for (const type of ['keyDown','keyUp']) await send('Input.dispatchKeyEvent',{type,key,code,windowsVirtualKeyCode:n});
    };
    for (const width of [1440,390]) {
      await send('Emulation.setDeviceMetricsOverride',{width,height:975,deviceScaleFactor:1,mobile:width<600});
      await send('Page.navigate',{url:pathToFileURL(path.resolve(file)).href});
      await run('new Promise(resolve=>document.readyState==="complete"?resolve():addEventListener("load",resolve,{once:true}))');
      assert.equal(await run('document.scripts.length'),0);
      assert.equal(await run('document.querySelectorAll("section:first-of-type tbody tr").length'),32);
      assert.equal(await run('document.querySelectorAll("polyline").length'),2);
      assert(await run('document.querySelector(".chosen").offsetHeight>0'));
      if (shots) {
        const png = await send('Page.captureScreenshot',{format:'png'});
        fs.writeFileSync(path.join(shots,width+'.png'),Buffer.from(png.data,'base64'),{flag:'wx'});
      }
      await run('document.querySelector("#chosen").focus()');
      await key('ArrowRight','ArrowRight',39);
      assert(await run('document.querySelector("#last").checked && !document.querySelector(".chosen").offsetHeight'));
      assert.equal(await run('document.querySelectorAll(".last svg path").length'),4);
      assert(await run('document.querySelector(".last").innerText.includes("query 127")'));
      await run('document.querySelector("summary").focus()');
      await key(' ','Space',32);
      assert(await run('document.querySelector("details").open'));
      await run('document.querySelectorAll("details").forEach(d=>d.open=true)');
      assert.deepEqual(await run('[...document.querySelectorAll("main,article,table,pre,section")].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.tagName)'),[]);
      assert(await run('document.documentElement.scrollWidth<=innerWidth'));
      console.log('Verified keyboard navigation, plots, case rows and layout at '+width+' px.');
    }
    assert.deepEqual(errors,[]);
  } finally {
    if (socket) socket.close();
    if (child.exitCode===null && child.signalCode===null) {
      const ended = once(child,'exit');
      child.kill();
      await ended;
    }
    fs.rmSync(tmp,{recursive:true,force:true});
  }
}
check().catch(error=>{console.error(error);process.exitCode=1;});
