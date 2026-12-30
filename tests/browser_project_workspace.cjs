'use strict';
// The project workspace (docs/plans/definition-first-projects/spec-w2.md, slices T18 and T19) in a headless
// browser: Tuldok started with --project-folder on a copy of the minimal fixture, or with --lab-root on a real
// project folder (opened in place, read only: opening imports it into the disposable database named by
// TULDOK_DATABASE_URL). The fixture copy also gets the buildable fixture's definitions and stand-in commands
// (which finish in a second and train nothing), and before Tuldok starts the command line builds some of them,
// lets one fail, imports per-case values, and an agent asks for a build that waits for approval: so the Train,
// Data and Analysis tabs have runs, products, a request and values to show.
// Signs in, opens every tab in light and dark at 1440 by 900, opens a model and its card, hovers a map node, uses
// the kind and text filters, the track, the status strip and Needs you; on Benchmarks picks a benchmark, hovers
// and focuses a point, sorts the table and makes a compare set of two that the address keeps; opens a run and a
// build request on Train, a dataset on Data, picks a metric on Analysis; and fails on any script error, failed
// request, sideways overflow or empty main area. The page is signed in with a credential that may only inspect, so
// it draws no control (spec-w3.md section 1); browser_project_workspace_actions.cjs checks the controls. Nothing may
// be asked of the project that changes it: its activity log gains nothing while the page is open and the fixture
// copy is unchanged byte for byte.
// --decision-proposal-only uses the same real host, browser and authenticated Overview on an unrun shallow Git fixture.
//   node tests/browser_project_workspace.cjs [--lab-root <project folder> | --decision-proposal-only]
const assert = require('node:assert/strict'), fs = require('node:fs'), os = require('node:os'), path = require('node:path'), crypto = require('node:crypto');
const { spawn, execFileSync } = require('node:child_process'), { once } = require('node:events');
const { authenticatedFixture } = require('./auth_helpers.cjs'), { waitForDebugger } = require('./browser_startup.cjs'), { cdpSession } = require('./browser_cdp_session.cjs'), { qaDirectory, screenshotOptions } = require('./qa_artifacts.cjs');

const { checkDecisionRecoveryViewport } = require('./decision_recovery_viewport.cjs');

const root = path.resolve(__dirname, '..');
const argv = process.argv.slice(2), labAt = argv.indexOf('--lab-root');
const decisionOnly = argv.includes('--decision-proposal-only');
const matrixOnly = argv.includes('--matrix-only');
const matchingAt = argv.indexOf('--matching-only');
const prebuilt = matrixOnly || matchingAt >= 0;
const matrixDraft = matrixOnly && (argv.includes('--draft-validation') ? 'validation' :
  argv.includes('--draft-final') ? 'final' : null);
const labRoot = labAt >= 0 ? path.resolve(argv[labAt + 1] || '') : null;
if (prebuilt) assert.ok(labRoot && process.env.TULDOK_PROJECT_HOME, 'Use the Python browser fixture');
if (labAt >= 0) assert.ok(argv[labAt + 1] && fs.existsSync(path.join(labRoot, 'tuldok.json')), '--lab-root names a project folder (it holds tuldok.json)');
assert.ok(!decisionOnly || !labRoot, 'Decision acceptance runs only on its disposable fixture');
assert.ok(process.env.TULDOK_DATABASE_URL, 'TULDOK_DATABASE_URL must name a disposable PostgreSQL cluster');
const venv = path.join(root, '.venv', 'bin');
if (fs.existsSync(path.join(venv, 'python'))) process.env.PATH = venv + path.delimiter + process.env.PATH;   // auth_helpers runs python3
const python = fs.existsSync(path.join(venv, 'python')) ? path.join(venv, 'python') : 'python3';
const WIDTH = 1440, HEIGHT = 900;
const TABS = ['map', 'data', 'train', 'benchmarks', 'analysis', 'overview'];

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'tuldok-workspace-browser-'));
const report = qaDirectory(root, matchingAt >= 0 ? 'project-matching' : matrixOnly ? 'project-matrix' : decisionOnly ? 'decision-proposal-actual' : labRoot ? 'project-workspace-lab' : 'project-workspace');
const children = [], checks = [], errors = [], failedRequests = [], bounds = [];
const decisionRequests = [], decisionAssets = new Map(), decisionNetworkErrors = [];
let decisionLogoutRequest, decisionLogoutStatus;
const savedCaseRefreshes = new Set();
function expectedLogoutDenial(url, status, requestId) {
  if (url === origin + '/api/project/saved_case') {
    // Existing Overview redraws its saved-validation card with a plain read after sign-out.
    return decisionLogoutStatus === 200 && status === 401 && savedCaseRefreshes.has(requestId);
  }
  // Sign-out can race its ordinary read-only Overview refresh, not any decision operation.
  return decisionLogoutStatus === 200 && status === 401 && [
    '/api/agent/capabilities', '/api/project/summary', '/api/project/map', '/api/project/workspace_refresh',
    '/api/project/definitions', '/api/project/environments', '/api/project/activity', '/api/project/results_overview',
  ].some(pathname => url === origin + pathname);
}
let server, serverErrors = '', origin, auth, socket, session, send, evaluate;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(fn, label, tries = 300) { for (let i = 0; i < tries; i++) { const value = await fn(); if (value) return value; await pause(100); } throw Error('Timed out: ' + label); }
function check(text) { checks.push(text); console.log('PASS ' + text); }
function launch(command, args, options) { const child = spawn(command, args, options); children.push(child); return child; }
async function stop(child) { if (!child || child.exitCode !== null || child.signalCode !== null) return; const exited = once(child, 'exit'); child.kill('SIGTERM'); await Promise.race([exited, pause(10000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await exited; } }
function snapshot(directory) {
  const files = {};
  (function walk(at) { for (const item of fs.readdirSync(at, { withFileTypes: true })) { const next = path.join(at, item.name); if (item.isDirectory()) walk(next); else files[path.relative(directory, next)] = item.isFile() ? crypto.createHash('sha256').update(fs.readFileSync(next)).digest('hex') : 'special'; } })(directory);
  return files;
}
function decisionFiles(folder) {
  return {project:snapshot(folder),code:snapshot(path.join(path.dirname(folder),'code'))};
}
function findBrowser() {
  const candidates = [process.env.BROWSER, '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'];
  const cache = path.join(os.homedir(), '.cache', 'ms-playwright');
  if (fs.existsSync(cache)) for (const name of fs.readdirSync(cache).filter(n => n.startsWith('chromium_headless_shell-')).sort().reverse()) candidates.push(path.join(cache, name, 'chrome-headless-shell-linux64', 'chrome-headless-shell'));
  const found = candidates.find(candidate => candidate && fs.existsSync(candidate));
  assert.ok(found, 'No headless browser: set BROWSER');
  return found;
}
/** Drops the project's schema and the catalog's from the disposable database, so each run imports afresh. */
function dropOwned(folder, catalog) {
  // The Python test owns its already built project. Only drop our catalog in that mode.
  const id = prebuilt ? '' : JSON.parse(fs.readFileSync(path.join(folder, 'tuldok.json'), 'utf8')).id;
  execFileSync(python, ['-c', `import json, os, pathlib, sys, psycopg
from psycopg import sql
from tuldok_project import store
if sys.argv[1]:
    store.drop_project(sys.argv[1], os.environ['TULDOK_DATABASE_URL'])
root = pathlib.Path(sys.argv[2])
if root.exists():
    with psycopg.connect(os.environ['TULDOK_DATABASE_URL'], autocommit=True) as c:
        for p in root.rglob('.tuldok.json'):
            v = json.loads(p.read_text())
            name = 'projection_' + v['projection_id'] if v.get('version') == 2 else 'catalog_' + v['dataset_id']
            c.execute(sql.SQL('DROP SCHEMA IF EXISTS {} CASCADE').format(sql.Identifier(name)))
`, id, catalog], { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] });
}
let owned = null;
async function api(name, body = {}) {
  const capabilities = await (await auth.fetch(origin + '/api/agent/capabilities')).json();
  const operation = capabilities.operations.find(item => item.id === 'project.' + name), contract = operation.contracts[operation.contracts.length - 1];
  const response = await auth.fetch(origin + '/api/project/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Tuldok-Operation-Contract': 'project.' + name + '/' + contract.version + '/' + contract.sha256 }, body: JSON.stringify(body) });
  const value = await response.json(); assert.equal(response.status, 200, JSON.stringify(value)); return value;
}

