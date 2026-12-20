'use strict';
// Renderer contract only: no network, workspace mount, or managed execution.
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
class Node {
  constructor(tag) { this.tagName = tag; this.children = []; this.textContent = ''; }
  append(...nodes) { this.children.push(...nodes); }
  get text() { return [this.textContent, ...this.children.map(child => child.text)].join(' '); }
}
const context = {window: {}, document: {
  createElement: tag => new Node(tag),
  createTextNode: text => Object.assign(new Node('#text'), {textContent: text}),
}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/decision-proposal.js'), 'utf8'), context);
const render = context.window.TuldokDecisionProposal.render;
const v = {format:'tuldok_decision_proposal_check_v1', scientific_verification:false,
  proposal: {basis_revision:'a'.repeat(40), question:'A question', rationale:'An idea', next_test:'Check new inputs.',
    comparison_report:{scope:'project',path:'notes/prior.json',repository_path:'project/notes/prior.json',blob:'d'.repeat(40),sha256:'d'.repeat(64)}},
  proposal_source:{revision:'b'.repeat(40),path:'notes/proposal.json'},
  original:{state:'checked',comparison_report:{state:'checked',revision:'e'.repeat(40),project_path:'project',manifest_blob:'c'.repeat(40)}},
  comparison:{state:'checked',revision:'b'.repeat(40),files:[{kind:'comparison-report',path:'notes/prior.json',state:'unchanged'}]}};
const rendered = render(v);
const [plan, selected] = rendered.children[1].children;
assert.match(plan.text,/Original evidence: +Checked/);
assert.match(plan.text,/Linked historical comparison/);
assert.match(plan.text,/Rechecked against its own historical Git evidence/);
assert.match(plan.text,/Historical evidence revision: +e{40}/);
assert.match(plan.text,/does not verify a current result or a scientific conclusion/);
assert.match(selected.text,/Linked comparison file: +notes\/prior\.json/);
assert.match(selected.text,/File check: +Unchanged/);
for (const [state, reason, description] of [
  ['refused', 'stale', /Report check: +Refused.*differs from its committed evidence/],
  ['unavailable', 'unknown-commit', /Report check: +Unavailable.*lacks the report’s historical Git revision/],
  ['refused', 'comparison-project-mismatch', /Report check: +Refused.*different project/],
  ['refused', 'comparison-provenance-mismatch', /Report check: +Refused.*manifest citation/],
]) {
  const blocked = render({...v, original:{state:'checked',comparison_report:{state,reason}},
    prepared_target:{state:'blocked',reason:'comparison-report-not-checked'}});
  const [history, source] = blocked.children[1].children;
  assert.match(history.text,/Original evidence: +Checked/);
  assert.match(history.text,description);
  assert.match(history.text,/plan cannot be previewed/);
  assert.doesNotMatch(history.text,/Rechecked against/);
  assert.match(source.text,/File check: +Unchanged/);
}
const inert = render({...v, proposal:{...v.proposal,comparison_report:{path:'notes/<script>.json'}}, original:{state:'checked'}});
assert.match(inert.text,/Report check: +Not checked/);
assert.match(inert.text,/notes\/<script>\.json/);
const tags = node => [node.tagName, ...node.children.flatMap(tags)];
assert.ok(!tags(inert).includes('script'));
const legacy = render({...v, proposal:{...v.proposal,comparison_report:undefined},original:{state:'checked'}});
assert.doesNotMatch(legacy.children[1].children[0].text,/Linked historical comparison|Report check/);
console.log('Decision proposal linked historical report renderer passed');
