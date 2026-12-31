'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const { projectCall, answered, projectNetwork } = require('./workspace_reads.cjs');

function fixture() {
  const calls = [];
  const state = { revision: 1, refuse: null, run: 'running', request: 'running', edits: 0 };
  async function fetch(url, options) {
    if (url === '/api/agent/capabilities') {
      const operations = ['workspace_refresh', 'summary', 'map', 'definitions', 'status', 'environments', 'runs', 'build_requests']
        .map(name => ({ id: 'project.' + name, contracts: [{ version: 1, sha256: name }] }));
      return { ok: true, json: async () => ({ operations }) };
    }
    const name = url.split('/').pop();
    const body = JSON.parse(options.body);
    calls.push([name, body]);
    if (state.refuse === name) return { ok: false, status: 409, json: async () => ({ error: 'Changed' }) };
    const revision = state.revision;
    const key = n => String(n).padStart(64, '0');
    function views(screen, known) {
      const summary = { revision, view_key: key(revision) };
      if (known === summary.view_key) return { summary };
      const map = { models: state.models || [], groups: [], edges: [], comparisons: [], revision, plotted: state.edits };
      return { summary, map, ...(screen === 'overview' ? { definitions: { definitions: [{revision}] } } : {}) };
    }
    if (name === 'runs' && body.reference) {
      return {ok: true, json: async () => ({runs: [{state: state.run}]})};
    }
    if (name === 'summary') {
      const {summary, map, definitions} = views(body.workspace);
      return {ok: true, json: async () => ({ ...summary, map, definitions: definitions?.definitions })};
    }
    if (name === 'workspace_refresh') {
      const activity_key = key(state.run === 'running' && state.request === 'running' ? 1 : 2);
      if (body.mode === 'activity' && body.known_activity === activity_key) {
        return {ok: true, json: async () => ({inspected: false, activity_key, reads: {}})};
      }
      const inspected = body.mode !== 'sources';
      if (state.refuse === 'status' || (inspected && state.refuse === 'summary')) {
        return {ok: false, status: 409, json: async () => ({ error: 'Changed' })};
      }
      const sources_key = key(Number(activity_key) + state.edits * 10 + (state.csv || 0));
      const reads = {
        runs: {runs: [{id: 'one', state: state.run}]},
        build_requests: {requests: [{id: 'two', state: state.request}]},
        environments: {environments: []}, status: {edits: state.edits},
        ...(inspected ? views(body.workspace, body.known_sources === sources_key && body.known_view) : {})
      };
      if (state.missing) delete reads[state.missing];
      return {ok: true, json: async () => ({inspected, reads, activity_key, sources_key})};
    }
    assert.fail('Redundant read of ' + name);
  }
  const window = { TuldokAuth: { fetch } };
  const file = path.join(__dirname, '../static/project-workspace/adapter.js');
  vm.runInNewContext(fs.readFileSync(file, 'utf8'), { window });
  return { P: window.TuldokProject, calls, state };
}

test('Opening and refresh share a read and preserve identity when unchanged', async () => {
  for (const screen of ['overview', 'train']) {
    const { P, calls } = fixture();
    const original = await P.opening(screen);
    await Promise.all(['status', 'environments', 'build_requests', 'runs'].map(name => P.read(name)));
    assert.equal((await P.poll(screen)).changed.length, 0);
    assert.equal(P.peek('summary'), original);
    assert.equal(P.peek('map').revision, 1);
    assert.equal(Boolean(P.peek('definitions')), screen === 'overview');
    const workspace = screen === 'overview' ? 'overview' : 'map';
    assert.deepEqual(calls, [
      ['summary', {workspace, known_view: ''}],
      ['workspace_refresh', {mode: 'sources'}],
      ['workspace_refresh', {mode: 'inspect', workspace}]
    ]);
  }
});

test('A refused refresh replaces no answers and the next read sees the edit', async () => {
  const { P, state } = fixture();
  await P.opening('overview');
  await P.poll('overview');
  state.revision = 2;
  for (const operation of ['status', 'summary']) {
    state.refuse = operation;
    await assert.rejects(P.poll('overview'), /Changed/);
    assert.equal(P.peek('summary').revision, 1);
    assert.equal(P.peek('map').revision, 1);
    assert.equal(P.peek('definitions').definitions[0].revision, 1);
  }
  state.refuse = null;
  assert.deepEqual([...(await P.poll('overview')).changed], ['summary', 'map', 'definitions']);
  assert.equal(P.peek('definitions').definitions[0].revision, 2);
});