async function decisionJourney(expected, activityBefore, folder, before) {
  const css = '#main .decision-proposal';
  const control = text => `[...document.querySelectorAll(${JSON.stringify(css + ' button')})].find(b => b.textContent === ${JSON.stringify(text)})`;
  async function click(text) {
    const point = await until(() => evaluate(`(() => { const b = ${control(text)}; if (!b || b.disabled) return null;
      if (${JSON.stringify(text)} === 'Preview proposed target' && window.decisionLogoutTest)
        decisionLogoutTest.initiating = b.closest('.decision-proposal');
      b.scrollIntoView({block:'center'}); const r = b.getBoundingClientRect();
      return {x:r.left+r.width/2,y:r.top+r.height/2}; })()`), text, 120);
    await mouse(point.x, point.y, true);
  }
  const text = () => evaluate(`document.querySelector('${css}')?.innerText || ''`);
  const calls = () => decisionRequests.map(request => request.operation);
  async function inspectHandoff(expectedReference) {
    const selector = css + ' > div > .decision-result > .proposal-handoff';
    const control = selector + ' > summary';
    assert.equal(await evaluate('document.querySelector(' + JSON.stringify(selector) + ').open'),false);
    await press(control);
    const shown = await evaluate(`(() => {
      const box = document.querySelector('${selector}'), field = box.querySelector('textarea');
      return {open:box.open, readonly:field.readOnly, label:field.labels[0].textContent,
        note:box.querySelector('p').innerText, value:field.value};
    })()`);
    assert.equal(shown.open,true);
    assert.equal(shown.readonly,true);
    assert.equal(shown.label,'Pinned proposal reference');
    assert.match(shown.note,/for review only, not approval or authorization to run/);
    assert.equal(shown.value,expectedReference.join('\n'));
    await press(control);
  }
  await send('Page.navigate', {url:origin+'/?theme=light#overview'});
  await until(() => evaluate(`!!(${control('Find committed proposals')}) && typeof window.TuldokDecisionReview?.mount === 'function'`),
              'authenticated Overview decision cards', 120);
  assert.deepEqual(await evaluate('TuldokAuth.identity().scopes'), ['inspect']);
  assert.deepEqual(calls(), [], 'Loading Overview must not discover, reopen or preview on its own.');
  for (const [file, mime] of [['decision-review.css','text/css'], ['decision-review.js','text/javascript'],
                              ['decision-proposal.js','text/javascript']]) {
    assert.deepEqual(decisionAssets.get('/project-workspace/'+file), {status:200,mime},
      'The real app must serve ' + file + ' to its Overview page.');
  }
  await click('Find committed proposals');
  await until(async () => (await text()).includes('Authored previews only'), 'authored committed index', 120);
  assert.match(await text(), new RegExp(expected.revision));
  assert.ok((await text()).includes(expected.question));
  const finderRows = await evaluate(`[...document.querySelectorAll('${css} > section:not(.proposal-comparison) > div > .proposal-files > li')].map(row =>
    ({label: row.querySelector('button')?.textContent, text: row.innerText, wrap:
      getComputedStyle([...row.querySelectorAll('p.decision-authored')].find(p =>
        p.firstElementChild?.textContent === 'Authored next test: ')).overflowWrap}))`);
  assert.equal(finderRows.length, 2);
  for (const entry of [expected,expected.alternate]) {
    const row = finderRows.find(row => row.label === 'Select ' + entry.name);
    assert.ok(row?.text.includes('Authored next test: ' + entry.next_test));
    assert.equal(row.wrap,'anywhere','The authored test wraps rather than forcing a wide finder row.');
  }
  assert.match(await text(), /Authored previews only, not approval requests/);
  assert.deepEqual(calls(), ['decision_proposal_index']);
  await click('Select ' + expected.name);
  assert.deepEqual(await evaluate(`[...document.querySelectorAll('${css} form input')].map(input => input.value)`),
    [expected.name, expected.revision, '']);
  assert.deepEqual(calls(), ['decision_proposal_index'], 'Selecting must not reopen the proposal or plan it.');
  await click('Reopen proposal');
  await until(async () => (await text()).includes('Proposal reopened.'), 'verified original Git proposal', 120);
  assert.match(await text(), new RegExp(expected.basis));
  assert.match(await text(), /Original selected-file check: Checked/);
  assert.ok(!(await text()).includes(expected.historical), 'The first proposal has no linked historical report.');
  const noLinked = /No historical comparison report is linked\. The selected-file check is not a measurement/;
  assert.match(await text(), noLinked);
  await inspectHandoff(['Project path in Git: project', 'Proposal name: '+expected.name,
    'Proposal note (relative to notes/): '+expected.name+'.json', 'Proposal revision: '+expected.revision]);
  assert.deepEqual(calls(), ['decision_proposal_index', 'decision_review_proposal']);
  await click('Preview proposed target');
  await until(async () => (await text()).includes('Nothing was requested, approved or launched.'), 'plan information', 120);
  assert.ok((await text()).includes('Preview of '+expected.target));
  assert.match(await text(), /Work is blocked or setup is needed/);
  await evaluate(`[...document.querySelectorAll('${css} h3')].find(h => h.textContent.startsWith('Preview of '))?.scrollIntoView({block:'center'})`);
  await shot('overview-proposal-preview');
  const firstCalls = ['decision_proposal_index','decision_review_proposal','decision_proposal_plan'];
  assert.deepEqual(calls(), firstCalls);
  const comparison = css + ' .proposal-comparison';
  const comparisonText = () => evaluate(`document.querySelector('${comparison}')?.innerText || ''`);
  await click('Keep as comparison');
  await until(async () => (await comparisonText()).includes('This is the kept proposal'), 'keep the first exact proposal', 120);
  assert.deepEqual(calls(), firstCalls, 'Keeping a proposal is local presentation only.');
  await click('Select ' + expected.alternate.name);
  assert.deepEqual(calls(), firstCalls, 'Selecting the alternative must not reopen it.');
  await click('Reopen proposal');
  const sideBySide = await until(async () => {
    const shown = await comparisonText();
    return shown.includes(expected.alternate.next_test) && shown;
  }, 'both pinned proposals visible in Overview', 120);
  for (const shown of [expected.next_test, expected.target, expected.alternate.target, expected.revision,
    'Kept proposal','Open proposal','Only in the kept proposal','Only in the open proposal','No scientific ranking',
    'notes/browser-evidence.json','notes/browser-alternative-evidence.json']) assert.ok(sideBySide.includes(shown), shown);
  const recovery = await evaluate(`(() => {
    const root = document.querySelector('${css}');
    const original = root.querySelector(':scope > div > .decision-result > .decision-grid > section:first-child');
    const selected = root.querySelector(':scope > div > .decision-result > .decision-grid > section:nth-child(2)');
    const sides = [...root.querySelectorAll('.proposal-comparison .decision-result > .decision-grid > section')];
    const plainText = node => node.innerText.replace(/\\s+/g, ' ').trim();
    return {
      original: plainText(original), selected: [...selected.querySelectorAll('li')].map(plainText),
      kept: plainText(sides[0]), open: plainText(sides[1]),
    };
  })()`);
  const locator = 'Missing historical revision: ' + expected.historical;
  const advice = 'Use an authorized checkout containing this Git revision, then recheck the linked report.';
  for (const shown of [recovery.original,recovery.open]) {
    assert.ok(shown.includes('Report check: Unavailable') && shown.includes(locator) && shown.includes(advice),
      'The exact missing historical revision and recovery are visible without expanding a detail.');
    assert.doesNotMatch(shown,/Rechecked against its own historical Git evidence/);
  }
  assert.match(recovery.original,/Original selected-file check: Checked/);
  assert.match(recovery.original,/A plan cannot be previewed/);
  assert.match(recovery.open,/At that revision: Preview blocked/);
  assert.ok(!recovery.kept.includes(expected.historical) && !recovery.kept.includes(advice),
    'Recovery belongs only to the proposal with unavailable history.');
  assert.match(recovery.kept,noLinked);
  assert.doesNotMatch(recovery.open,noLinked);
  assert.deepEqual(recovery.selected.filter(row => row.includes(expected.selected_file)), [
    'Selected input: project: ' + expected.selected_file + ' File check: Unchanged',
    'Selected input: code: ' + expected.selected_file + ' File check: Changed',
  ], 'Review must distinguish identical relative paths in different scopes and show each file check.');
  check('Actual Overview surfaces the exact missing Git history and distinct project/code file checks without treating either as verification.');
  const comparisonCalls = [...firstCalls,'decision_review_proposal'];
  assert.deepEqual(calls(), comparisonCalls, 'Only the explicit alternate reopen adds a request.');
  await evaluate(`document.querySelector('${comparison}').scrollIntoView({block:'start'})`);
  await shot('overview-compare-proposals');
  await checkDecisionRecoveryViewport({send,evaluate,inspect,shot,expected,css,comparison,calls,
    desktop:{width:WIDTH,height:HEIGHT},check});
  await click('Clear kept proposal');
  await until(async () => !(await comparisonText()).includes('Kept proposal'), 'clear the kept proposal', 120);
  assert.ok((await evaluate(`document.querySelector('${css} > div > .decision-result')?.innerText || ''`))
    .includes(expected.alternate.next_test), 'The open alternative stays visible after clearing.');
  assert.deepEqual(calls(), comparisonCalls, 'Clearing sends no request.');
  await inspect('actual decision proposal');
  assert.deepEqual(errors, [], 'No browser script error before sign-out.');
  assert.deepEqual(failedRequests, [], 'No app route failed before sign-out.');

  // Keep the alternate's checked selection at the note revision and reopen the same note against its earlier basis.
  await click('Keep as comparison');
  await until(async () => (await comparisonText()).includes('This is the kept proposal'), 'one exact check kept', 120);
  assert.match(await text(), /Reopen this note with a different Git revision in Compare to another commit/);
  const revisionInput = css + ' form label:nth-of-type(3) input';
  assert.deepEqual(await evaluate(`[...document.querySelectorAll('${css} form input')].map(input => input.value)`),
    [expected.alternate.name,expected.revision,'']);
  await press(revisionInput);
  assert.ok(await evaluate(`document.activeElement === document.querySelector('${revisionInput}')`));
  await send('Input.insertText', {text:expected.basis});
  assert.equal(await evaluate(`document.querySelector('${revisionInput}').value`),expected.basis);
  assert.deepEqual(calls(), comparisonCalls, 'Keeping and editing the comparison revision remain local.');
  await click('Reopen proposal');
  await until(async () => (await comparisonText()).includes('Same authored proposal; separate selected-file checks.'),
    'same Git proposal checked against two revisions', 120);
  const same = await evaluate(`(() => {
    const panel = document.querySelector('${comparison} .decision-result');
    const text = node => node.innerText.replace(/\\s+/g, ' ').trim();
    return {shown:text(panel),rows:[...panel.querySelectorAll('li')].map(text)};
  })()`);
  assert.ok(same.shown.includes('Kept check revision: '+expected.revision));
  assert.ok(same.shown.includes('Open check revision: '+expected.basis));
  assert.match(same.shown,/Only selected committed file checks are compared here. Not a scientific comparison or approval/);
  assert.doesNotMatch(same.shown,/Identical original pins|Preview of/);
  assert.deepEqual(same.rows, ['Selected input: code: '+expected.selected_file+
    ' Kept file check: Changed Open file check: Unchanged Different Git blobs were reported.']);
  await inspectHandoff(['Project path in Git: project', 'Proposal name: '+expected.alternate.name,
    'Proposal note (relative to notes/): '+expected.alternate.name+'.json', 'Proposal revision: '+expected.revision,
    'Compared revision: '+expected.basis]);
  const sameNoteCalls = [...comparisonCalls,'decision_review_proposal'];
  assert.deepEqual(calls(), sameNoteCalls, 'The same-note comparison adds only the one explicit inspect read.');
  check('Actual Overview compares complete selected-file checks of the same proposal at two exact Git revisions.');
  await click('Clear kept proposal');
  assert.deepEqual(calls(), sameNoteCalls, 'Clearing the same-note comparison sends no request.');
  await click('Select ' + expected.alternate.name);
  assert.deepEqual(calls(), sameNoteCalls, 'Restoring the alternate selection remains local until reopen.');
  await click('Reopen proposal');
  await until(async () => (await text()).includes('Proposal reopened.'), 'restore the exact alternate at the note revision', 120);
  const alternateRestoredCalls = [...sameNoteCalls,'decision_review_proposal'];
  assert.deepEqual(calls(), alternateRestoredCalls);

  // Keep the alternate; reopen the first through the real UI so both citations are on screen again.
  await click('Keep as comparison');
  await click('Select ' + expected.name);
  await click('Reopen proposal');
  await until(async () => {
    const shown = await comparisonText();
    return shown.includes(expected.next_test) && shown.includes(expected.alternate.next_test);
  }, 'two exact citations before sign-out', 120);
  const restoredCalls = [...alternateRestoredCalls,'decision_review_proposal'];
  assert.deepEqual(calls(), restoredCalls);

  // Delay delivery of one genuine accepted reply, not the HTTP request or the credential path.
  await evaluate(`(() => {
    const fetch = TuldokAuth.fetch.bind(TuldokAuth);
    const state = window.decisionLogoutTest = {};
    TuldokAuth.fetch = async (...args) => {
      const response = await fetch(...args);
      if (args[0] !== '/api/project/decision_proposal_plan') return response;
      TuldokAuth.fetch = fetch;
      const json = response.json.bind(response);
      response.json = async () => {
        const value = await json();
        await new Promise(resolve => {
          state.http = response.status; state.target = value.target; state.release = resolve;
        });
        return value;
      };
      return response;
    };
  })()`);
  await click('Preview proposed target');
  const held = await until(() => evaluate(`typeof decisionLogoutTest.release === 'function' &&
    [decisionLogoutTest.http,decisionLogoutTest.target]`), 'hold accepted proposal-plan response', 120);
  assert.deepEqual(held,[200,expected.target]);
  const beforeLogoutCalls = [...restoredCalls,'decision_proposal_plan'];
  assert.deepEqual(calls(), beforeLogoutCalls);
  const live = await evaluate(`(() => {
    const card = document.querySelector('${css}');
    decisionLogoutTest.detached = card;
    return {connected:card.isConnected, comparison:card.querySelector('.proposal-comparison').textContent,
      pending:[...card.querySelectorAll('button')].some(button =>
        button.textContent === 'Preview proposed target' && button.disabled)};
  })()`);
  assert.ok(live.connected && live.pending, 'Capture the mounted card with its preview still pending.');
  for (const marker of [expected.next_test,expected.alternate.next_test,expected.revision,expected.historical])
    assert.ok(live.comparison.includes(marker),'The mounted card must show both exact proposals before sign-out.');
  assert.deepEqual(errors, [], 'No authenticated script or console error.');
  assert.deepEqual(decisionNetworkErrors, [], 'No authenticated network console error.');
  assert.deepEqual(failedRequests, [], 'No authenticated app route failed.');
  await press('#session-logout');
  await until(() => evaluate(`TuldokAuth.identity() === null &&
    document.getElementById('session-dialog').open && !decisionLogoutTest.detached.isConnected &&
    !document.querySelector('#main .decision-review')`), 'sign-out removes both decision cards', 120);
  assert.equal(decisionLogoutStatus,200,'The real application must have accepted sign-out.');
  await evaluate(`new Promise(resolve => {
    decisionLogoutTest.release();
    requestAnimationFrame(() => requestAnimationFrame(resolve));
  })`);
  const retired = await evaluate(`({
    visible: document.getElementById('main').textContent,
    detached: decisionLogoutTest.detached.textContent,
    initiating: decisionLogoutTest.initiating.textContent,
    connected: decisionLogoutTest.detached.isConnected || decisionLogoutTest.initiating.isConnected
  })`);
  assert.equal(retired.connected,false);
  for (const marker of [expected.next_test,expected.alternate.next_test,expected.revision,expected.historical])
    assert.ok(!retired.visible.includes(marker),'Sign-out cannot leave a proposal citation visible.');
  for (const oldCard of [retired.detached,retired.initiating])
    assert.doesNotMatch(oldCard,/Preview read|Nothing was requested, approved or launched/,
      'A completed old reply must not paint the initiating or current-at-sign-out card.');
  assert.deepEqual(calls(), beforeLogoutCalls,'Sign-out cannot reopen or replay a protected decision request.');
  assert.deepEqual(decisionRequests.map(request => request.body), [{}, {name:expected.name,revision:expected.revision},
    {name:expected.name,revision:expected.revision}, {name:expected.alternate.name,revision:expected.revision},
    {name:expected.alternate.name,revision:expected.revision,compare_to:expected.basis},
    {name:expected.alternate.name,revision:expected.revision}, {name:expected.name,revision:expected.revision},
    {name:expected.name,revision:expected.revision}]);
  for (const request of decisionRequests) {
    assert.equal(request.method, 'POST');
    assert.match(request.contract, new RegExp('^project\\.'+request.operation+'/1/[a-f0-9]{64}$'));
  }
  assert.deepEqual((await api('runs')).runs, [], 'No run may be started in this acceptance fixture.');
  assert.deepEqual((await api('build_requests')).requests, [], 'No build request may be created in this fixture.');
  assert.equal(activityBefore, 0, 'The fixture must start without project mutations.');
  assert.equal((await api('activity')).total, activityBefore, 'No project mutations may be recorded.');
  assert.deepEqual(decisionFiles(folder), before, 'The served project and its code inputs remain unchanged.');
  assert.deepEqual(errors, [], 'No browser script or non-network console error.');
  assert.deepEqual(failedRequests.filter(({url,status,requestId}) => !expectedLogoutDenial(url,status,requestId)), [],
    'Only ordinary anonymous refresh reads may return 401 after the accepted sign-out.');
  assert.deepEqual(decisionNetworkErrors.filter(({url,text}) => !(
    /\b401\b/.test(text) && failedRequests.some(row => row.url === url && expectedLogoutDenial(row.url,row.status,row.requestId))
  )), [], 'No unrelated browser network console errors.');
  check('Real sign-out clears both decision cards and discards an already-accepted plan reply.');
  check('Actual authenticated Overview opens and previews an exact proposal, compares it to a second pinned proposal, and clears without a run or request.');
  fs.writeFileSync(path.join(report,'receipt.json'), JSON.stringify({status:'pass',scope:'Actual browser and project-folder HTTP; unrun fixture, no training or scientific claim',
    checks,bounds,revision:expected.revision,requests:decisionRequests},null,2)+'\n');
}
async function shot(name) {
  await evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))');
  fs.writeFileSync(path.join(report, name + '.jpg'), Buffer.from((await send('Page.captureScreenshot', screenshotOptions)).data, 'base64'));
}
/** No sideways overflow of the page or of a non-map main area, and a main area that shows something. */
async function inspect(label) {
  const value = await evaluate(`(() => {
    const main = document.getElementById('main'), top = document.querySelector('.top'), strip = document.getElementById('strip');
    const text = main.innerText.trim();
    return { label: ${JSON.stringify(label)}, viewport: innerWidth, page: document.documentElement.scrollWidth, body: document.body.scrollWidth,
      main: main.classList.contains('map') ? null : [main.scrollWidth, main.clientWidth], top: [top.scrollWidth, top.clientWidth], strip: [strip.scrollWidth, strip.clientWidth],
      text: text.length, children: main.children.length, reading: /^Reading/.test(text),
      shifted: [document.body, document.querySelector('.stage')].some(e => e.scrollLeft || e.scrollTop) };
  })()`);
  bounds.push(value);
  assert.ok(value.page <= value.viewport && value.body <= value.viewport, 'Sideways overflow of the page: ' + JSON.stringify(value));
  assert.ok(!value.main || value.main[0] <= value.main[1] + 1, 'Sideways overflow of the main area: ' + JSON.stringify(value));
  assert.ok(value.top[0] <= value.top[1] + 1 && value.strip[0] <= value.strip[1] + 1, 'Sideways overflow of the top bar or strip: ' + JSON.stringify(value));
  assert.ok(value.text > 0 && value.children > 0 && !value.reading, 'Empty main area: ' + JSON.stringify(value));
  assert.ok(!value.shifted, 'The shell is scrolled: ' + JSON.stringify(value));
}
async function open(theme, hash) {
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme }, { name: 'prefers-reduced-motion', value: 'reduce' }] });
  await send('Page.navigate', { url: origin + '/?theme=' + theme + '#' + hash });
  await until(() => evaluate(`document.readyState === 'complete' && !!document.getElementById('needs-btn') && !document.getElementById('needs-btn').disabled`), 'the project read (' + hash + ')');
}
async function tab(name) {
  await evaluate(`location.hash = '#${name}'`);
  await until(() => evaluate(`(() => { const t = document.getElementById('main').innerText; return t.trim().length > 0 && !t.includes('Reading'); })()`), 'tab ' + name);
}
async function mouse(x, y, click = false) {
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
  if (click) { await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 }); await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 }); }
}
async function centre(selector) {
  const box = await evaluate(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null; e.scrollIntoView({ block: 'nearest', inline: 'nearest' }); const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`);
  assert.ok(box, 'Missing ' + selector);
  return box;
}
async function press(selector) { const { x, y } = await centre(selector); await mouse(x, y, true); }

/** Waits until neither the main area nor the drawer is still reading. */
async function settled(label) {
  await until(() => evaluate(`(() => { const reading = e => [...e.querySelectorAll('.note')].some(n => n.textContent === 'Reading…'); return !reading(document.getElementById('main')) && !reading(document.getElementById('aside')) && !document.getElementById('main').hasAttribute('aria-busy'); })()`), label);
  await pause(150);
}
async function choose(selector, value) {
  await evaluate(`(() => { const s = document.querySelector(${JSON.stringify(selector)}); s.value = ${JSON.stringify(value)}; s.dispatchEvent(new Event('change')); })()`);
  await settled('the choice ' + value);
}
async function tipShown() { return until(() => evaluate(`(() => { const t = [...document.querySelectorAll('#main .tip')].find(t => !t.hidden); return t && t.innerText; })()`), 'a chart tip'); }
async function drawerOpen() { await until(() => evaluate(`document.getElementById('drawer').classList.contains('open')`), 'the drawer'); await settled('the drawer filled'); assert.deepEqual(await evaluate(`[...document.querySelectorAll('#aside .failure')].map(e => e.textContent)`), [], 'The drawer reads without failure'); }
async function scrollTo(selector) { await evaluate(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); const m = document.getElementById('main'); m.scrollTop += e.getBoundingClientRect().top - m.getBoundingClientRect().top - 8; })()`); }

