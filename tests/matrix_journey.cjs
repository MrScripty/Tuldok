'use strict';
const assert = require('node:assert/strict');

module.exports = async function matrixJourney({open, settled, send, evaluate, choose, inspect, shot, until, press}, design, draft) {
  const box = '.matrix-review';
  async function enter(selector) {
    await evaluate(`document.querySelector('${selector}').focus()`);
    assert.ok(await evaluate(`document.activeElement.matches('${selector}')`));
    for (const type of ['keyDown', 'keyUp'])
      await send('Input.dispatchKeyEvent', { type, key:'Enter', code:'Enter', windowsVirtualKeyCode:13,
        text: type === 'keyDown' ? '\r' : '' });
  }
  async function selectFile(files, selector = box) {
    const {root} = await send('DOM.getDocument');
    const {nodeId} = await send('DOM.querySelector', { nodeId: root.nodeId, selector: selector + ' input' });
    await send('DOM.setFileInputFiles', { nodeId, files });
  }
  if (draft) {
    const final = draft === 'final';
    await send('Emulation.setDeviceMetricsOverride', { width: final ? 1440 : 390, height:900, deviceScaleFactor:1, mobile:false });
    await open(final ? 'light' : 'dark', final ? 'overview' : 'benchmarks');
    if (final) {
      // A slow interval calculation must not replace the file picker during review.
      await evaluate(`(() => {
        const api = window.TuldokProject, read = api.read;
        api.read = async (...args) => {
          if (args[0] !== 'intervals') return read(...args);
          const result = await read(...args);
          await new Promise(resolve => { window.releaseIntervals = resolve; });
          return result;
        };
        location.hash = '#benchmarks';
      })()`);
      await until(() => evaluate('!!window.releaseIntervals'), 'deferred intervals');
    }
    await settled('paired study authoring');
    const editor = final ? '.matrix-review .matrix-create' : '.matrix-create';
    if (final) {
      assert.equal(await evaluate(`document.querySelector('select[data-key="benchmark"]').value`), 'study-validation');
      await enter(box + ' summary');
      await selectFile([design]);
      await evaluate('window.releaseIntervals()');
      await settled('intervals while reviewing');
      assert.ok(await evaluate("document.querySelector('.matrix-review').open"));
      await enter(box + ' button');
      await until(() => evaluate(`!!document.querySelector('${editor}')`), 'complete validation');
    }
    await enter(editor + ' summary');
    if (final) {
      await choose(editor + ' select', 'wide');
      // Simulate a validation rebuild between reading the scores and previewing the finalist.
      await evaluate(`(() => {
        const api = window.TuldokProject, call = api.call;
        api.call = async (...args) => {
          if (args[0] !== 'preview_matrix') return call(...args);
          api.call = call;
          const preview = await call(...args);
          preview.validation_runs[Object.keys(preview.validation_runs)[0]] = 'different';
          return preview;
        };
      })()`);
      await enter(editor + ' button');
      await until(() => evaluate(`document.querySelector('${editor}').innerText.includes('Validation runs changed')`),
        'stale validation runs refused');
      assert.equal(await evaluate(`!!document.querySelector('${editor} button.act')`), false);
    } else await selectFile([design], editor);
    const review = async () => {
      await enter(editor + ' button');
      await until(() => evaluate(`!!document.querySelector('${editor} button.act')`), 'reviewed draft');
    };
    await review();
    const text = await evaluate(`document.querySelector('${editor}').innerText`);
    for (const part of [final ? '4 final evaluations' : '4 fits · 4800', 'Seeds 2, 5',
                        'benchmarks/study-' + draft, (final ? '1 new definition' : '5 new definitions')])
      assert.ok(text.includes(part), text);
    if (!final) {
      assert.match(text, /wide · 2 measured updates \+ 2 warmup/);
      await evaluate(`document.querySelector('${editor} input').dispatchEvent(new Event('change', { bubbles:true }))`);
      assert.equal(await evaluate(`!!document.querySelector('${editor} button.act')`), false);
      await review();
    }
    await evaluate(`document.querySelector('${editor} h4').scrollIntoView({ block: 'start' })`);
    await inspect(draft + ' draft');
    await shot(draft + '-draft');
    await enter(editor + ' button.act');
    await until(() => evaluate(`decodeURIComponent(location.hash).includes('edit:benchmarks/study-${draft}')`),
      'staged benchmark in the editor');
    await settled('unsaved draft');
    return;
  }
  for (const [panel, width, theme] of [['validation', 1440, 'light'], ['final', 390, 'dark']]) {
    await send('Emulation.setDeviceMetricsOverride', { width, height:900, deviceScaleFactor:1, mobile:false });
    await open(theme, 'benchmarks');
    await settled('benchmark list');
    await choose('select[data-key="benchmark"]', 'study-' + panel);
    assert.equal(await evaluate("!!document.querySelector('.matrix-create')"), false);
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
                            'Worse on 5 of 6 cases', 'By seed in order · +2, +5', 'Worse on every seed · 5',
                            'Better on some seeds and worse on others · 1',
                            'Regressions despite a tied or better mean · 1', 'By seed in order · -6, +5'])
      assert.ok(text.includes(finding), text);
    assert.ok(text.includes(panel === 'final' ? 'test-0' : 'validation-0'), text);
    assert.ok(!text.includes(panel === 'final' ? 'validation-0' : 'test-0'));
    assert.ok(text.includes('Candidate scores by seed · 0 lower · 0 tied · 2 higher'), text);
    assert.ok(text.includes('Omit one seed pair · +2 to +5'), text);
    await enter(box + ' article .matrix-seeds summary');
    const seeds = await evaluate("document.querySelector('.matrix-seeds').innerText");
    assert.ok(seeds.includes('Seed 2 · difference +2 · without this pair +5'), seeds);
    assert.ok(seeds.includes('Seed 5 · difference +5 · without this pair +2'), seeds);
    if (panel === 'validation') {
      await enter(box + ' .matrix-followup summary');
      await evaluate("document.querySelector('.matrix-followup input').focus()");
      await send('Input.insertText', {text: '2'});
      const budget = await evaluate("document.querySelector('.matrix-followup').innerText");
      for (const expected of ['Target half width in error units', '7 fresh pairs · 14 fits · 16800',
                              'Cautious · above target at the limit of 64 pairs']) assert.ok(budget.includes(expected), budget);
      await evaluate("document.querySelector('.matrix-followup input').select()");
      await send('Input.insertText', {text: '0'});
      const message = await evaluate("document.querySelector('.matrix-followup').innerText");
      assert.ok(message.includes('Enter a positive margin') && !message.includes('fresh pairs'), message);
      await evaluate("document.querySelector('.matrix-followup input').select()");
      await send('Input.insertText', {text: '2'});
      await send('Emulation.setDeviceMetricsOverride', {width:390, height:900, deviceScaleFactor:1, mobile:false});
      await evaluate("document.querySelector('.matrix-followup').scrollIntoView({block:'center'})");
      await inspect('narrow validation budget');
      await shot('narrow-validation-budget');
      await send('Emulation.setDeviceMetricsOverride', {width, height:900, deviceScaleFactor:1, mobile:false});
    } else assert.ok(await evaluate("!document.querySelector('.matrix-followup')"));
    await inspect(theme + ' matrix');
    await shot(theme + '-matrix');
    const hidden = box + ' article ol:last-of-type li';
    assert.equal(await evaluate(`document.querySelector('${hidden} select').value`), '5');
    await enter(hidden + ' button');
    await until(() => evaluate(`document.querySelectorAll('${hidden} table').length === 2`), 'hidden loss producers');
    const loss = await evaluate(`document.querySelector('${hidden} .checked-case').innerText`);
    assert.ok(loss.includes('study-wide-s5 · error ' + (panel === 'validation' ? 19 : 20) + ' · run'), loss);
    assert.ok(loss.includes('Baseline · study-base-s5 · error 15 · run'), loss);
    await inspect(theme + ' hidden loss');
    await shot(theme + '-hidden');
    const first = box + ' article ol:first-of-type li:nth-child(2)';
    const button = first + ' button', evidence = first + ' .checked-case';
    await enter(button);
    await until(() => evaluate(`document.querySelector('${evidence} table') !== null`), 'first paired trace');
    const detail = () => evaluate(`document.querySelector('${evidence}').innerText`);
    assert.ok((await detail()).includes('study-wide-s2 · error ' + (panel === 'validation' ? 5 : 6) + ' · run'));
    assert.match(await detail(), /Baseline · study-base-s2 · error 4 · run/);
    await choose(first + ' select', '5');
    assert.equal(await detail(), '');
    if (panel === 'validation') {
      assert.match(text, /Each seed averages 2 groups/);
      await choose(first + ' select:nth-child(2)', 'source=camera;view=right');
    }
    await enter(button);
    await until(() => evaluate(`document.querySelectorAll('${evidence} table').length === 2`), 'both producer traces');
    const offset = panel === 'validation' ? 100 : 0;
    const result = await detail();
    assert.ok(result.includes('study-wide-s5 · error ' + (offset ? 116 : 15) + ' · run'), result);
    assert.ok(result.includes('Selected measurement · error change +' + (offset ? 6 : 5)), result);
    assert.ok(result.includes('Baseline · study-base-s5 · error ' + (10 + offset) + ' · run'), result);
    if (offset) assert.ok(result.includes('source=camera;view=right'));
    const links = await evaluate(`Array.from(document.querySelectorAll('${evidence} a'), a => a.hash)`);
    assert.deepEqual(links, Array.from(result.matchAll(/ · run ([0-9a-f]{32})/g), m => '#train/run%3A' + m[1]));
    assert.equal(links.length, 2);
    await inspect(theme + ' matrix pair');
    await shot(theme + '-pair');
    // A reply for another seed must not replace a newer selection.
    await choose(first + ' select', '2');
    await evaluate(`(() => {
      const api = window.TuldokProject, call = api.call;
      api.call = async (...args) => {
        if (args[0] !== 'inspect_cases') return call(...args);
        api.call = call;
        const value = await call(...args);
        await new Promise(resolve => { window.releasePair = resolve; });
        return value;
      };
    })()`);
    await enter(button);
    await until(() => evaluate('!!window.releasePair'), 'delayed seed inspection');
    await choose(first + ' select', '5');
    await enter(button);
    await until(() => evaluate(`document.querySelectorAll('${evidence} table').length === 2`), 'new selection');
    await evaluate('window.releasePair()');
    await settled('previous seed discarded');
    assert.equal(await detail(), result);
    const group = box + ' article .matrix-groups';
    if (panel === 'validation') {
      assert.match(text, /1 of 12 case and seed pairs with multiple readings/);
      assert.match(text, /validation-3 · seed 2 · source=camera;view=right/);
      assert.match(text, /Change \+6 · mean across 2 readings \+2/);
      await enter(group + ' button');
      await until(() => evaluate(`document.querySelectorAll('${group} table').length === 2`), 'group trace');
      const trace = await evaluate(`document.querySelector('${group} .checked-case').innerText`);
      for (const label of ['study-wide-s2 · error 113', 'Baseline · study-base-s2 · error 107',
                            'source=camera;view=right', 'Selected measurement · error change +6'])
        assert.ok(trace.includes(label), trace);
      await send('Emulation.setDeviceMetricsOverride', {width:390, height:900, deviceScaleFactor:1, mobile:false});
      await evaluate(`document.querySelector('${group}').scrollIntoView()`);
      await inspect('narrow grouped measurements');
      await shot('group-loss');
    } else assert.equal(await evaluate(`document.querySelector('${group}') === null`), true);
  }
};