test('A plain summary cannot satisfy a browser wait for a workspace view', () => {
  const observe = workspace => projectCall({ url: '/api/project/summary', postData: JSON.stringify({ workspace }) });
  assert.equal(answered([observe()], 0, ['summary', 'map']), false);
  assert.equal(answered([observe('map')], 0, ['summary', 'map']), true);
  assert.equal(answered([observe('map')], 0, ['definitions']), false);
  assert.equal(answered([observe('overview')], 0, ['summary', 'map', 'definitions']), true);
});

test('Progress ticks skip verification until the inspection is due, including after sleep', async () => {
  const { P, calls } = fixture();
  await P.poll('train');
  calls.length = 0;
  for (const elapsed of [2000, 4000, 14999]) {
    const tick = await P.poll('train', elapsed);
    assert.equal(tick.inspected, false);
    assert.equal(tick.changed.length, 0);
    assert.deepEqual(calls.splice(0), [['workspace_refresh',
      {mode: 'activity', workspace: 'map', known_activity: '1'.padStart(64, '0') }]]);
  }
  for (const elapsed of [15000, 3600000, -1]) {
    const tick = await P.poll('train', elapsed);
    assert.equal(tick.inspected, true);
    assert.equal(tick.changed.length, 0);
    assert.deepEqual(calls.splice(0), [['workspace_refresh',
      {mode: 'inspect', workspace: 'map', known_view: P.peek('summary').view_key, known_sources: '1'.padStart(64, '0')}]]);
  }
});

test('A failed run or interrupted request triggers immediate inspection with atomic retry', async () => {
  for (const [field, value] of [['run', 'failed'], ['request', 'cancelled']]) {
    const { P, calls, state } = fixture();
    await P.poll('overview');
    calls.length = 0;
    state[field] = value;
    state.revision++;
    state.refuse = 'summary';
    await assert.rejects(P.poll('overview', 2000), /Changed/);
    assert.equal(P.peek('runs').runs[0].state, 'running');
    assert.equal(P.peek('build_requests').requests[0].state, 'running');
    assert.equal(P.peek('map').revision, 1);
    state.refuse = null;
    calls.length = 0;
    const tick = await P.poll('overview', 4000);
    assert.equal(tick.inspected, true);
    assert.equal(P.peek('map').revision, 2);
    assert.equal(P.peek('definitions').definitions[0].revision, 2);
    assert.deepEqual(calls.map(([name, body]) => [name, body.mode]), [['workspace_refresh', 'activity']]);
  }
});

test('External edits are inspected even with identical run and request lists', async () => {
  const { P, state } = fixture();
  await P.poll('overview');
  state.edits++;
  state.revision++;
  await P.poll('overview', 15000);
  assert.equal(P.peek('map').revision, 2);
  assert.equal(P.peek('status').edits, 1);
});

test('A due inspection receives changed products without asking for the map twice', async () => {
  const { P, calls, state } = fixture();
  await P.poll('overview');
  const before = P.peek('summary').view_key;
  calls.length = 0;
  state.revision++;
  const result = await P.poll('overview', P.INSPECTION_MS);
  assert.equal(result.inspected, true);
  assert.equal(P.peek('map').revision, 2);
  assert.equal(P.peek('definitions').definitions[0].revision, 2);
  assert.deepEqual(calls, [['workspace_refresh',
    {mode: 'inspect', workspace: 'overview', known_view: before, known_sources: '1'.padStart(64, '0') }]]);
});

