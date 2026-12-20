// Called from the existing authenticated Overview journey while both proposals are mounted.
const assert = require('node:assert/strict');

function recoveryGeometry(rootSelector, comparisonSelector, historical) {
  const main = document.getElementById('main');
  const card = document.querySelector(rootSelector);
  const pair = document.querySelector(comparisonSelector);
  const mainRect = main.getBoundingClientRect();
  const contentLeft = mainRect.left + main.clientLeft;
  const contentRight = contentLeft + main.clientWidth;
  const locations = [
    ['original', card.querySelector(':scope > div > .decision-result > .decision-grid > section:first-child')],
    ['open', pair.querySelector(':scope > .decision-result > .decision-grid > section:nth-child(2)')],
  ];
  return locations.map(([location, section]) => {
    const rows = [...section.querySelectorAll('p.decision-reference')].filter(row =>
      row.firstElementChild?.textContent === 'Missing historical revision: ');
    if (rows.length !== 1) return { location, rows: rows.length };
    const row = rows[0];
    const sha = [...row.childNodes].find(node => node.nodeType === Node.TEXT_NODE && node.nodeValue === historical);
    if (!sha) return { location, rows: rows.length, missingExactTextNode: true };
    const line = document.createRange();
    line.selectNodeContents(sha);
    const box = row.getBoundingClientRect();
    const side = section.getBoundingClientRect();
    const rects = [...line.getClientRects()].map(rect => ({ left: rect.left, right: rect.right, width: rect.width }));
    return {
      location, rows: rows.length, rects,
      left: Math.max(0, contentLeft, box.left, side.left),
      right: Math.min(innerWidth, contentRight, box.right, side.right),
    };
  });
}

function focusFirstComparisonRationale(comparisonSelector) {
  const summary = document.querySelector(comparisonSelector)
    .querySelector(':scope > .decision-result > .decision-grid > section:first-child > details > summary');
  if (!summary || summary.textContent !== 'Authored rationale') return false;
  summary.focus();
  return document.activeElement === summary;
}

function clearButtonFocus(comparisonSelector) {
  const active = document.activeElement;
  const pair = document.querySelector(comparisonSelector);
  const button = [...pair.children].find(node =>
    node.tagName === 'BUTTON' && node.textContent === 'Clear kept proposal');
  if (!button || active !== button) return { focused: false, active: active?.tagName };
  const style = getComputedStyle(button);
  return { focused: true, enabled: !button.disabled, focusVisible: button.matches(':focus-visible'),
    outline: style.outlineStyle, width: parseFloat(style.outlineWidth) };
}

function rememberFocus(rootSelector) {
  const root = document.querySelector(rootSelector);
  const active = document.activeElement;
  if (active?.tagName !== 'BUTTON' || !root.contains(active)) return null;
  return active.textContent;
}

function restoreFocus(rootSelector, label) {
  if (!label) return;
  const button = [...document.querySelector(rootSelector).querySelectorAll('button')]
    .find(node => !node.disabled && node.textContent === label);
  button?.focus({ preventScroll: true });
}

function mainScroll(position) {
  const main = document.getElementById('main');
  if (position) { main.scrollLeft = position.left; main.scrollTop = position.top; }
  return { left: main.scrollLeft, top: main.scrollTop };
}

async function checkDecisionRecoveryViewport({
  send, evaluate, inspect, shot, expected, css, comparison, calls, desktop, check,
}) {
  const scene = (fn, ...args) => evaluate('(' + fn.toString() + ')(' + args.map(arg => JSON.stringify(arg)).join(',') + ')');
  const frames = () => evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))');
  const size = ({ width, height }) => send('Emulation.setDeviceMetricsOverride',
    { width, height, deviceScaleFactor: 1, mobile: false });
  const initialCalls = calls().slice();
  const initialScroll = await scene(mainScroll, null);
  const active = await scene(rememberFocus, css);
  const initialWidth = await evaluate('innerWidth');
  assert.equal(initialWidth, desktop.width, 'The authenticated desktop view must be mounted first.');

  try {
    for (const viewport of [desktop, { width: 390, height: 844 }]) {
      if (viewport !== desktop) await size(viewport);
      await frames();
      assert.equal(await evaluate('innerWidth'), viewport.width);
      await inspect('decision recovery ' + viewport.width);
      const bounds = await scene(recoveryGeometry, css, comparison, expected.historical);
      assert.deepEqual(bounds.map(row => row.location), ['original', 'open']);
      for (const row of bounds) {
        assert.equal(row.rows, 1, 'Exactly one recovery locator per view: ' + JSON.stringify(row));
        assert.ok(row.rects?.length > 0 && row.right > row.left && row.rects.every(rect =>
          rect.width > 0 && rect.left >= row.left - 1 && rect.right <= row.right + 1),
        'The exact recovery SHA must fit horizontally in its card and Overview: ' + JSON.stringify(row));
      }
    }

    // Start on the adjacent native summary; shift-tab, rather than .focus(), must reach the actual button.
    assert.ok(await scene(focusFirstComparisonRationale, comparison));
    for (const type of ['keyDown', 'keyUp'])
      await send('Input.dispatchKeyEvent', { type, key: 'Tab', code: 'Tab', modifiers: 8, windowsVirtualKeyCode: 9 });
    const focus = await scene(clearButtonFocus, comparison);
    assert.ok(focus.focused && focus.enabled && focus.focusVisible &&
      !['none', 'hidden'].includes(focus.outline) && focus.width >= 2, JSON.stringify(focus));
    await shot('overview-decision-recovery-390');
  } finally {
    await size(desktop);
    await frames();
    await scene(restoreFocus, css, active);
    await scene(mainScroll, initialScroll);
  }
  assert.equal(await evaluate('innerWidth'), desktop.width, 'The prior desktop viewport must be restored.');
  assert.deepEqual(calls(), initialCalls, 'Resizing and moving focus must not send a decision request.');
  check('Actual Overview recovery SHA stays inside both cards at desktop width and 390 pixels; keyboard focus visibly reaches Clear kept proposal without another decision request.');
}

module.exports = { checkDecisionRecoveryViewport };
