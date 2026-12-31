'use strict';
const assert = require('node:assert/strict');

module.exports = async (scenario, {open, press, key, byKey, settled, until, evaluate, shot, newestRequest, requestState, resize}) => {
  const text = selector => evaluate(`document.querySelector(${JSON.stringify(selector)})?.innerText`);
  async function click(selector) {
    await press(selector);
    await settled(selector);
    await until(() => text('.trace-detail h4'), 'measurement');
  }
  await open('benchmarks');
  if (scenario === 'regression') {
    const baseline = byKey('cases:baseline'), rank = byKey('cases:rank');
    const control = async value => {
      await evaluate(`(() => {
        const select = document.querySelector('${baseline}');
        select.value = '${value}';
        select.dispatchEvent(new Event('change'));
      })()`);
      await settled('change control');
      await until(() => text('.trace-detail h4'), 'raw page');
    };
    await click('.bench-chart .hit[data-id="recipes/fit-a"]');
    assert.equal(await text(rank), undefined);
    await control('zero');
    assert.match(await text('.trace-detail h4'), /item-00/);
    assert.doesNotMatch(await text('.trace-list'), /item-64/);
    await click(byKey('cases:next'));
    assert.match(await text('.trace-list'), /51–65 of 65/);
    await evaluate(`document.querySelector('${rank}').focus()`);
    await key('ArrowDown', 'ArrowDown', 40);
    await settled('rank by decline');
    await until(async () => (await text('.trace-detail h4'))?.includes('item-64'), 'largest regression');
    assert.match(await text('.trace-list'), /Worst change first.*1–50 of 65/);
    assert.match(await text('.case-change'), /Baseline zero · -28.*\+64 · worse/);
    assert.match(await text('.paired'), /1 improved · 63 regressed · 0 equal · 1 unpaired/);
    assert.match(await text('.trace-changes'), /Matched 4 of 8 recorded steps/);
    assert.match(await text('.trace-changes'), /1 selected only · 1 baseline only · 1 different reference · 1 missing value/);
    assert.match(await text('.trace-preview'), /Step 8 · Change \+4/);
    const countInspections = () => evaluate("performance.getEntriesByType('resource').filter(r=>r.name.includes('/inspect_cases')).length");
    const requests = await countInspections();
    assert.ok(requests > 0);
    const worst = '.trace-picks [data-change="largest_worse"]';
    await evaluate(`document.querySelector('${worst}').focus()`);
    await key(' ', 'Space', 32);
    assert.match(await text('.trace-preview'), /Step 42 · Change \+64[\s\S]*fit-a · 36 · Prediction fit-a[\s\S]*zero · -28 · Prediction zero/);
    await press('.trace-picks [data-change="largest_better"]');
    assert.match(await text('.trace-preview'), /Step 5 · Change -1/);
    assert.equal(await countInspections(),requests);
    for (const width of [1440, 390]) {
      await resize(width);
      await settled('width ' + width);
      await evaluate(`document.querySelector('${rank}').scrollIntoView({block:'center'})`);
      assert.ok(await evaluate(`document.documentElement.scrollWidth <= innerWidth &&
        [...document.querySelectorAll('.case-inspection .filters select')].every(s =>
          s.getBoundingClientRect().left >= 0 && s.getBoundingClientRect().right <= innerWidth)`));
      await shot('regression-' + width);
      await evaluate("document.querySelector('.trace-changes').scrollIntoView({block:'center'})");
      await shot('changes-' + width);
    }
    await click(byKey('cases:next'));
    assert.match(await text('.trace-list'), /51–65 of 65/);
    assert.equal(await text('.trace-changes'), undefined);
    assert.match(await text(byKey('cases:row:13')), /item-00\s*-10 · better/);
    await click(byKey('cases:row:14'));
    assert.match(await text('.case-change'), /Missing control.*Unpaired/);
    await evaluate(`document.querySelector('${rank}').focus()`);
    await key('ArrowUp', 'ArrowUp', 38);
    await settled('rank by score');
    await until(async () => (await text('.trace-detail h4'))?.includes('item-00'), 'highest score');
    assert.match(await text('.trace-list'), /Highest first.*1–50 of 65/);
    assert.equal(await text('.case-change'), undefined);
    await click(byKey('cases:next'));
    await control('');
    assert.equal(await text(rank), undefined);
    assert.match(await text('.trace-detail h4'), /item-00/);
    assert.ok(!await newestRequest());
    return;
  }
  if (scenario === 'recover' || scenario === 'recover-delayed') {
    const delayed = scenario === 'recover-delayed';
    assert.match(await text('.comparison-problem'), /Historical results.*Rebuild benchmarks\/score/);
    assert.equal(await text('.bench-iv'), undefined);
    if (delayed) {
      // Hold the real response until the test has observed the pending panel.
      await evaluate(`(() => {
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          if (response.url.endsWith('/api/project/inspect_cases')) {
            window.fetch = original;
            await new Promise(resolve => { window.releaseInspection = resolve; });
          }
          return response;
        };
      })()`);
    }
    const fit = '.bench-chart .hit[data-id="recipes/fit-a"]';
    await press(fit);
    if (delayed) {
      await until(() => evaluate("typeof window.releaseInspection === 'function'"), 'held inspection');
      assert.equal(await text('.case-inspection .note'), 'Reading…');
      assert.equal(await text(byKey('cases:plan')), undefined);
      await shot('reading');
      await evaluate('window.releaseInspection()');
    }
    const action = byKey('cases:plan');
    const explanation = await until(async () => await text(action) && await text('.case-inspection .note'),
      'committed rebuild action and explanation');
    assert.match(explanation, /Rebuild from committed sources/);
    assert.equal(await text(action), 'Review committed rebuild');
    await press(action);
    await until(() => text('.plan-view .btn.primary'), 'recovery plan');
    assert.match(await text('.plan-view'), /3 steps to build/);
    assert.equal(await evaluate("document.querySelectorAll('.plan-view .todo').length"), 3);
    assert.ok(!await newestRequest());
    await shot('recover');
    await press('.plan-view .btn.primary');
    const request = await until(newestRequest, 'committed build');
    await until(async () => await requestState(request.id) === 'succeeded', 'rebuilt');
    await open('benchmarks');
    await click(fit);
    assert.match(await text('.trace-source summary'), /3 runs/);
    assert.equal(await text('.comparison-problem'), undefined);
    return;
  }
  if (scenario === 'regions') {
    await click('.bench-chart .hit[data-id="recipes/fit-a"]');
    for (const [index, region, value] of [[1, 'lower', 4], [0, 'upper', 5]]) {
      await click(byKey('cases:row:' + index));
      const pressed = await evaluate(`Array.from(document.querySelectorAll('.trace-list [aria-pressed=true]'),
        button => button.dataset.key)`);
      assert.deepEqual(pressed, ['cases:row:' + index]);
      assert.match(await text('.measurement-source'), /^Local run [a-f0-9]{32}$/);
      assert.equal(await text(byKey('cases:row:' + index) + ' span:first-child'), 'case-2 · region=' + region);
      assert.equal(await text('.trace-detail h4'), 'case-2 · region=' + region + ' · ' + value);
      assert.match(await text('.case-inspection'), /ambiguous.*group.*predictions.json/i);
      assert.equal(await text('.trace-scroll'), undefined);
      await shot(region);
    }
    return;
  }
  assert.equal(scenario, 'grid');
  const point = grid => `[data-series="${grid}"] .hit`;
  await click(point('G60'));
  assert.match(await text('.trace-detail h4'), /fine.*grid=G60.*2\.45/);
  assert.match(await text('.case-inspection'), /max 2\.45.*51 measured.*1 unavailable/);
  assert.doesNotMatch(await text('.trace-list'), /coarse/);
  await shot('G60');
  await click(byKey('cases:next'));
  assert.match(await text('.trace-list'), /51–52 of 52/);
  assert.match(await text('.trace-list'), /missing.*grid=G60\s*Unavailable/);
  assert.match(await text('.trace-detail h4'), /grid=G60/);
  await click(byKey('cases:previous'));
  await click(point('G15'));
  assert.match(await text('.trace-detail h4'), /coarse.*grid=G15.*5\.88/);
  await press(byKey('tables'));
  await settled('chart table');
  await evaluate(`document.querySelector('table.pts[aria-label*="G60"] button').focus()`);
  await key(' ', 'Space', 32);
  await settled('table row');
  assert.match(await text('.trace-detail h4'), /fine.*grid=G60/);
  await click(byKey('cases:all'));
  assert.match(await text('.case-inspection'), /All groups/);
  assert.match(await text('.trace-detail h4'), /coarse.*5\.88/);
};
