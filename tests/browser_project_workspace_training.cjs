'use strict';
// What a training script logged, drawn live in a run's drawer on the Train tab
// (docs/plans/training-and-curation/spec-t1.md sections 6 and 8, slice T1c), in a headless browser, the owner signed
// in, no GPU. Tuldok runs with --project-folder on a copy of the minimal fixture with the buildable fixture's
// definitions beside it, in a Git repository of its own, and three recipes that run a stand-in training script
// (tests/project_training_stand_in.py: a linear model fitted in plain Python, logged through tuldok_log, which the
// recipe puts on PYTHONPATH): trainer-a and trainer-b are built before Tuldok starts (sixty steps, finished in a
// moment), trainer-live waits on a file lock before running for about ten seconds.
// The latter declares GPU use just to test scheduling. All three scripts run on CPU.
//   1. trainer-a's drawer shows Training: the loss drawn, with trainer-b overlaid from "Compare with" (two lines,
//      a legend of two); the address keeps it, and a reload draws the same.
//   2. Smoothing, log scale and By time draw the chart again (another image), the block the same element; another
//      series chosen adds its chart.
//   3. Histograms drawn (strips not blank, one per tensor, weights and gradients) and samples drawn (images
//      loaded, arrays drawn, steps under them).
//   4. trainer-live, opened while it runs: its curve grows across readings (more points, a later last step) while
//      a marker on the block, its chart and its strips survives and no node of the block is added or removed
//      outside the samples strip (where new samples are appended); when it ends, all sixty lines are drawn.
//   5. With the finished run open, a return to the window touches nothing in the drawer.
//   6. Light and dark at 1440 and 390 wide: no blank chart, nothing overflowing sideways; no script error and no
//      failed request.
//   7. Choose the older of two checkpoints, reload the plan, defer, approve and check the exact parent and restoration.
//   node tests/browser_project_workspace_training.cjs [--shots <dir>]
const assert = require('node:assert/strict'), fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { spawn, execFileSync } = require('node:child_process'), { once } = require('node:events');
const { authenticatedFixture } = require('./auth_helpers.cjs'), { waitForDebugger } = require('./browser_startup.cjs'), { cdpSession } = require('./browser_cdp_session.cjs'), { qaDirectory } = require('./qa_artifacts.cjs');

const root = path.resolve(__dirname, '..');
const argv = process.argv.slice(2), option = name => { const i = argv.indexOf(name); return i >= 0 ? argv[i + 1] : null; };
assert.ok(process.env.TULDOK_DATABASE_URL, 'TULDOK_DATABASE_URL must name a disposable PostgreSQL cluster');
const venv = path.join(root, '.venv', 'bin');
if (fs.existsSync(path.join(venv, 'python'))) process.env.PATH = venv + path.delimiter + process.env.PATH;   // auth_helpers runs python3
const python = fs.existsSync(path.join(venv, 'python')) ? path.join(venv, 'python')
  : execFileSync('python3', ['-c', 'import sys; print(sys.executable)'], {encoding:'utf8'}).trim();
const WATCHED = ['summary', 'status', 'build_requests', 'environments', 'runs'];
const STEPS = 60, LIVE_STEPS = 50, LIVE_SLEEP = 0.25;

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'tuldok-training-browser-'));
const report = qaDirectory(root, 'project-workspace-training');
const shots = option('--shots') ? path.resolve(option('--shots')) : null; if (shots) fs.mkdirSync(shots, { recursive: true });
const children = [], checks = [], errors = [], failures = [];
let server, serverErrors = '', origin, auth, socket, session, send, evaluate, owned = null;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(fn, label, tries = 300) { for (let i = 0; i < tries; i++) { const value = await fn(); if (value) return value; await pause(100); } throw Error('Timed out: ' + label); }
function check(text) { checks.push(text); console.log('PASS ' + text); }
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
/** Drops the project's schema and the catalog's from the disposable database, so each run imports afresh. */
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
async function contract(name) {
  const capabilities = await (await auth.fetch(origin + '/api/agent/capabilities')).json();
  const operation = capabilities.operations.find(item => item.id === 'project.' + name), c = operation.contracts[operation.contracts.length - 1];
  return 'project.' + name + '/' + c.version + '/' + c.sha256;
}
/** An operation as the owner. */
async function api(name, body = {}) {
  const headers = { 'Content-Type': 'application/json', 'Tuldok-Operation-Contract': await contract(name) };
  const response = await auth.fetch(origin + '/api/project/' + name, { method: 'POST', headers, body: JSON.stringify(body) });
  const value = await response.json(); assert.equal(response.status, 200, name + ': ' + JSON.stringify(value)); return value;
}

// ---- The page's requests, from the browser's network ---------------------------------------------------------------------
const { projectNetwork, answered } = require('./workspace_reads.cjs');
const { calls, finished, network } = projectNetwork(true);
const asked = (name, since = 0) => finished.concat([...calls.values()]).filter(f => f.name === name && f.sent >= since);
async function settled(label) {
  await until(() => evaluate(`(() => { const a = document.getElementById('aside'), m = document.getElementById('main'); return ![...a.querySelectorAll('.note'), ...m.querySelectorAll('.note')].some(n => n.textContent === 'Reading…') && !a.querySelector('[aria-busy]') && !m.hasAttribute('aria-busy'); })()`).then(ok => ok && !calls.size), 'settled: ' + label);
  await pause(250);
}
async function frames() { await evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))'); }
async function shot(name) {
  await frames();
  const png = Buffer.from((await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false })).data, 'base64');
  fs.writeFileSync(path.join(report, name + '.png'), png); if (shots) fs.writeFileSync(path.join(shots, name + '.png'), png);
}
const byKey = key => `[data-key=${JSON.stringify(key)}]`;
async function choose(selector, value) { await evaluate(`(() => { const s = document.querySelector(${JSON.stringify(selector)}); s.focus(); s.value = ${JSON.stringify(value)}; s.dispatchEvent(new Event('change', { bubbles: true })); return true; })()`); }
async function slide(selector, value) { await evaluate(`(() => { const r = document.querySelector(${JSON.stringify(selector)}); r.focus(); r.value = ${JSON.stringify(String(value))}; r.dispatchEvent(new Event('input', { bubbles: true })); return true; })()`); }
async function click(selector) { await evaluate(`(() => { const b = document.querySelector(${JSON.stringify(selector)}); b.click(); return true; })()`); }
// What a canvas shows: a sum over its pixels that changes when the drawing does, and how many are drawn.
const PIXELS = `c => { if (!c || !c.width) return null; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let drawn = 0, sum = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3]) { drawn++; sum = (sum + (i / 4 + 1) * (d[i] * 3 + d[i + 1] * 5 + d[i + 2] * 7)) % 2147483647; } return { drawn, sum, points: Number(c.dataset.points || 0), lines: Number(c.dataset.lines || 0), last: Number(c.dataset.last || -1), times: Number(c.dataset.drawn || 0) }; }`;
const chart = series => evaluate(`(${PIXELS})(document.querySelector('#aside .trn canvas.trn-chart[data-series=${JSON.stringify(series)}]'))`);
const block = () => evaluate(`(() => { const t = document.querySelector('#aside .trn'); if (!t) return null; return { run: t.dataset.run, legend: [...t.querySelectorAll('.trn-legend li')].map(li => li.dataset.run), charts: [...t.querySelectorAll('canvas.trn-chart')].map(c => c.dataset.series), strips: [...t.querySelectorAll('canvas.trn-strip')].map(c => [c.dataset.tensor, c.dataset.kind, Number(c.dataset.drawn || 0)]), samples: [...t.querySelectorAll('.trn-sample')].map(f => Number(f.dataset.step)), at: (t.querySelector('.trn-at') || {}).textContent || '', none: (t.querySelector('.trn-none') || {}).textContent || null }; })()`);

