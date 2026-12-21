'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
let activeElement;
class Node {
  constructor(tag) { this.tagName = tag; this.children = []; this.listeners = {}; this.textContent = ''; this.value = ''; this.dataset = {}; this.isConnected = true; }
  append(...nodes) { this.children.push(...nodes); }
  setAttribute() {}
  focus() { if (!this.disabled) { this.focused = true; activeElement = this; } }
  get childElementCount() { return this.children.length; }
  addEventListener(type, fun) { this.listeners[type] = fun; }
  contains(node) { return this === node || this.children.some(child => child.contains(node)); }
  replaceChildren(...nodes) {
    if (this.children.some(child => child.contains(activeElement))) activeElement = undefined;
    this.children = nodes;
  }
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
const externalRefusal = {kind:'input',scope:'code',path:'notes/endpoint.json',state:'refused',reason:'external-source-not-listed'};
const scopedFiles = view.render({...record,comparison:{...record.comparison,state:'partial',files:[
  {kind:'evidence',scope:'project',path:externalRefusal.path,state:'unchanged'},
  externalRefusal,
  {...externalRefusal,reason:'source-outside-code-paths'},
  {...externalRefusal,scope:'project'}, // A mismatched scope must not get the code-only explanation.
  {...externalRefusal,state:'unavailable'},
]}});
const scopedRows = scopedFiles.children[1].children[1].children.at(-1).children;
const explicitExternal = /This external code file is not individually listed at the compared revision\. Check the committed source selection\./;
assert.match(scopedRows[0].text,/Supporting evidence: +project: notes\/endpoint\.json.*File check: +Unchanged/);
assert.doesNotMatch(scopedRows[0].text,/Reason|not individually listed/);
assert.match(scopedRows[1].text,/Selected input: +code: notes\/endpoint\.json.*File check: +Refused/);
assert.match(scopedRows[1].text,explicitExternal);
assert.match(scopedFiles.children.at(-1).text,/"reason": "external-source-not-listed"/);
assert.match(scopedRows[2].text,/Reason: +source-outside-code-paths/);
for (const row of scopedRows.slice(3)) assert.match(row.text,/Reason: +external-source-not-listed/);
for (const row of scopedRows.slice(2)) assert.doesNotMatch(row.text,explicitExternal);
const handoffEligible = {...record, proposal:{...record.proposal,project:{id:'1'.repeat(32),path:"studies/étude's space"}},
  proposal_source:{...record.proposal_source, blob:'d'.repeat(40),sha256:'e'.repeat(64)}};
const handoff = value => view.render(value).children.find(node => node.className === 'proposal-handoff');
const referenceField = value => handoff(value)?.children[2].children[0];
const reference = referenceField(handoffEligible);
assert.equal(reference.readOnly,true);
assert.equal(reference.tagName,'textarea');
assert.equal(reference.rows,5);
assert.equal(referenceField(handoffEligible).value,[
  "Project path in Git: studies/étude's space", 'Proposal name: review', 'Proposal note (relative to notes/): review.json',
  'Proposal revision: '+'b'.repeat(40),
  'Compared revision: '+'c'.repeat(40),
].join('\n'));
assert.match(handoff(handoffEligible).text,/Share pinned proposal.*for review only, not approval or authorization to run.*Pinned proposal reference/);
assert.equal(referenceField(handoffEligible).listeners.click,undefined);
assert.doesNotMatch(reference.value,/Authored|Proposed test|Check the corrected file|^tu /);
const exact64 = handoffEligible.proposal_source.revision.repeat(2).slice(0,64);
assert.match(referenceField({...handoffEligible,proposal_source:{...handoffEligible.proposal_source,revision:exact64,blob:'6'.repeat(64)},
  comparison:{...handoffEligible.comparison,revision:'7'.repeat(64)}}).value,/Compared revision: 7{64}$/);
assert.doesNotMatch(reference.value,/1{32}|d{40}|e{64}/);
const scoped = value => ({...handoffEligible,proposal:{...record.proposal,project:{id:'1'.repeat(32),path:value}}});
assert.match(referenceField(scoped('.')).value,/^Project path in Git: \.\n/);
assert.match(referenceField(scoped('second')).value,/^Project path in Git: second\nProposal name: review\n/);
assert.equal(referenceField({...handoffEligible,proposal:record.proposal}).value,
  ['Proposal name: review','Proposal note (relative to notes/): review.json',
    'Proposal revision: '+'b'.repeat(40),'Compared revision: '+'c'.repeat(40)].join('\n'));
for (const path of ['',null,17,'/private/root','C:/private/root','C:\\private\\root','../second','a/../b','a/./b',
  'a//b','a/','a\\other','a\nforged','a\tb','a\u2028b','a\u202eb','\ud800','s'.repeat(513)])
  assert.equal(handoff(scoped(path)),undefined,path);
const noExtra = "Project path in Git: studies/étude's space\nProposal name: review\n" +
  'Proposal note (relative to notes/): review.json\nProposal revision: '+'b'.repeat(40);
for (const comparison of [
  null,{state:'checked',revision:'b'.repeat(40)},{state:'checked',revision:'b'.repeat(64)},
  {state:'checked',revision:'c'.repeat(40)+'\n'},{state:'partial',revision:'c'.repeat(40)},
  {state:'unavailable',revision:'c'.repeat(40)},{state:'refused',revision:'c'.repeat(40)},
  {state:'checked',revision:{untrusted:'text'}},
]) {
  const field = referenceField({...handoffEligible,comparison});
  assert.equal(field.rows,4);
  assert.equal(field.value,noExtra);
}
for (const source of [
  {path:'notes/../review.json'},{path:'notes/archive/review.json'},{path:'notes/δοκιμή.json'},{path:'notes/<script>.json'},
  {path:'notes/review.json\n'},{path:'notes/review\n.json'},{path:'/private/path.json'},
  {path:'other/review.json'},{path:'notes/Review.json'}, {path:'notes/'+'r'.repeat(81)+'.json'},
  {revision:'HEAD'},{revision:'b'.repeat(39)},{revision:'b'.repeat(40)+'\n'},
  {blob:'d'.repeat(64)},{blob:'d'.repeat(40)+'\n'},{sha256:'e'.repeat(40)},{sha256:{}},
]) assert.equal(handoff({...handoffEligible,proposal_source:{...handoffEligible.proposal_source,...source}}),undefined);
for (const original of [{state:'unavailable'}, {state:'refused'}, {state:'not-checked'}, null])
  assert.equal(handoff({...handoffEligible,original}),undefined);
assert.equal(handoff({...handoffEligible,scientific_verification:true}),undefined);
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
  const defaultRecord = {...record, comparison:{...record.comparison,revision:record.proposal_source.revision}};
  pending = form.listeners.submit(submit); finish(defaultRecord); await pending;
  assert.deepEqual(Object.keys(calls[1][1]), ['name','revision']);
  assert.match(status.text,/No work was approved or launched/);
  assert.equal(saved.value, defaultRecord); root = mount(); assert.match(root.text,/No work was approved or launched/);
  // A correct note/source match is not enough to reuse the selected comparison.
  for (const [requested,returned,reopen] of [
    ['',record.comparison,true],
    ['5'.repeat(40),record.comparison,true],
    ['5'.repeat(40),undefined,true],
    ['5'.repeat(40),{state:'unavailable',reason:'unknown-commit',revision:'5'.repeat(40),files:[]},false],
    ['5'.repeat(40),{state:'refused',reason:'project-mismatch',revision:'5'.repeat(40),files:[]},false],
    ['5'.repeat(40),{state:'not-checked',revision:'5'.repeat(40),files:[]},false],
  ]) {
    const calls=[], variant={...handoffEligible,comparison:returned};
    if (returned?.state==='not-checked') variant.original={state:'refused',reason:'pin-mismatch'};
    const state={name:'review',revision:'b'.repeat(40),compare_to:requested};
    const pane=view.mount((op,args)=>{calls.push([op,args]);return Promise.resolve(variant);},state);
    const [selection,status,opened]=pane.children.slice(2);
    await selection.listeners.submit(submit);
    assert.deepEqual(JSON.parse(JSON.stringify(calls)), [['decision_review_proposal',{
      name:'review',revision:'b'.repeat(40),...(requested ? {compare_to:requested} : {})}]]);
    if (reopen) {
      assert.match(status.text,/response does not match the selected Git note and comparison revision/);
      assert.equal(state.value,undefined);
      assert.equal(opened.children.length,0);
      assert.doesNotMatch(pane.text,/Pinned proposal reference|Selected changes|Keep as comparison/);
    } else {
      assert.equal(state.value,variant);
      assert.match(status.text,/Proposal reopened/);
      assert.match(opened.text,new RegExp(requested));
    }
  }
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
  const withTarget = { ...defaultRecord, proposal: { ...record.proposal, target:{reference:'steps/followup'} },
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
  const planButton = panel => panel.children.find(child => child.tagName === 'button');
  const planLive = panel => panel.children.at(-2);
  const planOutputOf = panel => panel.children.at(-1);
  const planStatus = planLive(pcontent.children[1]), planOutput = planOutputOf(pcontent.children[1]);
  const previewButton = planButton(pcontent.children[1]);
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
  const privateCalls = [];
  const privateView = view.mount(async (...args) => {
    privateCalls.push(args);
    return { ...planResult, counts: {build:1,built:0,blocked:0,'set-up':0,ready:1},
      steps: [{reference:'environments/python',action:'ready'},{reference:'steps/followup',action:'build'}],
      notice:'No work was requested or approved. Review this target’s pinned private input in a private local Tuldok profile on the authorized machine. This preview does not verify the input contents. Keep paths local and approve any execution separately.' };
  }, {name:'review',revision:'b'.repeat(40),value:withTarget});
  const privatePanel = privateView.children[4].children[1];
  assert.equal(privateCalls.length,0);
  assert.doesNotMatch(privatePanel.text,/pinned private input/);
  await planButton(privatePanel).listeners.click();
  assert.deepEqual(JSON.parse(JSON.stringify(privateCalls)), [['decision_proposal_plan',{name:'review',revision:'b'.repeat(40)}]]);
  assert.match(privatePanel.text,/1 to build · 0 reused · 0 blocked · 0 need setup/);
  assert.match(privatePanel.text,/No work was requested or approved.*pinned private input.*authorized machine.*does not verify.*approve any execution separately/);

  const changingPlans = [], selectionState = {name:'review',revision:'b'.repeat(40),value:withTarget};
  let selectionBucket = selectionState;
  const selectionMount = () => {
    const bucket = selectionBucket;
    return view.mount((op,args)=>new Promise(resolve=>changingPlans.push({op,args,resolve})),
      bucket, () => selectionBucket === bucket);
  };
  let selectionCard=selectionMount();
  const planOf = card => card.children[4].children[1];
  const detached = planOf(selectionCard), pendingPlan = planButton(detached).listeners.click();
  selectionCard = selectionMount();
  let visible = planOf(selectionCard);
  assert.equal(planButton(visible).disabled,true);
  assert.match(planLive(visible).text,/Rechecking the pinned files/);
  await planButton(visible).listeners.click(); assert.equal(changingPlans.length,1);
  changingPlans[0].resolve(planResult); await pendingPlan;
  assert.match(planOutputOf(visible).text,/Reused run/);
  assert.equal(planOutputOf(detached).children.length,0);
  selectionCard = selectionMount(); visible = planOf(selectionCard);
  assert.match(planOutputOf(visible).text,/Reused run/);
  const stalePlan = planButton(visible).listeners.click(), previousForm = selectionCard.children[2];
  const nextName = previousForm.children[0].children[0];
  nextName.value='other'; nextName.listeners.input();
  nextName.value='review'; nextName.listeners.input();
  const newOpen = previousForm.listeners.submit(submit);
  changingPlans[2].resolve(withTarget); await newOpen;
  visible = planOf(selectionCard);
  changingPlans[1].resolve(planResult); await stalePlan;
  assert.equal(planOutputOf(visible).children.length,0,'Old preview cannot be applied after selection changes away and back.');
  const retiredPlan = planButton(visible).listeners.click();
  selectionBucket = {}; selectionCard = selectionMount();
  changingPlans[3].resolve(planResult); await retiredPlan;
  assert.equal(selectionState.planValue,undefined);
  assert.equal(selectionCard.children[4].children.length,0);
  const question = '<strong>Authored</strong>';
  const shortTest = 'Inspect unavailable observations.';
  const fullExcerpt = '🧪'.repeat(239) + '…';
  const index = {format:'tuldok_decision_proposal_index_v1', revision:'3'.repeat(64), state:'authored-unchecked',
    scientific_verification:false, truncated:true, proposals:[
      {name:'use-this',question,next_test:shortTest},
      {name:'use-other',question,next_test:fullExcerpt,preview_truncated:true},
      {name:'literal',question:'A literal example',next_test:'<img src=x>' + String.fromCharCode(10) + '<script>'},
      {name:'unknown-test',question:'Malformed optional excerpt',next_test:{text:'Do not show this.'}},
      {name:'long-test',question:'Overlong optional excerpt',next_test:'X'.repeat(241)},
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
  assert.match(live.fstatus.text,/Authored previews only, not approval requests/);
  assert.match(live.list.text,/Some committed notes were not checked/);
  assert.doesNotMatch(live.list.text,/Invalid selector|Do not show this|X{241}/);
  assert.equal(first.list.children.length,0);
  const cards = live.list.children.at(-1).children, [aCard,bCard,literal,invalid,overlong] = cards;
  assert.equal(cards.length,5);
  assert.equal(aCard.children[0].text,bCard.children[0].text);
  assert.match(aCard.text,/Authored next test: +Inspect unavailable observations/);
  assert.equal(bCard.children[1].children[0].textContent,'Authored next test: ');
  assert.equal(bCard.children[1].children[1].textContent,fullExcerpt);
  assert.match(bCard.text,/Preview shortened/);
  assert.equal(bCard.children[1].className,'decision-authored');
  assert.match(literal.text,/<img src=x>[\s\S]*<script>/);
  assert.equal(literal.children[1].children[1].tagName,'#text');
  for (const card of [invalid,overlong]) assert.doesNotMatch(card.text,/Authored next test/);
  assert.match(fs.readFileSync(path.join(__dirname,'../static/project-workspace/decision-review.css'),'utf8'),
    /\.decision-reference, \.decision-authored \{ overflow-wrap: anywhere/);
  assert.equal(indexCalls.length,2,'Excerpts use the index reply, not a new request.');
  live.iForm.children[2].children[0].value = 'a'.repeat(40);
  aCard.children.find(node => node.tagName === 'button').listeners.click();
  assert.equal(indexCalls.length,2); assert.match(live.iStatus.text,/Reopen to check/);
  assert.equal(live.iForm.children[3].focused,true);
  const reopening = live.iForm.listeners.submit(submit);
  assert.deepEqual(JSON.parse(JSON.stringify(indexCalls[2])), ['decision_review_proposal',
    {name:'use-this',revision:index.revision}]);
  indexReplies[2]({...record, proposal_source:{revision:index.revision,path:'notes/use-this.json'},
    comparison:{...record.comparison,revision:index.revision}}); await reopening;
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
  const pin = (path, hex, scope = 'project', repo = 'project/' + path) =>
    ({path,scope,repository_path:repo,blob:hex.repeat(40),sha256:hex.repeat(64)});
  function proposal(label, hex, selection, original = 'checked', context = 'c') {
    return {...record, original:{state:original}, comparison:{state:'checked',revision:context.repeat(40),files:[]},
      proposal_source:{path:`notes/${label}.json`,revision:hex.repeat(40),blob:hex.repeat(40)},
      proposal:{...record.proposal, project:{id:'1'.repeat(32),path:'project'}, next_test:`Next for ${label}`, rationale:`Rationale for ${label}`,
        rule:pin('rule.json','a'), inputs:[], evidence:[], ...selection}};
  }
  const a = {...proposal('alpha','a',{evidence:[pin('retained.json','b')],inputs:[pin('cases.csv','3','code','src/cases.csv')],
    target:{reference:'steps/a',definition:pin('steps/a.json','4')}}),
    prepared_target:{state:'blocked',reason:'selected-files-changed'}};
  const b = {...proposal('beta','b',{evidence:[pin('alternate.json','c')],inputs:[pin('cases.csv','5','code','src/cases.csv')],
    target:{reference:'steps/b',definition:pin('steps/b.json','4')}},'checked','d'),
    prepared_target:{state:'ready-for-preview'}};
  const authoredUnavailable = proposal('unavailable','e',{inputs:[pin('cases.csv','f','code','src/cases.csv')]},'unavailable');
  const u = {...authoredUnavailable,comparison:{...authoredUnavailable.comparison,state:'not-checked'}};
  const pairCalls = [], pairReplies = []; let pairState = {value:a,name:'alpha',revision:a.proposal_source.revision};
  const pairMount = () => {
    const bucket = pairState;
    return view.mount((...args) => {pairCalls.push(args); return new Promise(resolve=>pairReplies.push(resolve));},
      bucket, () => pairState === bucket);
  };
  let pair = pairMount(), comparison = pair.children.at(-1);
  const keep = comparison.children[2];
  keep.focus(); keep.listeners.click();
  assert.equal(activeElement, pair.children[5].children[0], 'Keeping moves focus to the existing finder.');
  assert.match(pair.children.at(-2).text,/Proposal kept/);
  assert.equal(pairCalls.length,0); assert.equal(pairState.anchor,a);
  assert.match(comparison.text,/This is the kept proposal/);
  const focused = activeElement;
  pair=pairMount(); comparison=pair.children.at(-1);
  assert.equal(activeElement,focused,'A background remount never moves focus.');
  assert.match(comparison.text,/notes\/alpha.json/,'The exact anchor survives an Overview redraw.');
  async function reopenAs(value) {
    const form = pair.children[2];
    form.children[0].children[0].value = value.proposal_source.path.slice(6,-5);
    form.children[1].children[0].value = value.proposal_source.revision;
    form.children[2].children[0].value = value.comparison.revision;
    const pending = form.listeners.submit(submit);
    assert.match(comparison.text,/Reopen this note with a different Git revision/);
    pairReplies.at(-1)(value); await pending;
  }
  function startPair(value) {
    const form = pair.children[2];
    form.children[0].children[0].value = value.proposal_source.path.slice(6,-5);
    form.children[1].children[0].value = value.proposal_source.revision;
    form.children[2].children[0].value = value.comparison.revision;
    return form.listeners.submit(submit);
  }
  const detachedDuringOpen = comparison, openPair = startPair(b);
  pair = pairMount(); comparison = pair.children.at(-1);
  assert.equal(pair.children[2].children[3].disabled,true);
  assert.match(pair.children[3].text,/Reading the pinned proposal/);
  const duplicate = pair.children[2].listeners.submit(submit); await duplicate;
  assert.equal(pairCalls.length,1);
  pairReplies[0](b); await openPair;
  assert.doesNotMatch(detachedDuringOpen.text,/Next for beta/);
  assert.equal(pair.children[2].children[3].disabled,false);
  for (const label of ['Kept proposal','Open proposal','Next for alpha','Next for beta','Rationale for alpha','Rationale for beta','steps/a','steps/b',
      'Different exact file pin','Only in the kept proposal','Only in the open proposal','Preview blocked',
      'Ready to review a preview','Separate checks use different revisions',
      'src/cases.csv','3'.repeat(40),'5'.repeat(40),'c'.repeat(40),'d'.repeat(40),'No scientific ranking']) {
    assert.ok(comparison.text.includes(label),label);
  }
  assert.match(comparison.text,/Identical original pins:\s*1/);
  assert.deepEqual(pairCalls.map(row=>row[0]),['decision_review_proposal']);
  assert.equal(pairState.anchor,a);
  await reopenAs(u);
  assert.match(comparison.text,/Pin differences unavailable/);
  assert.match(comparison.text,/Next for unavailable/);
  assert.doesNotMatch(comparison.text,/Different exact file pin|Identical original pins/);
  const other = {...b, proposal:{...b.proposal, project:{id:'2'.repeat(32),path:'project'}}};
  await reopenAs(other); assert.match(comparison.text,/not be matched to the same project/);
  assert.doesNotMatch(comparison.text,/Different exact file pin|Next for beta/);
  const clear = comparison.children[2];
  clear.focus(); clear.listeners.click();
  assert.equal(activeElement,comparison.children[2],'Clearing focuses the replacement Keep button.');
  assert.match(pair.children.at(-2).text,/Kept proposal cleared/);
  assert.equal(pairState.anchor,undefined); assert.equal(pairState.value,other);
  const beforeRollover = comparison.children[2], retiredPair = pairState;
  pairState = {}; pair = pairMount();
  assert.equal(pair.children.at(-1).hidden,true);
  beforeRollover.listeners.click();
  assert.equal(retiredPair.anchor,undefined); assert.equal(pairState.anchor,undefined);
  assert.deepEqual(pairCalls.map(row=>row[0]),Array(3).fill('decision_review_proposal'));
  pairState = {anchor:a}; pair = pairMount(); comparison = pair.children.at(-1);
  const older = startPair(b);
  pair = pairMount(); comparison = pair.children.at(-1);
  const changed = pair.children[2].children[0].children[0];
  changed.value = 'unavailable'; changed.listeners.input();
  const newer = startPair(u);
  pairReplies[4](u); await newer;
  pairReplies[3](b); await older;
  assert.match(comparison.text,/Next for unavailable/);
  assert.doesNotMatch(comparison.text,/Next for beta/);
  const wrongNote = startPair(b);
  pairReplies[5](a); await wrongNote;
  assert.equal(pairState.value,undefined);
  assert.match(pair.children[3].text,/does not match the selected Git note/);
  const ending = startPair(b), endedState = pairState;
  pairState = {}; pair = pairMount();
  pairReplies[6](b); await ending;
  assert.equal(endedState.value,undefined); assert.equal(pair.children.at(-1).hidden,true);
  pairState = {anchor:a}; pair=pairMount();
  const clearingOnlyAnchor = pair.children.at(-1).children[2];
  clearingOnlyAnchor.focus(); clearingOnlyAnchor.listeners.click();
  assert.equal(activeElement,pair.children[2].children[3],'Without an open note, Clear focuses Reopen instead.');
  assert.equal(pair.children.at(-1).hidden,true);
  assert.equal(pairCalls.length,7,'Keep and Clear never call the service.');
  pairState = {anchor:a}; pair=pairMount();
  const whileReopening = startPair(b);
  assert.equal(pair.children[2].children[3].disabled,true);
  const clearWhileReading = pair.children.at(-1).children[2];
  clearWhileReading.focus(); clearWhileReading.listeners.click();
  assert.equal(activeElement,pair.children[2].children[0].children[0],
    'Clear during Reopen focuses the always-enabled name input, not the disabled submit button.');
  assert.equal(pairState.anchor,undefined);
  assert.equal(pairCalls.length,8);
  pairReplies[7](b); await whileReopening;
  assert.equal(activeElement,pair.children[2].children[0].children[0],
    'Completion does not move keyboard focus again.');
  // Simultaneously unavailable preferred controls must not strand focus.
  pair.children[5].children[0].disabled=true;
  pair.children[2].children[3].disabled=true;
  const keepWhileBusy=pair.children.at(-1).children[2];
  keepWhileBusy.focus(); keepWhileBusy.listeners.click();
  assert.equal(activeElement,pair.children[2].children[0].children[0]);
  assert.equal(pairCalls.length,8);
  const link = pin('notes/prior-report.json','c');
  const linkedCases = [
    {state:'unavailable',reason:'unknown-commit',description:/lacks the report’s historical Git revision/},
    {state:'refused',reason:'stale',description:/differs from its committed evidence/}
  ];
  for (const {state,reason,description} of linkedCases) {
    const left = {...a, proposal:{...a.proposal,comparison_report:link},
      original:{state:'checked',comparison_report:{state,reason}},
      comparison:{...a.comparison,files:[{kind:'comparison-report',path:link.path,state:'unchanged'}]},
      prepared_target:{state:'blocked',reason:'comparison-report-not-checked'}};
    const right = {...b, proposal:{...b.proposal,comparison_report:link},
      original:{state:'checked',comparison_report:{state:'checked',revision:'f'.repeat(40)}}};
    pairState = {anchor:left,value:right}; pair=pairMount();
    comparison=pair.children.at(-1);
    const [kept, open] = comparison.children.at(-1).children[0].children;
    assert.match(kept.text,description);
    assert.doesNotMatch(kept.text,/Rechecked against its own historical/);
    assert.match(open.text,/Rechecked against its own historical/);
    assert.doesNotMatch(open.text,description);
    assert.match(comparison.text,/Identical original pins:\s*2/);
    assert.match(comparison.text,/File identity does not establish whether a linked report was rechecked/);
  }
  const reportEvidenceGuide = /Some selected comparison evidence could not be found at the report’s recorded Git revision\. Check its benchmark, subject, and metric selections against the committed evidence\./;
  const missingReportEvidence = {...a, proposal:{...a.proposal,comparison_report:link},
    original:{state:'checked',comparison_report:{state:'refused',reason:'not-found'}},
    comparison:{...a.comparison,files:[{kind:'comparison-report',scope:link.scope,path:link.path,state:'unchanged',
      original_blob:link.blob,current_blob:link.blob}]},
    prepared_target:{state:'blocked',reason:'comparison-report-not-checked'}};
  const refusedReport = view.render(missingReportEvidence).text;
  assert.match(refusedReport,/Linked historical comparison.*Report check: +Refused/);
  assert.match(refusedReport,reportEvidenceGuide);
  assert.match(refusedReport,/A plan cannot be previewed from this proposal until its linked report can be rechecked/);
  assert.doesNotMatch(refusedReport,/Missing historical revision|wider ordinary plan/);
  for (const report of [{state:'unavailable',reason:'not-found'}, {state:'refused',reason:'stale'}]) {
    assert.doesNotMatch(view.render({...missingReportEvidence,
      original:{state:'checked',comparison_report:report}}).text,reportEvidenceGuide);
  }
  assert.doesNotMatch(view.render({...missingReportEvidence,proposal:a.proposal}).text,reportEvidenceGuide);
  const deletedLater = {...missingReportEvidence,
    original:{state:'checked',comparison_report:{state:'checked',revision:'e'.repeat(40)}},
    comparison:{...missingReportEvidence.comparison,files:[{...missingReportEvidence.comparison.files[0],
      state:'missing',current_blob:null}]},
    prepared_target:{state:'blocked',reason:'selected-files-changed'}};
  const historicalStillChecked = view.render(deletedLater).text;
  assert.match(historicalStillChecked,/Rechecked against its own historical Git evidence.*File check: +Missing/);
  assert.doesNotMatch(historicalStillChecked,reportEvidenceGuide);
  // The note stays fixed while the optional comparison commit changes.
  const sameName = 'same-note', selectedPath = 'notes/selected.csv';
  const selectedPins = [
    ['rule', pin('notes/rule.json','1')],
    ['evidence', pin('notes/evidence.json','2')],
    ['input', pin(selectedPath,'3')],
    ['input', pin(selectedPath,'4','code','code/' + selectedPath)],
    ['target', pin('steps/same.json','5')],
  ];
  const basis = 'a'.repeat(40), noteRevision = 'b'.repeat(40);
  const firstCheck = 'c'.repeat(40), nextCheck = 'd'.repeat(40);
  const sameNote = proposal(sameName,'b',{basis_revision:basis,rule:selectedPins[0][1],
    evidence:[selectedPins[1][1]],inputs:[selectedPins[2][1],selectedPins[3][1]],
    target:{reference:'steps/same',definition:selectedPins[4][1]}});
  sameNote.original.revision = basis;
  sameNote.proposal_source.sha256 = '6'.repeat(64);
  function checkAt(revision, status = 'unchanged', codeBlob = selectedPins[3][1].blob) {
    const files = selectedPins.map(([kind,p]) => ({kind,path:p.path,scope:p.scope,
      state:'unchanged',original_blob:p.blob,current_blob:p.blob}));
    files[3] = {...files[3],state:status,current_blob:codeBlob};
    return {...sameNote,comparison:{state:'checked',revision,files}};
  }
  const olderCheck = checkAt(firstCheck), newerCheck = checkAt(nextCheck,'changed','7'.repeat(40));
  const readChecks = [];
  const prior = {value:olderCheck,name:sameName,revision:noteRevision,compare_to:firstCheck};
  const paired = view.mount((name,args) => {
    readChecks.push([name,args]); return newerCheck;
  },prior);
  const sameReview = paired.children.at(-1);
  const discoverable = /Reopen this note with a different Git revision in Compare to another commit, or open a different committed proposal/;
  assert.match(sameReview.text, discoverable);
  sameReview.children[2].listeners.click();
  assert.match(paired.children.at(-2).text,/Proposal kept/);
  assert.match(paired.children.at(-2).text, discoverable);
  assert.match(sameReview.text,/This is the kept proposal. Comparing file checks requires different Git revisions and complete results/);
  assert.match(sameReview.text, discoverable);
  const compareField = paired.children[2].children[2].children[0];
  compareField.value = nextCheck; compareField.listeners.input();
  await paired.children[2].listeners.submit(submit);
  assert.deepEqual(JSON.parse(JSON.stringify(readChecks)), [
    ['decision_review_proposal',{name:sameName,revision:noteRevision,compare_to:nextCheck}],
  ]);
  assert.equal(prior.anchor,olderCheck);
  for (const label of ['Same authored proposal; separate selected-file checks.', 'Kept check revision:', firstCheck,
    'Open check revision:', nextCheck, 'code: '+selectedPath, 'Kept file check:  Unchanged',
    'Open file check:  Changed', 'Not a scientific comparison or approval.'])
    assert.ok(sameReview.text.includes(label), label);
  assert.doesNotMatch(sameReview.text,/This is the kept proposal|Identical original pins|project: notes\/selected\.csv/);
  const samePair = (kept, open) => view.mount(() => assert.fail('Comparing must not call the service'),
    {anchor:kept,value:open}).children.at(-1).text;
  const laterChange = checkAt('e'.repeat(40),'changed','8'.repeat(40));
  const differentBytes = samePair(newerCheck,laterChange);
  assert.match(differentBytes,/Kept file check: +Changed/);
  assert.match(differentBytes,/Open file check: +Changed/);
  assert.match(differentBytes,/Different Git blobs were reported/);
  assert.match(samePair(olderCheck,checkAt(nextCheck)),/No difference was reported in these selected file statuses or Git blobs/);
  assert.match(samePair(olderCheck,checkAt(nextCheck,'missing',null)),/Open file check: +Missing/);
  for (const bad of [olderCheck,
    {...newerCheck,comparison:undefined},
    {...newerCheck,comparison:{...newerCheck.comparison,revision:'invalid'}},
    {...newerCheck,comparison:{...newerCheck.comparison,state:'unavailable',files:[]}},
    {...newerCheck,comparison:{...newerCheck.comparison,files:newerCheck.comparison.files.slice(1)}},
    {...newerCheck,comparison:{...newerCheck.comparison,files:newerCheck.comparison.files.map((row,i) =>
      i === 3 ? {...row,original_blob:'8'.repeat(40)} : row)}},
    {...newerCheck,comparison:{...newerCheck.comparison,files:newerCheck.comparison.files.map((row,i) =>
      i === 3 ? {...row,scope:'project'} : row)}},
    {...newerCheck,comparison:{...newerCheck.comparison,files:newerCheck.comparison.files.map((row,i) =>
      i === 3 ? {...row,state:'missing'} : row)}},
    {...newerCheck,proposal_source:{...newerCheck.proposal_source,sha256:undefined}},
  ]) {
    const text = samePair(olderCheck,bad);
    assert.match(text,/This is the kept proposal. Comparing file checks requires different Git revisions and complete results/);
    assert.match(text, discoverable);
    assert.doesNotMatch(text,/Same authored proposal; separate selected-file checks|Kept file check/);
  }
  // A kept alternative is never the target of the current proposal's preview control.
  const blockedProjectReport = {...b,
    original:{state:'checked', comparison_report:{state:'unavailable',reason:'unknown-commit'}},
    proposal:{...b.proposal,comparison_report:link},
    prepared_target:{state:'blocked',reason:'comparison-report-not-checked'}};
  const previewCases = [
    [blockedProjectReport, /The linked historical comparison is unavailable/],
    [{...blockedProjectReport, original:{state:'checked', comparison_report:{state:'refused',reason:'stale'}}},
      /The linked historical comparison did not pass its check/],
    [{...blockedProjectReport, prepared_target:{state:'blocked',reason:'selected-files-changed'}}, null],
    [{...blockedProjectReport, original:{state:'checked', comparison_report:{state:'checked'}}}, null],
  ];
  for (const [opened,warning] of previewCases) {
    const outbound=[];
    const root=view.mount((operation,args) => {
      outbound.push([operation,args]); return Promise.reject({code:'comparison-report-not-checked'});
    }, {anchor:a,value:opened,name:'beta',revision:b.proposal_source.revision});
    assert.equal(outbound.length,0);
    assert.match(root.children.at(-1).text,/Proposed target: +steps\/a/);
    const action = planOf(root);
    assert.match(action.text,/Open proposal target: +steps\/b/);
    assert.doesNotMatch(action.text,/steps\/a/);
    assert.match(action.text,/This preview does not request, approve or launch work/);
    if (warning) assert.match(action.text,warning);
    else assert.doesNotMatch(action.text,/The linked historical comparison/);
    assert.equal(planButton(action).textContent,'Preview proposed target');
    assert.ok(!planButton(action).disabled);
    await planButton(action).listeners.click();
    assert.deepEqual(JSON.parse(JSON.stringify(outbound)),[
      ['decision_proposal_plan',{name:'beta',revision:b.proposal_source.revision}],
    ]);
    assert.match(planLive(action).text,/Preview unavailable/);
  }
  // Neither the delivery comparison nor a changed historical comparison proves currentness.
  const deliveryCheck = checkAt(noteRevision);
  const changedBase = checkAt(nextCheck);
  const changedTarget = {...changedBase, comparison:{...changedBase.comparison, files:changedBase.comparison.files.map(row =>
    row.kind === 'target' ? {...row,state:'changed',current_blob:'7'.repeat(40)} : row)}};
  const checkoutRevision = 'e'.repeat(40);
  const checkoutTarget = {...changedTarget, comparison:{...changedTarget.comparison, revision:checkoutRevision,
    files:changedTarget.comparison.files.map(row => row.kind === 'target' ? {...row,current_blob:'8'.repeat(40)} : row)}};
  const advice = 'Use Find committed proposals to confirm the checkout’s Git revision. If it differs from the displayed comparison, enter it in Compare to another commit and reopen the same note with its original proposal revision.';
  const currentCheckCalls = [];
  let problem = 'selected-files-changed';
  const currentCheck = view.mount((operation,args) => {
    currentCheckCalls.push([operation,args]);
    if (operation === 'decision_proposal_plan') return Promise.reject({code:problem});
    if (operation === 'decision_proposal_index') return Promise.resolve({...index,revision:checkoutRevision,proposals:[]});
    assert.equal(operation,'decision_review_proposal'); // No automatic discovery or plan after Reopen.
    return Promise.resolve(args.compare_to === checkoutRevision ? checkoutTarget : args.compare_to ? changedTarget : deliveryCheck);
  }, {name:sameName,revision:noteRevision,value:deliveryCheck,anchor:changedTarget});
  const currentForm = currentCheck.children[2], currentCompare = currentForm.children[2].children[0];
  const clickCurrentPreview = async () => {
    const action = planOf(currentCheck);
    await planButton(action).listeners.click();
    return planLive(action).text;
  };
  assert.deepEqual(currentCheckCalls,[]);
  assert.ok((await clickCurrentPreview()).includes(advice),'An already kept comparison is not the open comparison.');
  currentCompare.value = nextCheck; currentCompare.listeners.input();
  await currentForm.listeners.submit(submit);
  assert.match(currentCheck.children[4].children[0].text,/File check: +Changed/);
  assert.ok((await clickCurrentPreview()).includes(advice),'Historical differences do not establish currentness.');
  await currentCheck.children[5].children[0].listeners.click();
  assert.ok(currentCheck.children[5].text.includes(checkoutRevision));
  assert.equal(currentCompare.value,nextCheck,'Discovery does not change the selected comparison.');
  currentCompare.value = checkoutRevision; currentCompare.listeners.input();
  await currentForm.listeners.submit(submit);
  assert.ok((await clickCurrentPreview()).includes(advice),'The advice is conditional even after comparing to the explicitly found revision.');
  currentCompare.value = ''; currentCompare.listeners.input();
  await currentForm.listeners.submit(submit);
  assert.ok((await clickCurrentPreview()).includes(advice),'Clearing and reopening cannot reuse a previous difference.');
  problem = 'dirty';
  assert.match(await clickCurrentPreview(),/Selected files have uncommitted edits/);
  assert.doesNotMatch(planLive(planOf(currentCheck)).text,/Use Find committed proposals/);
  assert.deepEqual(JSON.parse(JSON.stringify(currentCheckCalls)), [
    ['decision_proposal_plan',{name:sameName,revision:noteRevision}],
    ['decision_review_proposal',{name:sameName,revision:noteRevision,compare_to:nextCheck}],
    ['decision_proposal_plan',{name:sameName,revision:noteRevision}],
    ['decision_proposal_index',{}],
    ['decision_review_proposal',{name:sameName,revision:noteRevision,compare_to:checkoutRevision}],
    ['decision_proposal_plan',{name:sameName,revision:noteRevision}],
    ['decision_review_proposal',{name:sameName,revision:noteRevision}],
    ['decision_proposal_plan',{name:sameName,revision:noteRevision}],
    ['decision_proposal_plan',{name:sameName,revision:noteRevision}],
  ]);
  {
    // Two independently authored same-title steps. A kept alternative cannot drive the shortcut.
    const name = 'steer', liveCommit = '4'.repeat(40), pinnedCommit = '5'.repeat(40);
    const step = 'steps/selected', alternative = 'steps/alternative';
    const source = {path:'notes/steer.json',revision:pinnedCommit,blob:'6'.repeat(40),sha256:'7'.repeat(64)};
    const selected = {...record, proposal:{...record.proposal, question:'Same title', target:{reference:step}},
      proposal_source:source, comparison:{state:'checked',revision:pinnedCommit,files:[]},
      prepared_target:{state:'ready-for-preview',reference:step,reason:null,revision:pinnedCommit}};
    const kept = {...selected, proposal:{...selected.proposal,target:{reference:alternative}},
      proposal_source:{...source,path:'notes/other.json',blob:'8'.repeat(40)}};
    const ready = {...planResult, target:step, proposal_source:source, planning_revision:liveCommit, state:'ready',
      counts:{build:1,blocked:0,'set-up':0,ready:1,built:0},
      steps:[{reference:'environments/cpu',action:'ready'},{reference:step,action:'build'}]};
    const targetOf = card => planOutputOf(planOf(card)).children[0]?.children
      .find(n => n.dataset.key === 'decision-proposal-current-step');
    let allowed = true, activeCard = true;
    const routes = [], exact = [];
    const options = {allowed: () => allowed, open: ref => routes.push(ref)};
    async function planCard(reply, open = selected, access = options) {
      const card = view.mount(async (...args) => {
        exact.push(args);
        if (reply instanceof Error) throw reply;
        return reply;
      }, {name,revision:pinnedCommit,value:open,anchor:kept}, () => activeCard, access);
      assert.equal(targetOf(card),undefined, 'Opening a checked note does not arm navigation.');
      await planButton(planOf(card)).listeners.click();
      return card;
    }
    const exactCard = await planCard(ready);
    const shortcut = targetOf(exactCard);
    assert.equal(shortcut.textContent,'Open current step editor');
    assert.equal(shortcut.type,'button');
    assert.match(exactCard.text,/separate review.*does not carry over this Git check or start a plan/);
    assert.deepEqual(routes,[]);
    assert.deepEqual(JSON.parse(JSON.stringify(exact)), [['decision_proposal_plan',{name,revision:pinnedCommit}]]);
    shortcut.listeners.click();
    assert.deepEqual(routes,[step]);
    assert.equal(exact.length,1,'A shortcut only selects the definition; it performs no plan/read/mutation itself.');
    allowed = false; shortcut.listeners.click();
    assert.equal(targetOf(await planCard(ready)),undefined);
    allowed = true; activeCard = false; shortcut.listeners.click();
    activeCard = true; shortcut.isConnected = false; shortcut.listeners.click();
    assert.deepEqual(routes,[step],'Revoked, replaced-session, and detached controls are inert.');
    const obsoleteCard = await planCard(ready);
    const obsolete = targetOf(obsoleteCard);
    const input = obsoleteCard.children[2].children[0].children[0];
    input.value = 'other'; input.listeners.input();
    obsolete.listeners.click();
    assert.deepEqual(routes,[step],'Reopening or changing the name retires the old control.');
    let settle;
    const late = view.mount(() => new Promise(resolve => { settle = resolve; }),
      {name,revision:pinnedCommit,value:selected,anchor:kept}, () => true, options);
    const waiting = planButton(planOf(late)).listeners.click();
    const lateName = late.children[2].children[0].children[0];
    lateName.value = 'other'; lateName.listeners.input();
    settle(ready); await waiting;
    assert.ok(!late.text.includes('Open current step editor'),'A late previous result cannot arm the editor link.');

    for (const response of [
      Object.assign(Error('detail withheld'),{code:'dirty'}),
      Object.assign(Error('detail withheld'),{code:'selected-files-changed'}),
      Object.assign(Error('detail withheld'),{code:'stale'}),
      {...ready,state:'blocked',notice:'Review pinned private files on the authorized machine.'},
      {...ready,counts:{...ready.counts,build:0,built:1},steps:[{reference:step,action:'built'}]},
      {...ready,target:alternative},
      {...ready,proposal_source:{...source,path:'notes/other.json'}},
      {...ready,proposal_source:{...source,sha256:'9'.repeat(64)}},
      {...ready,planning_revision:'HEAD'},
      {...ready,steps_omitted:1},
      {...ready,steps:[...ready.steps,{reference:alternative,action:'build'}]},
    ]) assert.equal(targetOf(await planCard(response)),undefined);
    for (const reference of ['steps/a\n','steps/a,b','recipes/a','steps/a/other']) {
      const wrong = {...selected,proposal:{...selected.proposal,target:{reference}},
        prepared_target:{...selected.prepared_target,reference}};
      assert.equal(targetOf(await planCard({...ready,target:reference,steps:[{reference,action:'build'}]},wrong)),undefined);
    }
    assert.equal(targetOf(await planCard(ready, {...selected,prepared_target:{
      ...selected.prepared_target,state:'blocked',reason:'selected-files-changed'}})),undefined);
    assert.deepEqual(routes,[step]);
  }
  {
    const revision = 'b'.repeat(40), planning = 'a'.repeat(40), run = 'e'.repeat(32);
    const name = 'review', ref = 'steps/exact', source = {path:'notes/review.json',revision,
      blob:'d'.repeat(40),sha256:'3'.repeat(64)};
    const value = {...record,proposal:{...record.proposal,target:{reference:ref}},proposal_source:source,
      comparison:{state:'checked',revision:'b'.repeat(40),files:[]},
      prepared_target:{state:'ready-for-preview',reference:ref,reason:null,revision}};
    const built = {reference:ref,action:'built',reused_run:run,exploratory:false};
    const ready = {...planResult,target:ref,proposal_source:source,planning_revision:planning,state:'ready',
      counts:{build:0,built:1,blocked:0,'set-up':0,ready:1},steps:[{reference:'environments/cpu',action:'ready'},built]};
    const calls = [], navigation = [];
    let current = true;
    const mountReuse = (response = ready, state = {name,revision,value}) => view.mount(async (...args) => {
      calls.push(args); return response;
    },state,() => current,null,id => navigation.push(id));
    const findRun = card => planOutputOf(planOf(card)).children[0]?.children
      .find(node => node.dataset.key === 'decision-proposal-reused-run');
    const preview = async (response, state) => {
      const card = mountReuse(response,state);
      assert.equal(findRun(card),undefined);
      await planButton(planOf(card)).listeners.click();
      return card;
    };
    const state = {name,revision,value};
    const exact = await preview(ready,state);
    assert.match(exact.text,/0 to build · 1 reused.*not a check of current results/);
    assert.deepEqual(JSON.parse(JSON.stringify(calls)),[['decision_proposal_plan',{name,revision}]]);
    const control = findRun(exact);
    assert.equal(control.type,'button');
    assert.equal(control.textContent,'Open reused run');
    current = false; control.listeners.click(); current = true;
    control.isConnected = false; control.listeners.click(); control.isConnected = true;
    assert.deepEqual(navigation,[]);
    control.listeners.click(); control.listeners.click();
    assert.deepEqual(navigation,[run]);
    assert.equal(calls.length,1,'The control only navigates to the exact existing Train run.');
    assert.equal(findRun(mountReuse(ready,state)),undefined,'Remembered preview text is not a fresh navigation receipt.');
    const reopened = await preview(ready,state);
    const superseded = findRun(reopened);
    mountReuse(ready,state); superseded.listeners.click();
    assert.deepEqual(navigation,[run],'A replaced card cannot navigate even if its old DOM is still attached.');
    const change = await preview(ready);
    const changing = findRun(change), field = change.children[2].children[0].children[0];
    field.value = 'other'; field.listeners.input(); changing.listeners.click();
    assert.deepEqual(navigation,[run]);
    let resolve;
    const waitingState = {name,revision,value};
    const pending = view.mount(() => new Promise(done => { resolve = done; }),
      waitingState, () => true, null, id => navigation.push(id));
    const finishing = planButton(planOf(pending)).listeners.click();
    const redraw = mountReuse(ready,waitingState);
    resolve(ready); await finishing;
    assert.match(redraw.text,/Preview read.*0 to build · 1 reused/);
    assert.equal(findRun(redraw),undefined,'A result crossing a remount is displayed but does not arm a stale control.');
    const exploratory = await preview({...ready,steps:[{...built,exploratory:true}]});
    assert.match(exploratory.text,/Reused record is exploratory or adopted/);
    assert.ok(findRun(exploratory),'An explicitly identified exploratory run is inspectable, not promoted.');
    const malformed = ['e'.repeat(31),run.toUpperCase(),run+'\n','run:'+run,null,{}];
    for (const result of [
      ...malformed.map(reused_run => ({...ready,steps:[{...built,reused_run}]})),
      {...ready,state:'blocked'},
      {...ready,steps_omitted:1},
      {...ready,steps:[built,{...built,reference:'steps/unrelated'}]},
      {...ready,steps:[built,{reference:'steps/unrelated',action:'build'}]},
      {...ready,steps:[{...built,exploratory:undefined}]},
      {...ready,steps:[{...built,reference:'steps/unrelated'}]},
      {...ready,proposal_source:{...source,sha256:'7'.repeat(64)}},
      {...ready,planning_revision:'HEAD'},
    ]) assert.equal(findRun(await preview(result)),undefined);
    for (const retiredValue of [
      {...value,scientific_verification:true},
      {...value,comparison:{...value.comparison,state:'partial'}},
      {...value,prepared_target:{...value.prepared_target,state:'blocked',reason:'selected-files-changed'}},
    ]) assert.equal(findRun(await preview(ready,{name,revision,value:retiredValue})),undefined);
  }
  console.log('Decision proposal view: all assertions passed');
}
main().catch(error => {console.error(error);process.exitCode=1;});
