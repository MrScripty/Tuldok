'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const { projectCall, answered } = require('./workspace_reads.cjs');

function fixture() {
  const calls = [];
  const state = { revision: 1, refuse: null };
  async function fetch(url, options) {
    if (url === '/api/agent/capabilities') {
      const operations = ['summary', 'map', 'definitions', 'status', 'environments', 'runs', 'build_requests']
        .map(name => ({ id: 'project.' + name, contracts: [{ version: 1, sha256: name }] }));
      return { ok: true, json: async () => ({ operations }) };
    }
    const name = url.split('/').pop();
    const body = JSON.parse(options.body);
    calls.push([name, body]);
    if (state.refuse === name) return { ok: false, status: 409, json: async () => ({ error: 'Changed' }) };
    if (name === 'summary') {
      const revision = state.revision;
      const result = { revision };
      if (body.workspace) result.map = { models: [], revision };
      if (body.workspace === 'overview') result.definitions = [{ revision }];
      return { ok: true, json: async () => result };
    }
    assert.ok(!['map', 'definitions'].includes(name), 'Redundant view request');
    return { ok: true, json: async () => ({ name }) };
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
    const views = P.watched(screen);
    await P.again(views);
    assert.equal((await P.again(views)).length, 0);
    assert.equal(P.peek('summary'), original);
    assert.equal(P.peek('map').revision, 1);
    assert.equal(Boolean(P.peek('definitions')), screen === 'overview');
    const combined = calls.filter(([name]) => name === 'summary');
    assert.equal(combined.length, 3);
    assert.ok(combined.every(([, args]) => args.workspace === (screen === 'overview' ? 'overview' : 'map')));
    await P.again(['summary']);
    assert.deepEqual(calls.at(-1), ['summary', {}]);
  }
});

test('A refused refresh replaces no answers and the next read sees the edit', async () => {
  const { P, state } = fixture();
  await P.opening('overview');
  const watched = P.watched('overview');
  await P.again(watched);
  state.revision = 2;
  for (const operation of ['status', 'summary']) {
    state.refuse = operation;
    await assert.rejects(P.again(watched), /Changed/);
    assert.equal(P.peek('summary').revision, 1);
    assert.equal(P.peek('map').revision, 1);
    assert.equal(P.peek('definitions').definitions[0].revision, 1);
  }
  state.refuse = null;
  assert.deepEqual([...await P.again(watched)], ['summary', 'map', 'definitions']);
  assert.equal(P.peek('definitions').definitions[0].revision, 2);
});

test('A plain summary cannot satisfy a browser wait for a workspace view', () => {
  const observe = workspace => projectCall({ url: '/api/project/summary', postData: JSON.stringify({ workspace }) });
  assert.equal(answered([observe()], 0, ['summary', 'map']), false);
  assert.equal(answered([observe('map')], 0, ['summary', 'map']), true);
  assert.equal(answered([observe('map')], 0, ['definitions']), false);
  assert.equal(answered([observe('overview')], 0, ['summary', 'map', 'definitions']), true);
});