(async () => {
  // ---- The fixture -----------------------------------------------------------------------------------------------------------
  fs.cpSync(path.join(root, 'tests', 'fixtures', 'tuldok_project', 'minimal'), path.join(temporary, 'fixture'), { recursive: true });
  const folder = path.join(temporary, 'fixture', 'project'), code = path.join(temporary, 'fixture', 'code'), buildable = path.join(root, 'tests', 'fixtures', 'tuldok_project', 'buildable');
  for (const kind of ['environments', 'datasets', 'recipes', 'benchmarks', 'charts']) for (const name of fs.readdirSync(path.join(buildable, 'project', kind))) fs.copyFileSync(path.join(buildable, 'project', kind, name), path.join(folder, kind, name));
  for (const name of fs.readdirSync(path.join(buildable, 'code'))) fs.cpSync(path.join(buildable, 'code', name), path.join(code, name), { recursive: true });
  fs.copyFileSync(path.join(root, 'tests', 'project_training_stand_in.py'), path.join(code, 'logged_train.py'));
  const recipe = (name, title, short, args) => fs.writeFileSync(path.join(folder, 'recipes', name + '.json'), JSON.stringify({ format: 'tuldok_definition_v1', kind: 'recipe', title, labels: { short }, change: 'training-policy', derived_from: 'recipes/fit-a',
    run: { command: ['python', 'logged_train.py', '--out', '{output}', ...args], environment: 'environments/test-python', resources: {gpu: name === 'trainer-live'}, env: { PYTHONPATH: root }, outputs: { weights: { path: 'weights.json', role: 'weights' } }, sources: ['logged_train.py'] } }, null, 2) + '\n');
  recipe('trainer-a', 'Stand-in trainer, rate 0.05', 'TRA', ['--steps', String(STEPS), '--lr', '0.05', '--seed', '1']);
  recipe('trainer-b', 'Stand-in trainer, rate 0.02', 'TRB', ['--steps', String(STEPS), '--lr', '0.02', '--seed', '1']);
  recipe('trainer-live', 'Stand-in trainer, slowed', 'TRL', ['--steps', String(LIVE_STEPS), '--lr', '0.05', '--seed', '2', '--sleep', String(LIVE_SLEEP)]);
  fs.writeFileSync(path.join(code, 'pilot.py'), `import json, sys, time
from pathlib import Path
from tuldok_log import Logger, OverheadTimer, PhaseSchedule, TrainingCost, WorkMeter
out = Path(sys.argv[1])
batch = int(sys.argv[2])
steps = json.loads(Path(sys.argv[3]).read_bytes())['updates']
meter = WorkMeter('training-browser', 'tokens', batch_size=batch, context_length=4, precision='fp32',
                  schedule={'checkpoint': PhaseSchedule(2, offset=1, skip_last=True, keep_last=1)},
                  measured_steps=steps, training=TrainingCost('test-v1', 'tiny', batch * 9007199254740993, 1))
with Logger(out) as log:
    for i in range(1, steps + 1):
        with meter.step() as step:
            step.compute(batch * 4)
            time.sleep(0.002)
        log.log(i, loss=1 / i)
        if meter.due('checkpoint'):
            with meter.phase('checkpoint') as saved:
                (out / 'latest.bin').write_bytes(b'm' * 600_000)
                saved.retain_total(600_000)
timer = OverheadTimer()
with timer.measure('write-model'):
    (out / 'weights.json').write_text('1')
meter.publish(overhead=timer, step_output_bytes=(out / 'training/metrics.jsonl').stat().st_size)
`);
  const pilots = [['pilot', 1, 4], ['larger', 3, 4], ['observed', 1, 10], ['repeat-a', 1, 4],
    ['repeat-b', 1, 4], ['incomplete', 1, 1]];
  for (const [name, batch, steps] of pilots) {
    fs.writeFileSync(path.join(folder, 'recipes', name + '.json'), JSON.stringify({
      format:'tuldok_definition_v1', kind:'recipe', title:'Measured ' + name,
      run:{command:['python', 'pilot.py', '{output}', String(batch), '{settings}'], settings:{updates:steps},
        environment:'environments/test-python',
        resources:{wall_hours:1/60, disk_gb:0.001, checkpoint_before_timeout_seconds:10},
        env:{PYTHONPATH:root}, outputs:{weights:{path:'weights.json', role:'weights'}}, sources:['pilot.py']}
    }));
  }
  fs.writeFileSync(path.join(code, 'restore.py'), `import json, sys
from pathlib import Path
from tuldok_log import Logger, checkpoints

out = Path(sys.argv[1])
with Logger(out) as log:
    if '--resume-from' not in sys.argv:
        log.log(4, loss=0.4)
        checkpoints.publish(out, 4, lambda f: f.write(b'4'), compatibility='drawer')
        checkpoints.publish(out, 5, lambda f: f.write(b'5'), compatibility='drawer')
        log.log(6, loss=0.25)
        sys.exit(9)
    source = sys.argv[sys.argv.index('--resume-from') + 1]
    item = checkpoints.inspect_checkpoint(source, 4)
    with checkpoints.open_checkpoint(source, 4, identity=item.identity, compatibility='drawer') as stream:
        restored = int(stream.read())
    receipt = dict(parent_run=item.run_id, restored_step=restored, parent_checkpoint=item.identity, restore_seconds=0.015, construction_seconds=0.125)
    (out / 'continuation.json').write_text(json.dumps(receipt))
    log.log(restored + 1, loss=0.2)
    (out / 'weights.json').write_text('5')
`);
  fs.writeFileSync(path.join(folder, 'recipes', 'restore.json'), JSON.stringify({
    format:'tuldok_definition_v1', kind:'recipe', title:'Continue a checkpoint',
    run:{command:['python', 'restore.py', '{output}'], environment:'environments/test-python', env:{PYTHONPATH:root},
      outputs:{weights:{path:'weights.json', role:'weights'}}, sources:['restore.py']}
  }));
  const git = ['-c', 'user.name=Tuldok Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'init.defaultBranch=main', '-C', path.join(temporary, 'fixture')];
  execFileSync('git', [...git, 'init', '-q']); execFileSync('git', [...git, 'add', '-A']); execFileSync('git', [...git, 'commit', '-q', '-m', 'The fixture.']);
  const home = path.join(temporary, 'home'), catalog = path.join(temporary, 'catalog'); fs.mkdirSync(home);
  const env = { ...process.env, CUDA_VISIBLE_DEVICES: '', TULDOK_PROJECT_HOME: home, TULDOK_SETTINGS: path.join(temporary, 'settings.json') };
  // The CPU stand-in requests the scheduling lock only. Keep host device probes out of this fixture.
  for (const name of ['TULDOK_GPU_LIMIT_MIB', 'TULDOK_GPU_RESERVE_MIB', 'TULDOK_GPU_BACKGROUND_MIB']) delete env[name];
  owned = [folder, catalog]; dropOwned(folder, catalog);
  const cli = (...args) => execFileSync(python, ['-m', 'tuldok_project', ...args], { cwd: root, env, stdio: ['ignore', 'pipe', 'pipe'] }).toString();
  cli('connect', folder, 'test-python', python);
  cli('build', folder, ...pilots.map(([name]) => 'recipes/' + name), '--yes');
  cli('build', folder, 'recipes/trainer-a', '--yes'); cli('build', folder, 'recipes/trainer-b', '--yes');
  assert.throws(() => cli('build', folder, 'recipes/restore', '--yes'));
  const parent = JSON.parse(cli('runs', folder, '--json')).find(r => r.reference === 'recipes/restore');
  assert.equal(parent.state, 'failed');
  const [checkpoint, later] = JSON.parse(cli('run', folder, parent.id, '--json')).recovery.checkpoints;
  assert.equal(checkpoint.step, 4);
  assert.equal(later.step, 5);
  assert.equal(checkpoint.logged_step_gap, 2);
  assert.equal(later.logged_step_gap, 1);
  assert.ok(Number.isFinite(checkpoint.logged_interval_seconds) && checkpoint.logged_interval_seconds >= 0);
  assert.equal(later.logged_interval_seconds, null);
  const span = Number(checkpoint.logged_interval_seconds.toPrecision(4)) + ' s';
  let output = '';
  server = launch(python, ['-u', 'app.py', '--port', '0', '--data', catalog, '--project-folder', folder], { cwd: root, env, stdio: ['ignore', 'pipe', 'pipe'] });
  server.stdout.on('data', chunk => { output += chunk; }); server.stderr.on('data', chunk => { serverErrors += chunk; });
  const port = await until(() => { if (server.exitCode !== null) throw Error('Tuldok exited: ' + serverErrors); return output.match(/127\.0\.0\.1:(\d+)/)?.[1]; }, 'Tuldok start-up', 3000);
  origin = 'http://127.0.0.1:' + port;
  auth = authenticatedFixture(); await auth.register(origin, catalog, root);
  const runs = (await api('runs')).runs, runA = runs.find(r => r.reference === 'recipes/trainer-a').id, runB = runs.find(r => r.reference === 'recipes/trainer-b').id;
  for (const id of [runA, runB]) { const o = await api('training', { run: id }); assert.equal(o.lines, STEPS, 'the stand-in logged every step'); }

  const browser = launch(findBrowser(), ['--headless', '--no-sandbox', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', '--window-size=1440,900', '--user-data-dir=' + path.join(temporary, 'browser'), 'about:blank'], { stdio: 'ignore', env: { ...process.env, XDG_CONFIG_HOME: temporary, XDG_CACHE_HOME: temporary } });
  const debugPort = await waitForDebugger(browser, path.join(temporary, 'browser', 'DevToolsActivePort'));
  const target = (await (await fetch('http://127.0.0.1:' + debugPort + '/json')).json()).find(item => item.type === 'page');
  socket = new WebSocket(target.webSocketDebuggerUrl); await once(socket, 'open');
  session = cdpSession(socket, { timeoutMs: 60000, onEvent: event => {
    network(event);
    if (event.method === 'Runtime.exceptionThrown') errors.push(event.params.exceptionDetails.exception?.description || event.params.exceptionDetails.text);
    if (event.method === 'Runtime.consoleAPICalled' && event.params.type === 'error') errors.push(event.params.args.map(a => a.value ?? a.description).join(' '));
    if (event.method === 'Log.entryAdded' && event.params.entry.level === 'error') errors.push(event.params.entry.text + ' ' + (event.params.entry.url || ''));
    if (event.method === 'Network.loadingFailed' && !event.params.canceled) failures.push({ id: event.params.requestId, error: event.params.errorText });
    if (event.method === 'Network.responseReceived' && event.params.response.status >= 400) failures.push({ url: event.params.response.url, status: event.params.response.status });
  } });
  send = session.send;
  evaluate = async expression => { const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails)); return result.result.value; };
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable'); await send('Log.enable');
  const size = async (width, height) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 600 });
  const theme = async name => { await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: name }, { name: 'prefers-reduced-motion', value: 'reduce' }] }); };
  await auth.browser(send, origin);
  /** Opens a run's drawer on the Train tab in a theme with the address's settings (a page of its own). */
  const load = async (name, run, query) => {
    await theme(name);
    await send('Page.navigate', { url: 'about:blank' });
    await until(() => evaluate("location.href === 'about:blank' && document.readyState === 'complete'"), 'blank page');
    await send('Page.navigate', { url: origin + '/?theme=' + name + (query ? '&' + query : '') + '#train/' + encodeURIComponent('run:' + run) });
    await until(() => evaluate(`document.readyState === 'complete' && !!document.getElementById('needs-btn') && !document.getElementById('needs-btn').disabled`), 'the project read', 1200);
    await until(() => evaluate(`!!document.querySelector('#aside .trn')`), 'the Training block');
    await settled('opened ' + run);
  };
  const drawnChart = (series, lines) => until(async () => { const c = await chart(series); return c && c.times > 0 && c.drawn > 100 && (!lines || c.lines === lines) ? c : null; }, 'the chart of ' + series);

  // ---- 1. trainer-a with trainer-b overlaid --------------------------------------------------------------------------------------
  await size(1440, 900); await load('light', runA);
  const one = await drawnChart('loss', 1);
  let b1 = await block();
  assert.deepEqual(b1.legend, [runA], 'one run in the legend'); assert.deepEqual(b1.charts, ['loss'], 'the loss is drawn first');
  assert.equal(one.points, STEPS, 'every logged step is a point'); assert.equal(one.last, STEPS);
  assert.match(b1.at, new RegExp('Step ' + STEPS + ' '));
  await choose(byKey('trn-with'), runB); await settled('compared');
  const two = await drawnChart('loss', 2);
  b1 = await block();
  assert.deepEqual(b1.legend, [runA, runB], 'two runs in the legend'); assert.equal(two.points, 2 * STEPS);
  const query1 = (await evaluate('location.search')).replace(/^\?/, '').split('&').filter(p => !p.startsWith('theme=')).join('&');
  assert.equal(new URLSearchParams(query1).get('trWith'), runB, 'the address keeps the run compared with');
  await load('light', runA, query1);
  const two2 = await drawnChart('loss', 2);
  assert.equal(two2.sum, two.sum, 'a reload draws the same');
  await shot('light-1440-1-overlaid');
  check('1. ' + runA.slice(0, 8) + ' drew its loss (' + one.points + ' points, last step ' + one.last + '); "Compare with" added ' + runB.slice(0, 8) + ': two lines, a legend of two; the address kept trWith and a reload drew the same image');

  // ---- 2. Smoothing, log scale, by time; another series ----------------------------------------------------------------------------
  await evaluate(`(() => { document.querySelector('#aside .trn').__mark = 1; document.querySelector('#aside canvas.trn-chart').__mark = 2; return true; })()`);
  const marks = () => evaluate(`(() => { const t = document.querySelector('#aside .trn'), c = document.querySelector('#aside canvas.trn-chart'); return [t && t.__mark, c && c.__mark]; })()`);
  const since2 = Date.now(), images = [two2.sum];
  await slide(byKey('trn-smooth'), 0.8); await frames(); images.push((await chart('loss')).sum);
  await click(byKey('trn-log')); await frames(); images.push((await chart('loss')).sum);
  await choose(byKey('trn-x'), 'time'); await frames(); images.push((await chart('loss')).sum);
  assert.equal(new Set(images).size, 4, 'each control draws another image: ' + images);
  assert.deepEqual(await marks(), [1, 2], 'the block and the chart are the same elements');
  assert.equal(asked('training_series', since2).length + asked('training', since2).length, 0, 'drawing again asks nothing');
  const q2 = new URLSearchParams(await evaluate('location.search'));
  assert.deepEqual([q2.get('trSmooth'), q2.get('trLog'), q2.get('trX')], ['0.8', '1', 'time']);
  await shot('light-1440-2-smoothed-log-time');
  await click(byKey('trn-series-val/loss')); await settled('val/loss');
  const val = await drawnChart('val/loss', 2);
  assert.deepEqual((await block()).charts, ['loss', 'val/loss']); assert.equal(val.points, 2 * STEPS / 10, 'val/loss has a point every ten steps');
  assert.equal((await marks())[0], 1, 'a series added builds the content in the same block');
  check('2. Smoothing 0.8, log scale and by time each drew another image (' + images.join(' → ') + ') with nothing asked and the block and chart the same elements; the address kept them; val/loss added its chart (' + val.points + ' points)');

  // ---- 3. Histograms and samples -----------------------------------------------------------------------------------------------------
  const intoView = sel => evaluate(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (e) e.scrollIntoView({ block: 'start' }); return !!e; })()`);
  await intoView('#aside .trn-hists');   // a strip is read when it comes on screen
  const strips = await until(async () => { const b = await block(); return b.strips.length === 2 && b.strips.every(s => s[2] > 0) ? b.strips : null; }, 'the strips drawn');
  assert.deepEqual(strips.map(s => s.slice(0, 2)), [['linear.weight', 'weights'], ['linear.bias', 'weights']]);
  const stripPixels = await evaluate(`[...document.querySelectorAll('#aside canvas.trn-strip')].map(c => (${PIXELS})(c).drawn)`);
  assert.ok(stripPixels.every(n => n > 200), 'the strips are not blank ' + stripPixels);
  const stripRows = await evaluate(`[...document.querySelectorAll('#aside canvas.trn-strip')].map(c => Number(c.dataset.rows))`);
  assert.deepEqual(stripRows, [STEPS / 5 + 1, STEPS / 5 + 1], 'one column a logged step (every five, and the first)');
  await click(byKey('trn-kind-gradients')); await settled('gradients'); await intoView('#aside .trn-hists');
  await until(async () => { const b = await block(); return b.strips.length === 2 && b.strips.every(s => s[1] === 'gradients' && s[2] > 0); }, 'the gradients drawn');
  const samples = (await block()).samples;
  assert.deepEqual(samples, [10, 20, 30, 40, 50, 60], 'the samples strip, newest last');
  const arrays = await until(() => evaluate(`(() => { const c = [...document.querySelectorAll('#aside .trn-sample canvas')]; return c.length === 6 && c.every(x => Number(x.dataset.drawn) > 0) ? c.map(x => (${PIXELS})(x).drawn) : null; })()`), 'the array samples drawn');
  assert.ok(arrays.every(n => n > 100), 'array samples not blank');
  await choose(byKey('trn-sample'), 'prediction'); await settled('prediction samples');
  const loaded = await until(() => evaluate(`(() => { const i = [...document.querySelectorAll('#aside .trn-sample img')]; return i.length === 6 && i.every(x => x.complete && x.naturalWidth === 8) ? i.length : null; })()`), 'the PNG samples loaded');
  await evaluate(`document.querySelector('#aside .trn-hists').scrollIntoView(); true`); await shot('light-1440-3-histograms-samples');
  check('3. Histograms: ' + strips.length + ' strips of ' + stripRows[0] + ' steps each, not blank (' + stripPixels + ' pixels), weights then gradients; samples: ' + arrays.length + ' arrays drawn at steps ' + samples.join(', ') + ', and ' + loaded + ' PNG images loaded');

  // ---- 4. A run drawn live -----------------------------------------------------------------------------------------------------------
  await load('light', runA, '');   // no settings: the loss alone, by step
  const holder = launch(python, ['-c', `import fcntl, sys
