'use strict';
// Renderer contract only: no network, workspace mount, or managed execution.
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
class Node {
  constructor(tag) { this.tagName = tag; this.children = []; this.textContent = ''; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute() {}
  addEventListener() {}
  get childElementCount() { return this.children.length; }
  get text() { return [this.textContent, ...this.children.map(child => child.text)].join(' '); }
}
const context = {window: {}, document: {
  createElement: tag => new Node(tag),
  createTextNode: text => Object.assign(new Node('#text'), {textContent: text}),
}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/decision-proposal.js'), 'utf8'), context);
const { render, mount } = context.window.TuldokDecisionProposal;
const v = {format:'tuldok_decision_proposal_check_v1', scientific_verification:false,
  proposal: {basis_revision:'a'.repeat(40), question:'A question', rationale:'An idea', next_test:'Check new inputs.',
    comparison_report:{scope:'project',path:'notes/prior.json',repository_path:'project/notes/prior.json',blob:'d'.repeat(40),sha256:'d'.repeat(64)}},
  proposal_source:{revision:'b'.repeat(40),path:'notes/proposal.json'},
  original:{state:'checked',comparison_report:{state:'checked',revision:'e'.repeat(40),project_path:'project',manifest_blob:'c'.repeat(40)}},
  comparison:{state:'checked',revision:'b'.repeat(40),files:[{kind:'comparison-report',path:'notes/prior.json',state:'unchanged'}]}};
const rendered = render(v);
const [plan, selected] = rendered.children[1].children;
assert.match(plan.text,/Original selected-file check: +Checked/);
assert.match(plan.text,/Linked historical comparison/);
assert.doesNotMatch(plan.text,/Original evidence:|No historical comparison report is linked/);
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
  assert.match(history.text,/Original selected-file check: +Checked/);
  assert.match(history.text,description);
  assert.match(history.text,/plan cannot be previewed/);
  assert.doesNotMatch(history.text,/Rechecked against|No historical comparison report is linked/);
  assert.match(source.text,/File check: +Unchanged/);
}
const inert = render({...v, proposal:{...v.proposal,comparison_report:{path:'notes/<script>.json'}}, original:{state:'checked'}});
assert.match(inert.text,/Report check: +Not checked/);
assert.match(inert.text,/notes\/<script>\.json/);
const tags = node => [node.tagName, ...node.children.flatMap(tags)];
assert.ok(!tags(inert).includes('script'));
const legacy = render({...v, proposal:{...v.proposal,comparison_report:undefined},original:{state:'checked'}});
const unlinked = legacy.children[1].children[0];
const noLinked = /No historical comparison report is linked. The selected-file check is not a measurement/;
assert.match(unlinked.text,/Original selected-file check: +Checked/);
assert.match(unlinked.text,noLinked);
assert.doesNotMatch(unlinked.text,/Linked historical comparison|Report check|No measured observations were reported/);
const missingRevision = '1f'.repeat(20);
const missingReport = {state:'unavailable',reason:'unknown-commit',attempted_revision:missingRevision,
  next_action:'use-authorized-checkout-containing-revision'};
const proposalReport = report => ({...v,
  original:{state:'checked',comparison_report:report},
  prepared_target:{state:'blocked',reason:'comparison-report-not-checked'}});
const selectedRecovery = render(proposalReport(missingReport));
const visibleRecovery = selectedRecovery.children[1].children[0].text;
assert.match(visibleRecovery,new RegExp('Missing historical revision: +' + missingRevision));
assert.match(visibleRecovery,/Use an authorized checkout containing this Git revision, then recheck the linked report/);
assert.match(visibleRecovery,/A plan cannot be previewed/);
assert.doesNotMatch(visibleRecovery,/Rechecked against/);
const extendedHash = '2f'.repeat(32);
assert.match(render(proposalReport({...missingReport,attempted_revision:extendedHash})).children[1].children[0].text,
  new RegExp('Missing historical revision: +' + extendedHash));
const marker = '<script>/synthetic/private</script>';
for (const edited of [{attempted_revision:marker}, {next_action:marker}, {attempted_revision:{path:marker}},
  {attempted_revision:missingRevision.toUpperCase()}, {attempted_revision:missingRevision+'\n'},
  {attempted_revision:undefined}, {next_action:undefined}, {state:'refused'},
  {reason:'comparison-project-mismatch'}, {reason:'stale'}]) {
  const report = {...missingReport,...edited};
  const outcome = proposalReport(report), before = JSON.stringify(outcome);
  const result = render(outcome);
  assert.doesNotMatch(result.text,/Missing historical revision|Use an authorized checkout|synthetic\/private/);
  assert.ok(!tags(result).includes('script'));
  assert.equal(JSON.stringify(outcome),before);
}
const oldReport = render(proposalReport({state:'unavailable',reason:'unknown-commit'}));
assert.match(oldReport.text,/lacks the report’s historical Git revision/);
assert.doesNotMatch(oldReport.text,/Missing historical revision/);

const id = {id:'3'.repeat(32),path:'project'};
const pin = v.proposal.comparison_report;
const eligible = (suffix, source, report) => ({...proposalReport(report),
  proposal:{...v.proposal,project:id,rule:{...pin,path:'notes/rule.json',repository_path:'project/notes/rule.json'},
    evidence:[],inputs:[]},
  proposal_source:{...v.proposal_source,path:'notes/'+suffix+'.json',blob:source.repeat(40)}});
const comparison = mount(() => {throw Error('No call while rendering a kept proposal');}, {
  anchor:eligible('anchor','a',missingReport), value:eligible('candidate','b',{...missingReport,next_action:marker}),
}).children.at(-1);
const sides = comparison.children[3].children[0].children;
assert.match(sides[0].text,new RegExp('Missing historical revision: +' + missingRevision));
assert.match(sides[0].text,/Use an authorized checkout/);
assert.doesNotMatch(sides[1].text,/Missing historical revision|Use an authorized checkout|synthetic\/private/);
assert.match(comparison.text,/No scientific ranking, currentness claim, or approval/);

const scopes = render({...v, comparison:{...v.comparison,files:[
  {kind:'input',scope:'project',path:'source/input.csv',state:'unchanged'},
  {kind:'input',scope:'code',path:'source/input.csv',state:'changed'},
  {kind:'input',scope:marker,path:'source/legacy.csv',state:'unavailable'},
  {kind:'input',scope:'code',path:'source/<img>.csv',state:'missing'},
]}});
const rows = scopes.children[1].children[1].children.at(-1).children;
assert.match(rows[0].text,/Selected input: +project: source\/input\.csv.*File check: +Unchanged/);
assert.match(rows[1].text,/Selected input: +code: source\/input\.csv.*File check: +Changed/);
assert.match(rows[2].text,/Selected input: +source\/legacy\.csv/);
assert.doesNotMatch(rows[2].text,/synthetic\/private/);
assert.match(rows[3].text,/Selected input: +code: source\/<img>\.csv/);
assert.ok(!tags(rows[3]).includes('img'));
const countEvidence = {metric:'cost',scope:'reported-ungrouped-row-counts',declaration_basis:'comparison-revision',
  baseline:{state:'count-differs', measured_observations:7, reported_unavailable_observations:1,
    declared_expected_observations:100, measurement_availability:'some-reported-unavailable'},
  candidate:{state:'count-matches', measured_observations:0, reported_unavailable_observations:64,
    declared_expected_observations:64, measurement_availability:'none-reported-measured'}};
const counts = render({...v, original:{...v.original, comparison_report:{...v.original.comparison_report,coverage:countEvidence}}});
assert.match(counts.text,/Baseline: +7 measured; 1 reported unavailable/);
assert.match(counts.text,/Declared expected observations: +100.*Reported count differs/);
assert.match(counts.text,/Candidate: +0 measured; 64 reported unavailable.*Declared expected observations: +64/);
assert.match(counts.text,/The reported total matches the declaration, but 64 observations were reported unavailable, not measured.*No measured observations were reported/);
assert.match(counts.text,/Matching a count does not validate.*independence were not checked/);
assert.doesNotMatch(counts.text,noLinked);
const aggregateCoverage = {...countEvidence, case_identity_coverage:'not-checked', fit_scope:'not-checked'};
const measuredReport = {...v.original.comparison_report,
  coverage:{...aggregateCoverage,candidate:{...countEvidence.baseline,measured_observations:8}}};
const authored = eligible('authored','a',undefined);
delete authored.proposal.comparison_report;
delete authored.original.comparison_report;
const mixed = mount(() => {throw Error('Rendering either proposal must not read more data');}, {
  anchor:authored, value:eligible('measured','b',measuredReport),
}).children.at(-1);
const [authoredSide, measuredSide] = mixed.children[3].children[0].children;
assert.match(authoredSide.text,/Original selected-file check: +Checked/);
assert.match(authoredSide.text,noLinked);
assert.doesNotMatch(authoredSide.text,/Historical observation counts|No measured observations were reported/);
assert.match(measuredSide.text,/Original selected-file check: +Checked.*Historical observation counts.*Candidate: +8 measured; 1 reported unavailable/);
assert.doesNotMatch(measuredSide.text,noLinked);
assert.match(mixed.text,/No scientific ranking, currentness claim, or approval/);
const historyView = (coverage, report = v.original.comparison_report) =>
  render(proposalReport({...report, coverage})).children[1].children[0].text;
const aggregateLimit = /does not establish that both settings scored the same cases or that the evaluation was held out/;
assert.match(historyView(aggregateCoverage),
  /Rechecked the archived aggregate rows against Git\. This does not establish that both settings scored the same cases or that the evaluation was held out.*does not verify a current result or a scientific conclusion.*Historical evidence revision: +e{40}.*Historical observation counts/);
for (const changed of [{scope:'other'}, {declaration_basis:'other'}, {metric:undefined},
  {case_identity_coverage:undefined}, {case_identity_coverage:'checked'}, {fit_scope:'checked'}]) {
  const text = historyView({...aggregateCoverage, ...changed});
  assert.match(text,/Rechecked against its own historical Git evidence/);
  assert.doesNotMatch(text,aggregateLimit);
}
assert.match(historyView(aggregateCoverage, missingReport),new RegExp('Missing historical revision: +' + missingRevision));
assert.doesNotMatch(historyView(aggregateCoverage, missingReport),/Rechecked the archived aggregate rows|both settings scored the same cases/);
const countView = candidate => render({...v, original:{...v.original, comparison_report:{...v.original.comparison_report,
  coverage:{...countEvidence, candidate}}}}).text;
const undercovered = {state:'count-differs', measured_observations:1, reported_unavailable_observations:1,
  declared_expected_observations:9, declaration:'assessment.tolerances.observations',
  reported_minus_expected_observations:-7};
assert.match(countView(undercovered), /Candidate: +1 measured; 1 reported unavailable.*9 \(metric-specific observation declaration\).*7 of the expected observations unaccounted for in this summary/);
assert.match(countView({...undercovered, state:'count-matches', declaration:'cases.count',
  measured_observations:9, reported_unavailable_observations:0, measurement_availability:'all-reported-measured',
  reported_minus_expected_observations:0}), /9 \(benchmark case count\).*Reported count matches/);
const partial = {state:'count-matches', measured_observations:8, reported_unavailable_observations:2,
  declared_expected_observations:10, declaration:'assessment.tolerances.observations',
  reported_minus_expected_observations:0, measurement_availability:'some-reported-unavailable'};
assert.match(countView(partial), /8 measured; 2 reported unavailable.*10 \(metric-specific observation declaration\).*The reported total matches the declaration, but 2 observations were reported unavailable, not measured/);
assert.match(countView({...partial, measured_observations:9, reported_unavailable_observations:1}),
  /1 observation was reported unavailable, not measured/);
for (const unavailable of [0, null, '2', Number.MAX_SAFE_INTEGER + 1]) {
  assert.doesNotMatch(countView({...partial, reported_unavailable_observations:unavailable}),
    /The reported total matches the declaration, but/);
}
assert.doesNotMatch(countView({...partial, measurement_availability:'unknown'}), /The reported total matches the declaration, but/);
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
const ruleGuide = 'This check does not evaluate the authored rule’s ranges or its conditions for an inconclusive result. ' +
  'Review the pinned rule before interpreting this historical check.';
const ruleAndCounts = {
  ...v, proposal:{...v.proposal, rule:{scope:'project',path:'notes/next-test.json'}, target:{reference:'steps/next'}},
  original:{...v.original, rule_check:{format:'tuldok_next_test_check_v1',state:'declared',scientific_verification:false},
    comparison_report:{...v.original.comparison_report,coverage:countEvidence}},
};
const withRule = render(ruleAndCounts).children[1].children[0].text;
assert.ok(withRule.includes('Historical observation counts') && withRule.includes(ruleGuide));
assert.match(withRule,/does not verify a current result or a scientific conclusion/);
const uncheckedCounts = {state:'unknown',measured_observations:null,reported_unavailable_observations:null};
const withoutNumbers = render({...ruleAndCounts, original:{...ruleAndCounts.original,
  comparison_report:{...ruleAndCounts.original.comparison_report,
    coverage:{...countEvidence,baseline:uncheckedCounts,candidate:uncheckedCounts}}}}).children[1].children[0].text;
assert.match(withoutNumbers,/Baseline: +unknown measured; unknown reported unavailable.*Candidate: +unknown measured; unknown reported unavailable/);
assert.ok(withoutNumbers.includes(ruleGuide));
for (const fallback of [
  {...ruleAndCounts, original:{...ruleAndCounts.original,comparison_report:v.original.comparison_report}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,comparison_report:{...ruleAndCounts.original.comparison_report,state:'refused',reason:'not-found'}}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,comparison_report:missingReport}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,comparison_report:undefined}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,state:'unavailable'}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,rule_check:undefined}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,rule_check:{state:'declared'}}},
  {...ruleAndCounts, original:{...ruleAndCounts.original,rule_check:{...ruleAndCounts.original.rule_check,state:'missing'}}},
  {...ruleAndCounts, proposal:{...ruleAndCounts.proposal,comparison_report:undefined}},
  {...ruleAndCounts, proposal:{...ruleAndCounts.proposal,rule:undefined}},
  {...ruleAndCounts, proposal:{...ruleAndCounts.proposal,target:undefined}},
  {...ruleAndCounts, proposal:{...ruleAndCounts.proposal,target:{reference:'steps/'}}},
]) assert.ok(!render(fallback).text.includes(ruleGuide));
console.log('Decision proposal linked historical report renderer passed');
