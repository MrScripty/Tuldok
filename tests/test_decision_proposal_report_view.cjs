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
const countEvidence = {metric:'cost',scope:'reported-ungrouped-row-counts',declaration_basis:'comparison-revision',
  baseline:{state:'count-differs', measured_observations:7, reported_unavailable_observations:1,
    declared_expected_observations:100, measurement_availability:'some-reported-unavailable'},
  candidate:{state:'count-matches', measured_observations:0, reported_unavailable_observations:64,
    declared_expected_observations:64, measurement_availability:'none-reported-measured'}};
const counts = render({...v, original:{...v.original, comparison_report:{...v.original.comparison_report,coverage:countEvidence}}});
assert.match(counts.text,/Baseline: +7 measured; 1 reported unavailable/);
assert.match(counts.text,/Declared expected observations: +100.*Reported count differs/);
assert.match(counts.text,/Candidate: +0 measured; 64 reported unavailable.*Declared expected observations: +64/);
assert.match(counts.text,/Reported count matches.*No measured observations were reported/);
assert.match(counts.text,/Matching a count does not validate.*independence were not checked/);
const countView = candidate => render({...v, original:{...v.original, comparison_report:{...v.original.comparison_report,
  coverage:{...countEvidence, candidate}}}}).text;
const undercovered = {state:'count-differs', measured_observations:1, reported_unavailable_observations:1,
  declared_expected_observations:9, declaration:'assessment.tolerances.observations',
  reported_minus_expected_observations:-7};
assert.match(countView(undercovered), /Candidate: +1 measured; 1 reported unavailable.*9 \(metric-specific observation declaration\).*7 of the expected observations unaccounted for in this summary/);
assert.match(countView({...undercovered, state:'count-matches', declaration:'cases.count',
  reported_minus_expected_observations:0}), /9 \(benchmark case count\).*Reported count matches/);
assert.match(countView({...undercovered, measured_observations:9, reported_minus_expected_observations:1}),
  /1 more observations reported than declared in this summary/);
assert.doesNotMatch(countView({...undercovered, state:'unknown', reported_minus_expected_observations:null,
  declaration:null}), /unaccounted for|more observations reported|metric-specific observation declaration/);
assert.match(countView({...undercovered, reported_minus_expected_observations:9007199254740992}),
  /Reported count differs from the declaration/);
const unknown = render({...v, original:{...v.original, comparison_report:{...v.original.comparison_report,
  coverage:{...countEvidence, candidate:{state:'unknown',measured_observations:null}}}}});
assert.match(unknown.text,/Candidate: +unknown measured; unknown reported unavailable/);
assert.match(unknown.text,/could not be compared with a declaration/);
const refusedCounts = render({...v, original:{state:'checked',comparison_report:{state:'refused',reason:'stale',coverage:countEvidence}}});
assert.doesNotMatch(refusedCounts.text,/Historical observation counts/);
const endpoint = {scope:'literal-metric-id-and-units',state:'differs',metric:'differs',
  baseline_units:'matches', candidate_units:'unknown'};
const endpoints = projection => render({...v, original:{state:'checked',
  comparison_report:{...v.original.comparison_report, ...projection}}});
assert.doesNotMatch(rendered.text,/Declared endpoint check/);
const differs = endpoints({rule_endpoint_alignment:endpoint});
assert.match(differs.text,/Declared endpoint check.*report differs/);
assert.match(differs.text,/Metric ID: +Differs.*Baseline units: +Matches.*Candidate units: +Unknown/);
assert.match(differs.text,/not scientific relevance, fit, or whether work should run/);
assert.match(endpoints({rule_endpoint_alignment:{...endpoint,state:'unknown',metric:'matches'}}).text,
  /could not all be compared/);
assert.doesNotMatch(endpoints({state:'refused',reason:'stale',rule_endpoint_alignment:endpoint}).text,/Declared endpoint check/);
assert.doesNotMatch(endpoints({rule_endpoint_alignment:{...endpoint,scope:'another-check'}}).text,/Declared endpoint check/);
console.log('Decision proposal linked historical report renderer passed');
