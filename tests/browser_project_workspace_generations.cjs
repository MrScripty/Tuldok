'use strict';
// Data generations on the page (docs/plans/training-and-curation/spec-generations.md section 4) in a headless
// browser, signed in with a credential that may only inspect. Tuldok runs with --project-folder on a copy of the
// minimal fixture whose solver step declares the generation toy-solver-1 (so datasets/waves, stepper-k1 and
// stepper-k2 inherit it), with a second solver step of toy-solver-2, a dataset made with it, and a recipe stepper-k3
// based on stepper-k1's design and trained from stepper-k2 on that dataset.
//   1. The Map's list shows each model's generation as a chip after its name (none for early-fit), k3's dashed.
//   2. The Generation filter: a chip per generation and one for models without; pressing toy-solver-2 leaves only
//      k3 in the list and makes the other nodes of the lane map faint; pressing it again shows them all.
//   3. k3's drawer shows its chip and "from a model of toy-solver-1".
//   4. The Data tab's cards show the datasets' generations.
//   5. Light and dark at 1440 and 390 wide: the chips shown (the list leaves them out at 390, for the names), no
//      sideways overflow of the page; no script error, no failed request.
//   node tests/browser_project_workspace_generations.cjs [--shots <dir>]
const assert = require('node:assert/strict'), fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { spawn, execFileSync } = require('node:child_process'), { once } = require('node:events');
const { authenticatedFixture } = require('./auth_helpers.cjs'), { waitForDebugger } = require('./browser_startup.cjs'), { cdpSession } = require('./browser_cdp_session.cjs');

const root = path.resolve(__dirname, '..');
assert.ok(process.env.TULDOK_DATABASE_URL, 'TULDOK_DATABASE_URL must name a disposable PostgreSQL cluster');
const venv = path.join(root, '.venv', 'bin');
if (fs.existsSync(path.join(venv, 'python'))) process.env.PATH = venv + path.delimiter + process.env.PATH;   // auth_helpers runs python3
const python = fs.existsSync(path.join(venv, 'python')) ? path.join(venv, 'python') : 'python3';