with open("gpu.lock", "a") as slot:
    fcntl.flock(slot, fcntl.LOCK_EX)
    print("locked", flush=True)
    sys.stdin.read()`], {cwd: home, env});
  await until(() => holder.stdout.read()?.toString().trim() === 'locked', 'the fixture holds the GPU lock');
  const asking = await api('request_build', { targets: ['recipes/trainer-live'] });
  const liveRun = await until(async () => { const r = (await api('runs')).runs.find(x => x.reference === 'recipes/trainer-live' && x.state === 'running'); return r ? r.id : null; }, 'the live run running', 300);
  // The page learns of a build asked for elsewhere on its next reading (at most fifteen seconds while idle, spec-w4 R1);
  // a return to the window makes that reading now, and from then on it reads every two seconds while the run runs.
  await evaluate(`window.dispatchEvent(new Event('focus')); true`);
  await evaluate(`location.hash = '#train/' + encodeURIComponent('run:${liveRun}'); true`);
  const waiting = () => evaluate(`document.querySelector('#aside .progress-line')?.innerText.includes('Waiting for the GPU')`);
  await until(waiting, 'the run drawer explains the GPU wait');
  assert.equal((await api('progress', {run: liveRun})).event, null);
  holder.stdin.end();
  await until(() => holder.exitCode === 0, 'the fixture releases the GPU lock');
  await until(async () => (await waiting()) === false, 'the run drawer clears the GPU wait');
  check('GPU wait was visible without a trainer event and cleared on release');
  // From its tenth step it has logged every name it will (val/loss, the samples): from then on a reading adds nothing but points and samples.
  await until(async () => { const b = await block(); return b && b.samples.length && (await evaluate(`!!document.querySelector('#aside [data-series="val/loss"]')`)); }, 'the live run\'s names', 300);
  // From its tenth step it has logged every name it will (val/loss, the samples): from then on a reading adds nothing but points and samples.
  await until(async () => { const b = await block(); return b && b.samples.length > 0 && await evaluate(`!!document.querySelector('#aside [data-series="val/loss"]')`); }, 'the live run\'s names', 300);
  const first = await until(async () => { const c = await chart('loss'); return c && c.points >= 3 ? c : null; }, 'the live run\'s first points', 300);
  await evaluate(`window.__trn = (() => { const t = document.querySelector('#aside .trn'); t.__mark = 'live'; t.querySelector('canvas.trn-chart').__mark = 'chart'; for (const c of t.querySelectorAll('canvas.trn-strip')) c.__mark = 'strip';
    const counts = { added: 0, removed: 0, what: [] }; new MutationObserver(list => { for (const r of list) { if (r.target.closest && r.target.closest('.trn-samples')) continue; if (r.type === 'childList' && (r.addedNodes.length || r.removedNodes.length)) { counts.added += r.addedNodes.length; counts.removed += r.removedNodes.length; if (counts.what.length < 6) counts.what.push(r.target.className); } } }).observe(t, { childList: true, subtree: true });
    return { counts, still: () => { const now = document.querySelector('#aside .trn'); return !!now && now.__mark === 'live' && now.querySelector('canvas.trn-chart').__mark === 'chart' && [...now.querySelectorAll('canvas.trn-strip')].every(c => c.__mark === 'strip'); } }; })(); true`);
  const seenPoints = [first.points], seenLast = [first.last];
  for (let i = 0; i < 3; i++) {
    const before = seenPoints[seenPoints.length - 1];
    const c = await until(async () => { const x = await chart('loss'); return x && x.points > before ? x : null; }, 'the curve grows (' + i + ')', 100);
    seenPoints.push(c.points); seenLast.push(c.last);
    const kept = await evaluate('window.__trn.still()'); assert.ok(kept, 'the block, its chart and its strips are the same elements after a reading');
  }
  const counts4 = await evaluate('window.__trn.counts');
  assert.deepEqual([counts4.added, counts4.removed], [0, 0], 'no node of the block added or removed by the readings: ' + JSON.stringify(counts4));
  const growing = await block();
  assert.match(growing.at, /s\/step since step/);
  const estimate = await evaluate(`(() => {
    const line = document.querySelector('#aside .trn-forecast');
    return line && line.getBoundingClientRect().height && line.getBoundingClientRect().bottom <= innerHeight
      ? line.textContent : '';
  })()`);
  assert.match(estimate, /From step \d+ to step 50 .* at recent pace/);
  if (seenLast.at(-1) > 25) assert.match(estimate, /at average pace/);
  const grownSamples = growing.samples;
  await shot('light-1440-4-live');
  const ended = await until(async () => { const r = (await api('runs')).runs.find(x => x.id === liveRun); return r.state !== 'running' ? r.state : null; }, 'the live run ends', 400);
  assert.equal(ended, 'succeeded');
  const last4 = await until(async () => { const c = await chart('loss'); const b = await block(); return c && c.points === LIVE_STEPS && !/read live/.test(b.at) ? c : null; }, 'all its lines drawn once it ended', 300);
  assert.equal(last4.last, LIVE_STEPS);
  assert.match((await block()).at, /s\/step since step 26/);
  assert.equal(await evaluate("!!document.querySelector('#aside .trn-forecast:not([hidden])')"), false);
  assert.equal(asking.state, 'queued');
  check('4. ' + liveRun.slice(0, 8) + ' opened while running: points ' + seenPoints.join(' → ') + ', last step ' + seenLast.join(' → ') + ' across readings, the block, its chart and strips the same elements, no node added or removed outside the samples strip (samples now ' + grownSamples.join(', ') + '); ended ' + ended + ' with all ' + last4.points + ' points drawn');

  // ---- 5. A return to the window touches nothing -------------------------------------------------------------------------------------
  await settled('after the live run');
  await pause(500);
  await evaluate(`window.__quiet = { n: 0, what: [] }; new MutationObserver(list => { for (const r of list) { window.__quiet.n++; if (window.__quiet.what.length < 6) window.__quiet.what.push(r.type + ' ' + (r.target.className || r.target.nodeName)); } }).observe(document.getElementById('aside'), { childList: true, subtree: true, characterData: true, attributes: true }); true`);
  const since5 = Date.now();
  await evaluate(`window.dispatchEvent(new Event('focus')); true`);
  await until(() => answered(finished, since5, WATCHED), 'the reading on focus');
  await settled('focus'); await pause(700);
  const quiet = await evaluate('window.__quiet');
  assert.equal(quiet.n, 0, 'a return to the window touches nothing in the drawer: ' + JSON.stringify(quiet));
  assert.equal(asked('training', since5).length + asked('training_series', since5).length, 0, 'and asks nothing of the training');
  check('5. With the finished run open, a return to the window read the project and touched nothing in the drawer, nothing of its training asked');

  // ---- 6. Light and dark, 1440 and 390 wide --------------------------------------------------------------------------------------------
  const seen6 = [];
  for (const [w, hgt] of [[1440, 900], [390, 844]]) for (const name of ['light', 'dark']) {
    const tag = name + '-' + w;
    await size(w, hgt); await load(name, runA, 'trWith=' + runB + '&trSeries=loss,grad_norm');
    await drawnChart('loss', 2); await drawnChart('grad_norm', 2);
    const r = await evaluate(`(() => { const a = document.getElementById('aside'), t = a.querySelector('.trn'); const cv = [...t.querySelectorAll('canvas.trn-chart')].map(c => (${PIXELS})(c).drawn); const wide = [...t.querySelectorAll('*')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.right > a.getBoundingClientRect().right + 1 && !e.closest('.trn-samples'); }).map(e => e.tagName + '.' + e.className).slice(0, 4); return { cv, page: document.documentElement.scrollWidth - innerWidth, aside: a.scrollWidth - a.clientWidth, wide }; })()`);
    assert.ok(r.cv.every(n => n > 100), tag + ': no blank chart ' + JSON.stringify(r.cv));
    assert.ok(r.page <= 0 && r.aside <= 1 && !r.wide.length, tag + ': nothing overflows sideways ' + JSON.stringify(r));
    await shot(tag + '-6-training');
    seen6.push(tag);
  }
  await size(1440, 900);
  check('6. Two charts of two runs drawn and nothing overflowing sideways: ' + seen6.join(', ') + (shots ? '; screenshots in ' + shots : ''));

  const control = text => `[...document.querySelectorAll('#aside button')].find(b => b.textContent === ${JSON.stringify(text)})`;
  const readAside = () => evaluate("document.querySelector('#aside').innerText");
  const fits = async () => assert.ok(await evaluate("document.querySelector('#aside').scrollWidth <= document.querySelector('#aside').clientWidth + 1"));
  const [pilot, larger, observed, repeatA, repeatB, incomplete] =
    pilots.map(([name]) => runs.find(r => r.reference === 'recipes/' + name).id);
  const cliForecast = JSON.parse(cli('budget', folder, pilot, larger, '--hours', '2', '--units', '65', '--json'));
  const initialRuns = (await api('runs')).runs.map(r => r.id);
  const cards = () => evaluate("Array.from(document.querySelectorAll('.budget-card'), e => e.dataset.pilot)");
  const showForecast = count => until(async () => (await cards()).length === count, 'budget comparison', 120);
  const update = async count => { await click(byKey('budget-calculate')); await showForecast(count); };
  for (const width of [390, 1440]) {
    await size(width, 900);
    await load(width === 390 ? 'dark' : 'light', pilot);
    await evaluate("location.hash = '#train'");
    const failure = byKey('todo:recipes/restore:failure');
    await until(() => evaluate(`!!document.querySelector('.planned ${failure}')?.offsetWidth`), 'the failed first build');
    await settled('first failure');
    const count = await evaluate("document.querySelector('.planned + .sect .sum').textContent");
    assert.equal(count, '5 of 15 models · 5 in Planned');
    assert.doesNotMatch(await evaluate('document.body.innerText'), /No model is out of date or failed/);
    await evaluate(`document.querySelector('${failure}').closest('li').scrollIntoView({block:'center'})`);
    assert.ok(await evaluate(`document.querySelector('${failure}').closest('li').scrollWidth <= document.querySelector('.planned').clientWidth + 1`));
    await shot('first-failure-' + width);
    await click(failure);
    await until(() => evaluate(`document.querySelector('#aside .kicker')?.textContent.includes('${parent.id}') && !!document.querySelector('[data-key="continuation-step"]')`), 'the failed attempt and its checkpoints');
    await load(width === 390 ? 'dark' : 'light', pilot);
    await click(byKey('budget-open')); await showForecast(1);
    assert.deepEqual(await cards(), [pilot]);
    assert.match(await evaluate("document.querySelector('.budget-card').innerText"), /Outside training .*write-model .*unassigned /);
    assert.match(await readAside(), /Requested time exceeds the pilot wall limit/);
    await choose(byKey('budget-mode'), 'flops');
    await slide(byKey('budget-flops'), String(9007199254740993n * 12n));
    await update(1);
    assert.ok((await readAside()).includes('Estimated matched capacity · ' + String(9007199254740993n * 4n)));
    assert.match(await readAside(), /Matched plan · 3 timed steps · 12 tokens/);
    await fits();
    await intoView('.budget-results');
    await shot('matched-capacity-' + width);
    await click(byKey('budget-smaller'));
    await showForecast(1);
    assert.equal(await evaluate(`document.querySelector('${byKey('budget-flops')}').value`), String(9007199254740993n * 4n));
    assert.doesNotMatch(await readAside(), /Review smaller plan|Rotation may exceed/);
    assert.match(await readAside(), /3 timed updates · 4 including warmup/);
    await fits();
    await choose(byKey('budget-mode'), 'units');
    await slide(byKey('budget-hours'), 2);
    await slide(byKey('budget-units'), 65);
    await slide(byKey('budget-intervals'), '4, 20');
    await update(1);
    const intervals = await readAside();
    assert.match(intervals, /Every 2 updates · pilot/);
    assert.match(intervals, /Up to 4 updates to repeat · 4 saves/);
    assert.match(intervals, /Up to 18 updates to repeat · 0 saves/);
    const alternatives = await evaluate("Array.from(document.querySelectorAll('.budget-interval'), e => e.innerText)");
    assert.equal(alternatives.length, 3);
    for (const [index, units] of [12, 28, 156].entries()) {
      assert.ok(alternatives[index].includes(units + ' tokens · limited by pilot disk limit'), alternatives[index]);
      assert.ok(alternatives[index].includes(index === 2 ? 'Target fits estimated limits' : 'Target exceeds pilot disk limit'));
    }
    await fits();
    assert.doesNotMatch(alternatives[0], /No periodic save/);
    assert.match(alternatives[2], /No periodic save before the target/);
    await intoView('.budget-interval');
    await shot('checkpoint-intervals-' + width);
    await choose(byKey('budget-candidate'), larger);
    await click(byKey('budget-add'));
    assert.deepEqual(await cards(), []);
    await update(2);
    assert.deepEqual(await cards(), [pilot, larger]);
    const projected = await readAside();
    assert.match(projected, /65 tokens · 2 h/);
    assert.match(projected, /Checkpoint request at 50 s/);
    assert.match(cli('budget', folder, pilot, '--hours', '2', '--units', '65'), /Checkpoint stop requested at 50 s/);
    assert.match(projected, /68 tokens/);
    assert.match(projected, /72 tokens/);
    assert.match(projected, /Growing output .* across 4 measured steps/);
    assert.match(projected, /Rotation reserve for checkpoint/);
    assert.match(projected, /Rotation may exceed the pilot disk limit/);
    assert.match(projected, /3 timed steps · 12 tokens · limited by pilot disk limit/);
    assert.match(projected, /3 timed steps · 36 tokens · limited by pilot disk limit/);
    assert.doesNotMatch(projected, /Scheduled output alone exceeds/);
    assert.ok(projected.includes('checkpoint × 8 (1 kept)') && projected.includes('checkpoint × 3 (1 kept)'));
    assert.ok(projected.includes('offset 1 · skip final step · keep last 1'));
    for (const item of cliForecast.runs) {
      const bytes = item.schedule.target_output_bytes;
      assert.equal(item.schedule.target_rotation.output_bytes, bytes + 600000);
      assert.ok(await evaluate(`!!document.querySelector('.budget-card[data-pilot="${item.run}"] [title="${bytes+600000} bytes with rotation"]')`));
      assert.ok(await evaluate(`!!document.querySelector('.budget-card[data-pilot="${item.run}"] [title="${bytes} bytes"]')`));
    }
    const downloadPath = path.join(temporary, 'forecasts-' + width);
    fs.mkdirSync(downloadPath);
    await send('Browser.setDownloadBehavior', {behavior:'allow', downloadPath});
    await click(byKey('budget-save'));
    const file = path.join(downloadPath, 'forecast-' + pilot + '.json');
    await until(() => fs.existsSync(file), 'the saved forecast');
    assert.deepEqual(JSON.parse(fs.readFileSync(file, 'utf8')), cliForecast);
    await fits();
    await slide(byKey('budget-units'), 1000000);
    await update(2);
    const conflict = await readAside();
    assert.match(conflict, /Within requested hours/);
    assert.match(conflict, /Pilot wall limit 60 s/);
    assert.match(conflict, /Target exceeds the work expected before the checkpoint request/);
    assert.match(conflict, /Target exceeds the pilot wall limit/);
    assert.match(conflict, /Scheduled output alone exceeds the pilot disk limit/);
    await fits();
    await intoView('.budget-results');
    await shot('budget-' + width);
    await choose(byKey('budget-mode'), 'flops');
    const common = 9007199254740993n * 12n;
    await slide(byKey('budget-flops'), String(common + 1n));
    await update(2);
    assert.ok((await readAside()).includes(String(common) + ' FLOPs per run'));
    assert.ok((await readAside()).includes('1 FLOP unused'));
    assert.match(await readAside(), /No equal total fits the estimated limits/);
    assert.match(await readAside(), /Smallest equal run · 5 timed steps/);
    assert.ok((await readAside()).includes(String(9007199254740993n * 6n) + ' FLOPs per run are needed'));
    assert.doesNotMatch(await readAside(), /Matched plan ·/);
    await fits();
    await choose(byKey('budget-mode'), 'actual');
    await choose(byKey('budget-candidate'), 'manual');
    await slide(byKey('budget-id'), observed);
    await update(1);
    assert.ok((await readAside()).includes('Observed ') && (await readAside()).includes(observed));
    const sections = await evaluate("document.querySelector('.budget-results').innerText");
    assert.equal((sections.match(/Outside training .*write-model .*unassigned /g) || []).length, 2);
    await evaluate(`Array.from(document.querySelectorAll('.budget-results span'))
      .find(e => e.textContent.startsWith('Outside training ')).scrollIntoView({block:'start'})`);
    await shot('budget-overhead-' + width);
    assert.match(await readAside(), /Measured window .*Outside window /);
    assert.match(await readAside(), /% of observed time/);
    await fits();
    const breakdown = byKey('budget-breakdown');
    await click(breakdown + ' summary');
    const details = await readAside();
    for (const label of ['Compute', 'Data wait', 'Other inside window', 'Phase checkpoint']) {
      assert.ok(details.includes(label + ' · '), details);
    }
    assert.doesNotMatch(details, /NaN|undefined/);
    await fits();
    await intoView(breakdown);
    await shot('budget-breakdown-' + width);
    // An earlier service can return only the total error.
    await evaluate(`(() => {
      const p = window.TuldokProject, call = p.call;
      p.call = async (name, args) => {
        if (name !== 'training_budget') return call(name, args);
        p.call = call;
        const result = await call(name, args);
        const actual = result.forecast.actual;
        delete actual.window_breakdown;
        delete actual.time_error_fraction;
        delete actual.window_error_seconds;
        delete actual.outside_error_seconds;
        return result;
      };
      return true;
    })()`);
    await slide(byKey('budget-hours'), 3);
    await update(1);
    assert.ok((await readAside()).includes(observed));
    assert.doesNotMatch(await readAside(), /Where the time estimate differed|Outside window|% of observed time|NaN/);
    await evaluate(`(() => {
      const p = window.TuldokProject, call = p.call;
      p.call = (name, args) => {
        if (name !== 'training_budget') return call(name, args);
        p.call = call;
        const response = call(name, args);
        return new Promise(resolve => { window.finishBudget = async () => resolve(await response); });
      };
      return true;
    })()`);
    await click(byKey('budget-calculate'));
    await slide(byKey('budget-hours'), 0);
    await evaluate('window.finishBudget().then(() => true)');
    await frames();
    assert.deepEqual(await cards(), [], 'A late response cannot restore a stale estimate.');
    assert.ok(!await evaluate('!!document.querySelector(\'[data-key="budget-save"]\')'));
    await click(byKey('budget-calculate'));
    assert.deepEqual(await cards(), []);
    assert.match(await readAside(), /one second to 8760 hours/);
  }
  await load('light', pilot);
  await click(byKey('budget-open')); await showForecast(1);
  await choose(byKey('budget-mode'), 'units');
  await click(byKey('budget-repeats'));
  await slide(byKey('budget-step-setting'), 'updates');
  await slide(byKey('budget-units'), 40);
  await click(byKey('budget-calculate'));
  assert.match(await readAside(), /at least two matching pilots/);
  for (const id of [repeatA, repeatB]) {
    await choose(byKey('budget-candidate'), id);
    await click(byKey('budget-add'));
  }
  await update(3);
  assert.match(await readAside(), /Median .* · Range .* to /);
  assert.match(await readAside(), /3 of 3 estimates within requested hours/);
  assert.match(await readAside(), /Verified measured step setting updates/);
  await choose(byKey('budget-mode'), 'actual');
  await choose(byKey('budget-candidate'), observed);
  await update(3);
  assert.match(await readAside(), /Predicted minus observed output/);
  assert.match(await readAside(), /Verified measured step setting updates/);
  await intoView('.budget-results');
  await shot('budget-recipe-length');
  assert.match(await readAside(), /Measured window .*Outside window /);
  await load('light', incomplete);
  await click(byKey('budget-open')); await showForecast(1);
  await choose(byKey('budget-mode'), 'units');
  await slide(byKey('budget-units'), 40);
  await update(1);
  assert.match(await readAside(), /Time fit unknown/);
  assert.match(await readAside(), /Extend the pilot to measure checkpoint/);
  assert.deepEqual((await api('runs')).runs.map(r => r.id), initialRuns);
  check('Compared scheduled pilots, exact FLOPs and an observed run at both widths without starting a job');
  const planReady = () => until(() => evaluate('!!' + control('Save for approval')), 'a committed continuation plan', 100);
  await size(390, 844); await load('light', parent.id);
  const picker = byKey('continuation-step');
  assert.equal(await evaluate(`document.querySelector('${picker}')?.value`), '');
  assert.ok(await evaluate(control('Review continuation') + '.disabled'));
  assert.ok(await evaluate(control('Review with original code') + '.disabled'));
  await choose(picker, checkpoint.identity);
  assert.ok((await readAside()).includes(checkpoint.identity));
  assert.ok((await readAside()).includes('Logged interval ' + span));
  await choose(picker, later.identity);
  assert.ok((await readAside()).includes('Logged interval unknown.'));
  await choose(picker, checkpoint.identity);
  assert.match(await readAside(), /2 steps behind the last logged step \(6\)/);
  const stateFile = path.join((await api('run', {run:parent.id})).directory, 'output', 'checkpoints-v1', 'step-5', 'state');
  const beforeCheck = fs.readFileSync(stateFile);
  assert.equal(beforeCheck.toString(), '5');
  const checkFiles = () => click(byKey('check-checkpoints'));
  const options = () => evaluate(`Array.from(document.querySelector('${picker}').options, o => o.value)`);
  const checkedStep = state => until(async () => (await readAside()).includes('Step 5 · ' + state),
                                     'checked step 5 ' + state, 100);
  // A wrong byte keeps the manifest and length intact. Never preselect the surviving step.
  fs.writeFileSync(stateFile, 'x');
  try {
    await checkFiles();
    await checkedStep('invalid');
    assert.deepEqual(await options(), ['', checkpoint.identity]);
    assert.equal(await evaluate(`document.querySelector('${picker}').value`), '');
    assert.ok(await evaluate(control('Review continuation') + '.disabled'));
    await fits();
    await shot('checkpoint-invalid-390');
    await choose(picker, checkpoint.identity);
    assert.match(await readAside(), /2 steps behind the last logged step/);
  } finally { fs.writeFileSync(stateFile, beforeCheck); }
  const receipt = path.join(path.dirname(stateFile), later.identity + '.json');
  const savedReceipt = fs.readFileSync(receipt);
  fs.writeFileSync(receipt, '{}');
  try {
    await load('dark', parent.id);
    await until(async () => (await readAside()).includes('Checkpoint list invalid'), 'bad receipt');
    assert.equal(await evaluate(`!!document.querySelector('${picker}')`), false);
    await checkFiles();
    await checkedStep('invalid');
    assert.deepEqual(await options(), ['', checkpoint.identity]);
  } finally { fs.writeFileSync(receipt, savedReceipt); }
  const stray = path.join(path.dirname(path.dirname(stateFile)), 'unrecognized');
  assert.deepEqual(errors, []);
  assert.deepEqual(failures, []);
  fs.mkdirSync(stray);
  try {
    await checkFiles();
    await until(async () => (await readAside()).includes('Could not check checkpoint files'), 'failed check');
    assert.equal(await evaluate(`!!document.querySelector('${picker}')`), false);
    const url = origin + '/api/project/run';
    assert.deepEqual(failures, [{url, status:409}]);
    failures.pop();
    if (errors.length) {
      assert.deepEqual(errors, ['Failed to load resource: the server responded with a status of 409 (Conflict) ' + url]);
      errors.pop();
    }
  } finally { fs.rmdirSync(stray); }
  await checkFiles();
  await checkedStep('verified');
  assert.deepEqual(await options(), ['', checkpoint.identity, later.identity]);
  assert.ok(await evaluate(control('Review continuation') + '.disabled'));
  assert.deepEqual((await api('runs')).runs.map(r => r.id), initialRuns);
  check('Checkpoint checks excluded the damaged state, cleared stale choices and recovered without running a job');
  await choose(picker, checkpoint.identity);
  await fits();
  await evaluate(control('Review continuation') + '.click(); true');
  await planReady();
  assert.ok(!(await readAside()).includes('Original trainer commit'));
  fs.writeFileSync(path.join(code, 'restore.py'), 'raise Exception("another experiment")\n');
  execFileSync('git', [...git, 'add', 'code/restore.py']);
  await load('light', parent.id);
  await choose(picker, checkpoint.identity);
  await evaluate(control('Review with original code') + '.click(); true');
  await planReady();
  await send('Page.reload', {ignoreCache:true});
  await until(() => evaluate("document.readyState === 'complete' && !!document.getElementById('needs-btn') && !document.getElementById('needs-btn').disabled"), 'the reloaded plan');
  await planReady();
  const review = await readAside();
  assert.ok(review.includes('Continue from step 4') && review.includes(parent.id) && review.includes(checkpoint.identity));
  assert.ok(review.includes('Original trainer commit ' + parent.commit));
  assert.ok(review.includes('Logged interval '));
  assert.ok(review.includes('2 steps behind the last logged step (6)'));
  assert.ok(!review.includes(later.identity) && !review.includes('Run from the code as it is on disk'));
  await fits();
  assert.deepEqual((await api('build_requests')).requests.map(r => r.id), [asking.id]);
  await evaluate(control('Save for approval') + '.click(); true');
  await until(() => evaluate('!!' + control('Approve')), 'a pending request', 100);
  const [pending] = (await api('build_requests', {state:'awaiting-approval'})).requests;
  assert.equal(pending.state, 'awaiting-approval');
  assert.deepEqual(pending.continuation, {run:parent.id,step:4,identity:checkpoint.identity,parent_commit:parent.commit});
  assert.ok((await readAside()).includes(parent.commit));
  assert.ok((await readAside()).includes(checkpoint.identity));
  assert.equal((await api('runs')).runs.filter(r => r.reference === 'recipes/restore').length, 1);
  await fits();
  await evaluate(control('Approve') + '.click(); true');
  const restored = await until(async () => (await api('runs')).runs.find(r =>
    r.reference === 'recipes/restore' && r.state === 'succeeded'), 'a continued recipe', 100);
  assert.equal(fs.readFileSync(path.join(code, 'restore.py'), 'utf8'), 'raise Exception("another experiment")\n');
  check('7. Reviewed the older save with original code, reloaded, deferred and approved with a staged edit intact');
  for (const width of [1440, 390]) {
    await size(width, 900); await load('light', restored.id);
    const reading = await evaluate(`document.querySelector('#aside').innerText`);
    assert.ok(reading.includes(parent.id) && reading.includes(checkpoint.identity));
    assert.ok(reading.includes('Original trainer commit ' + parent.commit));
    assert.match(reading, /Trainer confirmed restoration/);
    assert.match(reading, /Logged step gap 2/);
    assert.ok(reading.includes('Parent logged interval ' + span));
    assert.match(reading, /Trainer-reported restore 0.015 s/);
    assert.match(reading, /Trainer-reported construction 0.125 s/);
    assert.match(reading, /First log seen past checkpoint · step 5 at [\d.]+ s from staging/);
    assert.match(reading, /First metric past checkpoint · step 5 at [0-9.e+-]+ s on trainer log clock/);
    assert.match(reading, /First metric past parent · unknown/);
    assert.ok(reading.includes('from staging (launcher sample)'));
    assert.ok(await evaluate(`(() => {
      const report = document.querySelector('#aside .restoration-report');
      report.scrollIntoView({block:'center'});
      return report.scrollHeight <= report.clientHeight + 1 && report.scrollWidth <= report.clientWidth + 1;
    })()`), 'the full recovery report fits without a nested scroll area');
    await shot('recovery-clocks-' + width);
    assert.match(reading, /First log seen past parent · unknown/);
    assert.ok(await evaluate(`document.querySelector('#aside').scrollWidth <= document.querySelector('#aside').clientWidth + 1`));
    await evaluate(`[...document.querySelectorAll('#aside button')].find(b => b.textContent === 'Inspect parent run').click(); true`);
    await until(() => evaluate(`document.querySelector('#aside .kicker')?.textContent.includes('${parent.id}')`), 'the interrupted parent run');
  }
  check('8. Confirmed restoration and its exact parent opened at desktop and phone widths');

  // Reuse this recipe after the earlier staged-edit check. The trainer waits for the test
  // to release each boundary so registration, pending, and verified cannot race the UI.
  const initial = execFileSync('git', [...git, 'show', 'HEAD:code/restore.py'], {encoding:'utf8'});
  const resumed = initial.slice(initial.indexOf('    source = '));
  assert.ok(resumed.startsWith('    source = '));
  fs.writeFileSync(path.join(code, 'restore.py'), `import json, sys, time