/** The Benchmarks, Train, Data and Analysis tabs, with what can be done on them, in both themes. */
async function otherTabs(map) {
  const overview = await api('results_overview'), charts = (await api('definitions', { kind: 'chart' })).definitions;
  const chartBench = {};
  for (const c of charts) { const d = await api('definition', { reference: c.reference }); chartBench[c.reference] = { benchmark: String(d.document.benchmark).replace(/^benchmarks\//, ''), form: d.document.form }; }
  // The benchmark with the most chart forms (the fixture's rollout has all four).
  const forms = name => new Set(Object.values(chartBench).filter(c => c.benchmark === name).map(c => c.form)).size;
  const bench = overview.benchmarks.slice().sort((a, b) => forms(b.benchmark) - forms(a.benchmark) || b.subjects_with_results - a.subjects_with_results)[0].benchmark;
  const runs = (await api('runs')).runs, requests = (await api('build_requests')).requests, products = (await api('products')).products;
  for (const theme of ['light', 'dark']) {
    // Benchmarks: pick, hover and focus a point, sort, compare two, open one.
    await open(theme, 'benchmarks'); await settled('benchmarks');
    if (theme === 'light') {   // opened without a choice: a benchmark with results and an accuracy-against-time chart, if there is one
      const has = (name, form) => Object.values(chartBench).some(c => c.benchmark === name && (!form || c.form === form));
      const withResults = overview.benchmarks.filter(b => b.subjects_with_results > 0);
      const expected = (withResults.find(b => has(b.benchmark, 'tradeoff')) || withResults.find(b => has(b.benchmark)) || withResults[0] || overview.benchmarks[0]).benchmark;
      const shown = await evaluate(`document.querySelector('#main select[data-key="benchmark"]').value`);
      assert.equal(shown, expected, 'The tab opens on a benchmark with results and an accuracy-against-time chart');
      check('Benchmarks opens on ' + shown);
    }
    await choose('#main select[data-key="benchmark"]', bench);
    const expectedCharts = Object.values(chartBench).filter(c => c.benchmark === bench).length;
    await until(() => evaluate(`document.querySelectorAll('#main .bench-chart').length === ${expectedCharts}`), 'all study charts');
    const drawn = await evaluate(`({ charts: document.querySelectorAll('#main .bench-chart').length, svgs: document.querySelectorAll('#main .bench-chart svg').length, rows: document.querySelectorAll('#main .bench-all tbody tr').length, coverage: document.querySelector('#main .coverage').innerText, heads: [...document.querySelectorAll('#main .bench-chart .sect')].map(e => e.innerText.replace(/\\n/g, ' ')) })`);
    assert.equal(drawn.charts, expectedCharts, 'One section per chart of ' + bench);
    assert.ok(drawn.rows > 0, 'The all-subjects table has rows');
    await inspect(theme + ' benchmarks ' + bench); await shot(theme + '-benchmarks-picked');
    for (let i = 1; i < Math.min(drawn.charts, 4); i++) { await scrollTo(`#main .bench-chart:nth-of-type(${i + 1})`); await shot(theme + '-benchmarks-chart-' + (i + 1)); }
    await evaluate(`document.getElementById('main').scrollTop = 0`);
    if (drawn.svgs) {
      const hit = await evaluate(`(() => { const e = document.querySelector('#main .bench-chart .hit'); return e.getAttribute('aria-label'); })()`);
      const { x, y } = await centre('#main .bench-chart .hit'); await mouse(x, y);
      const tip = await tipShown(); assert.ok(tip.length > 0, 'The hovered point has a tip');
      await shot(theme + '-benchmarks-hover');
      await mouse(5, 5);
      await evaluate(`document.querySelectorAll('#main .bench-chart .hit')[1]?.focus() ?? document.querySelector('#main .bench-chart .hit').focus()`);
      const focused = await tipShown(); assert.ok(focused.length > 0, 'A focused point has a tip');
      await evaluate(`document.activeElement.blur()`);
      check(theme + ' Benchmarks ' + bench + ': ' + drawn.charts + ' charts (' + drawn.heads.join(' | ') + '); "' + drawn.coverage.replace(/\n/g, ' ') + '"; hovered "' + hit + '" and focused a point, each with a tip');
    } else check(theme + ' Benchmarks ' + bench + ': no chart drawn; "' + drawn.coverage.replace(/\n/g, ' ') + '"');
    // Sort by subject, then the other way.
    await press('#main .bench-all th button[data-key="sort-full"]'); await settled('sorted');
    const names = async () => evaluate(`[...document.querySelectorAll('#main .bench-all tbody td:nth-child(3)')].map(e => e.textContent)`);
    const up = await names(); assert.deepEqual(up, up.slice().sort((a, b) => a.localeCompare(b)), 'Sorted by subject');
    assert.equal(await evaluate(`document.querySelector('#main .bench-all th button[data-key="sort-full"]').getAttribute('aria-sort')`), 'ascending');
    await press('#main .bench-all th button[data-key="sort-full"]'); await settled('sorted back');
    assert.deepEqual(await names(), up.slice().reverse(), 'Sorted by subject, descending');
    await scrollTo('#main .bench-all'); await shot(theme + '-benchmarks-sorted');
    // A compare set of two, kept by the address.
    await press('#main .bench-all tbody tr:nth-child(1) input[type="checkbox"]'); await settled('compare one');
    await press('#main .bench-all tbody tr:nth-child(2) input[type="checkbox"]'); await settled('compare two');
    const cmp = await evaluate(`({ chips: document.querySelectorAll('#main .bench-cmp .cmp-chips .c').length, cols: document.querySelectorAll('#main .bench-cmp thead th').length, search: location.search })`);
    assert.equal(cmp.chips, 2); assert.equal(cmp.cols, 3); assert.match(cmp.search, /[?&]cmp=[^&,]+,[^&,]+/); assert.match(cmp.search, new RegExp('[?&]benchmark=' + bench));
    await scrollTo('#main .bench-cmp'); await inspect(theme + ' benchmarks compare'); await shot(theme + '-benchmarks-compare');
    // Open a subject in the drawer.
    await press('#main .bench-all tbody tr:nth-child(1) .linkish'); await drawerOpen();
    const opened = await evaluate(`({ title: document.querySelector('#aside h2').textContent, compare: !!document.querySelector('#aside .bench-acts'), hash: location.hash })`);
    assert.ok(opened.compare, 'The drawer offers Compare');
    await inspect(theme + ' benchmarks drawer'); await shot(theme + '-benchmarks-drawer');
    // The address alone gives the same compare set.
    const shared = origin + '/' + cmp.search + '#benchmarks';
    await send('Page.navigate', { url: shared }); await until(() => evaluate(`!!document.querySelector('#main .bench-cmp')`), 'the shared compare set');
    assert.equal(await evaluate(`document.querySelectorAll('#main .bench-cmp .cmp-chips .c').length`), 2);
    // The table view of the charts.
    await settled('shared'); if (drawn.svgs) { await press('#main .filters button[data-key="tables"]'); await settled('tables'); assert.ok(await evaluate(`document.querySelectorAll('#main table.pts').length > 0`)); await scrollTo('#main table.pts'); await shot(theme + '-benchmarks-tables'); await inspect(theme + ' benchmarks tables'); await press('#main .filters button[data-key="tables"]'); }
    check(theme + ' Benchmarks: table sorted both ways, a compare set of two (' + cmp.search + ') that the address restores, ' + opened.title + ' opened in the drawer (' + opened.hash + ')');

    // Train: open a run and a build request.
    await open(theme, 'train'); await settled('train');
    const train = await evaluate(`({ runs: document.querySelectorAll('#main .row.run').length, requests: document.querySelectorAll('#main .row.request').length, todo: document.querySelectorAll('#main .row.todo').length, envs: document.querySelectorAll('#main .row.env').length, text: document.getElementById('main').innerText })`);
    assert.equal(train.runs, Math.min(100, runs.length)); assert.equal(train.requests, requests.length);
    let trained = theme + ' Train: ' + train.todo + ' to build, ' + train.requests + ' build requests, ' + train.runs + ' runs, ' + train.envs + ' environments';
    if (runs.length) {
      const run = runs.find(r => r.state === 'failed') || runs[0];
      await press(`#main .row.run[data-run="${run.id}"]`); await drawerOpen();
      const shown = await evaluate(`({ blocks: [...document.querySelectorAll('#aside h3')].map(e => e.textContent), command: [...document.querySelectorAll('#aside .setup dt')].some(e => e.textContent === 'Command'), logs: [...document.querySelectorAll('#aside pre.evtext')].map(e => e.textContent.length) })`);
      assert.ok(shown.command, 'The run shows its command'); assert.ok(shown.blocks.some(b => b.startsWith('Standard error')), 'The run shows its logs');
      await inspect(theme + ' train run'); await shot(theme + '-train-run');
      trained += '; run ' + run.id.slice(0, 8) + ' (' + run.state + ') opened: ' + shown.blocks.join(', ');
    }
    if (requests.length) {
      await press('#main .row.request'); await drawerOpen();
      await until(() => evaluate(`!!document.querySelector('#aside h2') && document.getElementById('aside').innerText.includes('build request')`), 'the requested build details');
      const req = await evaluate(`({ title: document.querySelector('#aside h2').textContent, buttons: [...document.querySelectorAll('#aside button')].map(b => b.textContent) })`);
      assert.ok(!req.buttons.some(t => /approve|decline|cancel/i.test(t)), 'No control that changes the project: ' + req.buttons.join(', '));
      await shot(theme + '-train-request');
      trained += '; request opened: ' + req.title;
    } else await shot(theme + '-train-empty');
    check(trained);

    // Data: open a dataset (one with files when there is one).
    await open(theme, 'data'); await settled('data');
    const withFiles = products.find(p => p.reference.startsWith('datasets/'));
    const pick = withFiles ? withFiles.reference : await evaluate(`document.querySelector('#main .ds-card').dataset.ref`);
    await press(`#main .ds-card[data-ref="${pick}"]`); await drawerOpen();
    const ds = await evaluate(`({ cards: document.querySelectorAll('#main .ds-card').length, blocks: [...document.querySelectorAll('#aside h3')].map(e => e.textContent), files: [...document.querySelectorAll('#aside .setup dd.mono')].map(e => e.textContent).filter(t => t.includes('/')).length })`);
    assert.deepEqual(ds.blocks.slice(0, 4), ['Description', 'Definition', 'Files', 'Used by']);
    if (withFiles) assert.ok(ds.files > 0, 'The dataset shows its files\' paths');
    await inspect(theme + ' data drawer'); await shot(theme + '-data-dataset');
    check(theme + ' Data: ' + ds.cards + ' cards; ' + pick + ' opened with ' + ds.files + ' paths');

    // Analysis: pick a metric; hover a case when there are values.
    await open(theme, 'analysis'); await settled('analysis');
    const metrics = await evaluate(`[...document.querySelectorAll('#main select[data-key="ana-metric"] option')].map(o => o.value)`);
    if (metrics.length > 1) await choose('#main select[data-key="ana-metric"]', metrics[1]);
    const ana = await evaluate(`({ marks: document.querySelectorAll('#main .cases .b').length, rows: document.querySelectorAll('#main table.cases-t tbody tr').length, none: document.querySelector('#main .ana-none')?.innerText || '' })`);
    if (ana.marks) {
      assert.equal(ana.marks, ana.rows);
      const { x, y } = await centre('#main .cases .hit'); await mouse(x, y); const tip = await tipShown();
      await inspect(theme + ' analysis'); await shot(theme + '-analysis-metric');
      check(theme + ' Analysis: metric ' + (metrics[1] || metrics[0]) + ', ' + ana.marks + ' cases, a hovered case reads "' + tip.replace(/\n/g, ' ') + '"');
    } else {
      assert.ok(ana.none.length > 0, 'Without per-case values a sentence says so');
      await inspect(theme + ' analysis'); await shot(theme + '-analysis-metric');
      check(theme + ' Analysis: no per-case values: "' + ana.none + '"');
    }
  }
}

(async () => {
  let folder, proposal;
  if (decisionOnly) {
    const fixture = path.join(temporary, 'fixture');
    proposal = JSON.parse(execFileSync(python, ['tests/browser_decision_proposal_fixture.py', fixture], {
      cwd: root, env: {...process.env, PYTHONPATH:root, PYTHONDONTWRITEBYTECODE:'1'}, encoding:'utf8'
    }));
    folder = path.join(fixture, 'project');
  } else if (labRoot) folder = labRoot;
  else {
    fs.cpSync(path.join(root, 'tests', 'fixtures', 'tuldok_project', 'minimal'), path.join(temporary, 'fixture'), { recursive: true });
    folder = path.join(temporary, 'fixture', 'project');
    // One more model with no group, no kind of change, no training date and no result, to show each absence.
    fs.writeFileSync(path.join(folder, 'recipes', 'loose.json'), JSON.stringify({ format: 'tuldok_definition_v1', kind: 'recipe', title: 'A recipe with nothing set', description: 'Neither grouped, nor kinded, nor dated, nor measured.', earlier_work: { rebuild: 'no', reason: 'A browser check fixture.' }, model: 'models/stepper' }, null, 2) + '\n');
    // The buildable fixture's definitions and stand-in commands, beside the minimal fixture's (no name is shared).
    const buildable = path.join(root, 'tests', 'fixtures', 'tuldok_project', 'buildable');
    for (const kind of ['environments', 'datasets', 'recipes', 'benchmarks', 'charts']) for (const name of fs.readdirSync(path.join(buildable, 'project', kind))) fs.copyFileSync(path.join(buildable, 'project', kind, name), path.join(folder, kind, name));
    for (const name of fs.readdirSync(path.join(buildable, 'code'))) fs.cpSync(path.join(buildable, 'code', name), path.join(temporary, 'fixture', 'code', name), { recursive: true });
    const git = ['-c', 'user.name=Tuldok Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'init.defaultBranch=main', '-C', path.join(temporary, 'fixture')];
    execFileSync('git', [...git, 'init', '-q']); execFileSync('git', [...git, 'add', '-A']); execFileSync('git', [...git, 'commit', '-q', '-m', 'The fixture.']);
  }
  const home = prebuilt ? process.env.TULDOK_PROJECT_HOME : path.join(temporary, 'home'), catalog = path.join(temporary, 'catalog');
  if (!prebuilt) fs.mkdirSync(home);
  owned = [folder, catalog]; dropOwned(folder, catalog);
  if (!labRoot && !decisionOnly) {   // runs, products, a failed run, per-case values and a request awaiting approval, before Tuldok starts
    const cli = (...args) => execFileSync(python, ['-m', 'tuldok_project', ...args], { cwd: root, env: { ...process.env, TULDOK_PROJECT_HOME: home }, stdio: ['ignore', 'pipe', 'pipe'] }).toString();
    cli('connect', folder, 'test-python', python);
    cli('build', folder, 'datasets/numbers', 'recipes/fit-a', 'benchmarks/score', '--yes');
    try { cli('build', folder, 'recipes/fit-b', '--yes', '--env', 'BUILDABLE_FAIL=train'); assert.fail('The build of recipes/fit-b was to fail'); } catch (error) { if (error.code === 'ERR_ASSERTION') throw error; }
    cli('import-values', folder, ...fs.readdirSync(path.join(temporary, 'fixture', 'values')).map(name => path.join(temporary, 'fixture', 'values', name)));
    execFileSync(python, ['-c', `import sys
from tuldok_project import service
agent = {'actor_id': 'agent-browser-check', 'kind': 'agent', 'label': 'A browser check agent', 'scopes': ['inspect', 'execute']}
assert service.Service(sys.argv[1]).call('request_build', {'targets': ['recipes/fit-b']}, agent)['state'] == 'awaiting-approval'
`, folder], { cwd: root, env: { ...process.env, TULDOK_PROJECT_HOME: home }, stdio: ['ignore', 'pipe', 'pipe'] });
  }
  const before = labRoot ? null : decisionOnly ? decisionFiles(folder) : snapshot(folder);
  let output = '';
  server = launch(python, ['-u', 'app.py', '--port', '0', '--data', catalog, '--project-folder', folder], { cwd: root, env: { ...process.env, TULDOK_PROJECT_HOME: home }, stdio: ['ignore', 'pipe', 'pipe'] });
  server.stdout.on('data', chunk => { output += chunk; }); server.stderr.on('data', chunk => { serverErrors += chunk; });
  const port = await until(() => { if (server.exitCode !== null) throw Error('Tuldok exited: ' + serverErrors); return output.match(/127\.0\.0\.1:(\d+)/)?.[1]; }, 'Tuldok start-up', decisionOnly ? 600 : 1800);
  origin = 'http://127.0.0.1:' + port;
  auth = authenticatedFixture(); await auth.register(origin, catalog, root);
  const activityBefore = (await api('activity')).total;
  const map = decisionOnly ? null : await api('map'), summary = decisionOnly ? null : await api('summary');
  if (!decisionOnly) check('Tuldok serves ' + summary.name + ' with ' + map.models.length + ' models, ' + map.groups.length + ' groups, ' + map.edges.filter(e => e.kind === 'derived').length + ' derivations, ' + map.comparisons.length + ' comparisons and ' + map.models.filter(m => m.value != null).length + ' track values');

  const browser = launch(findBrowser(), ['--headless', '--no-sandbox', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', `--window-size=${WIDTH},${HEIGHT}`, '--user-data-dir=' + path.join(temporary, 'browser'), 'about:blank'], { stdio: 'ignore', env: { ...process.env, XDG_CONFIG_HOME: temporary, XDG_CACHE_HOME: temporary } });
  const debugPort = await waitForDebugger(browser, path.join(temporary, 'browser', 'DevToolsActivePort'));
  const target = (await (await fetch('http://127.0.0.1:' + debugPort + '/json')).json()).find(item => item.type === 'page');
  socket = new WebSocket(target.webSocketDebuggerUrl); await once(socket, 'open');
  session = cdpSession(socket, { timeoutMs: 60000, onEvent: event => {
    if (decisionOnly && event.method === 'Network.responseReceived') {
      const response = event.params.response, pathname = new URL(response.url).pathname;
      if (event.params.requestId === decisionLogoutRequest && response.url === origin + '/api/access/logout')
        decisionLogoutStatus = response.status;
      if (/^\/project-workspace\/decision-(?:review\.(?:css|js)|proposal\.js)$/.test(pathname)) {
        decisionAssets.set(pathname,{status:response.status,mime:response.mimeType});
      }
    }
    if (decisionOnly && event.method === 'Network.requestWillBeSent') {
      const request = event.params.request, pathname = new URL(request.url).pathname;
      if (request.method === 'POST' && request.url === origin + '/api/access/logout')
        decisionLogoutRequest = event.params.requestId;
      if (request.method === 'POST' && request.url === origin + '/api/project/saved_case' && request.postData === '{}' &&
          decisionLogoutStatus === 200) savedCaseRefreshes.add(event.params.requestId);
      const operation = pathname.match(/^\/api\/project\/(decision_[a-z_]+)$/)?.[1];
      if (operation) decisionRequests.push({operation,method:request.method,
        contract:Object.entries(request.headers).find(([name])=>name.toLowerCase()==='tuldok-operation-contract')?.[1],
        body:JSON.parse(request.postData || '{}')});
    }
    if (event.method === 'Runtime.exceptionThrown') errors.push(event.params.exceptionDetails.exception?.description || event.params.exceptionDetails.text);
    if (event.method === 'Runtime.consoleAPICalled' && event.params.type === 'error') errors.push(event.params.args.map(a => a.value ?? a.description).join(' '));
    if (event.method === 'Log.entryAdded' && event.params.entry.level === 'error') {
      const {source,text,url} = event.params.entry;
      if (decisionOnly && source === 'network') decisionNetworkErrors.push({text,url});
      else errors.push(text + ' ' + (url || ''));
    }
    if (event.method === 'Network.loadingFailed' && !event.params.canceled) failedRequests.push({ id: event.params.requestId, error: event.params.errorText });
    if (event.method === 'Network.responseReceived' && event.params.response.status >= 400) failedRequests.push({ url: event.params.response.url, status: event.params.response.status,
      ...(decisionOnly ? {requestId:event.params.requestId} : {}) });
  } });
  send = session.send;
  evaluate = async expression => { const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails)); return result.result.value; };
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable'); await send('Log.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false });
  // Only the dedicated draft journeys may stage definitions in their disposable fixture.
  const scopes = matrixDraft ? ['inspect', 'edit'] : ['inspect'];
  const issued = await auth.fetch(origin + '/api/access/credentials', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ label: 'A browser check', scopes, ttl_seconds: 3600 }) });
  const inspector = await issued.json(); assert.equal(issued.status, 201, JSON.stringify(inspector));
  assert.notEqual((await send('Network.setCookie', { name: 'tuldok_session', value: inspector.token, url: origin + '/', httpOnly: true, sameSite: 'Strict', path: '/' })).success, false);

  if (decisionOnly) { await decisionJourney(proposal, activityBefore, folder, before); return; }
  if (prebuilt) {
    const browser = { open, settled, send, evaluate, choose, inspect, shot, until, press };
    if (matchingAt >= 0)
      await require('./matching_journey.cjs')(browser, JSON.parse(fs.readFileSync(argv[matchingAt + 1], 'utf8')));
    else await require('./matrix_journey.cjs')(browser, path.join(path.dirname(folder), 'study.json'), matrixDraft);
    assert.equal((await api('activity')).total, activityBefore + (matrixDraft ? 1 : 0));
    assert.deepEqual(errors, []);
    assert.deepEqual(failedRequests, []);
    return;
  }

  for (const theme of ['light', 'dark']) {
    await open(theme, 'map');
    assert.equal(await evaluate(`getComputedStyle(document.documentElement).colorScheme`), theme);
    for (const name of TABS) {
      await tab(name);
      if (!labRoot && name === 'overview' && theme === 'light') {
        const {runs} = await api('runs', {reference:'recipes/fit-b',limit:1});
        assert.equal(runs[0].state,'failed');
        await choose('.decision-review select', 'recipes/fit-b');
        await press('.decision-review > button');
        await until(() => evaluate(`!!document.querySelector('.decision-review .decision-grid')`), 'recipe review');
        const review = await evaluate(`document.querySelector('.decision-review').innerText`);
        assert.ok(review.includes(runs[0].id));
        assert.match(review,/There is no retained product/);
        assert.ok(await evaluate(`!!document.querySelector('[data-key="decision-review-expected_latest"]')`));
        check('Overview identifies the failed recipe run and offers exact ID checks');
      }
      await inspect(theme + ' ' + name);
      assert.doesNotMatch(await evaluate(`document.getElementById('main').innerText`), /is not built yet/);
      await shot(theme + '-' + name);
      if (name === 'map') {   // the rest of a wide map, and the end of the list
        const wide = await evaluate(`(() => { const m = document.querySelector('.tree-map'); return m.scrollWidth > m.clientWidth + 10; })()`);
        if (wide) {
          await evaluate(`(() => { const m = document.querySelector('.tree-map'); m.scrollLeft = (m.scrollWidth - m.clientWidth) / 2; })()`); await shot(theme + '-map-middle');
          await evaluate(`(() => { const m = document.querySelector('.tree-map'); m.scrollLeft = m.scrollWidth; document.querySelector('.tree-host').scrollTop = 1e7; })()`); await shot(theme + '-map-end');
          await evaluate(`(() => { document.querySelector('.tree-map').scrollLeft = 0; document.querySelector('.tree-host').scrollTop = 0; })()`);
        }
      }
    }
    check('Every tab in ' + theme + ' at ' + WIDTH + ' by ' + HEIGHT + ': no overflow, no empty main area');
  }
  const fonts = await evaluate(`document.fonts.ready.then(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.style))`);
  assert.ok(fonts.some(f => /Ubuntu Sans"? normal/.test(f)) && fonts.some(f => /Ubuntu Sans Mono"? normal/.test(f)), 'The vendored faces load: ' + JSON.stringify(fonts));
  check('The vendored Ubuntu Sans and Ubuntu Sans Mono load: ' + fonts.join(', '));

  for (const theme of ['light', 'dark']) {
    await open(theme, 'map');
    const shown = await evaluate(`({ sections: [...document.querySelectorAll('.tree-map .bandlabel')].map(t => t.firstChild.textContent), nodes: document.querySelectorAll('.tree-map .node').length, rows: document.querySelectorAll('.tree-list .trow').length, lines: document.querySelectorAll('.tree-map .der').length,
      unset: document.querySelectorAll('.tree-map .node.unset').length, unsetChips: [...document.querySelectorAll('.tree-list .chip.unset')].map(c => c.textContent), noValue: document.querySelectorAll('.tree-list .mbar.none').length })`);
    assert.equal(shown.nodes, map.models.length); assert.equal(shown.rows, map.models.length);
    assert.equal(await evaluate("document.querySelectorAll('.tree-map .seq, .tree-list .lane0').length"), 0, 'Order alone cannot connect models');
    // Each absence is shown: a section for models without a group, a hollow mark named for those without a kind, an empty bar without a value.
    assert.equal(shown.sections.includes('Not in a group'), map.models.some(m => !m.group));
    assert.equal(shown.unset, map.models.filter(m => !m.change).length); assert.ok(shown.unsetChips.every(t => t === 'Kind not set'));
    assert.equal(shown.noValue, map.models.filter(m => m.value == null).length);
    // Hover a node with a track value: its tip names it.
    const hovered = map.models.find(m => m.value != null && m.short) || map.models[0];
    const { x, y } = await centre(`.tree-map .node[data-id="${hovered.reference}"]`);
    await mouse(x, y);
    const tip = await until(() => evaluate(`(() => { const t = document.querySelector('#main > .tip'); return t && !t.hidden && t.innerText; })()`), 'the hover tip');
    assert.ok(tip.includes(hovered.title), 'The tip names the hovered model: ' + tip);
    await shot(theme + '-map-hover');
    // Open a model with a card in the drawer.
    const opened = map.models.find(m => m.card && map.comparisons.some(c => c.from === m.reference || c.to === m.reference)) || map.models.find(m => m.card) || map.models[0];
    await press(`.tree-map .node[data-id="${opened.reference}"]`);
    await until(() => evaluate(`document.getElementById('drawer').classList.contains('open') && ![...document.querySelectorAll('#aside .note')].some(e => e.textContent === 'Reading…')`), 'the drawer filled');
    const drawer = await evaluate(`({ title: document.querySelector('#aside h2').textContent, card: document.querySelector('#aside .card-md') ? document.querySelector('#aside .card-md').children.length : 0, arcs: document.querySelectorAll('.tree-map .cmp').length, failures: [...document.querySelectorAll('#aside .failure')].map(e => e.textContent), hash: location.hash })`);
    assert.equal(drawer.title, opened.title); assert.deepEqual(drawer.failures, []);
    if (opened.card) assert.ok(drawer.card > 0, 'The card is rendered');
    assert.equal(drawer.hash, '#map/' + encodeURIComponent(opened.reference));
    await evaluate(`document.getElementById('drawer').scrollTop = 0`);
    await shot(theme + '-map-drawer');
    await evaluate(`(() => { const c = document.querySelector('#aside .card-md'); if (c) c.scrollIntoView({ block: 'start' }); })()`);
    await shot(theme + '-map-card');
    // The track.
    if (map.track) {
      await press('#main .filters button[title]');
      await until(() => evaluate(`document.querySelectorAll('.tree-map .tpt').length`), 'the track');
      assert.equal(await evaluate(`document.querySelectorAll('.tree-map .tpt').length`), map.models.filter(m => m.value != null).length);
      const aligned = await evaluate(`(() => {
        const x = new Map(Array.from(document.querySelectorAll('.tree-map .node'), n =>
          [n.dataset.id, n.querySelector('circle').cx.baseVal.value]));
        const line = document.querySelector('.tree-map .tgrid');
        return !!line && [...document.querySelectorAll('.tree-map .tpt')].every(p =>
          p.cx.baseVal.value === x.get(p.dataset.trackModel) &&
          p.cx.baseVal.value >= line.x1.baseVal.value && p.cx.baseVal.value <= line.x2.baseVal.value);
      })()`);
      assert.ok(aligned, 'Every score lies below its own model and inside the track grid');
      await evaluate(`document.querySelector('.tree-map').scrollTop = 1e6`);
      await shot(theme + '-map-track');
      await press('#main .filters button[title]');
    }
    await press('#drawer .close');
    await until(() => evaluate(`!document.getElementById('drawer').classList.contains('open')`), 'the drawer closed');
    check(theme + ': ' + shown.sections.length + ' sections, every model on the map and in the list, a hover tip, ' + opened.reference + ' opened with its card (' + drawer.card + ' blocks, ' + drawer.arcs + ' comparison arcs)' + (map.track ? ', the track drawn' : ''));
  }

  // The card renderer builds elements only, whatever the text holds.
  await open('light', 'map');
  const sample = ['# Title <img src=x>', '', 'Some **bold**, *italic*, `code` and [a link](https://example.invalid/x) <b>not bold</b>.', '',
    '- one', '  - nested *two*', '- three', '', '1. first', '2. second', '', '| A | B |', '| --- | ---: |', '| `x|y` | 2 |', '',
    '```js', 'const a = "<script>";', '```', '', '> quoted', '', '---', 'Setext', '======'].join('\n');
  const rendered = await evaluate(`(() => { const n = window.TuldokMarkdown.render(${JSON.stringify(sample)}); return {
    tags: [...n.querySelectorAll('*')].map(e => e.tagName.toLowerCase()).filter((t, i, a) => a.indexOf(t) === i).sort(),
    h1: n.querySelector('h1').textContent, code: n.querySelector('pre code').textContent, cell: n.querySelector('td code').textContent,
    nested: n.querySelector('ul ul li em').textContent, link: n.querySelector('.link').title, text: n.textContent }; })()`);
  assert.deepEqual(rendered.tags, ['blockquote', 'code', 'div', 'em', 'h1', 'hr', 'li', 'ol', 'p', 'pre', 'span', 'strong', 'table', 'tbody', 'td', 'th', 'thead', 'tr', 'ul']);
  assert.equal(rendered.h1, 'Title <img src=x>'); assert.equal(rendered.code, 'const a = "<script>";'); assert.equal(rendered.cell, 'x|y');
  assert.equal(rendered.nested, 'two'); assert.equal(rendered.link, 'https://example.invalid/x'); assert.ok(rendered.text.includes('<b>not bold</b>'));
  check('The card renderer makes headings, emphasis, code, nested lists, tables, quotes and rules as elements; markup in the text stays text');

  // Filters: one kind, then text; then both cleared.
  const kind = map.models.find(m => m.change)?.change;
  if (kind) {
    await press(`#main .filters button[data-kind="${kind}"]`);
    const dimmed = await until(() => evaluate(`document.querySelectorAll('.tree-map .node.dim').length || (document.querySelectorAll('.tree-list .trow').length === ${map.models.filter(m => m.change === kind).length} && -1)`), 'the kind filter');
    const rows = await evaluate(`document.querySelectorAll('.tree-list .trow').length`);
    assert.equal(rows, map.models.filter(m => m.change === kind).length, 'The list keeps only the chosen kind');
    assert.equal(await evaluate(`document.querySelector('#main .filters button[data-kind="${kind}"]').getAttribute('aria-pressed')`), 'true');
    await shot('light-map-kind-filter');
    await press(`#main .filters button[data-kind="${kind}"]`);
    await until(() => evaluate(`document.querySelectorAll('.tree-list .trow').length === ${map.models.length}`), 'the kind filter cleared');
    check('Kind filter ' + kind + ': ' + rows + ' rows, ' + Math.max(0, dimmed) + ' nodes dimmed; cleared again');
  }
  const word = (map.models.find(m => m.short) || map.models[0]).title.split(/\s+/)[0];
  await press('#main .filters input[type="search"]');
  await send('Input.insertText', { text: word });
  const wanted = map.models.filter(m => [m.title, m.short, m.description, m.reference].some(s => s && s.toLowerCase().includes(word.toLowerCase()))).length;
  await until(() => evaluate(`document.querySelectorAll('.tree-list .trow').length <= ${wanted}`), 'the text filter');
  const typed = await evaluate(`({ rows: document.querySelectorAll('.tree-list .trow').length, focus: document.activeElement && document.activeElement.type, value: document.activeElement && document.activeElement.value })`);
  assert.ok(typed.rows > 0 && typed.rows <= wanted, 'Text filter rows: ' + JSON.stringify(typed));
  assert.deepEqual([typed.focus, typed.value], ['search', word], 'The search box keeps the focus while typing');
  await shot('light-map-text-filter');
  check('Text filter "' + word + '": ' + typed.rows + ' rows, the search box keeps the focus');

  // Status strip and Needs you.
  for (const theme of ['light', 'dark']) {
    await open(theme, 'map');
    const strip = await evaluate(`document.getElementById('strip').innerText`);
    assert.match(strip, /\d+ models?: /); assert.match(strip, /Needs you · \d+/);
    await press('#needs-btn');
    await until(() => evaluate(`!document.getElementById('needs-panel').hidden && document.querySelectorAll('#needs-panel .needs li').length > 0`), 'Needs you opened');
    const needs = await evaluate(`[...document.querySelectorAll('#needs-panel .needs li')].map(li => li.innerText)`);
    await shot(theme + '-needs-you');
    await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
    await until(() => evaluate(`document.getElementById('needs-panel').hidden`), 'Needs you closed by Escape');
    check(theme + ' strip: "' + strip.split('\n').join(' ') + '"; Needs you lists ' + needs.length + ': ' + needs.join(' | '));
  }

  // The report, from the Overview tab.
  await open('light', 'overview');
  await press('#main a[href="#overview/report"]');
  await until(() => evaluate(`(() => { const f = document.querySelector('iframe.report-frame'); return f && f.srcdoc.length > 100; })()`), 'the report');
  await pause(500); await inspect('light report'); await shot('light-overview-report');
  assert.deepEqual(await evaluate(`[document.getElementById('main').scrollLeft, document.querySelector('.report-bar').getBoundingClientRect().top > 0]`), [0, true], 'The report view starts at its top left');
  const frameBox = await evaluate(`(() => { const r = document.querySelector('iframe.report-frame').getBoundingClientRect(), b = document.querySelector('.report-bar').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height), Math.round(b.left), Math.round(b.top)]; })()`);
  check('The Overview links to the report, shown in a sandboxed frame at ' + frameBox.join(','));

  await otherTabs(map);
  const activity = await api('activity');
  assert.equal(activity.total, activityBefore, 'Nothing was asked of the project while the page was open: ' + JSON.stringify(activity.items));
  if (before) assert.deepEqual(snapshot(folder), before, 'The fixture copy is unchanged');
  assert.deepEqual(errors, [], 'Script errors'); assert.deepEqual(failedRequests, [], 'Failed requests');
  check('No script error, no failed request, nothing added to the activity log (' + activityBefore + ' entries from the set-up)' + (before ? ', the folder unchanged' : ''));
  fs.writeFileSync(path.join(report, 'receipt.json'), JSON.stringify({ status: 'pass', folder, checks, bounds }, null, 2) + '\n');
  console.log('Screenshots and receipt in ' + report);
})().catch(async error => {
  process.exitCode = 1;
  console.error(error); if (serverErrors) console.error('Server:', serverErrors.slice(-4000));
  console.error('Script errors:', JSON.stringify(errors)); console.error('Failed requests:', JSON.stringify(failedRequests));
  try { if (evaluate) { await shot('failure'); console.error('Page:', (await evaluate('document.body.innerText')).slice(0, 2000)); } } catch (_) { /* the page is gone */ }
  fs.writeFileSync(path.join(report, 'failure.json'), JSON.stringify({ status: 'failed', error: String(error && error.stack || error), checks, bounds, errors, failedRequests }, null, 2) + '\n');
  console.error('Screenshots in ' + report);
}).finally(async () => {
  try { session?.close(); } catch (_) { /* closed */ }
  for (const child of children.reverse()) await stop(child);
  if (owned) try { dropOwned(...owned); } catch (error) { console.error('Dropping the disposable schemas failed:', error.message); process.exitCode = 1; }
  try { execFileSync('chmod', ['-R', 'u+w', temporary]); } catch (_) { /* nothing was made read-only */ }   // finished runs leave their directories read-only
  fs.rmSync(temporary, { recursive: true, force: true });
});
