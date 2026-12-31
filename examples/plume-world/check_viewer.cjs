'use strict';
// Check an exported viewer with a local Chromium headless shell and software rendering.
const assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { once } = require('node:events');
const { spawn } = require('node:child_process');
const { pathToFileURL } = require('node:url');
const { waitForDebugger } = require('../../tests/browser_startup.cjs');
const { cdpSession } = require('../../tests/browser_cdp_session.cjs');

async function checkDrift(run,send,expected) {
  const panels=await run(`(()=>{
    const rows=[];
    for(const scene of el('scene').options) {
      el('scene').value=scene.value;
      for(const branch of [0,1]) {
        el('branch').selectedIndex=branch;
        el('branch').dispatchEvent(new Event('change'));
        for(const rule of ['gather','scatter']) {
          const key=rule[0], button=el(key+'Jump'), mark=el(key+'Cell'), label=el(key+'Local');
          el('step').value=0;
          el('step').dispatchEvent(new Event('input'));
          if(!mark.hidden || !label.textContent.includes('No command')) throw Error('Stale initial command');
          let first=null;
          if(!button.disabled) {
            el('play').click();
            button.click();
            first=Number(el('step').value);
            if(el('play').textContent!=='Play' || !button.textContent.endsWith('Step '+first))
              throw Error('Jump did not pause at the advertised step');
          }
          const samples=[];
          for(let k=1;k<=48;k++) {
            el('step').value=k;
            el('step').dispatchEvent(new Event('input'));
            const numbers=label.textContent.match(/[+-]?[0-9.]+/g).map(Number);
            if(mark.hidden || Math.round(parseFloat(mark.style.left)*0.24)!==numbers[0] ||
               Math.round(parseFloat(mark.style.top)*0.24)!==numbers[1]) throw Error('Wrong marker');
            samples.push(numbers);
          }
          rows.push({scene:Number(scene.value),branch,rule,first,samples});
        }
      }
    }
    return rows;
  })()`);
  assert.equal(panels.length,expected.length);
  for(const [i,{samples,...record}] of panels.entries()) {
    const {samples:target,...reference}=expected[i];
    assert.deepEqual(record,reference);
    assert.equal(samples.length,target.length);
    for(const [k,values] of samples.entries()) {
      assert.equal(values.length,5);
      assert.deepEqual(values.slice(0,2),target[k].slice(0,2));
      for(let n=2;n<5;n++) assert(Math.abs(values[n]-target[k][n])<=0.000005000001);
    }
  }
  assert.deepEqual(await run('[firstDrift([100,99,101],100),firstDrift([100,102],100),firstDrift([100,98],100)]'),
    [-1,1,1]);
  const jump=expected.find(r=>r.first>8 && r.branch===1) || expected.find(r=>r.first!==null);
  if(jump) {
    await run(`el('scene').value=${Number(jump.scene)};el('branch').selectedIndex=${Number(jump.branch)};
      el('branch').dispatchEvent(new Event('change'));el(${JSON.stringify(jump.rule[0]+'Jump')}).focus();true`);
    const enter={key:'Enter',code:'Enter',windowsVirtualKeyCode:13};
    await send('Input.dispatchKeyEvent',{...enter,type:'keyDown',text:'\r'});
    await send('Input.dispatchKeyEvent',{...enter,type:'keyUp'});
    assert.equal(await run("Number(el('step').value)"),jump.first);
  }
  return {rollouts:panels.length,crossings:panels.filter(r=>r.first!==null).length,
    keyboard:jump && {scene:jump.scene,branch:jump.branch,step:jump.first}};
}

async function checkBudget(run) {
  return run(`(()=>{
    const jump=(k)=>{el('step').value=k;el('step').dispatchEvent(new Event('input'));};
    if(!data.scenes[0].balances) {
      if(!el('budget').hidden) throw Error('Unexpected source diagnostics');
      return null;
    }
    const original=[el('scene').selectedIndex,el('branch').selectedIndex,Number(el('step').value)];
    let checked=0;
    for(const [i,scene] of data.scenes.entries()) {
      el('scene').selectedIndex=i;
      for(const branch of [0,1]) {
        el('branch').selectedIndex=branch;
        el('branch').dispatchEvent(new Event('change'));
        jump(0);
        if(!['g','s'].every(key=>el(key+'Budget').hidden && el(key+'Source').hidden &&
           !el(key+'Command').textContent && !el(key+'Totals').textContent)) throw Error('Stale source at start');
        for(const k of [1,8,9,48]) {
          jump(k);
          for(const [n,key] of ['g','s'].entries()) {
            const balance=scene.balances[n], src=decode(balance.field);
            const offset=((branch*48)+k-1)*576, field=src.slice(offset,offset+576);
            const [x,y,u,v]=balance.peaks[branch][k-1], mark=el(key+'Source');
            const peak=field[y*24+x], max=Math.max(...field.map(Math.abs));
            const net=field.reduce((s,a)=>s+a,0)/initial;
            const label=el(key+'Command').textContent;
            if(el('budget').hidden || el(key+'Budget').hidden || !el(key+'Heading').textContent.includes(labels[n]) ||
               !el(key+'Change').textContent.endsWith(changes(net)) ||
               Math.abs(peak)!==max || mark.hidden!==(max<1e-6)) throw Error('Budget differs from the frame');
            if(!mark.hidden && (!label.includes('('+x+', '+y+')') ||
               !label.includes('('+u.toFixed(5)+', '+v.toFixed(5)+')') ||
               Math.round(parseFloat(mark.style.left)*0.24)!==x ||
               Math.round(parseFloat(mark.style.top)*0.24)!==y)) throw Error('Wrong source location or command');
            checked++;
          }
        }
      }
    }
    el('scene').selectedIndex=original[0];el('branch').selectedIndex=original[1];
    el('branch').dispatchEvent(new Event('change'));jump(original[2]);
    return checked;
  })()`);
}

