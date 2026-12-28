'use strict';
// Check an exported viewer with a local Chromium headless shell and software rendering.
const assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { once } = require('node:events');
const { spawn } = require('node:child_process');
const { pathToFileURL } = require('node:url');
const { waitForDebugger } = require('../../tests/browser_startup.cjs');
const { cdpSession } = require('../../tests/browser_cdp_session.cjs');

async function main() {
  const [file, screenshot] = process.argv.slice(2);
  assert(file && process.env.BROWSER, 'Set BROWSER to a Chromium executable and supply an exported viewer.');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'plume-browser-'));
  const child = spawn(process.env.BROWSER, ['--headless','--disable-gpu','--disable-background-networking',
    '--no-first-run','--remote-debugging-port=0','--user-data-dir='+tmp,'about:blank'], {stdio:'ignore'});
  let socket;
  try {
    const port = await waitForDebugger(child, path.join(tmp, 'DevToolsActivePort'));
    const page = (await (await fetch('http://127.0.0.1:'+port+'/json')).json()).find(t=>t.type==='page');
    socket = new WebSocket(page.webSocketDebuggerUrl);
    await once(socket, 'open');
    const errors = [];
    const {send} = cdpSession(socket, {timeoutMs:30000, onEvent:e=>{
      if(e.method==='Runtime.exceptionThrown') errors.push(e.params.exceptionDetails.text);
      if(e.method==='Network.requestWillBeSent' && /^https?:/.test(e.params.request.url)) errors.push(e.params.request.url);
    }});
    const run = async expression=>{
      const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
      assert(!r.exceptionDetails, JSON.stringify(r.exceptionDetails));
      return r.result.value;
    };
    for(const domain of ['Runtime','Page','Network']) await send(domain+'.enable');
    const size=(width,height)=>send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<600});
    await size(1120,1100);
    await send('Page.navigate',{url:pathToFileURL(path.resolve(file)).href});
    for(let i=0;i<200;i++){
      if(await run('document.readyState==="complete" && typeof render==="function"')) break;
      await new Promise(resolve=>setTimeout(resolve,50));
    }
    assert.deepEqual(errors,[]);
    const summary=await run(`(async()=>{
      const row = (k,b)=>{
        el('step').value=k;
        el('branch').selectedIndex=b;
        el('branch').dispatchEvent(new Event('change'));
        return Array.from(document.querySelectorAll('canvas'),c=>c.toDataURL());
      };
      const first=row(8,0), second=row(8,1), last=row(48,0), turn=row(48,1);
      const different=(a,b)=>a.filter((x,i)=>x!==b[i]).length;
      const count=el('scene').length;
      let changed=0;
      let previous=turn;
      for(let i=1;i<count;i++){
        el('scene').selectedIndex=i;
        el('scene').dispatchEvent(new Event('change'));
        const start=row(8,0), fork=row(8,1), straight=row(48,0), end=row(48,1);
        changed=different(previous,end);
        if(different(start,fork)!==0 || different(straight,end)!==5 ||
           different(start,straight)!==5 || changed!==5)
          throw new Error('Unexpected rendering for scene '+el('scene').value);
        previous=end;
      }
      if(count>1){
        el('scene').selectedIndex=0;
        el('scene').dispatchEvent(new Event('change'));
      }
      el('play').click();
      await new Promise(resolve=>setTimeout(resolve,360));
      el('play').click();
      const advanced=Number(el('step').value);
      el('step').value=48;
      el('step').dispatchEvent(new Event('input'));
      return {count,shared:different(first,second),after:different(last,turn),time:different(first,last),changed,
        advanced,position:el('position').value,scene:el('scene').value,gather:el('gScore').textContent,
        scatter:el('sScore').textContent};
    })()`);
    assert.equal(summary.shared,0);
    assert.equal(summary.after,5);
    assert.equal(summary.time,5);
    if(summary.count>1) assert.equal(summary.changed,5);
    assert(summary.advanced>0 && summary.advanced<48);
    assert.equal(summary.position,'Step 48 / 48');
    if(screenshot) {
      const capture=await send('Page.captureScreenshot',{format:'png'});
      fs.writeFileSync(screenshot,Buffer.from(capture.data,'base64'),{flag:'wx'});
    }
    for(const width of [375,640,960,1440]){
      await size(width,900);
      assert(await run('document.documentElement.scrollWidth<=innerWidth'), 'Horizontal overflow at '+width);
    }
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify(summary));
  } finally {
    if(socket) socket.close();
    if (child.exitCode===null && child.signalCode===null) {
      const ended=once(child,'exit');
      child.kill();
      await ended;
    }
    fs.rmSync(tmp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
