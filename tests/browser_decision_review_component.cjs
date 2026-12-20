'use strict';
// Real renderer/component acceptance only: no server, database, job or live-run claim.
const assert = require('node:assert/strict'), fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { spawnSync } = require('node:child_process');
const root = path.resolve(__dirname, '..'), temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'decision-review-browser-'));
const candidates = [process.env.BROWSER, '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'];
const browser = candidates.find(p => p && fs.existsSync(p));
assert.ok(browser, 'Install a browser through the existing test environment; no download is attempted.');
const value = { format: 'tuldok_decision_review_v1', reference: 'steps/candidate', scientific_verification: false,
  retained: { state: 'recorded', producer: { run: 'a'.repeat(32), commit: 'b'.repeat(40) }, output: {name:'cases',verification:'not-read'} },
  latest_attempt: { state: 'failed', run: 'c'.repeat(32), commit: 'd'.repeat(40), exit_status: 1 }, relation: 'different-attempt',
  input_check: {state:'not-requested'}, proposed_next_step: {state:'authored',text:'Review the corrected group identities before proposing a new evaluation.'},
  notice: 'Recorded metadata only. No work is approved or launched.' };
const html = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Decision Review component</title><style>body{font:16px system-ui;margin:24px;background:#f4f6f8;color:#17212b}button,select,textarea{font:inherit}</style><style>${fs.readFileSync(path.join(root,'static/project-workspace/decision-review.css'),'utf8')}</style><main id="main"></main><script>${fs.readFileSync(path.join(root,'static/project-workspace/decision-review.js'),'utf8')}
const value=${JSON.stringify(value)}; const panel=TuldokDecisionReview.mount([{kind:'step',reference:'steps/candidate',title:'Candidate'}],async()=>value); document.querySelector('main').append(panel);panel.querySelector('select').value='steps/candidate';panel.querySelector('button').click();setTimeout(()=>{const good=document.documentElement.scrollWidth<=innerWidth&&document.querySelectorAll('.decision-grid').length===1&&document.body.textContent.includes('not verified')&&document.querySelector('button').disabled===false;document.body.dataset.test=good?'passed':'failed';},100);</script></html>`;
const file=path.join(temporary,'component.html');fs.writeFileSync(file,html);
for(const width of [720,1440]){
 const result=spawnSync(browser,['--headless','--no-sandbox','--disable-gpu','--allow-file-access-from-files','--virtual-time-budget=1200',`--window-size=${width},1100`,`--screenshot=${path.join(temporary, width+'.png')}`,'--dump-dom','file://'+file],{encoding:'utf8',maxBuffer:2*1024*1024});
 assert.equal(result.status,0,result.stderr);assert.match(result.stdout,/data-test="passed"/,`Component failed at ${width}px`);
}
console.log('PASS Decision Review renderer: 720px and 1440px, read-only response, no horizontal overflow. Screenshots: '+temporary);
