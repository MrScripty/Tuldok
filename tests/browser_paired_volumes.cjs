// Run with a Lab-produced .tvol containing a failure before its last sample.
// Chromium reads the local file directly. No project server or data upload.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

async function check() {
  const path = process.argv[2], bytes = fs.readFileSync(path);
  const offset = 4 + bytes.readUInt32LE(0);
  const m = JSON.parse(bytes.subarray(4,offset));
  const failure = m.frames.find(f => f.error > m.threshold);
  assert.ok(failure && failure.seconds < m.frames.at(-1).seconds);
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(pathToFileURL('static/project-workspace/volumes.html').href);
    await page.setInputFiles('#file', path);
    const wait = text => page.waitForFunction(
      word => document.querySelector('#status').textContent.includes(word), text, {timeout:5000});
    await wait('matches');
    const views = () => page.locator('canvas').evaluateAll(all => all.map(c => c.toDataURL()));
    const initial = await views();
    assert.equal(initial[0],initial[1]);
    await page.click('#jump');
    await wait('matches');
    assert.equal(await page.innerText('#stamp'),failure.seconds+' s');
    const pair = await views();
    assert.notEqual(pair[0],pair[1]);
    await page.press('#orbit','ArrowRight');
    const rotated = await views();
    for (let i=0;i<2;i++) assert.notEqual(rotated[i],pair[i]);
    await page.setInputFiles('#file',{name:'missing.tvol',mimeType:'application/octet-stream',
      buffer:bytes.subarray(0,-1)});
    await wait('matches');
    await page.press('#time','End');
    await wait('Missing paired frame');
    assert.ok(await page.locator('canvas').evaluateAll(all => all.every(c =>
      !c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(Boolean))));
    await page.press('#time','Home');
    await wait('matches');
    assert.deepEqual(errors,[]);
    console.log('Passed shared time, failure jump, orbit, missing frames and recovery for '+m.case);
  } finally {
    await browser.close();
  }
}
check().catch(e=>{console.error(e);process.exitCode=1;});