const argv = process.argv.slice(2), shots = argv.includes('--shots') ? path.resolve(argv[argv.indexOf('--shots') + 1]) : null;
if (shots) fs.mkdirSync(shots, { recursive: true });
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'tuldok-generations-browser-'));
const children = [], errors = [], failedRequests = [];
let server, serverErrors = '', origin, auth, socket, session, send, evaluate, owned = null;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(fn, label, tries = 300) { for (let i = 0; i < tries; i++) { const value = await fn(); if (value) return value; await pause(100); } throw Error('Timed out: ' + label); }
const check = text => console.log('PASS ' + text);
function launch(command, args, options) { const child = spawn(command, args, options); children.push(child); return child; }
async function stop(child) { if (!child || child.exitCode !== null || child.signalCode !== null) return; const exited = once(child, 'exit'); child.kill('SIGTERM'); await Promise.race([exited, pause(10000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await exited; } }
function findBrowser() {
  const candidates = [process.env.BROWSER, '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'];
  const cache = path.join(os.homedir(), '.cache', 'ms-playwright');
  if (fs.existsSync(cache)) for (const name of fs.readdirSync(cache).filter(n => n.startsWith('chromium_headless_shell-')).sort().reverse()) candidates.push(path.join(cache, name, 'chrome-headless-shell-linux64', 'chrome-headless-shell'));
  const found = candidates.find(candidate => candidate && fs.existsSync(candidate));
  assert.ok(found, 'No headless browser: set BROWSER');
  return found;
}
/** Drops the project's schema and the catalog's from the disposable database. */
function dropOwned(folder, catalog) {
  const id = JSON.parse(fs.readFileSync(path.join(folder, 'tuldok.json'), 'utf8')).id;
  execFileSync(python, ['-c', `import json, os, pathlib, sys, psycopg
from psycopg import sql
from tuldok_project import store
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
async function api(name, body = {}) {
  const capabilities = await (await auth.fetch(origin + '/api/agent/capabilities')).json();
  const operation = capabilities.operations.find(item => item.id === 'project.' + name), contract = operation.contracts[operation.contracts.length - 1];
  const response = await auth.fetch(origin + '/api/project/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Tuldok-Operation-Contract': 'project.' + name + '/' + contract.version + '/' + contract.sha256 }, body: JSON.stringify(body) });
  const value = await response.json(); assert.equal(response.status, 200, JSON.stringify(value)); return value;
}
const readJson = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const writeJson = (file, value) => fs.writeFileSync(file, JSON.stringify(value, null, 2) + '\n');
async function open(theme, width, hash) {
  await send('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: 1, mobile: width < 600 });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme }, { name: 'prefers-reduced-motion', value: 'reduce' }] });
  await send('Page.navigate', { url: origin + '/?theme=' + theme + '#' + hash });
  await until(() => evaluate(`document.readyState === 'complete' && !!document.getElementById('needs-btn') && !document.getElementById('needs-btn').disabled`), 'the project read (' + hash + ')');
  await until(() => evaluate(`(() => { const t = document.getElementById('main').innerText; return t.trim().length > 0 && !t.includes('Reading'); })()`), 'tab ' + hash);
}
const listChips = () => evaluate(`[...document.querySelectorAll('.tree-list .trow')].map(r => { const g = r.querySelector('.nm .gen'); return [r.dataset.id, g ? g.textContent : null, !!(g && g.classList.contains('crosses'))]; })`);
async function shot(name) { if (shots) fs.writeFileSync(path.join(shots, name + '.png'), Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64')); }
const press = selector => evaluate(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return false; e.click(); return true; })()`);

(async () => {
  await require('./test_research_library_startup.cjs').verifyLibraryStartup();
  // ---- The fixture: generations on the minimal project -------------------------------------------------------------
  fs.cpSync(path.join(root, 'tests', 'fixtures', 'tuldok_project', 'minimal'), path.join(temporary, 'fixture'), { recursive: true });
  const folder = path.join(temporary, 'fixture', 'project');
  const project = readJson(path.join(folder, 'tuldok.json')); project.id = require('node:crypto').randomUUID().replace(/-/g, ''); writeJson(path.join(folder, 'tuldok.json'), project);
  const solver = readJson(path.join(folder, 'steps', 'solver.json'));
  writeJson(path.join(folder, 'steps', 'solver.json'), Object.assign({}, solver, { generation: 'toy-solver-1' }));
  writeJson(path.join(folder, 'steps', 'solver-new.json'), Object.assign({}, solver, { title: 'The new toy solver', generation: 'toy-solver-2' }));
  const waves = readJson(path.join(folder, 'datasets', 'waves.json'));
  writeJson(path.join(folder, 'datasets', 'waves-new.json'), Object.assign({}, waves, { title: 'Wave scenes, new solver',
    run: Object.assign({}, waves.run, { inputs: { solver: { from: 'steps/solver-new', output: 'binary' } } }) }));
  const k2 = readJson(path.join(folder, 'recipes', 'stepper-k2.json'));
  k2.labels.short = 'First adapter';
  writeJson(path.join(folder, 'recipes', 'stepper-k2.json'), k2);
  const k3 = Object.assign({}, k2, { title: 'Stepper fine-tuned on the new solver', labels: { short: 'Second adapter' }, derived_from: 'recipes/stepper-k1' });
  delete k3.compared_with;
  k3.run = Object.assign({}, k2.run, { inputs: { start: { from: 'recipes/stepper-k2', output: 'weights' }, training: 'datasets/waves-new' } });
  writeJson(path.join(folder, 'recipes', 'stepper-k3.json'), k3);
  // Two uses of one recipe, plus an unmeasured subject for the new branch.
  const benchPath = path.join(folder, 'benchmarks', 'rollout.json'), rollout = readJson(benchPath);
  rollout.subjects.push({name:'k2-long', title:'Long rollout', recipe:'recipes/stepper-k2', argument:'{recipe}/long.pt'},
    {name:'planned', recipe:'recipes/stepper-k3', argument:'{recipe}/model.pt'});
  writeJson(benchPath, rollout);
  const token = execFileSync(python, ['-c', `
import json, sys
from tuldok_project import documents, results
document = json.load(open(sys.argv[1]))
print(results.encode_producer('recipes/stepper-k2', documents.execution_digest(document, 'k2-long')))
`, benchPath], {cwd:root, encoding:'utf8'}).trim();
  const csv = path.join(folder, 'results', 'rollout.csv');
  const [header, ...scores] = fs.readFileSync(csv,'utf8').trimEnd().split('\n');
  scores.push('k2-long,rmse,,3,0,0.3,0.25,0.1,0.5,0.1,0.6,0123456789abcdef0123456789abcdef01234567,2026-11-02,'+token);
  fs.writeFileSync(csv, [header,...scores.sort(),''].join('\n'));
  const checked = JSON.parse(execFileSync(python, ['-m', 'tuldok_project', 'check', folder, '--json'], { cwd: root }).toString());
  assert.equal(checked.errors, 0, JSON.stringify(checked.problems));

  const home = path.join(temporary, 'home'), catalog = path.join(temporary, 'catalog'); fs.mkdirSync(home);
  owned = [folder, catalog]; dropOwned(folder, catalog);
  let output = '';
  server = launch(python, ['-u', 'app.py', '--port', '0', '--data', catalog, '--project-folder', folder], { cwd: root, env: { ...process.env, TULDOK_PROJECT_HOME: home }, stdio: ['ignore', 'pipe', 'pipe'] });
  server.stdout.on('data', chunk => { output += chunk; }); server.stderr.on('data', chunk => { serverErrors += chunk; });
  const port = await until(() => { if (server.exitCode !== null) throw Error('Tuldok exited: ' + serverErrors); return output.match(/127\.0\.0\.1:(\d+)/)?.[1]; }, 'Tuldok start-up', 1800);
  origin = 'http://127.0.0.1:' + port;
  auth = authenticatedFixture(); await auth.register(origin, catalog, root);
  const map = await api('map'), byRef = Object.fromEntries(map.models.map(m => [m.reference, m.generation || null]));
  assert.deepEqual(byRef, { 'recipes/early-fit': null, 'recipes/stepper-k1': 'toy-solver-1', 'recipes/stepper-k2': 'toy-solver-1', 'recipes/stepper-k3': 'toy-solver-2' });
  check('map answers the generations: ' + JSON.stringify(byRef));

  const browser = launch(findBrowser(), ['--headless', '--no-sandbox', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', '--window-size=1440,900', '--user-data-dir=' + path.join(temporary, 'browser'), 'about:blank'], { stdio: 'ignore', env: { ...process.env, XDG_CONFIG_HOME: temporary, XDG_CACHE_HOME: temporary } });
  const debugPort = await waitForDebugger(browser, path.join(temporary, 'browser', 'DevToolsActivePort'));
  const target = (await (await fetch('http://127.0.0.1:' + debugPort + '/json')).json()).find(item => item.type === 'page');
  socket = new WebSocket(target.webSocketDebuggerUrl); await once(socket, 'open');
  session = cdpSession(socket, { timeoutMs: 60000, onEvent: event => {
    if (event.method === 'Runtime.exceptionThrown') errors.push(event.params.exceptionDetails.exception?.description || event.params.exceptionDetails.text);
    if (event.method === 'Runtime.consoleAPICalled' && event.params.type === 'error') errors.push(event.params.args.map(a => a.value ?? a.description).join(' '));
    if (event.method === 'Network.loadingFailed' && !event.params.canceled) failedRequests.push({ id: event.params.requestId, error: event.params.errorText });
    if (event.method === 'Network.responseReceived' && event.params.response.status >= 400) failedRequests.push({ url: event.params.response.url, status: event.params.response.status });
  } });
  send = session.send;
  evaluate = async expression => { const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails)); return result.result.value; };
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  const issued = await auth.fetch(origin + '/api/access/credentials', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ label: 'A read-only browser check', scopes: ['inspect'], ttl_seconds: 3600 }) });
  const inspector = await issued.json(); assert.equal(issued.status, 201, JSON.stringify(inspector));
  assert.notEqual((await send('Network.setCookie', { name: 'tuldok_session', value: inspector.token, url: origin + '/', httpOnly: true, sameSite: 'Strict', path: '/' })).success, false);

  // ---- 1. The chips of the list ----------------------------------------------------------------------------------------
  await open('light', 1440, 'map');
  const chips = await until(async () => { const c = await listChips(); return c.length === 4 ? c : null; }, 'four rows');
  const shown = Object.fromEntries(chips.map(([id, g, crosses]) => [id, [g, crosses]]));
  assert.deepEqual(shown, { 'recipes/early-fit': [null, false], 'recipes/stepper-k1': ['toy-solver-1', false], 'recipes/stepper-k2': ['toy-solver-1', false], 'recipes/stepper-k3': ['toy-solver-2', true] });
  check('The list shows each model\'s generation after its name, k3\'s dashed (its parent is of toy-solver-1)');

  // ---- 2. The Generation filter ------------------------------------------------------------------------------------------
  const filter = await evaluate(`[...document.querySelectorAll('.filters [aria-label="Data generation"] button')].map(b => [b.dataset.generation, b.textContent, b.getAttribute('aria-pressed')])`);
  assert.deepEqual(filter, [['toy-solver-1', 'toy-solver-1', 'true'], ['toy-solver-2', 'toy-solver-2', 'true'], ['', 'no generation', 'true']]);
  assert.ok(await press('.filters button[data-generation="toy-solver-2"]'));
  await until(async () => (await listChips()).length === 1, 'the list filtered');
  assert.equal(await evaluate("document.querySelectorAll('.tree-list .lanek').length"), 0, 'no dangling fork for a hidden parent');
  assert.deepEqual((await listChips()).map(c => c[0]), ['recipes/stepper-k3']);
  const faint = await evaluate(`[...document.querySelectorAll('.tree-map g.node')].map(g => [g.dataset.id, g.classList.contains('dim')])`);
  assert.deepEqual(Object.fromEntries(faint), { 'recipes/early-fit': true, 'recipes/stepper-k1': true, 'recipes/stepper-k2': true, 'recipes/stepper-k3': false });
  assert.deepEqual(await evaluate(`[...document.querySelectorAll('.filters [aria-label="Data generation"] button')].map(b => b.getAttribute('aria-pressed'))`), ['false', 'true', 'false']);
  assert.ok(await press('.filters button[data-generation="toy-solver-2"]'));
  await until(async () => (await listChips()).length === 4, 'the list whole again');
  check('The Generation filter: toy-solver-2 alone leaves k3 in the list and the other nodes faint; pressed again, all four');

  // ---- 3. The drawer -----------------------------------------------------------------------------------------------------
  await evaluate(`location.hash = '#map/' + encodeURIComponent('recipes/stepper-k3')`);
  const drawer = await until(() => evaluate(`(() => { const g = document.querySelector('#aside .ins-meta .gen'), f = document.querySelector('#aside .gen-from'); return g && f ? [g.textContent, f.textContent] : null; })()`), 'the drawer of k3');
  assert.deepEqual(drawer, ['toy-solver-2', 'from a model of toy-solver-1']);
  const ancestry = '#aside .design-path';
  const pathRows = () => evaluate(`[...document.querySelectorAll('${ancestry} li')].map(li => [li.dataset.recipe, li.querySelector('.why').textContent])`);
  assert.ok(await press(ancestry + ' summary'), 'expand the full design path');
  assert.deepEqual(await pathRows(), [
    ['recipes/early-fit', 'First recorded design'],
    ['recipes/stepper-k1', 'No input from design parent'],
    ['recipes/stepper-k3', 'No input from design parent']
  ], 'the input-only adapter cannot become a design ancestor');
  assert.equal(await evaluate(`document.querySelector('${ancestry} [aria-current=step]').dataset.recipe`), 'recipes/stepper-k3');
  assert.match(await evaluate(`document.querySelector('${ancestry} summary').innerText`), /F42 → K1 → Second adapter/);
  await shot('design-ancestry');
  assert.ok(await press(ancestry + ' [data-recipe="recipes/early-fit"] button'));
  await until(() => evaluate("document.querySelector('#aside h2')?.textContent.includes('Early fit')"), 'jump two generations');
  assert.equal(await evaluate("!!document.querySelector('#aside .design-path')"), false, 'no invented parent at the root');
  await evaluate(`location.hash = '#map/' + encodeURIComponent('recipes/stepper-k3')`);
  await until(() => evaluate("!!document.querySelector('#aside .gen-from')"), 'return to second adapter');
  check('The design path includes every ancestor and jumps straight to the root');
  const modelLink = id => '#aside button[data-model="recipes/stepper-' + id + '"]';
  assert.ok(await press(modelLink('k2')), 'k3 takes k2 as an input');
  const parent = '#aside .actions button';
  await until(() => evaluate(`[...document.querySelectorAll('${parent}')].some(b => b.textContent.includes('From K1 · also an input'))`), 'k2 identifies both roles of k1');
  assert.ok(await press(ancestry + ' summary'));
  assert.deepEqual((await pathRows()).at(-1), ['recipes/stepper-k2', 'Design parent also used as input']);
  assert.doesNotMatch(await evaluate("document.querySelector('#aside').textContent"), /No (recorded ancestry|design parent)/);
  await evaluate(`[...document.querySelectorAll('${parent}')].find(b => b.textContent.includes('From K1')).click()`);
  await until(() => evaluate(`!!document.querySelector('${modelLink('k3')}') && !!document.querySelector('${modelLink('k2')}')`), 'both branches');
  assert.match(await evaluate(`document.querySelector('${modelLink('k2')}').textContent`), /uses this model as input/);
  const [first, second] = await evaluate(`['k2','k3'].map(k => {
    const box = document.querySelector('.tree-map [data-id="recipes/stepper-'+k+'"] .nl').getBoundingClientRect();
    return [box.left, box.right];
  })`);
  assert.ok(first[0] < first[1] && first[1] < second[0] && second[0] < second[1], 'readable sibling labels');
  const fork = await evaluate(`(() => {
    const children = ['recipes/stepper-k2','recipes/stepper-k3'];
    const family = document.querySelector('.tree-map .der[data-family="recipes/stepper-k1"]');
    return children.map(id => {
      const dot = document.querySelector('.tree-map .node[data-id="'+id+'"] circle');
      const drop = family.querySelector('[data-child="'+id+'"]');
      const arm = document.querySelector('.tree-list .trow[data-id="'+id+'"] [data-parent="recipes/stepper-k1"]');
      const mark = document.querySelector('.tree-list .trow[data-id="'+id+'"] .dot');
      return !!drop && !!arm && drop.x1.baseVal.value === dot.cx.baseVal.value &&
        drop.x2.baseVal.value === dot.cx.baseVal.value && drop.y1.baseVal.value < dot.cy.baseVal.value - 7 &&
        drop.y2.baseVal.value === dot.cy.baseVal.value && arm.x1.baseVal.value < mark.cx.baseVal.value - 5 &&
        arm.x2.baseVal.value === mark.cx.baseVal.value && arm.y2.baseVal.value === mark.cy.baseVal.value;
    });
  })()`);
  assert.deepEqual(fork, [true, true], 'Each sibling has its own branch from K1 on the map and list');
  await shot('sibling-fork');
  assert.doesNotMatch(await evaluate(`document.querySelector('${modelLink('k3')}').textContent`), /uses this model as input/);
  assert.ok(await press(modelLink('k3')));
  await until(() => evaluate("!!document.querySelector('#aside .gen-from')"), 'open the second branch');
  check('Both branches open independently and design ancestry stays distinct from training inputs');
  await shot('drawer-k3');
  check('k3\'s drawer: its generation and "from a model of toy-solver-1"');

  await until(() => evaluate("document.querySelector('.model-evaluation[data-subject=planned]')?.innerText.includes('No ungrouped results')"), 'planned evaluation');
  await evaluate("location.hash='#map/'+encodeURIComponent('recipes/stepper-k2')");
  const group = id => '.model-evaluation[data-subject="'+id+'"]';
  for (const [id,median] of [['k2-long','0.25'],['stepper-k2','0.5']]) {
    await until(() => evaluate("document.querySelectorAll('.model-evaluation').length===2"), 'separate evaluations');
    const row = await evaluate(`document.querySelector('${group(id)}').innerText`);
    assert.ok(row.includes(median),row);
    assert.equal(row.includes('supplies the map score'),id==='k2-long');
    await evaluate(`document.querySelector('${group(id)}').scrollIntoView({block:'center'})`);
    await shot('evaluation-'+id);
    assert.ok(await press(group(id)+' button'));
    await until(() => evaluate(`document.querySelector('#aside .kicker')?.textContent==='benchmark subject · ${id}'`), 'exact subject '+id);
    assert.equal(await evaluate("new URL(location.href).searchParams.get('benchmark')"), 'rollout');
    await evaluate("[...document.querySelectorAll('#aside button')].find(b=>b.textContent==='View recipes/stepper-k2').click()");
  }
  await until(() => evaluate("document.querySelectorAll('.model-evaluation').length===2"), 'back to model');
  assert.ok(await press('#main .filters button[title]'));
  const point = '.tree-map .tpt[data-track-model="recipes/stepper-k2"]';
  await until(() => evaluate(`document.querySelector('${point}')?.getAttribute('aria-label').includes('k2-long')`), 'selected evaluation named on the track');
  await shot('evaluation-track');
  assert.ok(await press('#main .filters button[title]'));
  check('Both evaluation arguments open their own subject and return to the same recipe');

  // ---- 4. The Data tab ---------------------------------------------------------------------------------------------------
  await evaluate(`location.hash = '#data'`);
  const cards = await until(() => evaluate(`(() => { const c = [...document.querySelectorAll('.ds-card')]; return c.length === 2 ? c.map(x => [x.dataset.ref, (x.querySelector('.meta .gen') || {}).textContent || null]) : null; })()`), 'the dataset cards');
  assert.deepEqual(Object.fromEntries(cards), { 'datasets/waves': 'toy-solver-1', 'datasets/waves-new': 'toy-solver-2' });
  check('The Data tab\'s cards show the datasets\' generations');

  // ---- 5. Themes and widths -----------------------------------------------------------------------------------------------
  for (const theme of ['light', 'dark']) for (const width of [1440, 390]) for (const hash of ['map', 'data']) {
    await open(theme, width, hash); await pause(200);
    const sizes = await evaluate(`[innerWidth, document.documentElement.scrollWidth, document.body.scrollWidth, [...document.querySelectorAll('#main .gen')].filter(e => e.offsetWidth > 0).length]`);
    assert.ok(sizes[1] <= sizes[0] && sizes[2] <= sizes[0], theme + ' ' + width + ' ' + hash + ': sideways overflow ' + JSON.stringify(sizes));
    // Narrow, the list leaves the chips out so that the names have the room (the drawer and the filter keep them).
    assert.equal(sizes[3], hash === 'data' ? 2 : width < 600 ? 0 : 3, theme + ' ' + width + ' ' + hash + ': generation chips shown ' + JSON.stringify(sizes));
    await shot(theme + '-' + width + '-' + hash);
  }
  check('Light and dark at 1440 and 390 wide, Map and Data: the chips shown (the list\'s left out at 390), nothing overflows sideways');
  await open('dark', 390, 'map/' + encodeURIComponent('recipes/stepper-k3'));
  await until(() => evaluate("!!document.querySelector('#aside .design-path')"), 'narrow design path');
  assert.ok(await evaluate(`(() => {
    const summary = document.querySelector('#aside .design-path summary');
    summary.focus();
    return document.activeElement === summary;
  })()`), 'design ancestry summary receives focus');
  await send('Input.dispatchKeyEvent', { type: 'keyDown', text: '\r', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await until(() => evaluate("!!document.querySelector('#aside .design-path[open]')"), 'open by keyboard', 35);
  assert.equal(await evaluate(`(() => {
    const path = document.querySelector('#aside .design-path');
    path.scrollIntoView({block:'center'});
    return path.clientWidth > 0 && path.scrollWidth <= path.clientWidth && document.body.scrollWidth <= innerWidth;
  })()`), true);
  await shot('design-ancestry-narrow');
  await open('light', 1440, 'map');
  assert.ok(await press('#open-library'));
  const load = text => evaluate(`(() => {
    const file = new DataTransfer(), input = document.querySelector('#research-library input[type=file]');
    file.items.add(new File([${JSON.stringify(text)}], 'Research map.html'));
    input.files = file.files; input.dispatchEvent(new Event('change'));
  })()`);
  const model = (id, title) => ({ id, title, links: {} });
  const downloads = fs.mkdtempSync(path.join(temporary, 'maps-'));
  await send('Browser.setDownloadBehavior', {behavior:'allow', downloadPath:downloads});
  assert.ok(await press('.library-head button:nth-of-type(2)'));
  const filename = await until(() => fs.readdirSync(downloads).find(f => f.endsWith('.json')), 'saved map');
  const saved = readJson(path.join(downloads, filename));
  const adapter = saved.studies[0].models.find(m => m.id === 'recipes/stepper-k2');
  adapter.settingsSha256 = 'e'.repeat(64);
  assert.deepEqual(adapter.comparedWith, ['recipes/stepper-k1']);
  for (const field of ['explanation', 'excerpt']) assert.ok(!JSON.stringify(saved).includes(k2.compared_with[0][field]));
  await load(JSON.stringify(saved));
  await until(() => evaluate("document.querySelectorAll('.library-studies button').length===2"), 'reopened snapshot');
  const selectAdapter = "Array.from(document.querySelectorAll('.library-models button')).find(b=>b.querySelector('small').textContent==='recipes/stepper-k2').click()";
  await evaluate(selectAdapter);
  const metadata = await evaluate("document.querySelector('.library-detail').textContent");
  assert.ok(metadata.includes('Settings file SHA-256') && metadata.includes(adapter.settingsSha256));
  assert.equal(await evaluate("document.querySelectorAll('.library-tree .node').length"),saved.studies[0].models.length);
  assert.ok(await evaluate("document.querySelector('.library-tree .node.sel').getAttribute('aria-label').length > 0"));
  assert.ok(await evaluate("!!document.querySelector('.library-tree .cmp')"));
  assert.ok(await evaluate("document.querySelector('.library-tree').scrollWidth<=document.querySelector('.library-tree').clientWidth"));
  const selected = () => evaluate("document.querySelector('.library-detail code').textContent");
  assert.ok(await press('.library-comparisons button'));
  assert.equal(await selected(), 'recipes/stepper-k1');
  const peers = "Array.from(document.querySelectorAll('.library-comparisons button'))";
  assert.equal(await evaluate(peers + '.length'), 2);
  await evaluate(peers + ".find(b=>b.textContent.includes('recipes/stepper-k2')).click()");
  assert.equal(await selected(), adapter.id);
  adapter.comparedWith = ['recipes/missing'];
  await load(JSON.stringify(saved));
  await until(() => evaluate("document.querySelector('#research-library [role=alert]').textContent"), 'missing comparison refused');
  assert.equal(await selected(), adapter.id);
  check('Comparison survived export and reopening without private notes');
  const recipe = model('recipes/early-fit', '<i>Original</i>');
  const child = model('recipes/early-fit', 'Remote copy');
  child.origin = { study: 'source', project_id: project.id, reference: recipe.id, run_id: 'a'.repeat(32), import_run_id: 'b'.repeat(32) };
  const control = model('recipes/control', 'Control');
  control.comparedWith = [recipe.id];
  const snapshot = [{id:'source',title:'First',project:project.id,models:[recipe,control],links:{}},
    {id:'other',title:'Second',project:'e'.repeat(32),models:[child],links:{},comparedWith:['source']}];
  const withRuns = snapshot.map(s=>({...s}));
  {
    const commit='7'.repeat(40), digest='9'.repeat(64);
    const producer = {commit,reference:recipe.id,subject:'',run_id:'5'.repeat(32),content_sha256:digest,scratch:false,adopted:false};
    const score = {...producer,reference:'benchmarks/test',subject:'left',run_id:'6'.repeat(32)};
    const inputs = {[score.run_id]:{'{recipe}':{reference:recipe.id,run_id:producer.run_id,output:null}},[producer.run_id]:{}};
    const prior = {...score,reference:'benchmarks/prior',run_id:'8'.repeat(32)};
    inputs[prior.run_id] = {};
    withRuns[0].sourceLinks = [{run:score.run_id,sha256:digest,sources:[prior.run_id]}];
    withRuns[0].revision = commit;
    withRuns[0].savedResults = [{project:project.id,revision:commit,sha256:digest,recipes:1,benchmarks:2,other:0}];
    withRuns[0].runGraphs = {[digest]:{format:'tuldok_saved_products_v2',project_id:project.id,products:[producer,score,prior],inputs}};
  }
  await load('<script id="data" type="application/json">'+JSON.stringify(withRuns)+'</script><script>window.injected=true</script>');
  await until(() => evaluate("document.querySelectorAll('.library-studies button').length===3"), 'loaded both studies');
  await press('.library-studies button:last-child');
  assert.equal(await evaluate("!!document.querySelector('.library-current')"), false);
  const comparedStudy = '.library-detail .library-study-comparisons button';
  assert.ok(await press(comparedStudy));
  assert.equal(await evaluate("document.querySelector('.library-detail h3').textContent"), recipe.title);
  const pickedRun = () => evaluate("document.querySelector('.library-run-id').textContent");
  assert.equal(await pickedRun(),'5'.repeat(32));
  assert.ok(await press('.library-run-consumer'));
  assert.equal(await pickedRun(),'6'.repeat(32));
  assert.ok(await press('.library-run-declared-source'));
  assert.equal(await pickedRun(),'8'.repeat(32));
  assert.ok(await press('.library-run-derived'));
  assert.equal(await pickedRun(),'6'.repeat(32));
  assert.ok(await press('.library-run-input'));
  assert.equal(await pickedRun(),'5'.repeat(32));
  assert.equal(await evaluate("document.activeElement.matches('.library-runs select')"),true);
  check('A saved recipe follows the recorded evaluation and returns by exact run ID');
  assert.ok(await press('.library-comparisons button'));
  assert.equal(await selected(), control.id);
  assert.ok(await press(comparedStudy));
  assert.equal(await evaluate("document.querySelector('.library-detail h3').textContent"), child.title);
  assert.equal(await evaluate("!!document.querySelector('.library-comparisons')"), false);
  assert.ok(await press('.library-parents button'));
  assert.equal(await evaluate("document.querySelector('.library-detail h3').textContent"), recipe.title);
  assert.ok(await press('.library-comparisons button'));
  assert.equal(await selected(), control.id);
  assert.equal(await evaluate("!!document.querySelector('.library-parents, .library-children')"), false);
  assert.ok(await press('.library-comparisons button'));
  assert.equal(await selected(), recipe.id);
  assert.equal(await evaluate("!!window.injected || !!document.querySelector('.library-detail i')"), false);
  assert.ok(await press('.library-children button'));
  assert.equal(await evaluate("document.querySelector('.library-detail h3').textContent"), child.title);
  await load('invalid');
  await until(() => evaluate("document.querySelector('#research-library [role=alert]').textContent"), 'invalid selection explained');
  assert.ok(await press('.library-parents button'));
  assert.ok(await press('.library-current'));
  await until(() => evaluate("decodeURIComponent(location.hash).endsWith('recipes/early-fit')"), 'jump to current recipe');
  check('Local library follows both directions, keeps markup inert and does not confuse matching names in different projects');
  assert.ok(await press('#open-library'));
  const study = (id,title,links,extra={}) => ({id,title,links,models:[],...extra});
  const studyMap = [
    study('baseline','Initial run',{}),
    study('panel','Twelve pairs',{baseline:['Follow-up']},{models:[recipe]}),
    study('left','Density',{panel:['Inventory revision']}),
    study('right','Magnitude',{panel:['Forecasts']},{comparedWith:['left']}),
    study('join','Readout exchange',{left:['Background'],right:['Response']})
  ];
  const loadStudies = studies => load(JSON.stringify({format:'tuldok_research_map_v1',studies}));
  const identity = {project:'a'.repeat(32),revision:'f'.repeat(40)};
  const reason = 'Mass labels reversed <i>even in the first fit</i>';
  const excluded = study('excluded','Rejected controls',{}, {...identity,models:[recipe],exclusion:{...identity,reason}});
  const corrected = study('fixed','Corrected controls',{}, {...identity,revision:'e'.repeat(40),gitParents:[identity.revision]});
  const dependent = study('related','Check sources',{}, {project:'c'.repeat(32),revision:'d'.repeat(40),
    inventorySources:[{project:identity.project,revisions:[identity.revision]}]});
  await loadStudies([dependent,corrected,excluded]);
  await until(()=>evaluate("document.querySelector('.library-studies').textContent.includes('Rejected controls')"),'review selection',60);
  assert.equal(await evaluate("document.querySelectorAll('.library-studies .library-review').length"),2);
  assert.ok(await press('.library-detail .library-review button'));
  assert.equal(await evaluate("document.querySelector('.library-detail .library-review strong').textContent"),'Excluded from conclusions');
  assert.equal(await evaluate("document.querySelector('.library-detail .library-review p').textContent"),reason);
  assert.equal(await evaluate("!!document.querySelector('.library-review i')"),false);
  await loadStudies([{...excluded,revision:corrected.revision}]);
  await until(()=>evaluate("document.querySelector('#research-library [role=alert]').textContent"),'moved exclusion rejected',60);
  assert.equal(await evaluate("document.querySelectorAll('.library-studies .library-review').length"),2);
  check('Scientific exclusion follows inventory links, leaves the Git correction clear and rejects a moved reason');
  const receipt = {...identity,sha256:'b'.repeat(64),runs:5,products:4,checkpoints:2};
  const earlier = {...receipt,sha256:'c'.repeat(64),runs:4,checkpoints:0};
  const grid = study('grid','Grid',{}, {...identity,projectBackups:[earlier,receipt]});
  const controls = [study('other','Other',{}),grid];
  await loadStudies(controls);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Grid')"), 'loaded backups');
  const filterBackups = value => evaluate(`(() => {
    const node = document.querySelector('.library-backups');
    node.value = '${value}'; node.dispatchEvent(new Event('change'));
    return Array.from(document.querySelectorAll('.library-studies button'),b=>b.firstChild.textContent);
  })()`);
  assert.deepEqual(await filterBackups('checkpoint'), ['Grid']);
  assert.ok(await press('.library-studies button'));
  assert.equal(await evaluate("document.querySelector('.library-backups').value"), 'checkpoint');
  const records = await evaluate("Array.from(document.querySelectorAll('.library-backup'),b=>b.textContent)");
  assert.equal(records.length,2);
  assert.ok(records[0].includes('0 checkpoints from interrupted runs. Total across all outputs unchecked.') && records[0].includes(earlier.sha256));
  assert.ok(records[1].includes('2 checkpoints') && records[1].includes(receipt.sha256));
  assert.ok((await filterBackups('missing')).includes('Other'));
  assert.deepEqual(await filterBackups('backup'), ['Grid']);
  await loadStudies([{...grid,revision:'e'.repeat(40)}]);
  await until(() => evaluate("document.querySelector('#research-library [role=alert]').textContent"), 'wrong backup revision refused');
  assert.equal(await evaluate("document.querySelectorAll('.library-backup').length"), 2);
  check('Backup filter keeps separate receipts, rejects changed revision and preserves the previous selection');
  const completed = {...grid,title:'Completed fit',projectBackups:[earlier],
    publishedCheckpoints:{[earlier.sha256]:3}};
  const zero = {...completed,id:'zero',title:'No saves',publishedCheckpoints:{[earlier.sha256]:0}};
  await loadStudies([completed,zero]);
  await until(()=>evaluate("document.querySelector('.library-studies').textContent.includes('Completed fit')"),'completed saves');
  assert.deepEqual(await filterBackups('checkpoint'), ['Completed fit']);
  await evaluate("document.querySelector('.library-studies button').focus()");
  await send('Input.dispatchKeyEvent', { type:'keyDown', text:'\r', key:'Enter', code:'Enter', windowsVirtualKeyCode:13 });
  await send('Input.dispatchKeyEvent', { type:'keyUp', key:'Enter', code:'Enter', windowsVirtualKeyCode:13 });
  await until(()=>evaluate("document.querySelector('.library-backup')?.textContent.includes('3 published checkpoints in all outputs, including 0 from interrupted runs')"),'published count');
  await loadStudies([{...grid,publishedCheckpoints:{[receipt.sha256]:1}}]);
  await until(()=>evaluate("document.querySelector('#research-library [role=alert]').textContent"),'impossible checkpoint total');
  assert.ok(await evaluate("document.querySelector('.library-backup').textContent.includes('3 published checkpoints')"));
  check('Completed saves remain discoverable with no interrupted runs and inconsistent totals are refused');
  await loadStudies(studyMap);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Readout exchange')"), 'study family');
  const branchView = '.library-show-branches';
  const sourceRows = () => evaluate("Array.from(document.querySelectorAll('.library-outline .library-source'),s=>[s.parentElement.firstChild.textContent,s.textContent])");
  assert.ok(await press(branchView));
  assert.deepEqual(await sourceRows(),[
    ['Twelve pairs','From Initial run · Follow-up'],
    ['Density','From Twelve pairs · Inventory revision'],
    ['Readout exchange','From Density · Background'],
    ['Magnitude','From Twelve pairs · Forecasts'],
    ['Readout exchange','From Magnitude · Response']
  ]);
  assert.ok(await evaluate("document.activeElement.matches('.library-outline button[aria-current]')"));
  await press('.library-outline button:last-child');
  assert.equal(await evaluate("document.querySelector('.library-focus').firstChild.textContent"),'Readout exchange');
  await press(branchView);
  assert.ok(await evaluate("document.activeElement.textContent.includes('From Magnitude')"), 'return to the chosen source of a shared study');
  await press(branchView);
  await press('.library-studies button:last-child');
  const names = selector => evaluate("Array.from(document.querySelectorAll('.library-family "+selector+" button'),b=>b.firstChild.textContent)");
  assert.deepEqual(await names('.library-earlier'),['Density','Magnitude']);
  assert.ok(await press('.library-earlier button'));
  assert.deepEqual(await names('.library-earlier'),['Initial run','Twelve pairs']);
  assert.deepEqual(await names('.library-peers'),['Magnitude']);
  assert.deepEqual(await names('.library-later'),['Readout exchange']);
  assert.ok(await evaluate("document.querySelector('.library-earlier').innerText.includes('Inventory revision')"));
  assert.ok(await press('.library-peers button'));
  assert.deepEqual(await names('.library-peers'),['Density']);
  await press('.library-earlier button:last-of-type');
  assert.deepEqual(await names('.library-later'),['Density','Magnitude']);
  assert.ok(await press('.library-show-models'));
  assert.equal(await selected(),recipe.id);
  await evaluate("document.querySelector('.library-show-family').focus()");
  await send('Input.dispatchKeyEvent', { type:'keyDown', text:'\r', key:'Enter', code:'Enter', windowsVirtualKeyCode:13 });
  await send('Input.dispatchKeyEvent', { type:'keyUp', key:'Enter', code:'Enter', windowsVirtualKeyCode:13 });
  await until(() => evaluate("!!document.querySelector('.library-show-family[aria-pressed=true]')"), 'study family by keyboard');
  assert.ok(await evaluate("document.activeElement.matches('.library-show-family')"));
  const otherMap = [study('baseline','Other origin',{}),study('panel','<i>Other panel</i>',{baseline:['Branch']})];
  const loadFiles = maps => evaluate(`(() => {
    const files = new DataTransfer(), input = document.querySelector('#research-library input[type=file]');
    for (const [name,studies] of ${JSON.stringify(maps)}) {
      files.items.add(new File([JSON.stringify({format:'tuldok_research_map_v1',studies})],name));
    }
    input.files = files.files; input.dispatchEvent(new Event('change'));
  })()`);
  {
    // Two fits have the same recipe, commit and output digest. Only the second was reused.
    const source = withRuns[0], graph = source.runGraphs['9'.repeat(64)];
    const [first,score] = graph.products, fit = {...first,run_id:'1'.repeat(32)};
    const original = {...score,run_id:'2'.repeat(32)}, later = {...score,commit:'a'.repeat(40),run_id:'3'.repeat(32)};
    const inventory = (projectId,run) => ({...graph,project_id:projectId,products:[fit,run],inputs:{
      [fit.run_id]:{},[run.run_id]:{'{recipe}':{reference:recipe.id,run_id:fit.run_id,output:null}}
    }});
    const receipt = (run,digit,recipes=0) => ({...source.savedResults[0],sha256:digit.repeat(64),
      revision:run.commit,recipes,benchmarks:1});
    const savedFit = {...source,title:'Both fits',
      savedResults:[...source.savedResults,receipt(original,'1',1)],
      runGraphs:{...source.runGraphs,['1'.repeat(64)]:inventory(project.id,original)}};
    const evaluation = (id,projectId,run) => study(id,id,{},{
      project:projectId,revision:run.commit,savedResults:[{...receipt(run,'2'),project:projectId}],
      runGraphs:{['2'.repeat(64)]:inventory(projectId,run)}});
    const reuse = evaluation('Reuse',project.id,later);
    const separate = evaluation('Separate','b'.repeat(32),{...later,run_id:'4'.repeat(32)});
    const outside = evaluation('Outside',project.id,{...later,run_id:'0'.repeat(32)});
    await loadFiles([['first.json',[savedFit,reuse,separate]],['second.json',[outside]]]);
    const visit = title=>evaluate("Array.from(document.querySelectorAll('.library-studies button')).find(b=>b.textContent.startsWith("+JSON.stringify(title)+"))?.click()");
    await until(()=>evaluate("document.querySelector('.library-studies').textContent.includes('Outside')"),'reuse files');
    await visit('Reuse');
    assert.equal(await pickedRun(),later.run_id);
    assert.ok(await press('.library-run-input'));
    assert.equal(await pickedRun(),fit.run_id);
    const uses = () => evaluate("Array.from(document.querySelectorAll('.library-run-consumer'),b=>b.querySelector('small:last-child').textContent).sort()");
    const inventories = () => evaluate("Array.from(document.querySelectorAll('.library-run-details details:last-child code'),n=>n.textContent).slice(1).sort()");
    assert.deepEqual(await inventories(),['1'.repeat(64),'2'.repeat(64)]);
    assert.deepEqual(await uses(),[original.run_id,later.run_id]);
    assert.ok(await press('.library-run-model'));
    assert.equal(await pickedRun(),fit.run_id);
    assert.equal(await selected(),recipe.id);
    assert.ok(await evaluate("document.activeElement.matches('.library-runs select')"));
    assert.deepEqual(await uses(),[original.run_id,later.run_id]);
    await evaluate("Array.from(document.querySelectorAll('.library-run-consumer')).find(b=>b.textContent.includes('Reuse')).click()");
    assert.equal(await pickedRun(),later.run_id);
    assert.ok(await evaluate("document.querySelector('.library-studies [aria-current]').textContent.startsWith('Reuse')"));
    await press('.library-run-input');
    await evaluate("Array.from(document.querySelectorAll('.library-run-consumer')).find(b=>b.textContent.includes('Both fits')).click()");
    assert.equal(await pickedRun(),original.run_id);
    await press('.library-run-input');
    assert.equal(await pickedRun(),fit.run_id);
    await loadStudies([reuse,{...reuse,id:'copy',title:'Duplicate'},savedFit]);
    await until(()=>evaluate("document.querySelector('.library-studies').textContent.includes('Duplicate')"),'ambiguous consumer');
    await visit('Both fits');
    await evaluate(`(() => {
      const selector = document.querySelector('.library-runs select');
      selector.value = ${JSON.stringify(fit.run_id)};
      selector.dispatchEvent(new Event('change'));
    })()`);
    assert.deepEqual(await inventories(),['1'.repeat(64),'2'.repeat(64)]);
    assert.equal(await pickedRun(),fit.run_id);
    assert.deepEqual(await uses(),[original.run_id,later.run_id]);
    assert.equal(await evaluate("document.querySelectorAll('button.library-run-consumer').length"),1);
    check('Exact fit reuse crosses inventories once, without crossing projects, files or ambiguous studies');
  }
  await loadFiles([['a.json',studyMap],['b.json',otherMap]]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Other origin')"), 'separate files');
  await press(branchView);
  assert.equal((await sourceRows()).length,6);
  assert.deepEqual((await sourceRows()).at(-1),['<i>Other panel</i>','From Other origin · Branch']);
  assert.ok(await evaluate("!document.querySelector('.library-outline i')"));
  await press('.library-outline details:last-child summary');
  await press('.library-outline details:last-child button:last-child');
  assert.deepEqual(await names('.library-earlier'),['Other origin']);
  await press(branchView);
  assert.ok(await evaluate("document.activeElement.textContent.includes('b.json')"));
  await press(branchView);
  await loadStudies([study('a','Same name',{}, {comparedWith:['b']}),study('b','Same name',{})]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Same name')"), 'comparison only');
  await press(branchView);
  assert.deepEqual(await sourceRows(),[]);
  assert.equal(await evaluate("document.querySelectorAll('.library-outline button').length"),2);
  await press(branchView);
  assert.equal(await evaluate("document.querySelector('.library-peers small').textContent"),'b');
  await press('.library-peers button');
  assert.equal(await evaluate("document.querySelector('.library-peers small').textContent"),'a');
  assert.deepEqual(await names('.library-earlier'),[]);
  assert.deepEqual(await names('.library-later'),[]);
  await loadStudies([study('x','Cycle A',{y:['Link']}),study('y','Cycle B',{x:['Link']})]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Cycle A')"), 'cycle loaded');
  await press(branchView);
  assert.ok(await evaluate("document.querySelector('.library-outline summary').textContent.includes('No starting point')"));
  assert.equal((await sourceRows()).length,2);
  await press(branchView);
  assert.ok(await evaluate("document.querySelector('.library-family').textContent.includes('Cycle in the saved study links')"));
  await loadStudies([study('bad','Broken',{}, {comparedWith:['missing']})]);
  await until(() => evaluate("document.querySelector('#research-library [role=alert]').textContent"), 'invalid study comparison');
  assert.ok(await evaluate("document.querySelector('.library-studies').textContent.includes('Cycle A')"));
  check('Study paths preserve both sides of a fork, multiple sources and symmetric comparisons');
  const analysis = {id:'analysis',title:'Forecast analysis',models:[],links:{source:['Inventory revision']},
    inventorySources:[{project:project.id,revisions:['4'.repeat(40)],sha256:'9'.repeat(64)}]};
  await load(JSON.stringify({format:'tuldok_research_map_v1',studies:[snapshot[0],analysis]}));
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Forecast analysis')"), 'analysis loaded');
  await press('.library-studies button:last-child');
  const facts = await evaluate("document.querySelector('.library-detail').textContent");
  assert.ok(facts.includes('Inventory revision') && facts.includes('4'.repeat(40)) && facts.includes('9'.repeat(64)));
  assert.equal(await evaluate("document.querySelectorAll('.library-models button').length"),0);
  assert.equal(await evaluate("document.querySelectorAll('.library-tree .node').length"),0);
  check('Analysis entries identify product inventories without creating model nodes');
  const gitBase = {...snapshot[0],revision:'1'.repeat(40),gitBranches:['base']};
  const gitBranch = {...analysis,links:{},revision:'2'.repeat(40),gitBranches:['trial/三'],
    gitParents:['3'.repeat(40)],gitFirstParentPath:['3'.repeat(40),gitBase.revision]};
  await load(JSON.stringify({format:'tuldok_research_map_v1',studies:[gitBase,gitBranch]}));
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('trial/三')"), 'branch names');
  await evaluate(`(() => {
    const search = document.querySelector('#research-library input[type=search]');
    search.value = 'trial/三'; search.dispatchEvent(new Event('input',{bubbles:true}));
  })()`);
  assert.equal(await evaluate("document.querySelectorAll('.library-studies button').length"),1);
  assert.ok(await evaluate("document.querySelector('.library-git-earlier').textContent.includes('2 commits earlier')"));
  assert.ok(await press('.library-git-earlier button'));
  assert.equal(await selected(),recipe.id);
  assert.equal(await evaluate("!!document.querySelector('.library-children')"),false);
  assert.ok(await press('.library-git-later button'));
  assert.equal(await evaluate("document.querySelectorAll('.library-models button').length"),0);
  const teacherFork = study('fork','Teacher neighborhood',{},{
    models:[recipe], revision:'7'.repeat(40), gitParents:[gitBase.revision], gitBranches:['teacher']
  });
  await loadStudies([gitBase,teacherFork]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Teacher neighborhood')"),'Git-only family');
  await press(branchView);
  assert.deepEqual(await sourceRows(),[]);
  await press(branchView);
  await press('.library-studies button:last-child');
  assert.equal(await selected(),recipe.id);
  assert.ok(await evaluate("!document.querySelector('.library-switch').hidden"), 'A Git-only study needs visible history');
  assert.ok(await press('.library-show-family'));
  assert.equal(await evaluate("document.querySelector('.library-show-family').textContent"),'Git history');
  assert.deepEqual(await names('.library-git-earlier'),[gitBase.title]);
  assert.deepEqual(await names('.library-earlier'),[]);
  assert.ok(await press('.library-family .library-git-earlier button'));
  assert.deepEqual(await names('.library-git-later'),[teacherFork.title]);
  assert.deepEqual(await names('.library-later'),[]);
  assert.ok(await press('.library-family .library-git-later button'));
  assert.ok(await press('.library-show-models'));
  assert.equal(await selected(),recipe.id);
  assert.equal(await evaluate("!!document.querySelector('.library-parents')"),false);
  check('A source-only fork exposes Git history without inferring model inputs or study links');
  check('A named Git branch finds its indexed predecessor without claiming model inheritance');
  const gitView = '.library-show-git';
  const merge = study('merge','Join',{},{
    revision:'9'.repeat(40),gitParents:[teacherFork.revision,gitBranch.revision]
  });
  await loadStudies([gitBase,teacherFork,gitBranch,merge,study('alone','Unrelated',{})]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Unrelated')"),'fork loaded');
  assert.ok(await press(gitView),'show source history across all saved studies');
  assert.deepEqual(await sourceRows(),[
    [teacherFork.title,'From First · Child'],['Join','From Teacher neighborhood · Child'],
    [gitBranch.title,'From First · 2 commits later'],['Join','From Forecast analysis · Child']
  ]);
  assert.ok(await evaluate("document.querySelector('.library-outline').textContent.includes('trial/三')"));
  await press('.library-outline details:first-of-type button:last-child');
  assert.deepEqual(await names('.library-git-earlier'),[teacherFork.title,gitBranch.title]);
  await press(gitView);
  assert.ok(await evaluate("document.activeElement.textContent.includes('From Forecast analysis')"));
  await press(branchView);
  assert.deepEqual(await sourceRows(),[]);
  await press(branchView);
  const shared = '8'.repeat(40);
  const left = {...teacherFork, gitParents:[shared],gitFirstParentPath:[shared]};
  const right = {...gitBranch, gitFirstParentPath:[gitBranch.gitParents[0],shared]};
  await loadStudies([left,right,study('unrelated','Unrelated source',{})]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Unrelated source')"),'unindexed fork loaded');
  await press(gitView);
  const sharedText = await evaluate("document.querySelector('.library-outline details').textContent");
  assert.ok(sharedText.includes('8888888888') && sharedText.includes('1 commit later') && sharedText.includes('2 commits later'));
  assert.equal(await evaluate("document.querySelectorAll('.library-outline details:first-of-type button').length"),2);
  assert.deepEqual(await sourceRows(),[]);
  await press(gitView);
  await loadStudies([left,right,{...gitBase,revision:shared},study('same','Ambiguous',{}, {revision:shared})]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('Ambiguous')"),'ambiguous revision loaded');
  await press(gitView);
  assert.deepEqual(await sourceRows(),[]);
  assert.ok(await evaluate("!document.querySelector('.library-outline').textContent.includes('Shared Git ancestor')"));
  await press(gitView);
  await loadFiles([['left.json',[left]],['right.json',[{...right,gitBranches:['<i>separate</i>']}]]]);
  await until(() => evaluate("document.querySelector('.library-studies').textContent.includes('<i>separate</i>')"),'separate maps loaded');
  await press(gitView);
  assert.ok(await evaluate("!document.querySelector('.library-outline').textContent.includes('Shared Git ancestor')"));
  assert.ok(await evaluate("!document.querySelector('.library-outline i')"));
  await press(gitView);
  check('Git overview preserves both merge parents, separates research links and identifies a missing fork point');
  const live = saved.studies[0];
  const alternate = {...gitBranch,id:'fork',project:project.id,title:live.title,gitParents:[gitBase.revision],
    gitFirstParentPath:[gitBase.revision],links:{source:['Follow-up']}};
  await loadStudies([gitBase, alternate, study('other-project',live.title,{}, {project:'e'.repeat(32)}),
    study('unknown',live.title,{})]);
  await until(() => evaluate("document.querySelectorAll('.library-studies button').length===5"),'two versions and two unrelated studies');
  assert.equal(await evaluate("document.querySelector('.library-studies h3').textContent"), 'Open project + 4 saved');
  await press('.library-studies button');
  await evaluate(selectAdapter);
  assert.equal(await selected(), adapter.id);
  assert.equal(await evaluate("document.querySelector('.library-show-family').textContent"), 'Saved studies · 2');
  await press('.library-show-family');
  const savedTitles = () => evaluate("Array.from(document.querySelectorAll('.library-project-studies button'),b=>b.firstChild.textContent)");
  assert.deepEqual(await savedTitles(),[gitBase.title,live.title]);
  assert.ok(await evaluate("document.querySelector('.library-project-studies').textContent.includes('trial/三')"));
  assert.ok(await evaluate("document.querySelector('.library-project-studies').textContent.includes('2222222222')"));
  assert.deepEqual(await names('.library-earlier'),[]);
  await shot('project-studies');
  assert.ok(await press('.library-project-studies button:last-child'));
  assert.deepEqual(await names('.library-earlier'),[gitBase.title]);
  assert.ok(await press('.library-detail .library-git-earlier button'));
  assert.deepEqual(await names('.library-later'),[live.title]);
  assert.ok(await press('.library-later button'));
  assert.ok(await press('.library-earlier button'));
  assert.deepEqual(await names('.library-later'),[live.title]);
  assert.ok(await press('.library-return'));
  assert.equal(await selected(), adapter.id);
  assert.equal(await evaluate("!!document.querySelector('.library-tree .node')"),false);
  await press(branchView);
  assert.equal((await sourceRows()).length,1);
  await press('.library-head button:nth-of-type(3)');
  assert.ok(await evaluate("document.querySelector('.library-show-branches').hidden && !document.querySelector('.library-outline button')"));
  assert.equal(await selected(), adapter.id);
  assert.ok(await evaluate("document.querySelector('.library-switch').hidden && !document.querySelector('.library-project-studies')"));
  check('Project ID finds both saved studies, keeps the live recipe and excludes title-only matches');
  await evaluate("document.querySelector('#research-library').close()");
  await until(() => evaluate("!document.querySelector('#research-library')"),'previous library closed');
  await evaluate(`window.LabLibrary.open({summary:{project_id:"analysis",name:"Forecast analysis"},
    map:{models:[],edges:[],comparisons:[]}})`);
  await loadStudies([gitBase,{...analysis,project:'analysis'}]);
  await until(() => evaluate("document.querySelectorAll('.library-studies button').length===3"),'analysis snapshots');
  assert.ok(await press('.library-studies button'));
  assert.deepEqual(await savedTitles(),[analysis.title]);
  assert.ok(await evaluate("document.activeElement.matches('.library-project-studies button')"));
  assert.ok(await press('.library-project-studies button'));
  assert.deepEqual(await names('.library-earlier'),[gitBase.title]);
  assert.ok(await press('.library-return'));
  assert.deepEqual(await savedTitles(),[analysis.title]);
  check('The live analysis goes straight to its saved study choices without a model or an invented parent');
  assert.deepEqual(errors, [], 'Script errors'); assert.deepEqual(failedRequests, [], 'Failed requests');
  check('No script error, no failed request');
})().catch(async error => {
  process.exitCode = 1;
  console.error(error); if (serverErrors) console.error('Server:', serverErrors.slice(-4000));
  console.error('Script errors:', JSON.stringify(errors)); console.error('Failed requests:', JSON.stringify(failedRequests));
  try { if (evaluate) console.error('Page:', (await evaluate('document.body.innerText')).slice(0, 2000)); } catch (_) { /* the page is gone */ }
}).finally(async () => {
  try { session?.close(); } catch (_) { /* closed */ }
  for (const child of children.reverse()) await stop(child);
  if (owned) try { dropOwned(...owned); } catch (error) { console.error('Dropping the disposable schemas failed:', error.message); process.exitCode = 1; }
  try { execFileSync('chmod', ['-R', 'u+w', temporary]); } catch (_) { /* nothing was made read-only */ }
  fs.rmSync(temporary, { recursive: true, force: true });
});