async function checkEndpoint(run) {
  return run(`(()=>{
    if(!data.scenes[0].contributions) {
      if(!el('endpoint').hidden) throw Error('Unexpected endpoint display');
      return null;
    }
    const original=[el('scene').selectedIndex,el('branch').selectedIndex,el('step').value];
    let count=0;
    for(const [i,scene] of data.scenes.entries()) {
      el('scene').selectedIndex=i;
      for(const branch of [0,1]) {
        el('branch').selectedIndex=branch;
        el('branch').dispatchEvent(new Event('change'));
        for(const [n,key] of ['g','s'].entries()) {
          const terms=scene.contributions[n][branch];
          if(!terms) {
            if(el(key+'Peak') || errors[n][48]) throw Error('Unexpected perfect endpoint');
            continue;
          }
          const net=terms.local.map((v,j)=>v+terms.routing[j]+terms.residual[j]);
          const peak=net.map(Math.abs).indexOf(Math.max(...net.map(Math.abs)))+1;
          if(el('endpoint').hidden || Math.abs(sum(net)-errors[n][48])>1e-6 ||
             !el(key+'Endpoint').textContent.includes(labels[n])) throw Error('Wrong final error or label');
          el('step').value=0;
          el('step').dispatchEvent(new Event('input'));
          if(el(key+'Focus').getAttribute('visibility')!=='hidden' ||
             !el(key+'Term').textContent.includes('Initial')) throw Error('Stale endpoint selection');
          el('play').click();
          el(key+'Peak').click();
          if(timer || +el('step').value!==peak || +el(key+'Focus').getAttribute('x')!==peak*6 ||
             !el(key+'Term').textContent.includes('Net '+points(net[peak-1]))) throw Error('Wrong peak');
          count++;
        }
      }
    }
    el('scene').selectedIndex=original[0];el('branch').selectedIndex=original[1];
    el('step').value=original[2];el('branch').dispatchEvent(new Event('change'));
    return count;
  })()`);
}

async function main() {
  const [file, screenshot, reference] = process.argv.slice(2);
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
        return Array.from(document.querySelectorAll('main > .grid canvas'),c=>c.toDataURL());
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
    if(await run('Boolean(data.validation)')) {
      summary.updates=await run(`(()=>{
        const v=data.validation, expected=[v.from_step,v.to_step];
        if(el('diagnosis').hidden || !el('panel').textContent.includes('Validation') ||
           el('scores').rows.length!==v.checkpoints.length ||
           !expected.every((step,i)=>document.querySelectorAll('h2.gather,h2.scatter')[i].textContent==='Update '+step) ||
           !v.checkpoints.every((row,i)=>el('scores').rows[i].cells[2].textContent===(100*row.means.endpoint).toFixed(2)+'%'))
          throw Error('Checkpoint labels or scores differ');
        el('diagnosis').querySelector('details').open=true;
        return expected;
      })()`);
      summary.byUpdate=Object.fromEntries(summary.updates.map((step,i)=>[step,i?summary.scatter:summary.gather]));
      delete summary.gather;
      delete summary.scatter;
    }
    summary.endpoints=await checkEndpoint(run);
    summary.balances=await checkBudget(run);
    if(reference) summary.drift=await checkDrift(run,send,JSON.parse(fs.readFileSync(reference,'utf8')));
    if(screenshot) {
      await run('new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))');
      const capture=await send('Page.captureScreenshot',{format:'png'});
      fs.writeFileSync(screenshot,Buffer.from(capture.data,'base64'),{flag:'wx'});
    }
    for(const width of [375,640,960,1440]){
      await size(width,900);
      assert(await run('document.documentElement.scrollWidth<=innerWidth'), 'Horizontal overflow at '+width);
      if(summary.balances) assert(await run(`['g','s'].every((key,i)=>{
        const k=Number(el('step').value), branch=el('branch').selectedIndex;
        const mark=el(key+'Source');
        if(mark.hidden) return el(key+'Command').textContent.includes('below');
        const [x,y]=data.scenes[el('scene').selectedIndex].balances[i].peaks[branch][k-1];
        const area=el(key+'Budget').getBoundingClientRect(), circle=mark.getBoundingClientRect();
        return circle.width>0 && Math.abs(circle.x-area.x-x*area.width/24)<1 &&
               Math.abs(circle.y-area.y-y*area.height/24)<1;
      })`),'Source marker alignment at '+width);
      if(reference) assert(await run(`['g','s'].every(k=>{
        const area=el(k+'Diff').getBoundingClientRect(), square=el(k+'Cell').getBoundingClientRect();
        const [x,y]=el(k+'Local').textContent.match(/\\d+/g).map(Number);
        return Math.abs(square.x-area.x-x*area.width/24)<1 &&
               Math.abs(square.y-area.y-y*area.height/24)<1 &&
               Math.abs(area.width-el('truth').getBoundingClientRect().width)<1;
      })`),'Marker alignment at '+width);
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