from pathlib import Path
from tuldok_log import Logger, checkpoints
from tuldok_log.checkpoint_stop import CheckpointStop

out = Path(sys.argv[1])
deadline = time.monotonic() + 90
def wait_for(name):
    while not (out.parent / name).exists():
        if time.monotonic() > deadline:
            raise TimeoutError(name)
        time.sleep(0.05)

with Logger(out) as log:
    if '--resume-from' not in sys.argv:
        log.log(3, loss=0.5)
        wait_for('register')
        with CheckpointStop() as stop:
            wait_for('release')
            assert stop.requested()
            log.log(4, loss=0.4)
            stop.finish(checkpoints.publish(out, 4, lambda f: f.write(b'4'), compatibility='drawer'))
${resumed}`);
  execFileSync('git', [...git, 'add', 'code/restore.py']);
  execFileSync('git', [...git, 'commit', '-q', '-m', 'Register for a checkpoint stop']);
  const saving = await api('request_build', {targets:['recipes/restore']});
  const liveSave = await until(async () => (await api('build_request', {request:saving.id})).runs.find(r =>
    r.reference === 'recipes/restore' && r.state === 'running'), 'the participating trainer', 300);
  const savingRun = await api('run', {run:liveSave.id});
  const key = 'run:' + liveSave.id + ':checkpoint';
  await size(1440, 900); await load('light', liveSave.id);
  const visible = label => evaluate('!!' + control(label));
  assert.equal(await visible('Save checkpoint and stop'), false);
  fs.writeFileSync(path.join(savingRun.directory, 'register'), '');
  await until(() => visible('Save checkpoint and stop'), 'live registration', 200);
  await fits(); await shot('checkpoint-ready-1440');
  await size(390, 900); await load('dark', liveSave.id);
  await click(byKey(key));
  assert.match(await readAside(), /next safe step/);
  assert.equal((await api('progress', {run:liveSave.id})).run.checkpoint_stop, 'ready');
  await fits(); await shot('checkpoint-confirm-390');
  await click(byKey(key + ':confirm'));
  const requested = () => until(async () => (await readAside()).includes('Checkpoint requested.'), 'pending stop', 200);
  await requested();
  await load('dark', liveSave.id); await requested();
  assert.equal(await visible('Save checkpoint and stop'), false);
  assert.equal(await visible('Cancel run'), true);
  assert.equal(fs.existsSync(path.join(savingRun.directory, 'cancel')), false);
  await fits(); await shot('checkpoint-pending-390');
  fs.writeFileSync(path.join(savingRun.directory, 'release'), '');
  await until(async () => (await readAside()).includes('Verified the requested checkpoint at step 4.'), 'verified save', 300);
  const stopped = await api('run', {run:liveSave.id});
  assert.equal(stopped.state, 'cancelled');
  assert.equal(stopped.product, null);
  const [saved] = (await api('training', {run:liveSave.id})).recovery.checkpoints;
  assert.equal(saved.step, 4);
  assert.equal(saved.logged_step_gap, 0);
  await choose(picker, saved.identity);
  await evaluate(control('Review continuation') + '.click(); true');
  await planReady();
  assert.ok((await readAside()).includes(saved.identity));
  await evaluate(control('Save for approval') + '.click(); true');
  await until(() => evaluate('!!' + control('Approve')), 'approval of saved step', 120);
  await evaluate(control('Approve') + '.click(); true');
  const continued = await until(async () => (await api('runs')).runs.find(r =>
    r.reference === 'recipes/restore' && r.id !== restored.id && r.state === 'succeeded'), 'restoration after a checkpoint stop', 300);
  await load('light', continued.id);
  const confirmation = await readAside();
  assert.ok(confirmation.includes(liveSave.id) && confirmation.includes(saved.identity));
  assert.match(confirmation, /Trainer confirmed restoration/);
  assert.match(confirmation, /First log seen past checkpoint · step 5/);
  assert.match(confirmation, /First metric past parent · step 5 at [0-9.e+-]+ s on trainer log clock/);
  await fits();
  check('9. Requested a stop after live registration, reloaded while pending and continued the verified step with no logged gap');

  assert.deepEqual(errors, [], 'Script errors');
  assert.deepEqual(failures, [], 'Failed requests');
  check('No script errors or unexpected request failures');
  fs.writeFileSync(path.join(report, 'receipt.json'), JSON.stringify({ status: 'pass', folder, checks }, null, 2) + '\n');
  console.log('Receipt in ' + report);
})().catch(async error => {
  process.exitCode = 1;
  console.error('Outstanding operations', [...calls.values()].map(c => c.name));
  console.error(error); if (serverErrors) console.error('Server:', serverErrors.slice(-4000));
  console.error('Script errors:', JSON.stringify(errors)); console.error('Failed requests:', JSON.stringify(failures));
  try { if (evaluate) { await shot('failure'); console.error('Drawer:', (await evaluate('document.getElementById("aside").innerText')).slice(0, 2500)); } } catch (_) { /* the page is gone */ }
  fs.writeFileSync(path.join(report, 'failure.json'), JSON.stringify({ status: 'failed', error: String(error && error.stack || error), checks, errors, failures }, null, 2) + '\n');
}).finally(async () => {
  try { session?.close(); } catch (_) { /* closed */ }
  for (const child of children.reverse()) await stop(child);
  if (owned) try { dropOwned(...owned); } catch (error) { console.error('Dropping the disposable schemas failed:', error.message); process.exitCode = 1; }
  try { execFileSync('chmod', ['-R', 'u+w', temporary]); } catch (_) { /* nothing was made read-only */ }
  fs.rmSync(temporary, { recursive: true, force: true });
});
