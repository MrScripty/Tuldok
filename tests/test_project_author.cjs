'use strict';
// A response to an earlier opening of the same drawer must never replace a fresh form.
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('an earlier definitions failure cannot replace a reopened chart form', async () => {
  const requests = [];
  const window = {
    TuldokProject: {read: () => new Promise((resolve, reject) => requests.push({resolve, reject}))},
    LabCharts: {h() {}}, LabActions: {refusal: e => e.message},
    LabScreens: {parts: {turn: aside => ++aside._turn}}
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/author.js'), 'utf8'), {window});
  const aside = {_turn: 0, replaceChildren(node) { this.display = node; }};
  const open = () => window.LabAuthor.create(aside, {}, {summary: {project_id: 'current'}}, () => {});
  open();
  aside._for = null;
  open();
  requests[1].reject(Error('new request'));
  await Promise.resolve();
  assert.equal(aside.display, 'new request');
  requests[0].reject(Error('old request'));
  await Promise.resolve();
  assert.equal(aside.display, 'new request');
});
