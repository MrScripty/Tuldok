'use strict';
const assert = require('node:assert/strict');

module.exports = async function matchingJourney({open, settled, send, evaluate, choose, inspect, shot, until}, expected) {
  const box = '.matching-cases';
  async function enter(selector) {
    await evaluate(`document.querySelector('${box} ${selector}').focus()`);
    for (const type of ['keyDown', 'keyUp'])
      await send('Input.dispatchKeyEvent', {type, key:'Enter', code:'Enter', windowsVirtualKeyCode:13,
        text:type === 'keyDown' ? '\r' : ''});
  }
  for (const [width, theme] of [[1440, 'light'], [390, 'dark']]) {
    await send('Emulation.setDeviceMetricsOverride', {width, height:900, deviceScaleFactor:1, mobile:false});
    await open(theme, 'benchmarks');
    await settled('benchmark list');
    await choose('select[data-key="benchmark"]', expected.benchmark);
    await enter('summary');
    await choose(box + ' select', expected.subject);
    await choose(box + ' label:nth-child(2) select', expected.metric);
    const content = () => evaluate(`document.querySelector('${box}').innerText`);
    if (width === 1440) {
      // Hold a real response until after the selection changes.
      await evaluate(`(() => {
        const api = window.TuldokProject, call = api.call;
        api.call = async (...args) => {
          if (args[0] !== 'matching_cases') return call(...args);
          api.call = call;
          const data = await call(...args);
          return new Promise(resolve => { window.releaseMatch = () => resolve(data); });
        };
      })()`);
      await enter('button');
      await until(() => evaluate('!!window.releaseMatch'), 'held result');
      await choose(box + ' select', expected.subject);
      await evaluate('window.releaseMatch()');
      await settled('obsolete result');
      assert.ok(!(await content()).includes(expected.run));
    }
    await enter('button');
    await until(() => evaluate(`!document.querySelector('${box} button').disabled`), 'checked scores');
    const text = await content();
    for (const value of ['Earlier result', 'plans checked 2', expected.run, expected.commit, expected.plan_id,
      expected.subject + ' · ' + expected.metric, expected.count + ' measured'])
      assert.ok(text.includes(value), value + ' missing from ' + text);
    assert.deepEqual(await evaluate(`[...document.querySelectorAll('${box} li')].map(li => li.textContent)`),
      expected.rows.map(row => [row.case, row.group || '', row.value ?? row.reason].filter(v => v !== '').join(' · ')));
    assert.equal(await evaluate(`document.querySelector('${box} a').hash`), '#train/run%3A' + expected.run);
    await evaluate(`document.querySelector('${box}').scrollIntoView()`);
    await inspect('matching cases ' + width);
    await shot('matching-' + width);
  }
};