test('The first live run remains unbuilt and a rerun preserves its previous product', async () => {
  const { P, state } = fixture();
  state.models = [
    { reference: 'recipes/first', state: 'running', build_history: 'none' },
    { reference: 'recipes/failed', state: 'failed', build_history: 'none', failed_run: 'exact-attempt' },
    { reference: 'recipes/damaged', state: 'out-of-date', build_history: 'built' },
    { reference: 'recipes/rerun', state: 'running', build_history: 'built', trained_at: null },
    { reference: 'recipes/adopted', state: 'running', build_history: 'adopted', adopted: true }
  ];
  await P.opening('map');
  const map = await P.map();
  assert.equal(map.byId.get('recipes/first').planned, true);
  assert.equal(map.byId.get('recipes/first').needsBuild, false);
  assert.equal(map.byId.get('recipes/failed').planned, true);
  assert.equal(map.byId.get('recipes/failed').failedRun, 'exact-attempt');
  assert.equal(map.byId.get('recipes/failed').needsBuild, true);
  assert.equal(map.byId.get('recipes/damaged').planned, false);
  assert.equal(map.byId.get('recipes/damaged').needsBuild, true);
  assert.equal(map.byId.get('recipes/rerun').planned, false);
  assert.equal(map.byId.get('recipes/adopted').planned, false);
  assert.equal(map.byId.get('recipes/adopted').adopted, true);
  assert.equal(map.byId.get('recipes/rerun').published, true);
  assert.equal(P.trainingLabel(map.byId.get('recipes/first')), 'never built');
  assert.equal(P.trainingLabel(map.byId.get('recipes/rerun')), 'no training date');
});

test('A display key cannot suppress a view the workspace no longer has', async () => {
  const { P, calls } = fixture();
  await P.poll('overview');
  for (const name of ['definitions', 'map']) {
    P.forget([name]);
    calls.length = 0;
    await P.poll('overview', P.INSPECTION_MS);
    assert.deepEqual(calls, [['workspace_refresh', {mode: 'inspect', workspace: 'overview'}]]);
    assert.ok(P.peek(name));
  }
});

test('A partial response cannot advance activity or replace any projection', async () => {
  const { P, state } = fixture();
  await P.poll('overview');
  state.run = 'failed';
  state.revision++;
  state.missing = 'environments';
  await assert.rejects(P.poll('overview', 1000), /Incomplete workspace/);
  assert.equal(P.peek('map').revision, 1);
  assert.equal(P.peek('runs').runs[0].state, 'running');
  state.missing = null;
  assert.equal((await P.poll('overview', 2000)).inspected, true);
  assert.equal(P.peek('map').revision, 2);
});

test('Only an unconditional inspection includes the map in a browser wait', () => {
  const observe = body => projectCall({url: '/api/project/workspace_refresh', postData: JSON.stringify(body)});
  const args = {mode: 'inspect', workspace: 'overview'};
  assert.equal(answered([observe(args)], 0, ['summary', 'runs', 'build_requests', 'map', 'definitions']), true);
  assert.equal(answered([observe({...args, known_view: 'key'})], 0, ['map']), false);
  assert.equal(answered([observe({mode: 'activity'})], 0, ['summary']), false);
});

test('An import between opening and background reads cannot leave an old map paired with new sources', async () => {
  const { P, state, calls } = fixture();
  await P.opening('overview');
  state.edits++;
  await P.read('status');
  assert.equal(P.peek('map').plotted, 0);
  await P.poll('overview', P.INSPECTION_MS);
  assert.equal(P.peek('map').plotted, 1);
  await P.poll('overview', P.INSPECTION_MS);
  assert.ok(calls.at(-1)[1].known_sources);
});

test('Missing history cannot silently remove the first build marker', async () => {
  const { P, state } = fixture();
  state.models = [{reference: 'recipes/first', state: 'running', build_history: 'none'}];
  await P.poll('train');
  state.revision++;
  state.models = [{reference: 'recipes/first', state: 'running'}];
  await assert.rejects(P.poll('train'), /build history/);
  assert.equal(P.peek('summary').revision, 1);
  assert.equal((await P.map()).byId.get('recipes/first').planned, true);
});

test('Only the workspace adapter decodes build history or initiates a workspace refresh', () => {
  const root = path.join(__dirname, '../static/project-workspace');
  for (const file of fs.readdirSync(root)) {
    if (file === 'adapter.js' || !file.endsWith('.js')) continue;
    const source = fs.readFileSync(path.join(root, file), 'utf8');
    assert.doesNotMatch(source, /\b(build_history|workspace_refresh)\b/, file);
  }
});

