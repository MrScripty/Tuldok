'use strict';
const assert = require('node:assert/strict');

module.exports = async function matrixJourney({open, settled, send, evaluate, choose, inspect, shot, until, press}, design) {
  const box = '.matrix-review';
  async function enter(selector) {
    await evaluate(`document.querySelector('${selector}').focus()`);
    assert.ok(await evaluate(`document.activeElement.matches('${selector}')`));
    for (const type of ['keyDown', 'keyUp'])
      await send('Input.dispatchKeyEvent', { type, key:'Enter', code:'Enter', windowsVirtualKeyCode:13,
        text: type === 'keyDown' ? '\r' : '' });
  }
  async function selectFile(files) {
    const {root} = await send('DOM.getDocument');
    const {nodeId} = await send('DOM.querySelector', { nodeId: root.nodeId, selector: box + ' input' });
    await send('DOM.setFileInputFiles', { nodeId, files });
  }
  for (const [panel, width, theme] of [['validation', 1440, 'light'], ['final', 390, 'dark']]) {
    await send('Emulation.setDeviceMetricsOverride', { width, height:900, deviceScaleFactor:1, mobile:false });
    await open(theme, 'benchmarks');
    await settled('benchmark list');
    await choose('select[data-key="benchmark"]', 'study-' + panel);
    await enter(box + ' summary');
    assert.ok(await evaluate("document.querySelector('.matrix-review').open"));
    if (panel === 'final') await choose(box + ' select', 'wide');
    await selectFile([design]);
    if (panel === 'validation') {
      // Hold a genuine reply while the researcher clears the file picker.
      await evaluate(`(() => {
        const api = window.TuldokProject, call = api.call;
        api.call = async (...args) => {
          if (args[0] !== 'matrix_report') return call(...args);
          api.call = call;
          const result = await call(...args);
          await new Promise(resolve => { window.releaseMatrix = resolve; });
          return result;
        };
      })()`);
      await press(box + ' button');
      await until(() => evaluate('!!window.releaseMatrix'), 'verified response');
      // Chromium keeps the previous selection when setFileInputFiles gets an empty list.
      await evaluate("document.querySelector('.matrix-review input').value = ''");
      assert.equal(await evaluate("document.querySelector('.matrix-review input').files.length"), 0);
      await evaluate('window.releaseMatrix()');
      await settled('discarded report');
      assert.equal(await evaluate("document.querySelector('.matrix-review article') === null"), true);
      await evaluate(`(() => {
        const input = document.querySelector('.matrix-review input'), data = new DataTransfer();
        data.items.add(new File([new Uint8Array(1048577)], 'large.json'));
        input.files = data.files;
        input.dispatchEvent(new Event('change', {bubbles:true}));
      })()`);
      await enter(box + ' button');
      assert.match(await evaluate("document.querySelector('.matrix-review').innerText"), /up to 1 MiB\.$/);
      await selectFile([design]);
    }
    await enter(box + ' button');
    await until(() => evaluate("!document.querySelector('.matrix-review button').disabled"), 'report ready');
    const text = await evaluate("document.querySelector('.matrix-review').innerText");
    assert.ok(text.includes(panel === 'final' ? 'Final evaluation' : 'Validation'), text);
    for (const finding of ['wide minus base', '+3.5', 'lower is better', '2 fit pairs', '95% paired bootstrap',
                            'Worse on 6 of 6 cases', 'By seed in order · +2, +5']) assert.ok(text.includes(finding), text);
    assert.ok(text.includes(panel === 'final' ? 'test-0' : 'validation-0'), text);
    assert.ok(!text.includes(panel === 'final' ? 'validation-0' : 'test-0'));
    await inspect(theme + ' matrix');
    await shot(theme + '-matrix');
  }
};
