'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
class Node {
  constructor(tag) { this.tagName = tag; this.children = []; this.listeners = {}; this.textContent = ''; this.value = ''; }
  append(...nodes) { this.children.push(...nodes); }
  setAttribute() {}
  focus() { this.focused = true; }
  get childElementCount() { return this.children.length; }
  addEventListener(type, fun) { this.listeners[type] = fun; }
  replaceChildren(...nodes) { this.children = nodes; }
  get text() { return this.textContent + this.children.map(n => n.text).join(' '); }
}
const context = { window: {}, document: { createElement: tag => new Node(tag), createTextNode: text => Object.assign(new Node('#text'), {textContent: text}) } };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/decision-proposal.js'), 'utf8'), context);
const view = context.window.TuldokDecisionProposal;
const record = {format: 'tuldok_decision_proposal_check_v1', scientific_verification: false,
  proposal: {question: 'Can the retained result support the next test?', basis_revision: 'a'.repeat(40), rationale: '<b>Author text</b>', next_test: 'Check the corrected file.'},
  proposal_source: {revision: 'b'.repeat(40), path: 'notes/review.json'}, original: {state: 'checked'},
  comparison: {revision: 'c'.repeat(40), state: 'checked', files: [{kind: 'input', path: 'rows.csv',state:'changed'}, {kind:'rule',path:'rule.json',state:'unchanged'}]},
  notice: 'Only selected committed files. Not scientific verification.'};