test('Refreshing all runs cannot keep an obsolete per-model run list', async () => {
  const { P, state } = fixture();
  const filter = {reference: 'recipes/first'};
  await P.poll('train');
  assert.equal((await P.read('runs', filter)).runs[0].state, 'running');
  state.run = 'failed';
  const result = await P.poll('train', 2000);
  P.forgetBut(result.keep);
  assert.equal(P.peek('runs').runs[0].state, 'failed');
  assert.equal((await P.read('runs', filter)).runs[0].state, 'failed');
});

test('A clean replacement outside the plotted metric still invalidates details', async () => {
  const { P, state } = fixture();
  await P.poll('overview');
  state.csv = 1;
  const result = await P.poll('overview', P.INSPECTION_MS);
  assert.ok(result.changed.length);
  assert.equal((await P.poll('overview', P.INSPECTION_MS)).changed.length, 0);
});

test('Idle requires an answer about both runs and requests', () => {
  const { P } = fixture();
  const map = {models: []};
  for (const [runs, requests] of [[null, null], [[], null], [null, []]]) {
    assert.equal(P.standing(map, runs, requests).word, 'Checking activity…');
  }
  assert.equal(P.standing(map, [], []).word, 'Idle');
  assert.equal(P.standing(map, [], []).text, 'Nothing is running.');
  assert.equal(P.standing(map, [], [{state: 'queued'}]).word, 'Queued');
  assert.equal(P.standing(map, [], [{state: 'running'}]).word, 'Building');
});

test('Needs you distinguishes unsaved benchmark summaries from changed files without reading again', () => {
  const { P, calls } = fixture();
  const warnings = (results_unsaved, results_changed) => {
    const status = {unsaved: [], removed: [], added: [], changed: [], missing: [], irregular: [],
      results_unsaved, results_changed};
    return Array.from(P.needs({summary: {}, status, requests: [], environments: [], runs: []}), item => {
      assert.equal(item.kind, 'changed');
      assert.equal(item.save, undefined);
      return item.text;
    });
  };
  const pending = '1 unsaved benchmark summary · duration.';
  const changed = '1 result file changed on disk since import or save · results/duration.json.';
  assert.deepEqual(warnings([], []), []);
  assert.deepEqual(warnings(['a', 'b', 'c', 'd'], ['x', 'y']), [
    '4 unsaved benchmark summaries · a, b, c and 1 more.',
    '2 result files changed on disk since import or save · x, y.'
  ]);
  assert.deepEqual(warnings(['duration'], []), [pending]);
  assert.deepEqual(warnings([], ['results/duration.json']), [changed]);
  assert.deepEqual(warnings(['duration'], ['results/duration.json']), [pending, changed]);
  assert.deepEqual(calls, []);
});

test('only the active document blocks settling after a workspace reload', () => {
  const { calls, finished, network } = projectNetwork(true);
  const navigate = (loaderId, parentId) => network({method: 'Page.frameNavigated', params: {frame: {loaderId, parentId}}});
  const start = (requestId, loaderId) => network({method: 'Network.requestWillBeSent', params: {
    requestId, loaderId, request: {url: '/api/project/training', postData: JSON.stringify({run: requestId})}
  }});
  const end = requestId => network({method: 'Network.loadingFinished', params: {requestId}});

  navigate('old');
  start('pending', 'old');
  navigate('child', 'main');
  navigate('old');
  assert.equal(calls.size, 1);
  // Chromium may omit both completion events when the old document is discarded.
  navigate('blank');
  assert.equal(calls.size, 0);
  start('current', 'new');
  navigate('new');
  end('pending');
  assert.equal(finished.length, 0);
  assert.equal(calls.size, 1);
  assert.equal(calls.get('current').body.run, 'current');
  end('current');
  assert.equal(calls.size, 0);
  assert.equal(answered(finished, 0, ['training']), true);
  start('cancelled', 'new');
  network({method: 'Network.loadingFailed', params: {requestId: 'cancelled', canceled: true}});
  assert.equal(answered(finished.slice(1), 0, ['training']), false);
  assert.equal(calls.size, 0);
});