const text = view.render(record).text;
for (const word of ['Original plan', 'Author’s reasoning', 'Changed', 'Unchanged', 'rows.csv', 'notes/review.json', 'not scientific verification', '<b>Author text</b>', 'Not approved or launched']) assert.ok(text.includes(word), word);
assert.match(view.render({...record,scientific_verification:true}).text,/unavailable/);
assert.match(view.render({...record,comparison:{state:'not-checked',files:[]}}).text,/does not mean that nothing changed/);
const submit = { preventDefault() {} };
async function main() {
  const saved = {}, calls = []; let finish;
  const mount = () => view.mount((name, values) => { calls.push([name, values]); return new Promise(resolve => { finish = resolve; }); }, saved);
  let root = mount(), [form, status, content] = root.children.slice(2);
  const [name, revision, compare, button] = form.children.map(node => node.children[0] || node);
  assert.equal(calls.length, 0);
  assert.equal(button.type, 'submit');
  name.value = '../review'; revision.value = 'b'.repeat(40); await form.listeners.submit(submit);
  assert.equal(calls.length, 0); assert.match(status.text,/short proposal name/);
  name.value = 'review'; compare.value = 'c'.repeat(40);
  let pending = form.listeners.submit(submit);
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0])), ['decision_review_proposal', {name:'review',revision:'b'.repeat(40),compare_to:'c'.repeat(40)}]);
  compare.value = ''; compare.listeners.input(); finish(record); await pending;
  assert.equal(content.children.length,0); assert.match(status.text,/Selection changed/);
  pending = form.listeners.submit(submit); finish(record); await pending;
  assert.deepEqual(Object.keys(calls[1][1]), ['name','revision']);
  assert.match(status.text,/No work was approved or launched/);
  assert.equal(saved.value, record); root = mount(); assert.match(root.text,/Previously read committed proposal/);
  const refused = view.mount(() => Promise.reject({code:'unknown-commit',message:'/home/local/private'}),{name:'review',revision:'b'.repeat(40)});
  await refused.children[2].listeners.submit(submit);
  assert.match(refused.text,/lacks the requested Git history/); assert.ok(!refused.text.includes('/home/local/private'));
  let active = {}, allow = true, sequence = [];
  const reopen = bucket => view.mount((op, args) => {
    sequence.push([op, args]); return new Promise(resolve => { finish = resolve; });
  }, bucket, () => active === bucket && allow);
  const old = active, retired = reopen(old);
  const [oldForm, , oldOutput] = retired.children.slice(2);
  oldForm.children[0].children[0].value = 'review'; oldForm.children[1].children[0].value = 'b'.repeat(64);
  oldForm.children[2].children[0].value = 'c'.repeat(64);
  pending = oldForm.listeners.submit(submit);
  assert.equal(sequence[0][1].revision.length, 64); assert.equal(sequence[0][1].compare_to.length, 64);
  active = {}; allow = false; finish(record); await pending;
  assert.equal(old.value, undefined); assert.equal(oldOutput.children.length, 0);
  await oldForm.listeners.submit(submit); assert.equal(sequence.length, 1);
  allow = true; assert.doesNotMatch(reopen(active).text,/Previously read committed proposal|Author text/);
  const withTarget = { ...record, proposal: { ...record.proposal, target:{reference:'steps/followup'} },
    proposal_source: { ...record.proposal_source, blob: 'd'.repeat(40) } };
  const planCalls = [], planState = {name:'review',revision:'b'.repeat(40),value:withTarget}; let finishPlan;
  const planResult = {format:'tuldok_decision_proposal_plan_v1', target:'steps/followup', proposal_source:withTarget.proposal_source,
    planning_revision:'e'.repeat(40), state:'blocked', counts:{build:1,built:1,blocked:1,'set-up':0},
    costs:{gpu_steps:0,disk_gb:0,disk_unknown:1,wall_hours:0,wall_unknown:1,estimated_disk_steps:0,estimated_wall_steps:0},
    steps:[{reference:'steps/source',action:'built',reused_run:'f'.repeat(32),exploratory:true}], steps_omitted:0,
    notice:'No work was requested.'};
  let binding = {current:true};
  const planView=view.mount((...args)=>{planCalls.push(args);return new Promise(resolve => {finishPlan=resolve})},planState,()=>binding.current);
  const [ , , pcontent] = planView.children.slice(2);
  const [ , , planStatus, planOutput] = pcontent.children[1].children;
  const previewButton = pcontent.children[1].children[1];
  assert.equal(previewButton.type,'button'); assert.equal(planCalls.length,0);
  let readPlan = previewButton.listeners.click();
  assert.deepEqual(JSON.parse(JSON.stringify(planCalls[0])), ['decision_proposal_plan',{name:'review',revision:'b'.repeat(40)}]);
  finishPlan({...planResult, target:'steps/other'}); await readPlan;
  assert.match(planStatus.text,/does not match/); assert.equal(planOutput.children.length,0);
  readPlan = previewButton.listeners.click(); finishPlan(planResult); await readPlan;
  assert.match(planOutput.text,/blocked or setup/);assert.match(planOutput.text,/1 unknown/);assert.match(planOutput.text,/Reused run/);
  readPlan=previewButton.listeners.click(); binding.current=false; finishPlan(planResult); await readPlan;
  assert.equal(planOutput.children.length,0);
  await previewButton.listeners.click(); assert.equal(planCalls.length,3);
  const index = {format:'tuldok_decision_proposal_index_v1', revision:'3'.repeat(64), state:'authored-unchecked',
    scientific_verification:false, truncated:true, proposals:[
      {name:'use-this',question:'<strong>Authored</strong>',preview_truncated:true},
      {name:'../outside',question:'Invalid selector.'}]};
  const indexCalls = [], indexReplies = []; let indexState = {};
  const finder = () => {
    const bucket = indexState;
    return view.mount((...args) => {
      indexCalls.push(args); return new Promise(resolve => indexReplies.push(resolve));
    }, bucket, () => indexState === bucket);
  };
  function mountedIndex() {
    const [iForm, iStatus, , iBox] = finder().children.slice(2);
    const [find, fstatus, list] = iBox.children;
    return {iForm, iStatus, find, fstatus, list};
  }
  let first = mountedIndex();
  assert.equal(indexCalls.length,0); assert.equal(first.find.type,'button');
  let readIndex = first.find.listeners.click();
  assert.deepEqual(JSON.parse(JSON.stringify(indexCalls[0])), ['decision_proposal_index', {}]);
  let live = mountedIndex();
  assert.equal(live.find.disabled,true); assert.match(live.fstatus.text,/Reading proposals/);
  await live.find.listeners.click(); assert.equal(indexCalls.length,1);
  indexReplies[0]({...index, scientific_verification:true}); await readIndex;
  assert.match(live.fstatus.text,/response cannot be displayed/); assert.equal(live.list.children.length,0);
  assert.match(first.fstatus.text,/Reading proposals/);
  readIndex = live.find.listeners.click(); first = live; live = mountedIndex();
  indexReplies[1](index); await readIndex;
  assert.match(live.fstatus.text,/Authored previews only/);
  assert.match(live.list.text,/Some committed notes were not checked/);
  assert.match(live.list.text,/<strong>Authored<\/strong>/);
  assert.doesNotMatch(live.list.text,/Invalid selector/);
  assert.equal(first.list.children.length,0);
  live.iForm.children[2].children[0].value = 'a'.repeat(40);
  live.list.children.at(-1).children[0].children[1].listeners.click();
  assert.equal(indexCalls.length,2); assert.match(live.iStatus.text,/Reopen to check/);
  assert.equal(live.iForm.children[3].focused,true);
  const reopening = live.iForm.listeners.submit(submit);
  assert.deepEqual(JSON.parse(JSON.stringify(indexCalls[2])), ['decision_review_proposal',
    {name:'use-this',revision:index.revision}]);
  indexReplies[2]({...record, proposal_source:{revision:index.revision,path:'notes/use-this.json'}}); await reopening;
  const selected = indexState.value;
  const latest = {...index, revision:'4'.repeat(64), proposals:[{name:'new-note',question:'New note'}]};
  readIndex = live.find.listeners.click();
  indexReplies[3](latest); await readIndex;
  assert.match(live.list.text,/New note/); assert.doesNotMatch(live.list.text,/Authored<\/strong>/);
  assert.equal(indexState.value,selected); assert.equal(indexState.revision,index.revision);
  const retiredIndex = indexState, retiredCard = live, retiredLookup = live.find.listeners.click();
  indexState = {}; live = mountedIndex(); const currentLookup = live.find.listeners.click();
  indexReplies[5](latest); await currentLookup;
  indexReplies[4](index); await retiredLookup;
  assert.equal(retiredIndex.index,undefined); assert.equal(retiredCard.list.children.length,0);
  assert.equal(indexState.index,latest); assert.match(live.list.text,/New note/);
  await retiredCard.find.listeners.click(); assert.equal(indexCalls.length,6);
  console.log('Decision proposal view: all assertions passed');
}
main().catch(error => {console.error(error);process.exitCode=1;});
