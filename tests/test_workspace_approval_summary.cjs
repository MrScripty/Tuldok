'use strict';
// Controlled renderer test; loads the production summary and controls without a server or approval.
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');

class Node {
  constructor(tag, text = '') {
    this.tagName = tag.toUpperCase(); this.textContent = text; this.children = []; this.listeners = {}; this.dataset = {};
    this.classList = {add() {}, toggle() {}, contains() { return false; }}; this.style = {};
  }
  appendChild(node) { this.children.push(node); node.parentNode = this; return node; }
  before(node) {
    const siblings = this.parentNode.children;
    siblings.splice(siblings.indexOf(this),0,node);
    node.parentNode = this.parentNode;
  }
  get firstChild() { return this.children[0]; }
  get childElementCount() { return this.children.length; }
  hasChildNodes() { return !!this.textContent || this.children.length > 0; }
  append(...nodes) { this.children.push(...nodes); }
  prepend(...nodes) { this.children.unshift(...nodes); }
  insertBefore(node, before) { this.children.splice(this.children.indexOf(before),1,node); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute(key, value) { (this.attributes ||= {})[key] = value; }
  getAttribute(key) { return this.attributes?.[key]; }
  removeAttribute(key) { if (this.attributes) delete this.attributes[key]; }
  addEventListener(type, callback) { this.listeners[type] = callback; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  get text() { return [this.textContent, ...this.children.map(node => node.text)].join(' ').trim(); }
  get buttons() { return this.tagName === 'BUTTON' ? [this] : this.children.flatMap(node => node.buttons); }
}
const owner = {kind:'owner', scopes:['inspect','edit','approve-execution']};
const inspector = {kind:'agent', scopes:['inspect']};
// Scope tuple issued to the authenticated editor in browser_access.cjs.
const editor = {kind:'agent', scopes:['inspect','edit']};
let identity = owner;
const document = {
  createElement:tag => new Node(tag), createElementNS:(_,tag) => new Node(tag), createTextNode:text => new Node('#text',text),
  createDocumentFragment:() => new Node('#document'), querySelectorAll:() => [],
};
const window = {TuldokAuth:{identity:() => identity, fetch:() => assert.fail('A summary or its navigation must not send a request.')},
  LabTree:{build:() => ({nodes:[],byId:new Map()})}};
const context = vm.createContext({document,window,innerWidth:1000,getComputedStyle:()=>({paddingLeft:'20'}),console});
for (const file of ['charts.js','adapter.js','actions.js','screens.js']) {
  const source = path.join(__dirname,'../static/project-workspace',file);
  vm.runInContext(fs.readFileSync(source,'utf8'),context,{filename:source});
}
const {needs} = window.TuldokProject, {needControls} = window.LabActions, {needsList} = window.LabScreens;
const opening = {summary:{}, status:{unsaved:[],removed:[],added:[],changed:[],missing:[],irregular:[]},
  environments:[],runs:[],shaped:{}};
const ready = {state:'awaiting-approval', every:false, requested_by:{label:'The same agent'},
  requested_at:'2026-12-20T16:00:00Z'};
const common = ['steps/first','steps/second','steps/third'];
// Deliberately equal prefixes: shortened IDs would leave these two cards indistinguishable.
const a = {...ready,id:'a'.repeat(31)+'1',targets:[...common,'steps/alternative-a']};
const b = {...ready,id:'a'.repeat(31)+'2',targets:[...common,'steps/alternative-b']};
const routes = [];
const render = requests => needsList(needs({...opening,requests}), n => needControls(n,(...args) => routes.push(args))).children;
const labels = row => row.buttons.map(button => button.textContent);
const pair = render([a,b]);
assert.equal(pair.length,2);
assert.notEqual(pair[0].text,pair[1].text);
for (const [row,request] of pair.map((row,i) => [row,[a,b][i]])) {
  assert.ok(row.text.includes(request.id));
  assert.match(row.text,/Not all targets are shown here/);
  assert.match(row.text,/steps\/first, steps\/second, steps\/third and 1 more/);
  assert.doesNotMatch(row.text,/steps\/alternative-/);
  assert.deepEqual(labels(row),['Review all 4 requested targets on Train']);
  row.buttons[0].listeners.click();
}
assert.deepEqual(routes,[['train','request:'+a.id],['train','request:'+b.id]]);
const fourPlus = render([{...a,targets:[...a.targets,'steps/another']}])[0];
assert.deepEqual(labels(fourPlus),['Review all 5 requested targets on Train']);
const short = {...a, targets:common};
const [continued] = render([{...short,targets:['recipes/fit'],
  continuation:{run:'c'.repeat(32),step:4,identity:'d'.repeat(64)}}]);
assert.deepEqual(labels(continued),['Review request on Train']);
assert.match(continued.text,/checkpoint/i);
for (const full of [short,{...short,targets:common.slice(0,1)}]) {
  const [row] = render([full]);
  assert.deepEqual(labels(row),['Approve','Decline','Open on Train']);
  assert.ok(!row.text.includes(full.id));
}
const unverifiable = [
  {...a,every:true}, {...a,every:true,targets:undefined}, {...a,every:undefined},
  {...a,targets:undefined}, {...a,targets:null}, {...a,targets:'steps/first'}, {...a,targets:{}},
  {...a,targets:[]}, {...a,targets:['steps/first','steps/first']},
  {...a,targets:[...common,'steps/first']}, {...a,targets:[...common,null]}, {...a,targets:['steps/first',{}]},
  {...a,targets:['not-a-target/first']}, {...a,targets:['steps/First']}, {...a,targets:['steps/first\n']},
  {...a,targets:['steps/one/two']}, {...a,targets:['steps/'+'a'.repeat(121)]},
  {...a,targets:Array.from({length:51},(_,i) => 'steps/t'+i)},
];
for (const request of unverifiable) {
  const [row] = render([request]);
  assert.ok(row.text.includes(request.id));
  assert.deepEqual(labels(row),['Review request on Train']);
  assert.doesNotMatch(row.text,/Review all \d+| and \d+ more|\[object Object\]/);
}
for (const valid of ['datasets/data-0','recipes/fit-one','benchmarks/score.1','steps/eval_1','sweeps/sweep-v1']) {
  assert.deepEqual(labels(render([{...short,targets:[valid]}])[0]),['Approve','Decline','Open on Train']);
}
identity = inspector;
assert.deepEqual(labels(render([a])[0]),['Review all 4 requested targets on Train']);
assert.deepEqual(labels(render([unverifiable[0]])[0]),['Review request on Train']);
assert.deepEqual(labels(render([short])[0]),['Open on Train']);
assert.deepEqual(render([{...a,state:'queued'}])[0].buttons,[]);
assert.equal(routes.length,2);
console.log('Needs you shows the exact request and routes truncated target lists to Train without approval controls.');

// Different IDs can describe the same target, actor label and displayed day, despite distinct code modes.
const duplicateA = {...short, id:'f'.repeat(31)+'1', targets:['steps/first'], scratch:false};
// Use the same instant, so the visible day agrees in every time zone.
const duplicateB = {...duplicateA, id:'f'.repeat(31)+'2', scratch:true};
const duplicateC = {...duplicateA, id:'f'.repeat(31)+'3', scratch:'false'};
const copyOfA = {...duplicateA};
const spacedA = {...duplicateA, requested_by:{label:'Research Agent'}};
const spacedB = {...duplicateB, requested_by:{label:'Research  Agent'}};
const nonbreaking = {...duplicateB, requested_by:{label:'Research Agent'}};
const testRequests = (requests, dispatch) => needsList(needs({...opening,requests,
  status:{...opening.status,changed:['steps/first']}}), n => needControls(n,dispatch)).children;
for (const role of [owner,inspector]) {
  identity = role;
  for (const inputs of [
    [duplicateA,duplicateB,duplicateC],
    [duplicateC,duplicateB,duplicateA],
    [duplicateA,duplicateB,copyOfA],
    [spacedA,spacedB],
  ]) {
    const visits = [], shown = testRequests(inputs,(...args)=>visits.push(args));
    assert.equal(shown.length,inputs.length+1,'Keep every visible pending card and the disk-change notice.');
    assert.match(shown.at(-1).text,/file changed on disk.*steps\/first/);
    for (const [i, entry] of inputs.entries()) {
      const row = shown[i];
      assert.ok(row.text.includes(entry.id));
      assert.match(row.text,/Another pending request has the same summary/);
      assert.ok(row.text.includes('asked by '+entry.requested_by.label+' on '),'Preserve authored label bytes.');
      if (entry.scratch === true) assert.match(row.text,/Working files \(scratch\)/);
      else if (entry.scratch === false) assert.match(row.text,/Committed code/);
      else assert.doesNotMatch(row.text,/Working files|Committed code/);
      assert.doesNotMatch(row.text,/stale|needs to rebuild|clean checkout/i);
      assert.deepEqual(labels(row),['Review request on Train']);
      row.buttons[0].listeners.click(); // Local route spy only; never run a request.
    }
    assert.deepEqual(visits,inputs.map(entry=>['train','request:'+entry.id]));
  }
}
const keepUnique = [
  [{...duplicateB,state:'queued'}],
  [{...duplicateB,requested_at:'2026-12-24T17:25:00Z'}],
  [{...duplicateB,requested_by:{label:'Different visible actor'}}],
  [{...nonbreaking,requested_by:{label:'The'+String.fromCharCode(160)+'same agent'}}],
  [{...duplicateB,targets:['steps/distinct']}],
  [{...duplicateB,targets:['steps/first','steps/first']}],
  [copyOfA],
];
identity = owner;
for (const controls of keepUnique) {
  const [row] = testRequests([duplicateA,...controls],()=>assert.fail('No navigation needed'));
  assert.deepEqual(labels(row),['Approve','Decline','Open on Train']);
  assert.doesNotMatch(row.text, /Another pending request has the same summary/);
  assert.ok(!row.text.includes(duplicateA.id));
}
const [literalNonbreaking] = testRequests([spacedA,nonbreaking],()=>assert.fail('No navigation needed'));
assert.deepEqual(labels(literalNonbreaking),['Approve','Decline','Open on Train']);
identity = inspector;
console.log('Needs you routes matching visible summaries to their distinct exact request drawers without a quick decision.');

// Exercise the real assessment renderer and the existing ordinary Save control for each role.
const matrixScript = path.join(__dirname,'../static/project-workspace/matrix.js');
vm.runInContext(fs.readFileSync(matrixScript,'utf8'),context,{filename:matrixScript});
const tabs = path.join(__dirname,'../static/project-workspace/tabs.js');
const tabsSource = fs.readFileSync(tabs,'utf8'), exposeFixture = '  S.paint = paint;';
assert.ok(tabsSource.includes(exposeFixture));
vm.runInContext(tabsSource.replace(exposeFixture, '  S.assessmentFixture = assessmentSection; S.comparisonChartFixture = chartSection;\n' +
  '  S.checkedReportFixture = checkedReport; S.receiptResultFixture = receiptResult;\n' + exposeFixture),
  context,{filename:tabs});
const savedDecisionScreen = window.LabScreens.savedDecision;
// Existing chart response: the server has stripped the legacy producer's recipe and title.
const errorMetric = {id:'error',title:'Absolute error',better:'lower'};
const chartData = {form:'comparison',statistic:'median',subject_count:2,missing:[],group:null,
  metric:errorMetric,metrics:[errorMetric],unbound:['fit-a'],rows:[
    {subject:'fit-a',title:'fit-a',recipe:null,group:'',values:{error:2}},
    {subject:'fit-managed',title:'Managed fit',recipe:'recipes/fit-a',group:'',values:{error:2}},
  ]};
const chartView = {byName:new Map([
  ['fit-a',{key:'recipes/fit-b',full:'Replacement recipe B'}],
  ['fit-managed',{key:'recipes/fit-a',full:'Managed fit A'}],
])};
const visited = [];
const comparisonChart = window.LabScreens.comparisonChartFixture(
  {reference:'charts/score-compare',title:'Compare errors',data:chartData},chartView,
  {sel:null,group:'',inspect:(...args)=>visited.push(args)});
const chartRows = comparisonChart.children[1].children[0].children[0].children[1].children;
assert.equal(chartRows.length,2);
assert.equal(chartRows[0].children[0].children[0].text,'fit-a');
assert.match(chartRows[0].children[0].text,/Some summaries for this subject lack producer evidence/);
assert.doesNotMatch(comparisonChart.text,/Replacement recipe B/);
assert.equal(chartRows[1].children[0].text,'Managed fit A');
for (const row of chartRows) {
  assert.equal(row.children[1].text,'2');
  assert.equal(row.children[1].title,'Best of the column, lower is better');
}
function inertComparisonRow(row) {
  assert.deepEqual(row.buttons,[]);
  assert.equal(row.listeners.click,undefined);
  assert.equal(row.dataset.key,undefined);
  assert.doesNotMatch(row.className || '',/rowbtn|is-sel/);
}
function activateBound(row, metricIndex) {
  assert.equal(row.children[0].buttons[0].type,'button');
  const metricControl = row.children[metricIndex].buttons[0];
  assert.equal(metricControl.type,'button');
  row.listeners.click();
  metricControl.listeners.click({stopPropagation(){}});
}
assert.deepEqual(visited,[]);
inertComparisonRow(chartRows[0]);
activateBound(chartRows[1],1);
assert.deepEqual(visited,[['recipes/fit-a','error','','median'],['recipes/fit-a','error','','median']]);

// An undrawn legacy count-zero group marks the subject unbound while another
// group's score can still be displayed. The payload has no per-row binding.
const groupedChart = window.LabScreens.comparisonChartFixture(
  {reference:'charts/grouped-score-compare',title:'Grouped errors',
    data:{...chartData,group:'region',rows:chartData.rows.map(row => ({...row,group:'north'}))}},
  chartView,{sel:'recipes/fit-b',group:'region=north',inspect:(...args)=>visited.push(args)});
const groupedRows = groupedChart.children[1].children[0].children[0].children[1].children;
assert.equal(groupedRows[0].children[0].children[0].text,'fit-a');
assert.match(groupedRows[0].children[0].text,/Some summaries for this subject lack producer evidence/);
assert.doesNotMatch(groupedChart.text,/Historical|Replacement recipe B/);
assert.equal(groupedRows[0].children[1].text,'north');
assert.equal(groupedRows[0].children[2].text,'2');
assert.equal(groupedRows[1].children[0].text,'Managed fit A');
inertComparisonRow(groupedRows[0]);
activateBound(groupedRows[1],2);
assert.deepEqual(visited.slice(2),[['recipes/fit-a','error','region=north','median'],['recipes/fit-a','error','region=north','median']]);

// The backend's subject-wide unbound flag covers ranking, scatter, and progression too.
const plotNames = {legacy:'legacy',bound:'Managed fit A'};
const legacy = {subject:'legacy',title:plotNames.legacy,recipe:null,value:2,x:4,count:12,
  frontier:true,trained_at:null,best_so_far:2};
const managed = {subject:'bound',title:'Managed fit',recipe:'recipes/fit-a',value:3,x:2,count:12,
  frontier:true,trained_at:'2026-12-19',best_so_far:2};
const missingMap = {subject:'unmapped',title:'Unmapped score',recipe:'recipes/not-in-view',value:4,x:5,count:2,
  frontier:false,trained_at:null,best_so_far:2};
const plotView = {byName:new Map([
  ['legacy',{key:'recipes/current',name:'legacy',full:'Replacement recipe',short:'Replacement',title:'Replacement recipe',kind:'refinement',model:true}],
  ['bound',{key:'recipes/fit-a',name:'bound',full:plotNames.bound,short:'Managed',title:plotNames.bound,kind:'refinement',model:true}],
])};
const flatPlot = node => [node,...node.children.flatMap(flatPlot)];
const only = (items, where) => { const found = items.filter(where); assert.equal(found.length,1); return found[0]; };
for (const form of ['ranking','tradeoff','progression']) {
  const plotRef='charts/scores-'+form, reads=[], selected=[];
  const data={form,statistic:'median',metric:errorMetric,metric_x:{id:'time',title:'Time',better:'lower'},
    subject_count:3,missing:[],group:null,title:'Scores',unbound:['legacy'],
    series:[{group:'',points:[legacy,managed,missingMap]}]};
  const shown=window.LabScreens.comparisonChartFixture({reference:plotRef,title:'Scores',data},plotView,{
    sel:'subject:legacy',group:'',width:700,tables:true,show:()=>true,
    ivs:{of:subject=>{reads.push(subject);return [1,4];},
      frontiers:new Map([[plotRef,{pairs:[{subjects:['legacy','bound'],separated:false}]}]])},
    inspect:(...args)=>selected.push(args),
  });
  const nodes=flatPlot(shown);
  const hit = name => only(nodes,node=>node.getAttribute('data-id')===name);
  const historic=hit('subject:legacy'), bound=hit('recipes/fit-a'), unmapped=hit('subject:unmapped');
  assert.doesNotMatch(shown.text,/Replacement recipe/);
  assert.equal(unmapped.getAttribute('role'),'img');
  assert.match(unmapped.getAttribute('aria-label'),/Unmapped score/);
  assert.doesNotMatch(unmapped.getAttribute('aria-label'),/lack producer evidence/);
  assert.equal(unmapped.listeners.click,undefined);
  assert.equal(unmapped.listeners.keydown,undefined);
  assert.match(historic.getAttribute('aria-label'),/legacy, .*2.*Some summaries for this subject lack producer evidence/);
  assert.equal(historic.getAttribute('role'),'img');
  assert.equal(historic.getAttribute('tabindex'),0);
  const panel = only(nodes,node=>node.dataset.series==='');
  const svg = only(panel.children,node=>node.tagName==='SVG');
  panel.getBoundingClientRect = svg.getBoundingClientRect = () => ({left:0,top:0,width:700,height:340});
  svg.viewBox = {baseVal:{width:700,height:340}};
  for (const interaction of ['pointerenter','focus']) {
    historic.listeners[interaction]();
    assert.match(panel._tip.node.text,/^legacy .*Some summaries for this subject lack producer evidence/);
    assert.doesNotMatch(panel._tip.node.text,/Replacement recipe/);
    panel._tip.hide();
  }
  assert.equal(historic.listeners.click,undefined);
  assert.equal(historic.listeners.keydown,undefined);
  assert.equal(nodes.some(node=>node.getAttribute('class')==='sel'),false);
  assert.equal(bound.getAttribute('role'),'button');
  bound.listeners.click();
  bound.listeners.keydown({key:'Enter',preventDefault(){}});
  bound.listeners.keydown({key:' ',preventDefault(){}});
  const row=only(nodes,node=>node.tagName==='TR' && node.children[0]?.text.startsWith('legacy'));
  assert.match(row.text,/legacy.*Some summaries for this subject lack producer evidence.* 2/);
  assert.deepEqual(row.buttons,[]);
  assert.equal(row.listeners.click,undefined);
  const unmappedRow=only(nodes,node=>node.tagName==='TR' && node.children[0]?.text==='Unmapped score');
  assert.deepEqual(unmappedRow.buttons,[]);
  assert.equal(unmappedRow.listeners.click,undefined);
  const boundRow=only(nodes,node=>node.tagName==='TR' && node.children[0]?.text==='Managed fit');
  boundRow.listeners.click();
  if(form==='tradeoff') {
    assert.equal(nodes.filter(node=>node.getAttribute('aria-label')==='Inspect cases for Replacement recipe').length,0);
    const chip=only(nodes,node=>node.getAttribute('aria-label')==='Inspect cases for '+plotNames.bound);
    chip.listeners.click();
    boundRow.children[2].buttons[0].listeners.click({stopPropagation(){}});
    assert.deepEqual(selected.pop(),['recipes/fit-a','time','','median']);
    assert.ok(nodes.some(node=>node.getAttribute('class')==='frontier'),'Historical points remain on the drawn frontier.');
    assert.ok(!nodes.some(node=>node.getAttribute('class')==='nsig'),'Do not attach local pair evidence to an unbound point.');
  }
  assert.equal(selected.length,form==='tradeoff'?5:4);
  assert.ok(selected.every(route=>route[0]==='recipes/fit-a' && route[1]==='error'));
  assert.deepEqual(reads,form==='ranking'?['bound']:[]);
  if(form==='ranking') {
    assert.doesNotMatch(historic.getAttribute('aria-label'),/95% interval/);
    assert.match(bound.getAttribute('aria-label'),/95% interval/);
  }
  if(form==='progression') assert.ok(nodes.some(node=>node.getAttribute('class')==='best'),'Historical values still contribute to the drawn series.');
}

const study = {name:'score',title:'Exact score'};
const assessed = {metrics:[],objectives:[],reproduction:'matched'};
const renderAssessment = (differs = true, report = assessed) => window.LabScreens.assessmentFixture(study,differs,report);
const assessment = 'Write summary for Git';
const ordinary = () => labels(window.LabActions.stripSave({unsaved:['steps/draft'],removed:[]}));
assert.deepEqual(labels(renderAssessment()),[]);
assert.deepEqual(ordinary(),[]);
identity = editor;
assert.deepEqual(labels(renderAssessment()),[]);
assert.deepEqual(ordinary(),['Save']);
identity = owner;
const offered = renderAssessment();
assert.deepEqual(labels(offered),[assessment]);
const group = offered.children.at(-1);
assert.deepEqual(JSON.parse(JSON.stringify(group._items[0].args())),{publish_results:'score'});
assert.equal(group._items[0].op,'save');
assert.ok(group._items[0].confirm,'The owner must still confirm.');
assert.deepEqual(labels(renderAssessment(false)),[]);
assert.deepEqual(labels(renderAssessment(true,{...assessed,reproduction:'pending'})),[]);
assert.deepEqual(ordinary(),['Save']);
console.log('Assessed Git summary publication is owner-only; ordinary Save remains available to an editor.');

async function objectivePartialMeasurements() {
  const S = window.LabScreens, P = window.TuldokProject;
  const forbidden = () => assert.fail('Rendering must not read, navigate or request work.');
  const validation = ['benchmarks/score'], file = {target:validation[0], subject:'fit-a', name:'results',
    run:'a'.repeat(32), commit:'b'.repeat(40), sha256:'c'.repeat(64), comparison:'observations', state:'matched', producer:'cited-run'};
  file.original = {source:'receipt', run:file.run, commit:file.commit};
  const note = {question:'Does validation repeat?',outcome:'The author says the candidate passed.',
    limitation:'Only the selected evidence.',evidence:'Use the two recorded cases.',next_experiment:'Review the control.'};
  const count = {benchmark:'score',subject:'fit-a',metric:'error',above:2,count:1,cases:2};
  const rule = {title:'Beat zero',subject:'fit-a',metric:'error',at_most:1,baseline:'zero'};
  const selection = {benchmark:'score',subject:'fit-a',metric:'error',case:'y',case_group:'',
    run:file.run,baseline:'zero',baseline_run:'d'.repeat(32)};
  const view = {name:'score',title:'Score',metrics:[errorMetric]};
  const append = Node.prototype.append, read = P.read, call = P.call;
  Node.prototype.append = function(...nodes) { return append.call(this,...nodes.map(n=>typeof n==='string'?new Node('#text',n):n)); };
  P.read = P.call = forbidden;
  try {
    for (const [example, status, expected] of [
      // Stock assessment has a measured candidate, but cannot establish its paired target.
      [{case:'y',value:4,target:null}, 'incomplete', 'y · measured 4 · limit unavailable'],
      [{case:'y',value:0,target:null}, 'incomplete', 'y · measured 0 · limit unavailable'],
      [{case:'y',value:null,target:null}, 'incomplete', 'y · unavailable'],
      [{case:'y',value:4,target:3,selection}, 'missed', 'y · measured 4 · limit 3'],
    ]) {
      const report = {benchmark:'score',reproduction:'undeclared',metrics:[],objectives:[{rule,status,passed:1,cases:2,
        misses: status === 'missed' ? 1 : null,examples:[example]}]};
      const comparison = {state:'matched',validation,files:[file],assessments:[report],studies:{score:view},
        plan:{steps:[],targets:validation,counts:{build:0}},coverage:{validation:'matched',final:'undeclared'},
        receipt_check:{all_files_matched:true},count_checks:[{recorded:count,measured:{count:1,cases:2},state:'matched'}]};
      const train = S.checkedReportFixture({...note,comparison},{},{openBenchmark:forbidden,go:forbidden},forbidden,null,{ui:{}});
      const receipt = S.receiptResultFixture({...comparison,study:note},new Date(0),forbidden,forbidden,forbidden);
      for (const panel of [train,receipt]) {
        assert.match(panel.text,/Author report · interpretation unchecked The author says the candidate passed/);
        assert.match(panel.text,/The local outputs match the receipt.*Count matches/);
        const row = only(flatPlot(panel),n=>n.className==='objective');
        assert.match(row.text,status==='missed'?/1\/2 passed · 1 missed/:/1\/2 · incomplete/);
        assert.equal(only(flatPlot(row),n=>n.className==='mono').text,expected);
        assert.deepEqual(row.buttons.map(b=>b.text),status==='missed'?[expected]:[]);
      }
    }
    const controlFile = {...file,subject:'zero',run:selection.baseline_run};
    const otherFile = {...controlFile,target:'benchmarks/other',run:'e'.repeat(32)};
    const files = [otherFile,file,controlFile].map(f=>({...f,expected:f.sha256,original:{source:'receipt',run:f.run,commit:f.commit}}));
    const runs = Object.fromEntries(files.map(f=>[f.target+'#'+f.subject,{run:f.run,commit:f.commit,files:{[f.name]:f.sha256}}]));
    const objective = {rule,status:'incomplete',passed:1,cases:2,misses:null,examples:[{case:'y',value:4,target:null}]};
    const assessments = [{benchmark:'score',reproduction:'pending',metrics:[],objectives:[objective]}];
    const baseFixture = path.join(__dirname,'fixtures/tuldok_project/buildable/project');
    const benchmark = JSON.parse(fs.readFileSync(path.join(baseFixture,'benchmarks/score.json'),'utf8'));
    const dataset = JSON.parse(fs.readFileSync(path.join(baseFixture,benchmark.run.inputs.data.from+'.json'),'utf8'));
    const recorded = {reference:benchmark.run.inputs.data.from,run:'1'.repeat(32),consumers:[{run:file.run,depth:1},{run:controlFile.run,depth:1}]};
    const newer = {reference:recorded.reference,id:'2'.repeat(32),state:'succeeded',subject:''};
    const shared = {state:'shared',shared:[recorded],without_inputs:[]};
    const comparison = {state:'matched',validation:[...validation,'benchmarks/other'],files,runs,assessments,studies:{score:view},
      plan:{steps:[],targets:[...validation,'benchmarks/other'],counts:{build:0}},
      coverage:{validation:'matched',final:'undeclared'},receipt_check:{all_files_matched:true},shared_inputs:shared};
    const routes = [], act = {openBenchmark:forbidden,go:forbidden,reopen:forbidden,select:id=>routes.push(id),
      keepUI:(key,value)=>{workspace.ui[key]=value;}};
    const opened = {read:Promise.resolve()};
    const workspace = {screen:'train',sel:{},ui:{openedCase:opened}};
    const draw = (changes = {}) => S.checkedReportFixture({...note,comparison:{...comparison,...changes}},
      opened,act,forbidden,null,workspace);
    const actions = node => node.buttons.filter(b=>b.text==='Inspect recorded control run');
    const inputActions = node => node.buttons.filter(b=>b.text==='Inspect recorded input run');
    const upstream = {reference:otherFile.target,run:otherFile.run,selected:true,consumers:[{run:file.run,depth:1}]};
    const linked = draw({shared_inputs:{...shared,shared:[upstream]}});
    assert.match(linked.text,/Selected result used as input/);
    assert.deepEqual(inputActions(linked),[]);
    identity = inspector;
    const [button] = actions(draw());
    assert.equal(button.getAttribute('aria-label'),'Inspect recorded control run for Beat zero · zero');
    button.isConnected = true;
    const otherOrigin = {run:otherFile.run,actor:inspector};
    workspace.ui.fromCase = otherOrigin;
    button.listeners.click();
    assert.deepEqual(routes,['run:'+controlFile.run]);
    assert.equal(workspace.ui.fromCase,otherOrigin,'A different run’s prior case is not consumed by the study control.');
    const matchingOrigin = {run:controlFile.run,actor:inspector};
    workspace.ui.fromCase = matchingOrigin;
    for (const retire of [
      () => { button.isConnected = false; return () => { button.isConnected = true; }; },
      () => { workspace.ui.openedCase = {}; return () => { workspace.ui.openedCase = opened; }; },
      () => { workspace.sel.train = 'run:'+otherFile.run; return () => { delete workspace.sel.train; }; },
      () => { workspace.screen = 'benchmarks'; return () => { workspace.screen = 'train'; }; },
      () => { identity = null; return () => { identity = inspector; }; },
      () => { identity = {...inspector}; return () => { identity = inspector; }; },
    ]) {
      const restore = retire();
      button.listeners.click();
      assert.deepEqual(routes,['run:'+controlFile.run]);
      assert.equal(workspace.ui.fromCase,matchingOrigin,'A retired control must not consume the case origin.');
      restore();
    }
    for (const changes of [
      {files:files.slice(0,2)}, {files:[...files,files[2]]}, {runs:{}},
      {files:[...files.slice(0,2),{...files[2],run:otherFile.run,producer:'different-run'}]},
      {files:[...files.slice(0,2),{...files[2],expected:'f'.repeat(64)}]},
      {files:[...files.slice(0,2),{...files[2],state:'different'}]},
      {files:[...files.slice(0,2),{...files[2],comparison:'bytes'}]},
      {runs:{...runs,'benchmarks/score#zero':{...runs['benchmarks/score#zero'],run:'not-an-exact-id'}}},
      {runs:{...runs,'benchmarks/score#zero':{...runs['benchmarks/score#zero'],commit:'b'.repeat(40)+'\n'}}},
      {assessments:[{...assessments[0],objectives:[{...objective,examples:[{case:'y',value:null,target:null}]}]}]},
      {validation:['benchmarks/other']}, {from_plans:['f'.repeat(32)]}, {receipt_check:{all_files_matched:false}},
    ]) {
      // Keep native displayed ancestry coherent even with a missing check-result row.
      const panel = draw({shared_inputs:undefined,...changes});
      assert.deepEqual(actions(panel),[]);
      assert.deepEqual(inputActions(panel),[]);
    }
    assert.deepEqual(inputActions(draw({runs:{}})),[]);
    assert.deepEqual(inputActions(draw({from_plans:['f'.repeat(32)]})),[]);
    for (const shared_inputs of [
      {state:'no-overlap',description:'No recorded input runs in common.',shared:[],without_inputs:[]},
      {...shared,shared:[{...recorded,consumers:[recorded.consumers[0],{run:otherFile.run,depth:1}]}]},
      {...shared,shared:[{...recorded,consumers:[recorded.consumers[0],{run:controlFile.run,depth:2}]}]},
    ]) assert.deepEqual(inputActions(draw({shared_inputs})),[]);
    const receipt = S.receiptResultFixture({...comparison,study:note},new Date(0),forbidden,forbidden,forbidden);
    assert.deepEqual(actions(receipt),[]);
    assert.deepEqual(inputActions(receipt),[]);
    const [input] = inputActions(draw());
    assert.ok(input,'The exact dataset run that directly fed both selected subjects can be inspected.');
    assert.equal(input.dataset.key,'shared-input-run:'+recorded.run);
    assert.equal(input.getAttribute('aria-label'),'Inspect recorded input run for '+recorded.reference);
    input.isConnected = true;
    const priorRead = opened.read;
    opened.read = Promise.resolve(); input.listeners.click();
    opened.read = priorRead; identity = {...inspector}; input.listeners.click();
    identity = inspector;
    assert.deepEqual(routes,['run:'+controlFile.run],'An old read or actor cannot use the shared input control.');
    input.listeners.click();
    assert.deepEqual(routes,['run:'+controlFile.run,'run:'+recorded.run]);

    // Run the shell's real hash and reopen handlers plus the same-key Train drawer.
    const app = path.join(__dirname,'../static/project-workspace/app.js'), source = fs.readFileSync(app,'utf8');
    const startup = "  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true }); else start();";
    assert.ok(source.includes(startup));
    const elements = new Map(), location = {hash:'#train/'+encodeURIComponent('run:'+controlFile.run)};
    const appWindow = {TuldokProject:P,LabScreens:S,LabActions:window.LabActions};
    const element = id => {
      if (!elements.has(id)) elements.set(id,new Node('div'));
      return elements.get(id);
    };
    element('aside').parentElement = element('drawer');
    vm.runInNewContext(source.replace(startup,'  data.map = {}; window.shell = { state, parse, render };'),
      {window:appWindow,document:{getElementById:element},location},{filename:app});
    const shell = appWindow.shell, calls = [];
    const realOpened = {read:Promise.resolve({...note,comparison})};
    const former = {run:controlFile.run,actor:inspector,inspection:{case:'old-case'}};
    shell.parse();
    shell.state.ui = {openedCase:realOpened,fromCase:former};
    P.read = async (op,args) => {
      if (op === 'run') {
        calls.push([op,args.run]);
        if (args.run === recorded.run) return {id:args.run,reference:recorded.reference,state:'succeeded',
          commit:'3'.repeat(40),settings:dataset.run.settings,product:{directory:'/inert',current:false,outputs:{data:{path:dataset.run.outputs.data.path}}}};
        assert.equal(args.run,controlFile.run);
        return {id:args.run,reference:validation[0],state:'succeeded',subject:'zero'};
      }
      return {runs:{runs:[newer]},build_requests:{requests:[]},environments:{environments:[]}}[op] ?? forbidden();
    };
    P.call = async (op,args) => {
      assert.equal(op,'progress'); assert.ok([controlFile.run,recorded.run].includes(args.run)); calls.push([op,args.run]);
      return {run:{state:'succeeded'}};
    };
    const connected = Object.getOwnPropertyDescriptor(Node.prototype,'isConnected');
    Node.prototype.isConnected = true;
    try {
      const idle = () => new Promise(resolve=>setImmediate(resolve));
      shell.render(); await idle();
      const oldBack = only(element('aside').buttons,b=>b.text==='Back to current case · old-case');
      only(actions(element('main')),()=>true).listeners.click();
      assert.equal(shell.state.ui.fromCase,null);
      oldBack.listeners.click();
      await idle();
      assert.equal(shell.state.ui.openedCase,realOpened);
      assert.equal(shell.state.sel.train,'run:'+controlFile.run);
      assert.ok(!element('aside').buttons.some(b=>b.text.startsWith('Back to ')));
      assert.deepEqual(calls,['run','progress','run','progress'].map(op=>[op,controlFile.run]),
        'Only the existing destination reads redraw the already-open run.');
      only(inputActions(element('main')),()=>true).listeners.click();
      assert.equal(decodeURIComponent(location.hash),'#train/run:'+recorded.run);
      shell.parse(); shell.render(); await idle();
      assert.equal(shell.state.ui.openedCase,realOpened,'The previous study stays open while inspecting the input.');
      assert.match(element('aside').text,/numbers\.json.*no longer current/s);
      assert.deepEqual(calls.slice(4),[['run',recorded.run],['progress',recorded.run]]);
    } finally {
      if (connected) Object.defineProperty(Node.prototype,'isConnected',connected);
      else delete Node.prototype.isConnected;
    }
  } finally {
    Node.prototype.append = append;
    P.read = read;
    P.call = call;
  }
  console.log('Checked reports preserve known measurements. Train opens only the exact recorded control and its verified direct shared input.');
}

// Run the actual Train preview click handler. Only its existing inspect read is allowed.
async function pendingPreview() {
  const id = 'a'.repeat(32), commit = 'b'.repeat(40);
  const counts = {build:1};
  const plan = {counts,notes:[],steps:[{kind:'step',action:'build',number:1,reference:'steps/first'}],
    gpu_steps:0,disk_unknown:1,wall_unknown:1};
  const pending = {id,state:'awaiting-approval',scratch:false,covers:{commit,scratch:false},preview:plan,preview_problem:null};
  const advisory = /This preview does not confirm that the selected code paths are clean[.] Tuldok checks them before starting a committed build/;
  const log = [];
  let reply;
  window.TuldokProject.call = async (operation,args) => {
    assert.equal(operation,'build_request');
    log.push(JSON.parse(JSON.stringify(args)));
    return reply;
  };
  async function open(response, role = inspector) {
    identity = role; reply = response;
    const before = log.length, container = new Node('aside');
    window.LabActions.pendingReview(container,id);
    assert.equal(log.length,before);
    const [button,panel] = container.children; button.isConnected = true;
    assert.ok(panel.hidden);
    await button.listeners.click();
    assert.equal(panel.hidden,false);
    assert.deepEqual(log.slice(before), [role===owner ?
      {request:id,preview:true,include_experiment:true} : {request:id,preview:true}]);
    const shown = panel.text;
    await button.listeners.click(); // Collapse is local.
    assert.ok(panel.hidden);
    assert.equal(log.length,before+1);
    return shown;
  }
  const mixed = {...plan, notes:['Use a separate worktree.'], steps:[
    {kind:'environment',action:'set-up',number:1,reference:'environments/python'},
    ...plan.steps,
    {kind:'step',action:'built',number:3,reference:'steps/baseline'},
  ]};
  for (const [answer, role] of [
    [pending,inspector],
    [{...pending,covers:{...pending.covers,commit:'c'.repeat(64)},preview:mixed},owner],
  ]) {
    const shown = await open(answer,role);
    assert.match(shown,/This plan matches the request. Tuldok checks again at approval/);
    assert.match(shown,advisory);
    assert.doesNotMatch(shown,/checkout (?:is clean|has passed)|queued|approved|launched/i);
  }
  for (const blocked of [
    {...pending,state:'queued'}, {...pending,state:'succeeded'}, {...pending,id:'d'.repeat(32)},
    {...pending,preview:null,preview_problem:'The original plan changed after review.'},
    {...pending,preview_problem:'Stale'}, {...pending,scratch:true}, {...pending,scratch:undefined},
    {...pending,covers:{commit,scratch:true}}, {...pending,covers:{commit}}, {...pending,covers:null},
    {...pending,covers:{commit:null,scratch:false}}, {...pending,covers:{commit:commit+'\n',scratch:false}},
    ...[undefined,false,0,''].map(preview_problem => ({...pending,preview_problem})),
    ...[true,false,0,'false',null].map(scratch => ({...pending,preview:{...plan,scratch}})),
    {...pending,preview:{...plan,counts:{build:0,built:1}}},
    {...pending,preview:{...plan,counts:{build:'1'}}}, {...pending,preview:{...plan,counts:{build:0.5}}},
    {...pending,preview:{...plan,notes:undefined}}, {...pending,preview:{...plan,notes:[27]}},
    {...pending,preview:{...plan,steps:undefined}}, {...pending,preview:{...plan,steps:[]}},
    {...pending,preview:{...plan,steps:[{...plan.steps[0],action:'built'}]}},
    {...pending,preview:{...plan,steps:[...plan.steps,null]}},
    {...pending,preview:{...plan,steps:[...plan.steps,{action:'unknown'}]}},
    {...pending,preview:{...plan,steps:[...plan.steps,{...plan.steps[0],action:['built']}]}},
    {...pending,preview:{...plan,steps:[...plan.steps,...plan.steps]}},
  ]) assert.doesNotMatch(await open(blocked),advisory);
  console.log('Pending Train preview distinguishes confirmed request coverage from the later checkout check.');
}
// The actual Train list and drawer see the same existing inspect receipt. No mutation control is used.
async function stopRequested() {
  const id = 'e'.repeat(32), key = 'request:'+id, P = window.TuldokProject;
  const operator = {kind:'agent',scopes:['inspect','cancel']};
  const readers = [];
  let request;
  P.read = async (operation,args) => {
    readers.push([operation,args && JSON.parse(JSON.stringify(args))]);
    if (operation === 'build_request') return request;
    if (operation === 'build_requests') return {requests:[request]};
    if (operation === 'runs') return {runs:[]};
    if (operation === 'environments') return {environments:[]};
    assert.fail('Unexpected request: '+operation);
  };
  P.call = async () => assert.fail('Rendering stop status must not call a mutation.');
  const find = (node, match) => match(node) ? node : node.children.map(child => find(child,match)).find(Boolean);
  async function train(state, cancel_requested, role, label) {
    identity = role;
    request = {id,state,cancel_requested,targets:['steps/first'],every:false,scratch:false,
      requested_by:{kind:'agent'},runs:[]};
    const expectedCalls = readers.length, main = new Node('main'), drawer = new Node('aside');
    main._view = 'train'; drawer.parentElement = new Node('section');
    const navigate = () => assert.fail('Rendering must not navigate');
    window.LabScreens.train(main,drawer,{sel:{train:key},ui:{}},{go:navigate,select:navigate},{map:{}});
    await new Promise(resolve => setImmediate(resolve));
    const row = find(main,n=>n.dataset.key === 'open-'+key), header = drawer.children[0].children[0];
    const rowState = row.children[0], detailState = header.children[2].children[0];
    assert.equal(rowState.text,label);
    assert.equal(detailState.text,label);
    if (state === 'running') assert.equal(rowState.className,detailState.className);
    const controls = drawer.buttons.filter(button=>!button.hidden).map(button=>button.textContent);
    assert.deepEqual(controls,role===operator && ['running','queued'].includes(state) ? ['Cancel'] : []);
    assert.deepEqual(readers.slice(expectedCalls),[['runs',undefined],['build_requests',undefined],
      ['environments',undefined],['build_request',{request:id}]]);
  }
  await train('running',true,operator,'Stop requested');
  await train('running',true,inspector,'Stop requested');
  for (const flag of [false,undefined,'true',1,null]) await train('running',flag,operator,'running');
  for (const state of ['failed','cancelled','succeeded','expired','queued']) await train(state,true,operator,state);
  console.log('Train shows the recorded cancellation request without claiming terminal status or changing controls.');
}
async function cancelledPlanReturn() {
  const P = window.TuldokProject, S = window.LabScreens;
  const ref = 'steps/retired-eval', plan = 'plan:'+ref;
  const a = 'd'.repeat(31)+'1', b = 'd'.repeat(31)+'2';
  const requestKey = id => 'request:'+id, hash = key => '#train/'+encodeURIComponent(key);
  const cancelled = id => ({id,state:'cancelled',every:false,scratch:false,targets:[ref],
    covers:{commit:'f'.repeat(40),steps:[{reference:ref,subjects:[]}]},runs:[],
    recovery:{message:'The request was cancelled. No run was recorded.',run:null}});
  const failure = {message:'There is no definition '+ref+'.',code:'not-found',references:[ref]};
  const ready = {buildable:true,targets:[ref],blocked_targets:[],notes:[],steps:[],counts:{build:0,blocked:0,'set-up':0,built:0},
    wall_hours:0,wall_unknown:0,disk_gb:0,disk_unknown:0,gpu_steps:0};
  const reads=[], plans=[], listeners={}, location={hash:hash(requestKey(a))};
  let refuse = true;
  P.read = async (name,args) => {
    reads.push([name,args && JSON.parse(JSON.stringify(args))]);
    if (name==='build_request') {
      assert.ok([a,b].includes(args.request));
      return cancelled(args.request);
    }
    return {runs:{runs:[]},build_requests:{requests:[]},environments:{environments:[]}}[name]
      ?? assert.fail('Unexpected read '+name);
  };
  P.call = async (name,args) => {
    assert.equal(name,'plan','Neither a return nor its preview sends an operation to start work');
    plans.push(JSON.parse(JSON.stringify(args)));
    assert.deepEqual(plans.at(-1),{targets:[ref],every:false});
    if (refuse) throw failure;
    return ready;
  };
  const main = new Node('main'), aside = new Node('aside');
  main._view='train'; aside.parentElement=new Node('section');
  const elements=new Map([['main',main],['aside',aside]]);
  const appWindow={TuldokProject:{map:()=>new Promise(()=>{})},LabActions:{connect() {}},
    LabScreens:{theme:{init() {}},icon:()=>new Node('svg')},
    addEventListener:(event,callback)=>{listeners[event]=callback;}};
  const appDocument={querySelector:()=>null,getElementById:key=>{
    if (!elements.has(key)) elements.set(key,new Node('div'));
    return elements.get(key);
  }};
  const app=path.join(__dirname,'../static/project-workspace/app.js');
  const appSource=fs.readFileSync(app,'utf8'), hook="    window.addEventListener('tuldok-session-ended', sessionChanged);";
  assert.ok(appSource.includes(hook));
  vm.runInNewContext(appSource.replace(hook,hook+'\n    data.map = {}; window.fixture = { state, parse, act }; return;'),
    {window:appWindow,document:appDocument,location},{filename:app});
  const {state,parse,act}=appWindow.fixture;
  const render = async () => {
    parse();
    S.train(main,aside,state,act,{map:{byId:new Map()}});
    await new Promise(resolve=>setImmediate(resolve));
    for (const node of aside.buttons) node.isConnected = true;
  };
  const button = text => aside.buttons.find(b=>b.textContent===text && !b.hidden);
  const from = async id => {
    location.hash=hash(requestKey(id));
    await render();
    const before = reads.length, planned=plans.length;
    button('Review a fresh plan').listeners.click();
    assert.equal(location.hash,hash(plan));
    assert.equal(reads.length,before);
    assert.equal(plans.length,planned);
    await render();
    assert.equal(plans.length,planned+1);
  };
  identity = inspector;
  await render();
  const oldRetry=button('Review a fresh plan');
  identity={...inspector};
  oldRetry.listeners.click();
  assert.equal(location.hash,hash(requestKey(a)),'An obsolete actor cannot establish a return origin');
  identity=inspector;
  oldRetry.isConnected=false;
  oldRetry.listeners.click();
  assert.equal(location.hash,hash(requestKey(a)),'A detached retry cannot establish a return origin');
  assert.equal(state.ui.fromCancelledPlan,undefined);
  await from(a);
  assert.match(aside.text,/There is no definition steps.retired-eval/);
  const readCount=reads.length;
  const original=button('Back to request');
  assert.ok(original);
  assert.deepEqual(aside.buttons.filter(b=>!b.hidden).map(b=>b.textContent),['Back to request']);
  original.listeners.click();
  assert.equal(location.hash,hash(requestKey(a)));
  assert.equal(reads.length,readCount,'Only explicit return navigation, no prefetch');
  await render();
  assert.deepEqual(reads.at(-1),['build_request',{request:a}]);

  refuse=false;
  await from(b);
  assert.match(aside.text,/nothing to build/);
  const back=button('Back to request');
  assert.ok(back);
  original.listeners.click();
  assert.equal(location.hash,hash(plan),'An old action cannot substitute a different request for the same plan');
  identity={...inspector};
  back.listeners.click();
  assert.equal(location.hash,hash(plan),'A different identity object retires even an inspector-to-inspector return');
  listeners['tuldok-session']();
  assert.equal(state.ui.fromCancelledPlan,undefined);
  await from(b);
  button('Back to request').listeners.click();
  assert.equal(location.hash,hash(requestKey(b)));
  await render();
  assert.deepEqual(reads.at(-1),['build_request',{request:b}]);

  refuse=true;
  await from(a);
  const abandoned=button('Back to request');
  location.hash='#overview';
  parse();
  abandoned.listeners.click();
  assert.equal(location.hash,'#overview');
  assert.equal(state.ui.fromCancelledPlan,undefined);
  location.hash=hash(plan);
  aside._for=null;
  await render();
  assert.match(aside.text,/There is no definition/);
  assert.equal(button('Back to request'),undefined,'A direct or revisited plan cannot recover an unrelated receipt');
  const choice = {run:'e'.repeat(32),step:8,identity:'a'.repeat(64)};
  const pending = cancelled(a);
  pending.targets = ['recipes/decoder'];
  pending.covers.steps[0].reference = pending.targets[0];
  pending.covers.continuation = choice;
  const priorRead = P.read;
  P.read = async (name,args) => name === 'build_request' ? pending : priorRead(name,args);
  P.call = async (name,args) => {
    assert.equal(name,'plan');
    plans.push(JSON.parse(JSON.stringify(args)));
    throw failure;
  };
  location.hash=hash(requestKey(a));
  await render();
  assert.ok(aside.text.includes(choice.identity));
  button('Review a fresh plan').listeners.click();
  await render();
  assert.deepEqual(plans.at(-1),{targets:pending.targets,every:false,continuation:choice});
  button('Back to request').listeners.click();
  assert.equal(location.hash,hash(requestKey(a)));
  pending.covers.continuation = {...choice,step:2**53};
  await render();
  assert.equal(button('Review a fresh plan'),undefined);
  assert.match(aside.text,/Cannot represent this selection exactly/);
  console.log('Cancelled requests can return from a refused or ordinary plan to their exact receipt without asking for work.');
}
async function runtimePlanRetirement() {
  const P=window.TuldokProject, S=window.LabScreens;
  const priorRead=P.read, priorCall=P.call, previousIdentity=identity;
  const ref='steps/earlier', plan='plan:'+ref, env='environments/lab-cpu', key='env:'+env;
  const other='env:environments/other';
  const plans=[], readEnv=[], fixtureReads=[], listeners={};
  const route=id=>'#train/'+encodeURIComponent(id);
  const location={hash:route(plan)};
  const makePlan={buildable:true,targets:[ref],every:false,blocked_targets:[],notes:[],review:'validation-preview',
    counts:{build:1,'set-up':1,blocked:0,built:0,ready:0},disk_gb:0,disk_unknown:1,wall_hours:0,wall_unknown:1,gpu_steps:0,
    steps:[{reference:env,kind:'environment',number:1,title:'Local CPU',state:'not-set-up',action:'set-up',
      requirements:{python:'3.12',device:'cpu',packages:{}}},
    {reference:ref,kind:'step',number:2,state:'not-built',action:'build',resources:{},
      command:['python','check.py'],environment:env}]};
  let envResponse;
  P.read=async (name,args)=>{
    if (name==='environment') {
      readEnv.push(args.reference);
      return {reference:envResponse || args.reference,title:'Local CPU',state:'not-set-up',python:'3.12',device:'cpu'};
    }
    return {runs:{runs:[]},build_requests:{requests:[]},environments:{environments:[]}}[name] || assert.fail(name);
  };
  P.call=async (op,args)=>{
    assert.equal(op,'plan','Environment return does not make a new execution request or connect anything.');
    plans.push(JSON.parse(JSON.stringify(args))); return makePlan;
  };
  const main=new Node('main'), aside=new Node('aside'); main._view='train'; aside.parentElement=new Node('section');
  const elements=new Map([['main',main],['aside',aside]]);
  const appWindow={TuldokAuth:window.TuldokAuth,TuldokProject:{map:()=>new Promise(()=>{})},LabActions:{connect(){}},
    LabScreens:{theme:{init(){}},icon:()=>new Node('svg')},addEventListener:(e,fn)=>{listeners[e]=fn;}};
  const appDocument={querySelector:()=>null,getElementById:id=>{if (!elements.has(id)) elements.set(id,new Node('div'));return elements.get(id);}};
  const file=path.join(__dirname,'../static/project-workspace/app.js');
  const hook="    window.addEventListener('tuldok-session-ended', sessionChanged);";
  vm.runInNewContext(fs.readFileSync(file,'utf8').replace(hook,hook+
    '\n    data.map = {}; window.fixture = {state, parse, act}; return;'),
    {window:appWindow,document:appDocument,location},{filename:file});
  const {state,parse,act}=appWindow.fixture;
  const render=async () => {
    parse();
    if (state.screen === 'train') S.train(main,aside,state,act,{map:{byId:new Map()}});
    else {aside._for=null; aside.replaceChildren();}
    await new Promise(resolve=>setImmediate(resolve));
    for (const node of aside.buttons) node.isConnected=true;
  };
  const find=key=>aside.buttons.find(node=>node.dataset.key===key && !node.hidden);
  const link=()=>find('plan-env:'+env), back=()=>find('review-runtime-plan');
  async function enter(origin=plan) {
    location.hash=route(origin); await render();
    const before=[plans.length,readEnv.length];
    const button=link(); assert.ok(button); button.listeners.click();
    assert.deepEqual([plans.length,readEnv.length],before,'Only intentional navigation reads after the hash changes.');
    assert.equal(location.hash,route(key)); await render();
    assert.deepEqual(readEnv.slice(before[1]),[env]);
    assert.ok(back()); return back();
  }
  try {
    identity=inspector;
    const first=await enter();
    assert.equal(state.ui.runtimePlan.actor,identity);
    assert.match(aside.text,/Return to steps\/earlier to check the work again/);
    const reads=[plans.length,readEnv.length];
    aside._again='control'; await render(); aside._again=null;
    assert.ok(back(),'A re-render after an environment check retains the genuine return.');
    assert.equal(plans.length,reads[0]); assert.equal(readEnv.length,reads[1]+1);
    const actual=back(); actual.listeners.click(); actual.listeners.click();
    assert.equal(location.hash,route(plan));
    await render(); assert.deepEqual(plans.slice(reads[0]),[{targets:[ref],every:false}]);
    assert.equal(state.ui.runtimePlan,null);
    first.listeners.click();
    assert.equal(location.hash,route(plan));

    const abandoned=await enter();
    location.hash='#overview'; await render();
    assert.equal(state.ui.runtimePlan,undefined); abandoned.listeners.click();
    assert.equal(location.hash,'#overview');
    location.hash=route(key); await render();
    assert.equal(back(),undefined,'An independent return to the identical environment has no stale plan origin.');

    const wrong=await enter();
    location.hash=route(other); await render();
    assert.equal(state.ui.runtimePlan,undefined); wrong.listeners.click();
    assert.equal(location.hash,route(other));
    location.hash=route(key); await render(); assert.equal(back(),undefined);

    const oldActor=await enter();
    identity={...inspector}; oldActor.listeners.click();
    assert.equal(location.hash,route(key));
    parse(); assert.equal(state.ui.runtimePlan,undefined);
    identity=inspector;
    const afterSession=await enter();
    listeners['tuldok-session']();
    assert.equal(state.ui.runtimePlan,undefined);
    afterSession.listeners.click(); assert.equal(location.hash,route(key));
    await render(); assert.equal(back(),undefined);

    location.hash=route(plan); await render();
    const fromOldActor=link();
    identity={...inspector}; fromOldActor.listeners.click();
    assert.equal(location.hash,route(plan),'Older plan control may not mint a new origin after the actor changes.');
    identity=inspector; envResponse='environments/other'; fromOldActor.listeners.click();
    await render(); assert.equal(back(),undefined,'A result for another environment does not attach the return.');
    envResponse=null;

    const note={checksum:'f'.repeat(64),selection:{case:'kept-case'},rebuild:{...makePlan,recover:true}};
    const validation='rebuild:'+note.checksum;
    const opened={offset:20,read:Promise.resolve(note),load:offset=>{fixtureReads.push(offset);return Promise.resolve(note);}};
    state.ui.openedCase=opened;
    const caseBack=await enter(validation);
    assert.match(aside.text,/Return to the validation case/);
    assert.deepEqual(fixtureReads,[]);
    caseBack.listeners.click(); caseBack.listeners.click();
    assert.deepEqual(fixtureReads,[20],'Only explicit validation return rechecks the original page.');
    assert.equal(location.hash,route(validation));
    state.ui.openedCase=opened;
    const obsolete=await enter(validation);
    state.ui.openedCase={...opened};
    obsolete.listeners.click(); assert.equal(location.hash,route(key));
    assert.deepEqual(fixtureReads,[20]);
  } finally {P.read=priorRead; P.call=priorCall; identity=previousIdentity;}
  console.log('Runtime-review return remains only on its exact environment route and authorized actor.');
}
async function coldAssessment() {
  const S = window.LabScreens, P = window.TuldokProject, calls = [], opened = [];
  const measured = {kind:'benchmark',reference:'benchmarks/measured',title:'Measured study',
    assessed:true,state:'built',subject_count:1,case_count:6};
  const plain = {...measured,reference:'benchmarks/plain',title:'Unassessed study',assessed:false};
  let cached, result = {benchmarks:[
    {benchmark:'measured',rows_file:2,subjects_with_values:1},
    {benchmark:'plain',rows_file:2,subjects_with_values:1},
  ]}, painting;
  identity = inspector;
  P.read = async name => {
    calls.push(name);
    if (name === 'results_overview' && result instanceof Error) throw result;
    return {definitions:{definitions:[measured,plain]},environments:{environments:[]},
      activity:{items:[]},results_overview:result}[name];
  };
  P.peek = (name,args) => {
    if (name === 'definitions') return {definitions:[measured,plain]};
    assert.equal(name,'assess');
    return args.benchmark === 'measured' ? cached : undefined;
  };
  P.call = () => assert.fail('No transport or evaluation on opening or rendering');
  S.savedDecision = () => new Node('section');
  let initial;
  S.paint = (main,load,build,preview) => {
    initial = preview();
    painting = load().then(values=>build(main,values));
  };
  const find = (node,match) => match(node) ? node : node.children.map(child=>find(child,match)).find(Boolean);
  function cards(box) {
    const list = node => (node.tagName === 'ARTICLE' ? [node] : node.children.flatMap(list));
    return list(box);
  }
  async function open() {
    const box = new Node('main');
    const before = calls.length;
    S.overview(box,new Node('aside'),{sel:{},ui:{}},{openBenchmark:name=>opened.push(name)},
      {needs:[],readAt:'fixture',standing:{tone:'good'},summary:{kinds:{benchmark:2}}});
    await painting;
    assert.deepEqual(calls.slice(before),['definitions','environments','activity','results_overview']);
    return {box,initial};
  }
  const unchecked = /Assessment outcomes not checked here/;
  const cold = await open();
  assert.match(cards(cold.box)[0].text,/Measured study.*built.*Criteria registered.*Local measurements.*Assessment outcomes not checked here/);
  assert.doesNotMatch(cards(cold.box)[1].text,unchecked);
  find(cold.box,n=>n.tagName==='BUTTON' && n.textContent==='Measured study').listeners.click();
  assert.deepEqual(opened,['measured']);
  assert.equal(calls.length,4);
  const valid = {benchmark:'measured',reproduction:'matched',objectives:[{status:'missed'}]};
  cached = valid;
  assert.match(cards((await open()).box)[0].text,/built.*Registered statistics match · 1 objective missed/);
  cached = {benchmark:'measured',reproduction:'matched',objectives:[]};
  assert.doesNotMatch(cards((await open()).box)[0].text,/objective.*missed|Assessment outcomes not checked here/);
  for (const invalid of [
    {...valid,benchmark:'different'}, {...valid,benchmark:undefined}, {...valid,reproduction:'unexpected'},
    {...valid,objectives:{}}, {...valid,objectives:[null,{status:'missed'}]},
    {...valid,objectives:[{status:'missed'},{status:'unknown'}]},
  ]) {
    cached = invalid;
    const shown = cards((await open()).box)[0].text;
    assert.match(shown,unchecked);
    assert.doesNotMatch(shown,/objective missed|Registered statistics match/);
  }
  cached = {...valid,reproduction:'undeclared',objectives:[{status:'missed'}]};
  result = new Error('Controlled missing results count');
  const unavailable = await open();
  assert.match(cards(unavailable.initial)[0].text,/Reading summary… · 1 objective missed/);
  assert.match(cards(unavailable.box)[0].text,/Summary status unavailable · 1 objective missed/);
  for (const card of [...cards(unavailable.initial),...cards(unavailable.box)])
    assert.doesNotMatch(card.text,/No summary|Assessment outcomes not checked here/);
  cached = {...valid,reproduction:'undeclared',objectives:[]};
  const pendingZero = await open();
  assert.doesNotMatch(cards(pendingZero.initial)[0].text,/No summary|Assessment outcomes not checked here|objective missed/);
  result = {benchmarks:[{benchmark:'measured',rows_file:0,subjects_with_values:0}]};
  assert.match(cards((await open()).box)[0].text,/Criteria registered.*No summary/);
  console.log('Cold Overview distinguishes unread, missed and empty assessment states without new reads.');
}
async function savedStepPlan() {
  const P = window.TuldokProject, S = window.LabScreens, A = window.LabActions;
  const ref = 'steps/gpu-one', fixture = path.join(__dirname,'fixtures/tuldok_project/buildable/project',ref+'.json');
  const text = fs.readFileSync(fixture,'utf8'), document = JSON.parse(text);
  const definition = {reference:ref,text,document,kind:'step',state:'not-built',unsaved:false,removed:false,title:document.title};
  const editorFile = path.join(__dirname,'../static/project-workspace/editor.js');
  window.LabTree.mark = () => new Node('span');
  window.LabAuthor = {parseDefinition:JSON.parse};
  vm.runInContext(fs.readFileSync(editorFile,'utf8'),context,{filename:editorFile});
  const E = window.LabEditor, routes = [], reads = [], plans = [];
  // These are only exact read results. No production source/data or operation is read or changed.
  let found = definition;
  P.read = async (operation,args) => {
    reads.push([operation,args?.reference]);
    if (operation === 'definition') return found;
    if (operation === 'definitions') return {definitions:[found]};
    assert.fail('Unexpected default read: '+operation);
  };
  const names = 'DATASET_INPUT', note = 'A matching private local input is required. Supply an absolute path locally.';
  P.call = async (operation,args) => {
    assert.equal(operation,'plan');
    plans.push(JSON.parse(JSON.stringify(args)));
    return {targets:[ref],buildable:true,counts:{build:1,built:0,'set-up':0,blocked:0},
      blocked_targets:[],notes:[],steps:[{reference:ref,number:1,kind:'step',action:'build',
        command:['python','hold.py','{env.'+names+'}'],local_inputs:{[names]:'file:'+'a'.repeat(64)},resources:{}}],
      request_problem:note,wall_unknown:1,disk_unknown:1,gpu_steps:0};
  };
  S.parts.putInPlace = (aside,node)=>{aside.replaceChildren(node);return {found:true,inside:false};};
  S.parts.putDrawer = (aside,node)=>aside.replaceChildren(node);
  const labels = node=>node.buttons.filter(button=>!button.hidden).map(button=>button.textContent);
  const find = (node,match)=>match(node) ? node : node.children.map(n=>find(n,match)).find(Boolean);
  const role = {kind:'agent',scopes:['inspect','edit','execute']};
  const viewer = {kind:'agent',scopes:['inspect','execute']};
  let state = {status:{...opening.status},map:{byId:new Map()}};
  const actions = {select:id=>routes.push(['definition',id]),openBenchmark:name=>assert.fail(name),go:(...args)=>routes.push(args)};
  async function open(record, auth, status = opening.status, key = ref) {
    found = record; identity = auth; state={...state,status};
    const panel = new Node('aside'), args=reads.length;
    assert.ok(E.owns('edit:'+key,state));
    assert.equal(E.drawer(panel,'edit:'+key,actions,state,'overview'),true);
    await new Promise(resolve=>setImmediate(resolve));
    assert.deepEqual(reads.slice(args),[['definition',key],['definitions',undefined]]);
    return panel;
  }
  identity = role;
  const list = new Node('div');
  E.definitionList(list,[definition],'',actions);
  find(list,n=>n.dataset.ref===ref).listeners.click();
  assert.deepEqual(routes,[['definition','edit:'+ref]]);
  for (const auth of [inspector,viewer]) { identity=auth; assert.equal(E.owns('edit:'+ref,state),false); }
  const panel=await open(definition,role), review=find(panel,n=>n.textContent==='Review step plan');
  assert.ok(review);
  assert.doesNotMatch(panel.text,/DATASET_INPUT|absolute path|file:[a-f0-9]{64}/);
  assert.equal(plans.length,0);
  review.listeners.click();
  assert.deepEqual(routes.at(-1),['train','plan:'+ref]);
  assert.equal(plans.length,0,'Click only transitions to the preexisting plan view.');
  const previewDrawer = new Node('aside');
  A.planView(previewDrawer,routes.at(-1)[1],actions.go);
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(plans,[{targets:[ref],every:false}]);
  assert.match(previewDrawer.text,/local build required.*matching private local input is required.*Local input DATASET_INPUT/);
  assert.doesNotMatch(previewDrawer.text,/Request build|Ask the owner for this build|Approve/);
  assert.ok(!labels(previewDrawer).includes('Request build'));
  const withCommand = command => {
    const modified = {...document,run:{...document.run,command}};
    return {...definition,document:modified,text:JSON.stringify(modified)};
  };
  const emptyArg = await open(withCommand([...document.run.command,'--label','']),role);
  const emptyArgReview = find(emptyArg,n=>n.textContent==='Review step plan');
  assert.ok(emptyArgReview,'An empty application argument is valid ordinary Python argv.');
  emptyArgReview.listeners.click();
  assert.deepEqual(routes.at(-1),['train','plan:'+ref]);
  assert.equal(plans.length,1,'The editor still only routes; it never asks for work.');
  for (const status of [
    null,{...opening.status,unsaved:[ref]}, {...opening.status,changed:[ref]},
    {...opening.status,removed:[ref]}, {...opening.status,missing:[ref]},
    {...opening.status,irregular:[ref+'.json']},
  ]) assert.ok(!labels(await open(definition,role,status)).includes('Review step plan'));
  for (const record of [
    {...definition,unsaved:true},{...definition,removed:true},{...definition,unsaved:undefined},
    {...definition,text:'{invalid'}, {...definition,reference:'steps/a-different-target'},
    withCommand([123]), withCommand(['python','','--label','']),
    withCommand(['python3','hold.py','--label','']),
    withCommand([...document.run.command,'--label',42]),
    withCommand([...document.run.command,'--label','bad\0value']),
  ]) assert.ok(!labels(await open(record,role)).includes('Review step plan'));
  assert.ok(!labels(await open(definition,editor)).includes('Review step plan'));
  const clean = await open(definition,role,{...opening.status,changed:['steps/unrelated']});
  const currentReview = find(clean,n=>n.textContent==='Review step plan');
  assert.ok(currentReview);
  const orphans = routes.length;
  find(clean,n=>n.tagName==='TEXTAREA').value = text+' ';
  find(clean,n=>n.tagName==='TEXTAREA').listeners.input();
  currentReview.listeners.click();
  assert.equal(routes.length,orphans,'An obsolete control opened before a typed edit must not navigate.');
  assert.equal(plans.length,1);
  // One blocked target refuses the whole selection even if a sibling can build.
  // Deferred requests go through the same backend guard as immediate requests.
  P.call=()=>assert.fail('Rendering a plan or reviewing eligible targets does not send work.');
  const target = 'steps/solver', held = 'recipes/early-fit';
  const targetRow = (reference, action, number) => ({reference,action,number,title:reference,
    state:action==='blocked'?'cannot-rebuild':'not-built',kind:reference===held?'recipe':'step',
    resources:{gpu:false,wall_hours:0.1,disk_gb:null},
    blocked_by:action==='blocked'?[{reference,rebuild:'no',reason:'Original method not recorded.'}]:[]});
  const ready = {buildable:true,targets:[target],blocked_targets:[],notes:[],review:'fixture-review',
    counts:{build:1,ready:0,'set-up':0,blocked:0,built:0},steps:[targetRow(target,'build',1)],
    wall_hours:0.1,wall_unknown:0,disk_gb:0,disk_unknown:1,gpu_steps:0};
  const mixed = {...ready,buildable:false,targets:[target,held],blocked_targets:[held],
    counts:{...ready.counts,blocked:1},steps:[...ready.steps,targetRow(held,'blocked',2)]};
  const needSetup = {...ready,counts:{...ready.counts,'set-up':1},
    steps:[{number:1,reference:'environments/lab-cpu',kind:'environment',action:'set-up',state:'not-set-up',
      requirements:{python:'3.11',device:'cpu',packages:{}}},{...ready.steps[0],number:2}]};
  const requestAgent = {kind:'agent',scopes:['inspect','execute']};
  function fill(plan, actor, extra={}) {
    identity=actor;
    const screen = new Node('aside');
    A.fillPlan(screen,plan,{scope:{targets:plan.targets,every:false,...extra},key:'guarded-mixed-plan',
      go:(...args)=>routes.push(args),refreshPlan:()=>assert.fail('No plan refresh requested')});
    return screen;
  }
  for (const actor of [owner,requestAgent,editor,inspector]) {
    const scoped = fill(mixed,actor);
    assert.match(scoped.text,/cannot be built.*1 step to build.*1 blocked/);
    assert.ok(scoped.text.includes(held));
    assert.doesNotMatch(scoped.text,/Request build|Save for approval|Ask the owner for this build|queues work/);
  }
  const all=fill(mixed,owner,{every:true});
  const eligible=all.buttons.find(button=>button.dataset.key==='plan-eligible');
  assert.ok(eligible);
  eligible.listeners.click();
  assert.deepEqual(routes.at(-1),['train','plan:eligible']);
  assert.ok(find(all,n=>n.dataset.key==='guarded-mixed-plan:scratch'),'Keep explicit working-file review.');
  assert.doesNotMatch(fill({...mixed,scratch:true},owner).text,/Request build|Save for approval/);
  assert.doesNotMatch(fill({...ready,buildable:'false'},owner).text,/Request build|Save for approval/);
  assert.doesNotMatch(fill(mixed,owner,{recover:true}).text,/Request build|Save for approval/);
  assert.match(fill(needSetup,owner).text,/environment setup required.*Request build.*Save for approval/);
  assert.deepEqual(labels(fill({...ready,scratch:true},owner)),['Request build','Save for approval']);
  assert.deepEqual(labels(fill(ready,requestAgent)),['Ask the owner for this build']);
  assert.deepEqual(labels(fill(ready,editor)),[]);
  console.log('Saved ordinary step opens its exact existing plan; private input still blocks any browser request.');
}
async function olderCheckpointServer() {
  const names = ['plan','request_build'], requests = [];
  let version = 1;
  const server = {TuldokAuth:{fetch:async url => {
    requests.push(url);
    return {ok:true,json:async () => ({operations:names.map(name => ({
      id:'project.'+name, contracts:[{version,sha256:'c'.repeat(64)}]
    }))})};
  }}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/project-workspace/adapter.js'),'utf8'), {window:server});
  for (const name of names) {
    await assert.rejects(server.TuldokProject.call(name,{continuation:{run:'a'.repeat(32),identity:'b'.repeat(64),step:4}}),
      /needs version 2/);
  }
  assert.deepEqual(requests,['/api/agent/capabilities','/api/agent/capabilities']);
  requests.length = 0;
  version = 2;
  for (const name of names) {
    const continuation = {run:'a'.repeat(32),identity:'b'.repeat(64),step:4,parent_commit:'c'.repeat(40)};
    await assert.rejects(server.TuldokProject.call(name,{continuation}),/needs version 3/);
  }
  assert.deepEqual(requests,['/api/agent/capabilities','/api/agent/capabilities']);
  console.log('A legacy plan or build operation cannot receive a checkpoint selection.');
}
async function exploratoryRecoveryPreview() {
  const P=window.TuldokProject, S=window.LabScreens, A=window.LabActions;
  const priorCall = P.call, priorDrawer = S.parts.putDrawer, previous=identity;
  const refs=['steps/score','benchmarks/score'], ordinary=ref=>({
    targets:[ref],every:false,buildable:true,blocked_targets:[],
    counts:{build:0,built:1,ready:0,'set-up':0,blocked:0},
    steps:[{reference:ref,kind:ref.startsWith('steps/')?'step':'benchmark',number:1,
      action:'built',state:'built',scratch:true,adopted:false}],
    notes:[],gpu_steps:0,disk_gb:0,disk_unknown:0,wall_hours:0,wall_unknown:0,
  });
  const recovery = ref => ({...ordinary(ref), recover:true,
    counts:{build:1,built:0,ready:0,'set-up':0,blocked:0},
    steps:[{...ordinary(ref).steps[0],action:'build',state:'out-of-date',scratch:false,
      command:['python','score.py'],resources:{disk_gb:4,wall_hours:2}}],
    disk_gb:4,wall_hours:2,review:'preview-only',
  });
  const calls=[],routes=[],tick=()=>new Promise(resolve=>setImmediate(resolve));
  let answer;
  P.call=async (operation,args)=>{
    assert.equal(operation,'plan','No request operation can be called from the new control.');
    calls.push(JSON.parse(JSON.stringify(args))); return typeof answer==='function' ? answer(args) : answer;
  };
  S.parts.putDrawer=(aside,node)=>{
    aside.replaceChildren(node);
    for (const control of aside.buttons) control.isConnected=true;
  };
  const drawer=(ref,plan=ordinary(ref),{actor=inspector,selection='plan:'+ref,fromCancelled=false,into}={})=>{
    identity=actor; answer=plan;
    const aside=into || new Node('aside');
    A.planView(aside,selection,(...args)=>routes.push(args),undefined,fromCancelled);
    return tick().then(()=>aside);
  };
  const compare=aside=>aside.buttons.find(button=>button.dataset.key==='plan-compare-recovery');
  try {
    const recipe = 'recipes/decoder';
    const choice = {run:'a'.repeat(32), step:24, identity:'b'.repeat(64)};
    const selection = A.continuationPlan(recipe, choice);
    assert.deepEqual(JSON.parse(JSON.stringify(A.checkpointScope(selection))), {targets:[recipe], every:false, continuation:choice});
    for (const size of [40, 64]) {
      const pinned = {...choice, parent_commit:'c'.repeat(size)};
      const route = A.continuationPlan(recipe, pinned);
      assert.deepEqual(JSON.parse(JSON.stringify(A.checkpointScope(route))).continuation, pinned);
      const refused = await drawer(recipe,{...recovery(recipe),recover:false,continuation:choice},{selection:route,actor:owner});
      assert.match(refused.text,/does not match the selected checkpoint/);
      assert.equal(refused.buttons.length,0);
    }
    for (const parent_commit of [undefined, null, 1, 'HEAD', 'a'.repeat(12), 'a'.repeat(40)+'\n']) {
      assert.equal(A.continuationPlan(recipe,{...choice,parent_commit}),null);
    }
    for (const step of [null, '24', 24.5, -1, Number.MAX_SAFE_INTEGER + 1]) {
      assert.equal(A.continuationPlan(recipe, {...choice,step}), null);
    }
    for (const invalid of [selection + ':more', selection.replace(':24:', ':024:'),
      selection.replace(':24:', ':9007199254740993:'), selection.replace(recipe,'steps/decoder')]) {
      assert.equal(A.checkpointScope(invalid),null);
      const before = calls.length;
      const refused = await drawer(recipe,null,{selection:invalid,actor:owner});
      assert.equal(before,calls.length);
      assert.equal(refused.buttons.length,0);
    }
    const fit = {...recovery(recipe),recover:false};
    for (const changed of [{}, {continuation:{...choice,step:25}}, {continuation:choice,scratch:true},
      {continuation:choice,recover:true},
      {continuation:choice,targets:['recipes/other']}]) {
      const refused = await drawer(recipe,{...fit,...changed},{selection,actor:owner});
      assert.match(refused.text,/does not match the selected checkpoint/);
      assert.equal(refused.buttons.length,0);
    }
    const exact = await drawer(recipe,{...fit,continuation:choice},{selection,actor:inspector});
    assert.ok(exact.text.includes(choice.identity));
    assert.equal(exact.buttons.length,0);
    for (const ref of refs) {
      const shown = await drawer(ref);
      const action=compare(shown);
      assert.ok(action); assert.equal(action.type,'button');
      assert.match(shown.text,/0 steps to build.*1 built already.*reuses an exploratory result without new work/);
      assert.deepEqual(calls.at(-1),{targets:[ref],every:false});
      const before=calls.length;
      action.listeners.click();
      assert.equal(calls.length,before,'Only navigation, not another plan until the destination opens.');
      assert.deepEqual(routes.at(-1),['train','plan:recover:'+ref]);
      const recovered=await drawer(ref,recovery(ref),{selection:routes.at(-1)[1]});
      assert.deepEqual(calls.at(-1),{targets:[ref],every:false,recover:true});
      assert.match(recovered.text,/1 step to build.*Time declared for 1 of 1 steps · 2.0 h/);
      assert.equal(compare(recovered),undefined);
    }
    const ref=refs[0], base=ordinary(ref), step=base.steps[0];
    const adopted={...base,steps:[{...step,scratch:false,adopted:true}]};
    assert.ok(compare(await drawer(ref,adopted)));
    for (const plan of [
      {...base,scratch:true},{...base,scratch:'false'},{...base,recover:true},
      {...base,targets:[ref,'steps/other']},{...base,targets:['steps/other']},{...base,every:true},
      {...base,buildable:false},{...base,request_problem:'Local binding not checked'},
      {...base,blocked_targets:['steps/other']},{...base,counts:{...base.counts,built:2}},
      {...base,steps:[step,step]},{...base,steps:[{...step,scratch:'true'}]},
      {...base,steps:[{...step,scratch:false,adopted:false}]},
      {...base,steps:[{...step,scratch:true,adopted:true}]},
      {...base,steps:[{...step,scratch:false},{...step,reference:'steps/dependency'}],
        counts:{...base.counts,built:2}},
    ]) assert.equal(compare(await drawer(ref,plan)),undefined);
    for (const selection of ['plan:*','plan:eligible','plan:'+ref+',steps/other','plan:recover:'+ref]) {
      assert.equal(compare(await drawer(ref,base,{selection})),undefined);
    }
    assert.equal(compare(await drawer(ref,base,{fromCancelled:true})),undefined);
    assert.equal(compare(await drawer(ref,base,{actor:null})),undefined);
    const live=await drawer(ref), orphan=compare(live), before=routes.length;
    identity={...inspector}; orphan.listeners.click();
    identity=inspector; orphan.isConnected=false; orphan.listeners.click(); orphan.isConnected=true;
    await drawer(ref,base,{selection:'plan:steps/other',into:live});
    orphan.listeners.click();
    assert.equal(routes.length,before,'Changed actor, detached control, and different drawer turn all retire the route.');
  } finally { P.call=priorCall; S.parts.putDrawer=priorDrawer; identity=previous; }
  console.log('Zero-work exploratory reuse can preview an exact committed rebuild without requesting it.');
}
async function checkedProducerLinks() {
  const P = window.TuldokProject, caseFile = path.join(__dirname,'../static/project-workspace/cases.js');
  vm.runInContext(fs.readFileSync(caseFile,'utf8'),context,{filename:caseFile});
  const candidate = 'a'.repeat(32), baseline = 'b'.repeat(32), file = 'https://example.invalid/not-a-link';
  const selection = {benchmark:'score',subject:'fit-a',metric:'error',case:'case-2',case_group:'region=east',
    run:candidate,baseline:'zero',baseline_run:baseline};
  const run = id => ({run:id,reference:'benchmarks/score',commit:'c'.repeat(40),inputs:{},sources:['score.py',file]});
  const row = {case:selection.case,group:selection.case_group,value:3,baseline:2};
  const response = {rows:[row],selected:row.case,selected_group:row.group,trace:[],lineage:[run(candidate)],
    comparison:{lineage:[run(baseline)],trace:[],trace_reason:'Prediction unavailable'}};
  const calls = [];
  let request, answer;
  P.read = () => assert.fail('The producer links do not add any source reads.');
  P.call = async (name,args) => {
    assert.equal(name,'inspect_cases');
    assert.equal(args,request,'The only operation is the original pinned inspection.');
    calls.push(name);
    return answer;
  };
  const nodes = (n,test) => [...(test(n) ? [n] : []), ...n.children.flatMap(c=>nodes(c,test))];
  async function open(pin,response,actor=inspector) {
    const parent = new Node('section'), before = calls.length;
    identity = actor; request = {...pin}; answer = response;
    window.LabCases.checkedCase(parent,'Exact case evidence',request,'case-test');
    assert.equal(calls.length,before);
    assert.equal(nodes(parent,n=>n.tagName==='A').length,0);
    const button = parent.buttons[0];
    await button.listeners.click();
    assert.equal(calls.length,before+1);
    const links = nodes(parent,n=>n.tagName==='A');
    return {parent,button,links};
  }
  const {parent,button,links} = await open(selection,response);
  assert.deepEqual(links.map(a=>a.textContent),
    ['Open selected producer run (new tab)','Open baseline producer run (new tab)']);
  assert.match(parent.text,/fit-a · error 3.*Baseline · zero · error 2.*Prediction unavailable/s);
  for (const [i,id] of [candidate,baseline].entries()) {
    const link = links[i];
    const href = link.getAttribute('href');
    assert.equal(href,'#train/run%3A'+id);
    assert.equal(link.getAttribute('target'),'_blank');
    assert.equal(link.getAttribute('rel'),'noopener');
    for (const current of ['http://127.0.0.1:8133/?theme=dark#benchmarks','https://fixture.invalid/project-workspace#benchmarks']) {
      const have = new URL(href, current), origin = new URL(current);
      assert.deepEqual([have.origin,have.pathname,have.search],[origin.origin,origin.pathname,origin.search]);
      assert.equal(decodeURIComponent(have.hash.slice('#train/'.length)),'run:'+id);
    }
    const before = parent.text;
    link.listeners.click({preventDefault:()=>assert.fail('Current inspector can use the normal Train route.')});
    assert.equal(parent.text,before);
  }
  await button.listeners.click();
  await button.listeners.click();
  assert.deepEqual(calls,['inspect_cases'],'Closing and reopening keeps the same pinned result and never rechecks.');
  assert.equal(nodes(parent,n=>n.tagName==='A')[0],links[0],'The source links and evidence stay in place.');
  identity = {kind:'agent',scopes:['edit']};
  let prevented = false;
  links[0].listeners.click({preventDefault:()=>{prevented=true;}});
  assert.ok(prevented,'The current inspect gate is checked again on ordinary activation.');
  const {baseline:_,baseline_run:__,...onePin} = selection;
  const {comparison:___,...oneResult} = response;
  assert.deepEqual((await open(onePin,oneResult,owner)).links.map(a=>a.getAttribute('href')),['#train/run%3A'+candidate]);
  assert.deepEqual((await open({...selection,case_group:''},
    {...response,selected_group:'',rows:[{...row,group:'',baseline:0}]})).links.map(a=>a.getAttribute('href')),
    ['#train/run%3A'+candidate,'#train/run%3A'+baseline]);
  for (const [pin,value,role] of [
    [selection,response,{kind:'agent',scopes:['edit']}],
    [{...selection,case_group:undefined},response],
    [selection,{...response,selected_group:'region=west'}],
    [selection,{...response,selected:'case-1'}],
    [selection,{...response,rows:[{...row,group:'region=west'}]}],
    [selection,{...response,rows:[row,row]}],
    [selection,{...response,lineage:[run('x'.repeat(32)),run(candidate)]}],
    [selection,{...response,lineage:[{...run(candidate),reference:'benchmarks/wrong'}]}],
    [selection,{...response,rows:[{...row,baseline:null}]}],
    [selection,{...response,comparison:{...response.comparison,lineage:[run(candidate)]}}],
    [selection,{...response,comparison:{...response.comparison,reason:'The control is unavailable.'}}],
    [selection,oneResult],
    [onePin,response],
    [{...selection,run:candidate+'\n'},{...response,lineage:[run(candidate+'\n')]}],
    [{...selection,run:'https://example.invalid'},{...response,lineage:[run('https://example.invalid')]}],
  ]) assert.equal((await open(pin,value,role)).links.length,0);
  console.log('Exact assessment examples link only their checked producers and retain the source evidence.');
}
async function declinedActivityRoute() {
  const P = window.TuldokProject, S = window.LabScreens;
  const a = 'a'.repeat(31)+'1', b = 'a'.repeat(31)+'2', at = '2026-12-20T16:00:00Z';
  const actor = {kind:'owner',label:'Fixture reviewer'}, asked = {kind:'agent',label:'Fixture agent'};
  const reason = 'Keep the control separate from the new evaluation.';
  const ref = 'benchmarks/score', reads = [], routes = [];
  const row = {operation:'decline_build',target:a,outcome:'done',actor,at,detail:''};
  const declined = id => ({id,state:'declined',targets:[ref],every:false,scratch:false,
    requested_at:at,decided_at:at,requested_by:asked,decided_by:actor,problem:reason,runs:[]});
  const items = [row,{...row,target:b},{...row,target:a.slice(0,8)},
    {...row,target:null},{...row,target:a+'\n'},{...row,target:a.toUpperCase()},
    {...row,target:['a']},{...row,target:'https://example.invalid/request'},
    {...row,target:undefined},{...row,target:'[redacted]'},
    {...row,outcome:'stale'},{...row,outcome:'not-found'},{...row,outcome:undefined},
    {...row,operation:'approve_build'},{...row,operation:'request_build'}];
  const data = {map:{byId:new Map()},summary:{kinds:{}},needs:[],standing:{tone:'good'},readAt:'fixture'};
  const acts = {go:(...route)=>routes.push(route),select:()=>assert.fail('Use exact Train request navigation')};
  const find = (node,match) => match(node) ? node : node.children.map(n=>find(n,match)).find(Boolean);
  let painting, readId;
  S.paint = (node,load,build) => { painting=load().then(answer=>build(node,answer)); };
  S.savedDecision = () => new Node('section');
  P.peek = () => undefined;
  P.read = async (name,args) => {
    reads.push([name,args && JSON.parse(JSON.stringify(args))]);
    if (name==='build_request') {
      assert.equal(args.request,readId);
      return declined(args.request);
    }
    return {definitions:{definitions:[]},environments:{environments:[]},activity:{items,total:items.length},
      results_overview:{benchmarks:[]},runs:{runs:[]},build_requests:{requests:[declined(a),declined(b)]}}[name]
      ?? assert.fail('Unexpected read '+name);
  };
  P.call = () => assert.fail('Viewing recorded declines does not send operations.');
  async function overview(role) {
    identity = role;
    const before = reads.length, main = new Node('main'), aside = new Node('aside');
    S.overview(main,aside,{sel:{},ui:{}},acts,data);
    await painting;
    assert.deepEqual(reads.slice(before),[['definitions',undefined],['environments',undefined],
      ['activity',{limit:12}],['results_overview',undefined]]);
    return find(main,n=>n.className==='ov-history');
  }
  const history = await overview(inspector);
  assert.match(history.text,new RegExp('decline_build · '+a+' Fixture reviewer'));
  assert.match(history.text,/done/);
  assert.doesNotMatch(history.text,/benchmarks\/score|Keep the control|Scientific/i);
  assert.deepEqual(history.buttons.map(button=>[button.type,button.textContent,button.getAttribute('aria-label')]),[
    ['button','Review declined request','Review declined request '+a],
    ['button','Review declined request','Review declined request '+b],
  ]);
  const before = reads.length;
  history.buttons[1].listeners.click();
  assert.deepEqual(routes,[['train','request:'+b]]);
  assert.equal(reads.length,before,'Click only navigates to existing Train; no history prefetch.');
  identity = null;
  history.buttons[0].listeners.click();
  assert.equal(routes.length,1,'An obsolete control must recheck current inspect access.');
  assert.equal((await overview(identity)).buttons.length,0);
  identity = inspector; readId=b;
  const main = new Node('main'), aside = new Node('aside');
  main._view='train'; aside.parentElement = new Node('section');
  S.train(main,aside,{sel:{train:routes[0][1]},ui:{}},acts,data);
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(reads.slice(-4),[['runs',undefined],['build_requests',undefined],
    ['environments',undefined],['build_request',{request:b}]]);
  assert.match(aside.text,new RegExp('build request '+b+' A build of '+ref+' declined Declined: '+reason));
  assert.match(aside.text,/Decided by Fixture reviewer.*No recorded runs/);
  assert.equal(aside.buttons.filter(button=>!button.hidden).length,0);
  console.log('Activity opens exact declined requests without background reads or approval controls.');
}
async function terminalRequestCoverage() {
  const P = window.TuldokProject, S = window.LabScreens, Tree = window.LabTree;
  const ref = 'recipes/fit-one', missing = 'steps/old-control';
  const laterTitle = 'Renamed fit from later checkout', at = '2026-12-20T16:00:00Z';
  const id = 'd'.repeat(32), stopped = 'e'.repeat(32), current = 'f'.repeat(32);
  const pin = 'a'.repeat(40), step = {reference:ref,subjects:[]};
  const actor = {kind:'agent',label:'Fixture agent'};
  const ownerActor = {kind:'owner',label:'Fixture reviewer'};
  const base = {id,targets:[ref],every:false,scratch:false,requested_by:actor,requested_at:at,
    covers:{commit:pin,steps:[step,{reference:missing,subjects:[]}],definitions:{[ref]:'b'.repeat(64),[missing]:'c'.repeat(64)}},
    decided_at:at,decided_by:ownerActor,runs:[],result:[]};
  const declined = {...base,state:'declined',finished_at:at,
    problem:'The request was declined because the commit and recipes/fit-one changed after review.'};
  const cancelledBeforeStart = {...base,state:'cancelled',decided_at:null,decided_by:null,finished_at:at,
    problem:'Cancelled by Fixture agent.',recovery:{message:'The request was cancelled. No run was recorded.',run:null}};
  const stoppedRun = {id:stopped,reference:ref,subject:'',state:'cancelled',queued_at:at,started_at:at,finished_at:at};
  const cancelledDuringRun = {...base,state:'cancelled',cancel_requested:true,started_at:at,finished_at:at,runs:[stoppedRun],
    problem:'It was cancelled while it ran.',
    recovery:{message:'Work stopped. Review the log and check which completed products can be reused.',run:stopped}};
  const stopping = {...base,state:'running',cancel_requested:true,started_at:at,
    runs:[{...stoppedRun,state:'running',finished_at:null}]};
  const approved = {...base,state:'queued'};
  const succeeded = {...base,state:'succeeded',started_at:at,finished_at:at,
    runs:[{...stoppedRun,id:current,state:'succeeded'}]};
  const data = {map:{byId:new Map([[ref,{id:ref,title:laterTitle,kind:'recipe'}]])}};
  const previousName = Tree.nameOf;
  Tree.nameOf = model => model.title;
  const reads=[], selected=[], stay=()=>assert.fail('Only the existing selection route is allowed');
  const actions={select:key=>selected.push(key),go:stay,openBenchmark:stay,keepUI:()=>{}};
  let answer;
  P.read = async (name,args) => {
    reads.push([name,args && JSON.parse(JSON.stringify(args))]);
    return {runs:{runs:[]},build_requests:{requests:[]},environments:{environments:[]},build_request:answer}[name]
      ?? assert.fail('Unexpected read '+name);
  };
  P.call = stay;
  const render = async (receipt,role=inspector) => {
    identity = role;
    answer = receipt;
    const before = reads.length;
    const main = new Node('main'), aside = new Node('aside');
    aside.parentElement = new Node('section');
    main._view = 'train';
    S.train(main,aside,{sel:{train:'request:'+id},ui:{}},actions,data);
    await new Promise(resolve=>setImmediate(resolve));
    assert.deepEqual(reads.slice(before),[['runs',undefined],['build_requests',undefined],
      ['environments',undefined],['build_request',{request:id}]]);
    return aside;
  };
  try {
    for (const receipt of [declined,cancelledBeforeStart,cancelledDuringRun]) {
      const aside = await render(receipt);
      assert.match(aside.text,/What it covered · 2 steps.*recipes\/fit-one.*steps\/old-control/);
      assert.match(aside.text,/Historical definition contents are not shown/);
      assert.ok(aside.text.includes('commit '+pin));
      assert.doesNotMatch(aside.text,new RegExp(laterTitle+'|'+current));
      const coverageList = node => node.className==='links' ? node : node.children.map(coverageList).find(Boolean);
      const stepRefs = coverageList(aside).children
        .map(li=>[li.children[0].tagName,li.children[0].textContent]);
      assert.deepEqual(stepRefs,[['SPAN',ref],['SPAN',missing]],'Show the original refs as text, not as routes');
      const currentLinks = aside.buttons.filter(b=>b.textContent==='Open current workspace view');
      assert.deepEqual(currentLinks.map(b=>b.getAttribute('aria-label')),['Open current workspace view of '+ref]);
      assert.ok(!aside.buttons.some(b=>b.textContent===missing),'Missing current targets are plain recorded references');
      const before = reads.length, n = selected.length;
      currentLinks[0].listeners.click();
      assert.deepEqual(selected.slice(n),[ref]);
      assert.equal(reads.length,before,'Only navigation, no current or historical data is prefetched');
      identity = {kind:'agent',scopes:['edit']};
      currentLinks[0].listeners.click();
      identity = inspector;
      aside._for = 'request:'+'b'.repeat(32);
      currentLinks[0].listeners.click();
      assert.equal(selected.length,n+1,'Retired or unauthorized links are inert');
      const inspect = aside.buttons.find(b=>b.textContent==='Inspect run');
      if (receipt===declined) assert.match(aside.text,/Declined:.*changed after review.*No recorded runs/);
      if (receipt===cancelledBeforeStart) assert.match(aside.text,/The request was cancelled. No run was recorded.*No recorded runs/);
      if (receipt===cancelledDuringRun) {
        assert.match(aside.text,/It was cancelled while it ran/);
        assert.ok(inspect);
        inspect.listeners.click();
        assert.equal(selected.at(-1),'run:'+stopped,'Retain the exact stopped run route separately');
      } else assert.equal(inspect,undefined);
    }
    for (const receipt of [approved,succeeded,stopping]) {
      const aside = await render(receipt,{kind:'owner',scopes:['inspect','edit','approve-execution','cancel']});
      assert.match(aside.text,new RegExp('What it covers · 2 steps.*'+laterTitle));
      assert.doesNotMatch(aside.text,/Historical definition contents|Open current workspace view/);
      const open = aside.buttons.find(b=>b.textContent===laterTitle);
      assert.ok(open);
      open.listeners.click();
      assert.equal(selected.at(-1),ref,'Unchanged ordinary definition route');
      if (receipt===stopping) {
        assert.match(aside.text,/build request .* Stop requested .* Its runs .* running/);
        assert.ok(aside.buttons.some(b=>b.textContent==='Cancel' && !b.hidden));
      }
    }
  } finally { Tree.nameOf = previousName; }
  console.log('Declined and cancelled receipts keep recorded refs separate from optional current views and exact stopped runs.');
}
async function terminalPlannedReuse() {
  const P=window.TuldokProject, S=window.LabScreens, id='a'.repeat(32), key='request:'+id;
  const validation='steps/gpu-one', earlier='3'.repeat(32), later='f'.repeat(32), stopped='e'.repeat(32);
  const digest='a'.repeat(64), at='2026-12-20T16:00:00Z';
  // Request covers holds pending build steps separately from already-built products.
  const steps=['benchmarks/score','recipes/fit-b','steps/gpu-two'].map(reference=>({reference,subjects:[]}));
  const products={'datasets/numbers':'1'.repeat(32),'recipes/fit-a':'2'.repeat(32),[validation]:earlier};
  const definitions=Object.fromEntries([...steps.map(s=>s.reference),...Object.keys(products)].map(ref=>[ref,digest]));
  const covers={targets:[],every:true,scratch:false,commit:'a'.repeat(40),steps,products,definitions};
  const declined={id,targets:[],every:true,scratch:false,state:'declined',covers,runs:[]};
  const run=(id,reference=validation,state='succeeded')=>({id,reference,state,finished_at:at});
  const cancelled={...declined,state:'cancelled',runs:[run(stopped,steps.at(-1).reference,'cancelled')],
    recovery:{run:stopped,message:'Work stopped.'}};
  const data={map:{byId:new Map()}}, reads=[], calls=[], selected=[], idle=()=>new Promise(ok=>setImmediate(ok));
  const forbidden=()=>assert.fail('No other read, write, or route is allowed for recorded reuse.');
  const label='Planned reuse at request time';
  let receipt;
  P.read=async (op,args)=>{
    reads.push([op,args&&JSON.parse(JSON.stringify(args))]);
    if(op==='runs') return {runs:[run(later)]};
    if(op==='build_requests') return {requests:[receipt]};
    if(op==='environments') return {environments:[]};
    if(op==='build_request') { assert.equal(args.request,id); return receipt; }
    if(op==='run') { assert.equal(args.run,earlier); return run(earlier); }
    return forbidden();
  };
  P.call=async(op,args)=>{
    calls.push([op,args]); assert.equal(op,'progress'); assert.equal(args.run,earlier);
    return {run:{state:'succeeded'}};
  };
  const findBlock=aside=>flatPlot(aside).find(node=>node.tagName==='DETAILS' && node.firstChild?.text===label);
  const render=async(request,role=inspector)=>{
    receipt=request; identity=role;
    const main=new Node('main'), aside=new Node('aside');
    main._view='train/'; aside.parentElement=new Node('section');
    const state={screen:'train',sel:{train:key},ui:{}}, before=reads.length, n=calls.length;
    const act={select:target=>{selected.push(target);state.sel.train=target;},keepUI:(name,value)=>{state.ui[name]=value;},
      go:forbidden,openBenchmark:forbidden,setUI:forbidden};
    S.train(main,aside,state,act,data); await idle();
    assert.deepEqual(reads.slice(before),[['runs',undefined],['build_requests',undefined],['environments',undefined],['build_request',{request:id}]]);
    assert.equal(calls.length,n);
    return {main,aside,state,act,block:findBlock(aside)};
  };
  const {main,aside,state,act,block}=await render(declined);
  assert.equal(block.open,undefined,'Do not open the historical list by default.');
  assert.match(aside.text,/What it covered · 3 steps.*Planned reuse at request time.*Its runs No recorded runs/);
  assert.match(block.text,/listed for reuse. This record does not establish that they can be reused now/);
  assert.match(block.text,new RegExp(validation+' · '+earlier));
  assert.doesNotMatch(block.text,new RegExp(later+'|Some recorded entries'));
  assert.equal(block.buttons.length,3);
  const open=only(block.buttons,b=>b.dataset.key==='planned-reuse:'+validation);
  const before=reads.length;
  open.listeners.click();
  open.isConnected=true;
  identity={...inspector}; open.listeners.click(); identity=inspector;
  state.sel.train='request:'+'b'.repeat(32); open.listeners.click(); state.sel.train=key;
  aside._for='request:'+'b'.repeat(32); open.listeners.click(); aside._for=key;
  aside._turn++; open.listeners.click(); aside._turn--;
  identity=null; open.listeners.click(); identity=inspector;
  assert.deepEqual(selected,[]);
  state.ui.fromCase={run:earlier};
  open.listeners.click();
  assert.deepEqual(selected,['run:'+earlier]);
  assert.equal(state.ui.fromCase,null);
  assert.equal(reads.length,before,'Only deliberate ordinary run navigation reads the run.');
  S.train(main,aside,state,act,data); await idle();
  assert.deepEqual(reads.filter(([op])=>op==='run'),[['run',{run:earlier}]]);
  assert.deepEqual(JSON.parse(JSON.stringify(calls)),[['progress',{run:earlier}]]);
  assert.match(aside.text,new RegExp('run '+earlier));
  assert.doesNotMatch(aside.text,/Back to case/);
  const stoppedView=await render(cancelled);
  assert.match(stoppedView.aside.text,/Planned reuse at request time.*Its runs steps\/gpu-two/);
  assert.doesNotMatch(stoppedView.block.text,/steps\/gpu-two/);
  const targets=['steps/gpu-two'];
  assert.equal((await render({...declined,every:false,targets,covers:{...covers,every:false,targets}})).block.buttons.length,3);
  const wrong={...covers,products:{[validation]:earlier,'steps/no-binding':later,'steps/bad-hash':later,
    'steps/gpu-one#other':later,'steps/trailing\n':later,'steps/short':'bad'},
    definitions:{...definitions,'steps/bad-hash':'wrong','steps/gpu-one#other':digest,'steps/trailing\n':digest,'steps/short':digest}};
  const partial=(await render({...declined,covers:wrong})).block;
  assert.deepEqual(partial.buttons.map(b=>b.dataset.key),['planned-reuse:'+validation]);
  assert.match(partial.text,/Some recorded entries are not shown/);
  assert.doesNotMatch(partial.text,new RegExp(later));
  const many=Array.from({length:33},(_,i)=>['recipes/m'+i,String(i).padStart(32,'0')]);
  const capped=(await render({...declined,covers:{...covers,products:Object.fromEntries(many),
    definitions:Object.fromEntries(many.map(([ref])=>[ref,digest]))}})).block;
  assert.equal(capped.buttons.length,32);
  assert.match(capped.text,/Some recorded entries are not shown/);
  for (const request of [
    {...declined,id:'b'.repeat(32)}, {...declined,state:'queued'}, {...declined,state:'succeeded'},
    {...declined,scratch:true}, {...declined,covers:{...covers,scratch:true}},
    {...declined,covers:{...covers,commit:null}}, {...declined,covers:{...covers,every:false}},
    {...declined,covers:{...covers,targets:['steps/other']}}, {...declined,covers:{...covers,products:undefined}},
    {...declined,covers:{...covers,products:[]}}, {...declined,covers:{...covers,products:{}}},
    {...declined,covers:{...covers,definitions:{}}},
  ]) assert.equal((await render(request)).block,undefined);
  assert.equal((await render(declined,{kind:'agent',scopes:['edit']})).block,undefined);
  assert.deepEqual(selected,['run:'+earlier]);
  assert.equal(calls.length,1);
  console.log('Terminal Train keeps exact request-time reuse separate from actual runs and requires an explicit inspect click.');
}
async function currentBenchmarkRoute() {
  const P = window.TuldokProject, S = window.LabScreens;
  const ref = 'benchmarks/score', id = 'a'.repeat(32), commit = 'f'.repeat(40);
  const requestRuns = ['b'.repeat(32),'c'.repeat(32)], currentRuns = ['d'.repeat(32),'e'.repeat(32)];
  const fixture = JSON.parse(fs.readFileSync(path.join(__dirname,'fixtures/tuldok_project/buildable/project',ref+'.json'),'utf8'));
  const receipt = {id,state:'succeeded',targets:[ref],every:false,scratch:false,decided_at:'2026-12-20T16:00:00Z',
    covers:{commit,steps:[]},runs:requestRuns.map((run,i)=>({id:run,reference:ref,subject:fixture.subjects[i].name,state:'succeeded'}))};
  let answer = receipt, emptyPage;
  const reads=[], routes=[], noChange=()=>assert.fail('The transition must not write or stage work.');
  const actions={openBenchmark:(...args)=>routes.push(args),go:noChange,keepUI:noChange,setUI:noChange};
  const metric=fixture.metrics[0], subjects=fixture.subjects.map(s=>({...s,key:'subject:'+s.name}));
  const source=run=>({run,reference:ref,commit,environment:'environments/test-python',sources:['score.py'],inputs:{}});
  const row={case:'case-2',group:'region=east',value:6,baseline:2};
  const parentAttempt = 'e'.repeat(32);
  const resumed = {...source('d'.repeat(32)),reference:'recipes/fit-a',checkpoint_history:{
    state:'truncated', selections:[{run:parentAttempt,step:16,identity:'f'.repeat(64),
      commit:'a'.repeat(40),restoration:'confirmed',recovery:{staging_seconds:0,
        last_logged_step:18,logged_step_gap:2,logged_interval_seconds:1.5,
        first_after_parent:{step:19,seconds:3.25}}}]}};
  P.call = noChange;
  P.read = async (name,args) => {
    reads.push([name,args && JSON.parse(JSON.stringify(args))]);
    if (name==='build_request') { assert.equal(args.request,id); return answer; }
    if (name==='inspect_cases' && emptyPage) {
      if (emptyPage instanceof Error) throw emptyPage;
      return emptyPage;
    }
    if (name==='inspect_cases') return {rows:[row],selected:row.case,selected_group:row.group,offset:0,total:1,rules:[],trace:[],
      summary:{median:6,min:6,p10:6,p90:6,max:6,count:1,unavailable:0},lineage:[source(currentRuns[0])],
      comparison:{counts:{higher:1,lower:0,equal:0,missing:0},lineage:[source(currentRuns[1]),resumed],trace:[]}};
    return {environments:{environments:[]},runs:{runs:[]},build_requests:{requests:[answer]}}[name] ?? assert.fail(name);
  };
  const idle=()=>new Promise(ok=>setImmediate(ok));
  const name='Inspect current benchmark', note='This view may include later runs.';
  async function train(value) {
    identity = inspector; answer=value;
    const main=new Node('main'), aside=new Node('aside'), before=reads.length;
    main._view='train'; aside.parentElement=new Node('section');
    S.train(main,aside,{sel:{train:'request:'+id},ui:{}},actions,{map:{byId:new Map()}});
    await idle();
    assert.deepEqual(reads.slice(before),[['runs',undefined],['build_requests',undefined],
      ['environments',undefined],['build_request',{request:id}]]);
    return aside;
  }
  const aside = await train(receipt), open = aside.buttons.find(button=>button.textContent===name);
  assert.ok(open); assert.ok(aside.text.includes(note));
  assert.ok(!aside.buttons.some(button=>button.textContent==='Inspect results'));
  const before=reads.length; open.listeners.click();
  assert.deepEqual(routes,[['score']]);
  assert.equal(reads.length,before,'The click selects the same current benchmark, with no extra data passed or fetched.');
  // This is the existing case component after ordinary subject/control selection, not a new read or pinned chart.
  context.Option = function(text,value) { return Object.assign(new Node('option',text),{value}); };
  Node.prototype.add = Node.prototype.appendChild;
  Node.prototype.remove = function(){};
  const append = Node.prototype.append;
  Node.prototype.append = function(...nodes) { return append.call(this,...nodes.map(node=>typeof node==='string'?new Node('#text',node):node)); };
  const view={name:routes[0][0],subjects,metrics:fixture.metrics};
  const panel=window.LabCases.section(view,subjects[0],{inspection:{benchmark:view.name,subject:'fit-a',baseline:'zero'}},actions);
  await idle();
  assert.deepEqual(reads.slice(before),[['inspect_cases',{benchmark:'score',subject:'fit-a',metric:metric.id,
    group:'',offset:0,baseline:'zero'}]]);
  assert.ok(panel.text.includes('Local run '+currentRuns[0]));
  assert.ok(panel.buttons.some(button=>button.dataset.key==='cases:baseline:run:'+currentRuns[1]));
  assert.ok(panel.buttons.some(button=>button.dataset.key==='cases:baseline:run:'+parentAttempt));
  assert.ok(panel.text.includes('Checkpoint '+'f'.repeat(64)));
  assert.match(panel.text,/Step 16.*Restoration confirmed.*Earlier checkpoint history truncated/s);
  assert.match(panel.text,/Staging 0 s.*Logged step gap 2 through parent step 18.*Parent logged interval 1.5 s/s);
  assert.ok(panel.text.includes('First log past parent at step 19 after 3.25 s from staging'));
  assert.match(panel.text,/case-2 region=east 2 6 4 Regressed/);
  assert.ok(requestRuns.every(run=>!panel.text.includes(run)));
  // A previously valid next page can disappear when a current producer has fewer rows.
  const summary = {count:8,unavailable:1};
  const empty = {group:'',offset:50,total:0,rows:[],summary,reason:'No measurements on this page. Return to the first page or rebuild the benchmark.'};
  const scope = {benchmark:'score',subject:'fit-a',metric:metric.id,baseline:'zero',group:'',offset:50};
  const ui = {inspection:{...scope}}, callsBefore=reads.length, updates=[];
  const pageActions = {...actions,setUI:(key,value)=>{updates.push([key,value]);ui[key]=value;}};
  async function page(reply, selection = scope) {
    emptyPage=reply;
    ui.inspection={...selection};
    const shown=window.LabCases.section(view,subjects[0],ui,pageActions);
    await idle();
    return shown;
  }
  const control = (box,key) => box.buttons.find(b=>b.dataset.key==='cases:'+key);
  const beyond = await page(empty);
  assert.ok(control(beyond,'first'));
  assert.equal(control(beyond,'plan'),undefined);
  assert.match(beyond.text,/No measurements on this page/);
  assert.doesNotMatch(beyond.text,/rebuild/i);
  control(beyond,'first').listeners.click();
  assert.deepEqual(reads.slice(callsBefore),[['inspect_cases',scope]],'The control only selects the first page.');
  assert.equal(updates[0][0],'inspection');
  const recovered = await page(null,ui.inspection);
  assert.deepEqual(reads.slice(callsBefore),[['inspect_cases',scope],['inspect_cases',{...scope,offset:0}]]);
  assert.match(recovered.text,/case-2/);
  assert.ok(recovered.text.includes('Local run '+currentRuns[0]));
  assert.ok(recovered.buttons.some(button=>button.dataset.key==='cases:baseline:run:'+currentRuns[1]));
  const boundary = await page({...empty,offset:9},{...scope,offset:9});
  assert.ok(control(boundary,'first'));
  assert.equal(control(boundary,'plan'),undefined,'Unavailable rows contribute to the recorded page range.');
  for (const [reply,selector] of [
    [{...empty,summary:null,reason:'No current measurements.'},scope],
    [{...empty,summary:{count:0,unavailable:9}},scope],
    [{...empty,summary:{count:'8',unavailable:1}},scope],
    [{...empty,summary:{count:8,unavailable:-1}},scope],
    [{...empty,summary:{count:48,unavailable:3}},scope],
    [{...empty,summary:{count:Number.MAX_SAFE_INTEGER,unavailable:1}},scope],
    [{...empty,offset:0},scope],
    [{...empty,group:'region=another'},scope],
    [{...empty,total:1},scope],
    [{...empty,offset:0},{...scope,offset:0}],
  ]) {
    const unproven = await page(reply,selector);
    assert.ok(control(unproven,'plan'),'Keep the existing recovery for absent or unproven evidence.');
  }
  const refused = await page(Object.assign(new Error('The checked measurements are no longer current.'),{code:'stale'}));
  assert.match(refused.text,/no longer current/);
  assert.equal(control(refused,'first'),undefined);
  assert.equal(control(refused,'plan'),undefined);
  emptyPage=null;
  for (const value of [{...receipt,state:'declined'},{...receipt,every:true},
    {...receipt,targets:['steps/no-chart']},{...receipt,targets:[ref,'benchmarks/other']}]) {
    const skipped=await train(value);
    assert.ok(!skipped.text.includes(note));
    assert.ok(!skipped.buttons.some(button=>button.textContent===name));
  }
  console.log('Train labels the existing checkout benchmark as current, not as the completed request’s evidence.');
}
async function truncatedObjectiveRoute() {
  const P = window.TuldokProject, S = window.LabScreens, ref = 'benchmarks/score', subject = 'fit-a', control = 'zero';
  const fixture = JSON.parse(fs.readFileSync(path.join(__dirname,'fixtures/tuldok_project/buildable/project/benchmarks/score.json'),'utf8'));
  const digest='f'.repeat(64), commit='c'.repeat(40), metric='error';
  const files = [subject,control].map((name,i)=>{
    const run = String(i+1).repeat(32);
    return {target:ref,subject:name,run,commit,name:'results',state:'matched',producer:'cited-run',comparison:'observations',
      expected:digest,sha256:digest,original:{source:'receipt',run,commit}};
  });
  const runs = Object.fromEntries(files.map(f=>[ref+'#'+f.subject,{run:f.run,commit,files:{results:digest}}]));
  const rule = {title:'Review the missed threshold',subject,metric,baseline:control,at_most:2};
  const objective = {rule,status:'missed',cases:16,passed:3,misses:13,examples:Array.from({length:10},(_,i)=>
    ({case:String(i+3),value:i+3,target:2,selection:{benchmark:'score',subject,metric,baseline:control,
      run:files[0].run,baseline_run:files[1].run,case:String(i+3),case_group:''}}))};
  const assessment = {benchmark:'score',reproduction:'undeclared',metrics:[],objectives:[objective]};
  const compared = {state:'matched',validation:[ref],coverage:{validation:'matched'},receipt_check:{all_files_matched:true},files,runs,
    assessments:[assessment],studies:{score:{name:'score',title:fixture.title,metrics:fixture.metrics}},plan:{steps:[],counts:{build:0}}};
  const note = {question:'Where are the remaining misses?',outcome:'Reported result.',limitation:'Sample only.',evidence:'Checked case examples.',
    next_experiment:'Inspect the remaining measurements.',comparison:compared};
  const opened = {read:Promise.resolve(note)}, priorOrigin = {run:'e'.repeat(32)}, reads=[], routes=[];
  const workspace = {screen:'train',sel:{},ui:{openedCase:opened,fromCase:priorOrigin}};
  const forbidden = () => assert.fail('Opening a current inspection must not request work or recheck the study.');
  const act = {go:forbidden,select:forbidden,setUI:forbidden,keepUI:(key,val)=>{workspace.ui[key]=val;},
    openBenchmark:(...args)=>routes.push(args)};
  const actions = node => node.buttons.filter(b=>b.text==='Inspect current cases for this objective');
  const render = (changes={})=>S.checkedReportFixture({...note,comparison:{...compared,...changes}},opened,act,forbidden,null,workspace);
  identity=inspector;
  P.read=P.call=forbidden;
  const initial = render();
  assert.match(initial.text,/Inspect 10 of 13 misses.*3\/16 passed · 13 missed/);
  const open = only(actions(initial),()=>true); open.isConnected=true;
  const oldRead = opened.read;
  opened.read=Promise.resolve(); open.listeners.click(); opened.read=oldRead;
  identity={...inspector}; open.listeners.click(); identity=inspector;
  assert.deepEqual(routes,[]);
  open.listeners.click();
  assert.deepEqual(routes,[['score','subject:fit-a']]);
  const objectiveIntent = {benchmark:'score',subject,metric,baseline:control,currentObjective:{metric,baseline:control}};
  assert.deepEqual(JSON.parse(JSON.stringify(workspace.ui.inspection)),objectiveIntent);
  assert.equal(workspace.ui.openedCase,opened);
  assert.equal(workspace.ui.fromCase,priorOrigin,'The shortcut does not change a prior case origin itself.');
  assert.equal(objective.misses,13);
  for (const changes of [
    {runs:{}}, {from_plans:['a'.repeat(32)]}, {files:[files[0]]},
    {assessments:[{...assessment,objectives:[{...objective,misses:10,passed:6}]}]},
    {assessments:[{...assessment,objectives:[{...objective,rule:{...rule,metric:'missing'}}]}],
      studies:{score:{...compared.studies.score,metrics:[...fixture.metrics,{id:'missing',title:'Absent metric'} ,{id:'missing',title:'Ambiguous metric'}]}}},
  ]) assert.deepEqual(actions(render(changes)),[]);
  const absolute = render({assessments:[{...assessment,objectives:[{...objective,rule:{title:rule.title,subject,metric,at_most:2}}]}]});
  const absoluteOpen = only(actions(absolute),()=>true);absoluteOpen.isConnected=true;absoluteOpen.listeners.click();
  assert.equal(workspace.ui.inspection.baseline,undefined,'No baseline is inferred for an absolute objective.');

  // The actual Benchmarks route resolves an explicit subject, never a recipe alias or a default metric/control.
  workspace.ui.inspection = objectiveIntent;
  workspace.screen='benchmarks'; workspace.benchmark='score'; workspace.sel.benchmarks='subject:fit-a';
  workspace.cmp=[];
  const treeNames = [window.LabTree.refName,window.LabTree.nameOf];
  window.LabTree.refName = window.LabTree.nameOf = model=>model.title;
  const model={id:'recipes/fit-a',title:'Fit A',kind:'refinement'};
  const map={byId:new Map([[model.id,model]])};
  P.peek = name=>name==='intervals'?null:undefined;
  try {
    for (const [doc,exists,expected] of [
      [{...fixture,metrics:[...fixture.metrics].reverse()},true,true],
      [{...fixture,subjects:[...fixture.subjects,{...fixture.subjects[0],name:'alias'}]},true,true],
      [{...fixture,subjects:[fixture.subjects[0]]},true,false],
      [{...fixture,subjects:[fixture.subjects[1]]},true,false],
      [{...fixture,subjects:[...fixture.subjects,fixture.subjects[0]]},true,false],
      [{...fixture,metrics:fixture.metrics.filter(m=>m.id!==metric)},true,false],
      [fixture,false,false],
    ]) {
      const before=reads.length;
      P.read=async (op,args)=>{
        reads.push([op,args&&JSON.parse(JSON.stringify(args))]);
        if(op==='definitions') return {definitions:[]};
        if(op==='results_overview') return {benchmarks:[{benchmark:exists?'score':'other',subjects_with_results:1}]};
        if(op==='results') return {document:doc,rows:[],total:0,historical_subjects:[]};
        if(op==='inspect_cases') return new Promise(()=>{});
        return forbidden();
      };
      const main=new Node('main'),aside=new Node('aside');main._view='benchmarks/';main.clientWidth=930;aside.parentElement=new Node('section');
      S.benchmarks(main,aside,workspace,act,{map});
      await new Promise(resolve=>setImmediate(resolve));
      const scoped=reads.slice(before).filter(([op])=>op==='inspect_cases');
      assert.deepEqual(scoped,expected?[['inspect_cases',{benchmark:'score',subject,metric,group:'',offset:0,baseline:control}]]:[]);
      if (!exists) assert.ok(!reads.slice(before).some(([op])=>op==='results'),'Do not fall back to another benchmark.');
      assert.match(main.text,expected?/Current cases for this objective. The checked study is unchanged/:/not available in the current/);
      assert.doesNotMatch(main.text,/13 misses/);
    }

    // Exercise the normal hash, redraw and control callbacks after the first response,
    // with a unique recipe key different from the saved objective's literal subject key.
    const main = new Node('main'), aside = new Node('aside'), elements = new Map([['main',main],['aside',aside]]);
    main.clientWidth=930; aside.parentElement=new Node('section');
    const listeners = {}, loc = {hash:'#train', search:'', pathname:'/project'};
    const shellWindow = {TuldokProject:{map:()=>new Promise(()=>{})}, LabActions:{connect(){}},
      LabScreens:{...S,theme:{init(){}},overview:()=>false}, addEventListener:(event,fn)=>{listeners[event]=fn;}};
    const appDocument = {querySelector:()=>null, getElementById:key=>{
      if (!elements.has(key)) elements.set(key,new Node('div'));
      const el=elements.get(key); el.classList.remove=()=>{}; return el;
    }};
    const app=path.join(__dirname,'../static/project-workspace/app.js');
    const source=fs.readFileSync(app,'utf8'), hook="    window.addEventListener('tuldok-session-ended', sessionChanged);";
    assert.ok(source.includes(hook));
    vm.runInNewContext(source.replace(hook,hook+'\n    data.map = fixtureMap; window.fixture = { state, parse, render, act }; return;'),
      {window:shellWindow,document:appDocument,location:loc,history:{replaceState(){}},URLSearchParams,fixtureMap:map},{filename:app});
    const shell=shellWindow.fixture, idle=()=>new Promise(resolve=>setImmediate(resolve));
    const mount=async()=>{ shell.parse(); shell.render(); await idle(); };
    const byKey=key=>only(flatPlot(main),node=>node.dataset.key===key);
    const queries=()=>reads.filter(([name])=>name==='inspect_cases').slice(queryStart).map(([,args])=>args);
    const queryStart=reads.filter(([name])=>name==='inspect_cases').length;
    const staleRead=()=>assert.fail('No check or workload is needed for this transition.');
    const runFile = run => ({run,reference:ref,commit,sources:[],inputs:{}});
    const chosenRun=files[0].run, previousControl=files[1].run;
    const caseId = i => 'current-' + String(i).padStart(2,'0');
    const extraControl = {...fixture.subjects[1],name:'another-control'};
    let currentDoc = {...fixture,subjects:[...fixture.subjects,extraControl]};
    P.call=async(op,args)=>{
      assert.equal(op,'progress','The existing explicit Train run inspector is the only call.');
      assert.equal(args.run,chosenRun); return {run:{state:'succeeded'}};
    };
    P.read=async(op,args)=>{
      reads.push([op,args&&JSON.parse(JSON.stringify(args))]);
      if (op==='definitions') return {definitions:[]};
      if (op==='results_overview') return {benchmarks:['score','other'].map(benchmark=>({benchmark,subjects_with_results:1}))};
      if (op==='results') return {document:currentDoc,rows:[],total:0,historical_subjects:[]};
      if (op==='run') return {id:args.run,reference:ref,state:'succeeded',subject};
      if (op==='inspect_cases') {
        assert.equal(args.benchmark,'score'); assert.equal(args.subject,subject);
        const rows=Array.from({length:Math.min(50,51-args.offset)},(_,i)=>({case:caseId(args.offset+i),group:'',value:9,baseline:6}));
        return {offset:args.offset,total:51,rows,selected:args.case,selected_group:args.case_group,rules:[],trace:[],
          summary:{count:51,unavailable:0,min:9,p10:9,median:9,p90:9,max:9},lineage:[runFile(chosenRun)],
          ...(args.baseline && {comparison:{counts:{higher:51,lower:0,equal:0,missing:0},lineage:[runFile(previousControl)],trace:[]}})};
      }
      return {runs:{runs:[]},build_requests:{requests:[]},environments:{environments:[]}}[op] ?? staleRead();
    };
    const visit=async()=>{
      loc.hash='#train'; shell.parse();
      shell.state.ui.openedCase=opened;
      const initial= S.checkedReportFixture(note,opened,shell.act,staleRead,null,shell.state);
      const cta=only(actions(initial),()=>true); cta.isConnected=true;
      const prior=queries().length;
      cta.listeners.click();
      assert.equal(queries().length,prior,'No case read before visiting the explicit route.');
      assert.equal(loc.hash,'#benchmarks/subject%3Afit-a');
      await mount();
    };
    const scope={benchmark:'score',subject,metric,group:'',offset:0,baseline:control};
    await visit();
    assert.deepEqual(queries(),[scope]);
    assert.match(main.text,/Current cases for this objective.*current-00/);
    const oldControl=byKey('cases:row:0'), panel=only(flatPlot(main),node=>node.className==='case-inspection');
    panel.isConnected=true;
    identity={...inspector}; oldControl.listeners.click(); await idle(); identity=inspector;
    assert.deepEqual(queries(),[scope],'Superseded actor cannot act on an old current-case control.');
    oldControl.listeners.click(); await idle();
    assert.deepEqual(queries().at(-1),{...scope,case:caseId(0),case_group:''});
    assert.equal(byKey('cases:row:0').getAttribute('aria-pressed'),'true');

    const operate = async (key,event='click',value)=>{
      only(flatPlot(main),node=>node.className==='case-inspection').isConnected=true;
      const control=byKey('cases:'+key);
      if (value!==undefined) control.value=value;
      control.listeners[event](); await idle();
    };
    await operate('subject:run:'+chosenRun);
    assert.equal(loc.hash,'#train/run%3A'+chosenRun);
    await mount();
    assert.equal(shell.state.ui.inspection,undefined,'The current selector is parked only in its explicit run origin.');
    assert.equal(shell.state.ui.fromCase.key,'subject:fit-a');
    only(aside.buttons,b=>b.text==='Back to case · '+caseId(0)).listeners.click();
    await mount();
    assert.deepEqual(queries().at(-1),{...scope,case:caseId(0),case_group:''});
    assert.equal(byKey('cases:row:0').getAttribute('aria-pressed'),'true');
    await operate('next');
    assert.deepEqual(queries().at(-1),{...scope,offset:50});
    assert.match(main.text,/current-50/);
    await operate('previous');
    assert.deepEqual(queries().at(-1),scope);
    await operate('metric','change','seconds');
    assert.deepEqual(queries().at(-1),{...scope,metric:'seconds'});
    assert.match(main.text,/Current cases with your selected metric or control. The checked study is unchanged/);
    assert.doesNotMatch(main.text,/Current cases for this objective/);
    await operate('baseline','change','another-control');
    assert.deepEqual(queries().at(-1),{...scope,metric:'seconds',baseline:'another-control'});

    // Ordinary departure does not keep the special selector for a direct URL or an old control.
    const before=queries().length;
    shell.act.go('overview'); await mount();
    assert.equal(shell.state.ui.inspection,undefined);
    oldControl.listeners.click();
    shell.act.go('benchmarks','subject:fit-a'); await mount();
    assert.equal(queries().length,before);
    assert.doesNotMatch(main.text,/Current cases for this objective|Inspect cases · Fit a/);
    await visit();
    assert.deepEqual(queries().at(-1),scope);
    assert.equal(queries().length,before+1);
    listeners['tuldok-session-ended']();
    assert.equal(shell.state.ui.inspection,undefined);
    await mount(); assert.equal(queries().length,before+1);
    await visit();
    shell.act.setBenchmark('other'); await mount();
    assert.equal(shell.state.ui.inspection,undefined);
    assert.equal(loc.hash,'#benchmarks');
    assert.equal(queries().length,before+2);
    assert.equal(objective.misses,13);
  } finally {
    [window.LabTree.refName,window.LabTree.nameOf] = treeNames;
  }
  console.log('Truncated objective cases keep the exact subject through current controls and explicit Back, without changing the checked study.');
}

async function pairedProducerProvenance() {
  const P = window.TuldokProject, cases = window.LabCases;
  const fixture = path.join(__dirname,'fixtures/tuldok_project/buildable/project/benchmarks/score.json');
  const benchmark = JSON.parse(fs.readFileSync(fixture,'utf8'));
  const subjects = benchmark.subjects.map(s=>({...s,key:'subject:'+s.name}));
  const [subject,baseline] = subjects, view = {name:'score',subjects,metrics:benchmark.metrics};
  const target = 'benchmarks/score', selected = 'a'.repeat(32), control = 'b'.repeat(32), newer = 'c'.repeat(32), commit = 'd'.repeat(40);
  const source = run => ({run,reference:target,commit,sources:[],inputs:{}});
  const checked = (subject,run) => ({subject,run,target,commit,comparison:'observations',state:'matched'});
  const files = [checked(subject.name,selected),checked(baseline.name,control)];
  const current = {lineage:[source(control)],counts:{lower:0,higher:1,equal:0,missing:0},trace:[]};
  const moved = {...current,lineage:[source(newer)]};
  const match = 'matches the checked study', differs = 'differs from the checked study', unknown = 'identity could not be confirmed';
  const forbidden = () => assert.fail('Producer provenance must not read again, change selection, or request work.');
  const read = P.read, call = P.call;
  P.call = forbidden;
  try {
    for (const scenario of [
      {answer:current,primary:match,other:match},
      {answer:moved,primary:match,other:differs}, // Identical case, group and score, different producer.
      {answer:current,candidate:newer,primary:differs,other:match},
      {answer:current,cited:[files[0],{...files[1],target:'benchmarks/other'}],primary:match,other:'not checked in this study'},
      {answer:current,cited:[],primary:unknown,other:unknown},
      {answer:current,cited:[files[0],{...files[1],commit:undefined}],primary:match,other:unknown},
      {answer:current,cited:[files[0],files[1],checked(baseline.name,newer)],primary:match,other:unknown},
      {answer:{...current,lineage:[]},primary:match,other:unknown},
      {answer:{...current,lineage:[{...source(control),commit:'e'.repeat(40)}]},primary:match,other:unknown},
      {answer:{reason:'Current control unavailable.'},primary:match,other:'unavailable'},
      {answer:null,single:true},
      {answer:moved,notMatched:true},
    ]) {
      const args = {benchmark:'score',subject:subject.name,metric:'error',...(scenario.single?{}:{baseline:baseline.name})};
      const row = {case:'y',group:'',value:4,baseline:3};
      const result = {rows:[row],selected:row.case,selected_group:row.group,offset:0,total:1,rules:[],trace:[],
        summary:{median:4,min:4,p10:4,p90:4,max:4,count:1,unavailable:0},lineage:[source(scenario.candidate || selected)],
        ...(scenario.answer?{comparison:scenario.answer}:{})};
      const reads = [];
      P.read = async (op,selection) => { reads.push([op,JSON.parse(JSON.stringify(selection))]); return result; };
      const comparison = {state:scenario.notMatched?'different':'matched',files:scenario.cited || files};
      const panel = cases.section(view,subject,{inspection:args,openedCase:{studyCheck:{comparison}}},
        {go:forbidden,setUI:forbidden,keepUI:forbidden});
      await new Promise(resolve=>setImmediate(resolve));
      assert.deepEqual(reads,[['inspect_cases',{...args,group:'',offset:0}]]);
      const provenance = only(flatPlot(panel),n=>n.className==='small measurement-source');
      const prefix = 'Local run '+(scenario.candidate || selected);
      assert.equal(provenance.text.replace(/ +/g,' '),scenario.single?prefix+' · Same local run as the study checked in Train':
        scenario.notMatched?prefix:prefix+' · Selected producer: '+scenario.primary+' · Control producer: '+scenario.other);
      if (scenario.answer && !scenario.answer.reason) assert.match(panel.text,/y 3 4 1 Regressed/);
    }
  } finally {
    P.read = read;
    P.call = call;
  }
  console.log('Current paired cases label each producer independently of its numeric value and the checked study.');
}
async function caseReturnContinuity() {
  const P=window.TuldokProject, S=window.LabScreens, caseAPI=window.LabCases;
  const ref='benchmarks/roundtrip', a='a'.repeat(32), b='b'.repeat(32), c='c'.repeat(32), d='d'.repeat(32);
  const subjects=['candidate','control'].map(name=>({name,title:name,key:'subject:'+name}));
  const [subject] = subjects, metric={id:'error',title:'Error',better:'lower'};
  const view={name:'roundtrip',subjects,metrics:[metric]};
  const source=run=>({run,reference:ref,commit:'f'.repeat(40),environment:'environments/cpu',sources:[],inputs:{}});
  const caseId='case-2', fullGroup='region=east;host=toy';
  const answer=({primary=a, control=c, value=11, g=fullGroup, withControl=false, missingControl=false, empty=false, extra}={})=> {
    if (empty) return {rows:[],reason:'No current measurements.'};
    const row={case:caseId,group:g,value,...(withControl?{baseline:missingControl?null:2}:{})};
    return {rows:[row],selected:row.case,selected_group:row.group,offset:0,total:1,rules:[],trace:[],
      summary:{median:value,min:value,p10:value,p90:value,max:value,count:1,unavailable:0},
      lineage:[source(primary),...(extra?[source(extra)]:[])],
      ...(withControl?{comparison:{counts:{higher:1,lower:0,equal:0,missing:0},lineage:[source(control)],trace:[]}}:{})};
  };
  const idle=()=>new Promise(ok=>setImmediate(ok));
  for (const {label,first,later,blocked,invalidated,removed,opened,side='subject',closeSource} of [
    {label:'same single producer',first:answer(),later:answer(),blocked:false},
    {label:'replaced producer with identical case scope',first:answer(),later:answer({primary:b,value:77}),blocked:true},
    {label:'changed baseline only',first:answer({withControl:true}),later:answer({withControl:true,control:d}),blocked:true},
    {label:'same pair',first:answer({withControl:true}),later:answer({withControl:true}),blocked:false},
    {label:'previously unmeasured baseline now available',first:answer({withControl:true,missingControl:true}),
      later:answer({withControl:true}),blocked:true},
    {label:'same subject and unmeasured baseline',first:answer({withControl:true,missingControl:true}),
      later:answer({withControl:true,missingControl:true}),blocked:false},
    {label:'clicked input run removed with same primary producer',first:answer({extra:d}),later:answer(),
      opened:d,blocked:true},
    {label:'clicked unpaired baseline source replaced',first:answer({withControl:true,missingControl:true}),
      later:answer({withControl:true,missingControl:true,control:d}),opened:c,side:'baseline',blocked:true},
    {label:'same unpaired baseline source remains',first:answer({withControl:true,missingControl:true}),
      later:answer({withControl:true,missingControl:true}),opened:c,side:'baseline',blocked:false},
    {label:'closing baseline source does not retire custody on redraw',first:answer({withControl:true}),
      later:answer({withControl:true}),opened:c,side:'baseline',closeSource:true,blocked:false},
    {label:'changed selected full group',first:answer(),later:answer({g:'region=west;host=toy',value:77}),blocked:true},
    {label:'no current measurement',first:answer(),later:answer({empty:true}),blocked:true},
    {label:'metric removed',first:answer(),later:answer(),removed:'metric'},
    {label:'baseline removed',first:answer({withControl:true}),later:answer(),removed:'baseline'},
    {label:'no familiar producer shown',first:answer({primary:'legacy'}),later:answer({primary:b,value:77}),blocked:false},
    {label:'retired response in flight',first:answer(),later:answer({primary:b,value:77}),invalidated:true},
  ]) {
    identity=inspector;
    const state={sel:{},ui:{inspection:{benchmark:view.name,subject:subject.name,metric:metric.id,
      group:'region=east',...(first.comparison?{baseline:subjects[1].name}:{})}}};
    const routes=[], reads=[], calls=[], selections=[];
    let phase=0, resolve;
    P.call=async (op,args)=>{
      calls.push([op,args]); assert.equal(op,'progress');
      return {run:{state:'succeeded'}};
    };
    P.read=async (op,args)=>{
      reads.push([op,args&&JSON.parse(JSON.stringify(args))]);
      if (op==='inspect_cases') return phase===0?first:new Promise(ok=>{resolve=ok;});
      if (op==='run') return {id:args.run,reference:ref,state:'succeeded',subject:subject.name};
      return {environments:{environments:[]},runs:{runs:[]},build_requests:{requests:[]}}[op]??assert.fail(op);
    };
    const act={keepUI:(key,value)=>{state.ui[key]=value;},go:(screen,key)=>{
      state.sel[screen]=key;routes.push([screen,key]);
    },openBenchmark:(...args)=>routes.push(args),setUI:(...args)=>selections.push(args)};
    const initial=caseAPI.section(view,subject,state.ui,act);
    await idle();
    const firstRun=opened||first.lineage[0].run;
    const button=only(initial.buttons,node=>node.dataset.key==='cases:'+side+':run:'+firstRun);
    button.listeners.click();
    assert.deepEqual(routes,[['train','run:'+firstRun]]);
    const main=new Node('main'),aside=new Node('aside');
    main._view='train';aside.parentElement=new Node('section');
    S.train(main,aside,state,act,{map:{byId:new Map()}});
    await idle();
    const expected=firstRun==='legacy'?'Back to current case':'Back to case';
    const back=only(aside.buttons,node=>node.textContent===expected+' · '+caseId);
    back.listeners.click();
    assert.deepEqual(routes.at(-1),['roundtrip',subject.key]);
    phase=1;
    const prior=reads.length;
    state.ui.focusCase=false;
    const returnedView=removed==='metric'?{...view,metrics:[{...metric,id:'replacement'}]}:
      removed==='baseline'?{...view,subjects:[subject]}:view;
    const returned=caseAPI.section(returnedView,subject,state.ui,act);
    returned.isConnected=true;
    if (closeSource) Node.prototype.querySelectorAll = function(selector) {
      const nodes = flatPlot(this);
      if(selector==='.trace-source') return nodes.filter(n=>n.className===selector.slice(1));
      if(selector==='button') return this.buttons;
      return [];
    };
    if (removed) {
      assert.equal(reads.length,prior,label);
      assert.match(returned.text,/previous metric or baseline is no longer available/,label);
      only(returned.buttons,node=>node.textContent==='Inspect current measurements').listeners.click();
      assert.equal(state.ui.fromCase,null,label);
      assert.equal(selections.length,1,label);
      assert.equal(selections[0][0],'inspection',label);
      assert.equal(selections[0][1].case,undefined,label);
      assert.equal(selections[0][1].baseline,undefined,label);
      assert.equal(selections[0][1].metric,removed==='metric'?'replacement':metric.id,label);
      assert.equal(reads.length,prior,label);
      continue;
    }
    if(invalidated) state.ui.fromCase=null;
    resolve(later);
    await idle();
    assert.deepEqual(reads.slice(prior),[['inspect_cases',{benchmark:view.name,subject:subject.name,metric:metric.id,
      group:'region=east',offset:0,case:caseId,case_group:fullGroup,...(first.comparison?{baseline:'control'}:{})}]],label);
    assert.deepEqual(JSON.parse(JSON.stringify(calls)),[['progress',{run:firstRun}]],label);
    if(invalidated) {
      assert.doesNotMatch(returned.text,/Local run|77|match the previous case/,label);
      continue;
    }
    if(blocked) {
      assert.match(returned.text,/Could not match the previous case to the same producing runs/,label);
      assert.match(returned.text,/Current values are hidden until you choose to inspect them/,label);
      assert.doesNotMatch(returned.text,/Local run|77|11|No current measurements/,label);
      only(returned.buttons,node=>node.textContent==='Inspect current measurements').listeners.click();
      assert.equal(state.ui.fromCase,null,label);
      assert.equal(reads.length,prior+1,label);
    } else {
      assert.doesNotMatch(returned.text,/Could not match the previous case|Inspect current measurements/,label);
    }
    assert.ok(returned.text.includes(later.rows.length?'Local run '+later.lineage[0].run:'No current measurements.'),label);
    if(later.rows.length) assert.ok(returned.text.includes(caseId+' · '+later.selected_group+' · '+later.rows[0].value),label);
    if (closeSource) {
      try {
        const box=only(flatPlot(returned),node=>node.className==='trace-source'&&node.dataset.side==='baseline');
        box.isConnected=true; box.open=false; box.listeners.toggle();
        assert.equal(state.ui.inspection.source,undefined);
        assert.equal(state.ui.fromCase.sourceSide,'baseline');
        const again=caseAPI.section(view,subject,state.ui,act);
        resolve(later); await idle();
        assert.match(again.text,/Local run/);
        assert.doesNotMatch(again.text,/failure|Cannot read properties|Current values are hidden/);
      } finally {
        Node.prototype.querySelectorAll = function(){return [];};
      }
    }
  }
  console.log('Returning from Train never substitutes a newer case producer until the researcher chooses the current measurements.');
}
async function inspectExactPredictionRow() {
  const P=window.TuldokProject, S=window.LabScreens;
  const descriptors=['isConnected','focus','lastChild','parentElement'].map(key=>
    [key,Object.getOwnPropertyDescriptor(Node.prototype,key)]);
  Node.prototype.isConnected=true;
  Node.prototype.focus=function(){};
  Object.defineProperty(Node.prototype,'lastChild',{configurable:true,get(){return this.children.at(-1);}});
  Object.defineProperty(Node.prototype,'parentElement',{configurable:true,get(){return this.parentNode;},
    set(value){this.parentNode=value;}});
  const run='d'.repeat(32), control='e'.repeat(32), output='times', id='table:'+run+':'+output;
  const compare={run:control,output,key:'id',truth:'label',prediction:'new',baseline:'old'};
  const sources=[run,control].map((id,i)=>({run:id,output,reference:i?'steps/gpu-one':'steps/gpu-two',
    columns:i?['id','label','old']:['id','label','new'],current:true,scratch:false,adopted:false,
    commit:(i?'c':'b').repeat(40),file_sha256:(i?'b':'a').repeat(64)}));
  const [source,baseline]=sources;
  // Same case/predictions as the existing displaced-products case-note scenario.
  const row=['01','A','A','B','regressed'], gain=['02','B','A','B','improved'];
  const page={source,baseline,columns:['case','reference','baseline','prediction','outcome'],
    summary:{columns:{key:'id',truth:'label',prediction:'new',baseline:'old'},matched:3,selected_errors:1,
      baseline_errors:1,selected_rate:1/3,baseline_rate:1/3},
    counts:{improved:1,regressed:1,both_correct:1,both_wrong:0,unpaired:1},
    rows:[row,gain,['03','B','B','B','both_correct'],['04','B','B',null,'unpaired']],total:4,previous:null,next:null,offset:0};
  const idle=()=>new Promise(ok=>setImmediate(ok));
  const controlName='Inspect case 01';
  try {
    for (const {label,initial=page,later,eligible=true,refused=false} of [
      {label:'exact regression remains',later:{...page,rows:[row],total:1}},
      {label:'files replaced',later:{...page,rows:[row],total:1,baseline:{...baseline,file_sha256:'f'.repeat(64)}},refused:true},
      {label:'run no longer current',later:{...page,rows:[row],total:1,source:{...source,current:false}},refused:true},
      {label:'no matching case',later:{...page,rows:[],total:0},refused:true},
      {label:'different outcome or values',later:{...page,rows:[['01','A','A','A','both_correct']],total:1},refused:true},
      {label:'column mapping changed',later:{...page,rows:[row],total:1,
        summary:{...page.summary,columns:{...page.summary.columns,key:'label'}}},refused:true},
      {label:'source in working files',initial:{...page,source:{...source,scratch:true}},eligible:false},
      {label:'adopted baseline',initial:{...page,baseline:{...baseline,adopted:true}},eligible:false},
      {label:'no committed identity',initial:{...page,baseline:{...baseline,commit:''}},eligible:false},
      {label:'unverified output digest',initial:{...page,source:{...source,file_sha256:null}},eligible:false},
    ]) {
      identity=inspector;
      const calls=[], visits=[], state={screen:'train',sel:{train:id},ui:{outputTable:{id,compare}},drafts:{}};
      P.call=async (op,args)=>{
        assert.equal(op,'output_table','No note, approval, or action beyond reading the comparison.');
        calls.push(JSON.parse(JSON.stringify(args)));
        return args.case?later:initial;
      };
      P.read=async op=>{
        assert.equal(op,'products');
        return {products:sources.map(file=>({run_id:file.run,csv_outputs:[file.output],reference:file.reference}))};
      };
      const main=new Node('main'); main._view='train/'+id;
      const act={keepUI:(key,value)=>{state.ui[key]=value;},setUI:(key,value)=>{visits.push(key);state.ui[key]=value;},
        select:()=>assert.fail('No run or write navigation.')};
      async function render() {
        S.train(main,new Node('aside'),state,act,{});
        await idle();
      }
      await render();
      const buttons=()=>main.buttons.filter(n=>n.textContent.startsWith('Inspect case '));
      assert.deepEqual(buttons().map(n=>n.textContent),eligible?[controlName,'Inspect case 02']:[],label);
      assert.match(main.text,/01 .*A A B regressed/,label);
      assert.equal(calls.length,1,label);
      assert.deepEqual(state.drafts,{},label);
      if(!eligible) continue;

      const stale=buttons()[0];
      await render(); // A background redraw supersedes the old generation.
      stale.listeners.click();
      assert.deepEqual(visits,[],label);
      const selected=buttons()[0];
      selected.isConnected=false; selected.listeners.click(); selected.isConnected=true;
      const original=state.screen;
      state.screen='overview'; selected.listeners.click(); state.screen=original;
      identity=owner; selected.listeners.click(); identity=inspector;
      assert.deepEqual(visits,[],label);

      selected.listeners.click();
      assert.deepEqual(visits,['outputTable'],label);
      assert.equal(calls.length,2,'Click does not eagerly prefetch.');
      await render();
      assert.deepEqual(calls.at(-1),{run,output,compare,offset:0,case:'01'},label);
      assert.equal(calls.length,3,label);
      assert.deepEqual(state.drafts,{},label);
      assert.deepEqual(buttons(),[],label);
      if(refused) {
        assert.match(main.text,/Open the comparison again/,label);
        assert.doesNotMatch(main.text,/Handoff · case 01|01 A A B/,label);
      } else {
        assert.match(main.text,/case 01.*01 A A B regressed/,label);
        assert.doesNotMatch(main.text,/Handoff · case 01|Preview validation note/,label);
        const author=only(main.buttons,n=>n.textContent==='Draft a validation note');
        author.replaceWith=value=>{
          const children=author.parentNode.children;
          children.splice(children.indexOf(author),1,value);
        };
        author.listeners.click();
        assert.match(main.text,/Handoff · case 01.*Preview validation note/,label);
        assert.equal(calls.length,3,'Explicitly drafting opens only the local editor; preview remains a separate choice.');
        const find=only(flatPlot(main),n=>n.className==='csv-find');
        find.children[0].value='02';
        find.listeners.submit({preventDefault(){}});
        assert.equal(state.ui.outputTable.case,'02');
        assert.equal(state.ui.outputTable.exactCase,undefined,'An ordinary selection retires the exact row check.');
      }
    }
  } finally {
    for(const [key,value] of descriptors) {
      if(value) Object.defineProperty(Node.prototype,key,value); else delete Node.prototype[key];
    }
  }
  console.log('Paired CSV rows open and recheck only the inspected disagreement without typing its ID or staging a note.');
}
async function modelComparisonIntervals() {
  const P = window.TuldokProject, S = window.LabScreens;
  const recipes = ['recipes/cm-b','recipes/cm-c'];
  window.LabTree.build = () => ({byId:new Map(recipes.map(id => [id,{id,title:id,kind:'refinement'}]))});
  window.LabTree.nameOf = m => m.title;
  window.LabInside = {drawing:{}};
  window.LabFields = {parts:{keptCases:async () => ({none:true})}};
  const source = path.join(__dirname,'../static/project-workspace/compare.js');
  vm.runInContext(fs.readFileSync(source,'utf8'),context,{filename:source});
  const flatten = node => [node,...node.children.flatMap(flatten)];
  const point = (low,high) => ({value:2,count:12,low,high});
  async function render(points, notSeparated, statistic = 'median', chartStatistic = 'median', chart = {}) {
    const reads = [], main = new Node('main');
    P.call = () => assert.fail('Compare must not send operations.');
    P.read = async (name,args) => {
      reads.push([name,JSON.parse(JSON.stringify(args))]);
      return {statistic,resamples:2000,seed:20261119,differs:[],same:0,more:0,benchmarks:[{
        benchmark:'cmp-bench',title:'Compare bench',
        metrics:[{id:'err',title:'Error',better:'lower'}],
        models:points.map((v,i)=>({subject:recipes[i].slice(8),values:{err:v}})),
        frontiers:chart == null ? [] : [{chart:'charts/cmp-tradeoff',title:'Error against time',
          ...(chartStatistic == null ? {} : {statistic:chartStatistic}),models:recipes.map((_,i) => ({
            on:true,not_separated_from:notSeparated ? [recipes[1-i].slice(8)] : [],
          })),...chart}],
      }]};
    };
    let painting;
    S.paint = (host,load,build) => { painting = load().then(value=>build(host,value)); };
    S.compare(main,new Node('aside'),{cmp:recipes,ui:{stat:statistic},sel:{}},{},{map:{}});
    await painting;
    assert.deepEqual(reads,[['model_compare',{recipes,statistic}]]);
    const nodes = flatten(main), cells = nodes.find(node=>node.dataset.metric==='err').children.slice(1);
    const frontier = nodes.find(node=>node.dataset.chart==='charts/cmp-tradeoff')?.children || [];
    const frontierCells = frontier.slice(1);
    return {heading:nodes.find(node=>node.textContent==='Compare bench').text,cells,frontierCells,
      frontierName:frontier[0]?.text,frontier:frontierCells.map(node=>node.text)};
  }
  const empty = await render([point(null,null),point(null,null)],false);
  assert.equal(empty.heading,'Compare bench median · No intervals available from local per-case values');
  assert.deepEqual(empty.cells.map(cell=>[cell.text,cell.dataset.value,cell.dataset.low,cell.dataset.high]),
    [['2 12 measured values','2',undefined,undefined],['2 12 measured values','2',undefined,undefined]]);
  assert.deepEqual(empty.frontier,['on the frontier','on the frontier']);
  const absent = await render([point(null,null),{...point(2,2),value:null,count:null}],false);
  assert.equal(absent.heading,empty.heading,'Bounds on a metric with no displayed value do not support the header.');
  assert.equal(absent.cells[1].text,'—');
  // A summary may deliberately omit the selected statistic, or have no measured values.
  // Neither is the same as no summary, a measured zero, or a missing interval.
  const missingValue = count => ({value:null,count,low:null,high:null});
  const missingStats = await render([missingValue(12),missingValue(0)],false);
  assert.equal(missingStats.heading,empty.heading);
  assert.deepEqual(missingStats.cells.map(cell=>cell.text),
    ['Selected statistic not reported 12 measured values','No measured values']);
  for (const cell of missingStats.cells)
    assert.deepEqual([cell.dataset.value,cell.dataset.low,cell.dataset.high], [undefined,undefined,undefined]);
  const zeroVsMissing = await render([{...point(null,null),value:0},missingValue(null)],false);
  assert.deepEqual(zeroVsMissing.cells.map(cell=>cell.text),['0 12 measured values','—']);
  assert.equal(zeroVsMissing.cells[0].dataset.value,'0');
  const single = await render([{...point(null,null),count:1},missingValue(1)],false);
  assert.deepEqual(single.cells.map(cell=>cell.text),['2 1 measured value','Selected statistic not reported 1 measured value']);
  // These two ungrouped summary rows each aggregate multiple horizons. The
  // Compare payload has the measured count, not unavailable or unique cases.
  const rollout = fs.readFileSync(path.join(__dirname,'fixtures/tuldok_project/minimal/project/results/rollout.csv'),'utf8');
  const archived = ['early-fit','stepper-k1'].map(subject => {
    const row = rollout.split('\n').find(line=>line.startsWith(subject+',rmse,,'));
    const [,,,count,unavailable,,median] = row.split(',');
    return {count:Number(count),unavailable:Number(unavailable),value:Number(median)};
  });
  assert.deepEqual(archived.map(({count,unavailable})=>[count,unavailable]),[[4,4],[8,0]]);
  const measuredOnly = await render(archived.map(({count,value})=>({count,value,low:null,high:null})),false);
  assert.deepEqual(measuredOnly.cells.map(cell=>cell.text),['0.625 4 measured values','0.875 8 measured values']);
  for (const missing of [point(null,null),point(2,null),point(2,Infinity),point(2,'2'),point(3,2)]) {
    const mixed = await render([point(2,2),missing],false);
    assert.match(mixed.heading,/95 % interval from 2,000 resamples/);
    assert.deepEqual(mixed.cells.map(cell=>[cell.dataset.value,cell.dataset.low,cell.dataset.high]),
      [['2','2','2'],['2',undefined,undefined]]);
    assert.doesNotMatch(mixed.cells[0].text,/Interval unavailable/);
    assert.match(mixed.cells[1].text,/Interval unavailable/);
    assert.deepEqual(mixed.frontier,['on the frontier','on the frontier']);
  }
  const full = await render([point(2,2),point(2,2)],true);
  assert.match(full.heading,/95 % interval from 2,000 resamples/);
  assert.match(full.heading,/assumes independent cases/);
  assert.deepEqual(full.cells.map(cell=>[cell.dataset.value,cell.dataset.low,cell.dataset.high]),
    [['2','2','2'],['2','2','2']]);
  assert.ok(full.cells.every(cell=>!cell.text.includes('Interval unavailable')));
  assert.deepEqual(full.frontier,['on the frontier, not separated from cm-c','on the frontier, not separated from cm-b']);
  assert.equal(full.frontierName,'Frontier · Error against time (median)');
  const p90 = await render([{...point(2,4),value:3},{...point(1,3),value:2.5}],true,'p90','median');
  assert.match(p90.heading,/Compare bench p90 · 95 % interval/);
  assert.deepEqual(p90.cells.map(cell=>cell.dataset.value),['3','2.5']);
  assert.equal(p90.frontierName,full.frontierName,'The chart still uses its own statistic.');
  assert.deepEqual(p90.frontier,full.frontier);
  const p10 = await render([point(2,2),point(2,2)],false,'p90','p10');
  assert.equal(p10.frontierName,'Frontier · Error against time (p10)');
  for (const unknown of [null,'unrecognized']) {
    const legacy = await render([point(2,2),point(2,2)],true,'p90',unknown);
    assert.equal(legacy.frontierName,'Frontier · Error against time','Do not invent a statistic for an older response.');
    assert.deepEqual(legacy.frontier,full.frontier);
  }
  const note = 'Frontier is defined separately for each group; see the benchmark chart.';
  // Each server row only preserves the last drawable group. In the source chart
  // these two group panels put opposite subjects on the frontier.
  for (const lastGroup of [[true,false],[false,true]]) {
    const grouped = await render([point(2,2),point(2,2)],false,'p90','median',{
      grouped:true,models:lastGroup.map(on=>({on,not_separated_from:[]})),
    });
    assert.equal(grouped.frontierName,full.frontierName);
    assert.deepEqual(grouped.frontier,[note]);
    const [cell] = grouped.frontierCells;
    assert.equal(cell.colSpan,recipes.length);
    assert.deepEqual([cell.dataset.on,cell.dataset.nsig,cell.buttons.length],[undefined,undefined,0]);
    assert.deepEqual(grouped.cells.map(c=>c.dataset.value),['2','2']);
  }
  const omitted = await render([point(2,2),point(2,2)],false,'p90','median',null);
  assert.equal(omitted.frontierName,undefined);
  assert.deepEqual(omitted.frontier,[]);
  assert.deepEqual(omitted.cells.map(c=>c.dataset.value),['2','2']);
  console.log('Compare preserves numeric evidence and distinguishes grouped, ungrouped and omitted frontiers.');
}
async function frontierRingExplanation() {
  const P = window.TuldokProject, S = window.LabScreens;
  const benchmark = 'cmp-bench', reference = 'charts/cmp-tradeoff';
  const metrics = [{id:'err',title:'Error',better:'lower'},{id:'ms',title:'Time',units:'ms',better:'lower'}];
  const subjects = [{name:'a',title:'Subject A'},{name:'b',title:'Subject B'}];
  const points = [{subject:'b',title:'Subject B',x:2,value:5,count:5,frontier:true},
    {subject:'a',title:'Subject A',x:10,value:0,count:5,frontier:true}];
  const chart = {chart:reference,title:'Error against time',form:'tradeoff',statistic:'median',group:null,
    metric:metrics[0],metric_x:metrics[1],series:[{group:'',points}],subject_count:2,missing:[]};
  const rows = points.flatMap(p=>[
    {subject:p.subject,metric:'err',median:p.value,count:p.count,origin:'values'},
    {subject:p.subject,metric:'ms',median:p.x,count:p.count,origin:'values'},
  ]);
  const subjectPair = ['b','a']; // Existing backend orders frontier points by x.
  // A=(10,0), B=(2,5) on the chart, but B−A over shared entries is x=+1, y=−1.
  // An axis can have different measurement keys; the display must not apply these directions to the dots.
  const pairedY = {low:-1,high:-1,paired:true,count:2,significant:true};
  const pairedX = {low:1,high:1,paired:true,count:2,significant:true};
  const unpairedX = {low:-9,high:2,paired:false,count:4,significant:false};
  const options = [
    {pair:{metric:pairedY,metric_x:pairedX,separated:true}, rings:0,
      context:['difference on both metrics','Error: paired, 2 shared measurements','Time: paired, 2 shared measurements']},
    {pair:{metric:pairedY,metric_x:unpairedX,separated:false}, rings:2,
      context:['difference not established on both metrics','Error: paired, 2 shared measurements','Time: unpaired, smaller sample: 4 measurements']},
    {pair:{metric:pairedY,metric_x:null,separated:null}, rings:0,
      context:['comparison unavailable on one or both metrics','Error: paired, 2 shared measurements','Time: comparison unavailable']},
    {pair:{metric:{...pairedY,count:4,significant:false},metric_x:pairedX,separated:false}, rings:2,
      context:['difference not established on both metrics','Error: paired, 4 shared measurements','Time: paired, 2 shared measurements']},
    {pair:{metric:pairedY,metric_x:pairedX,separated:true}, unbound:['a'], rings:0},
    {pair:{metric:pairedY,metric_x:pairedX,separated:true}, group:'cohort', rings:0},
    {pair:{metric:pairedY,metric_x:unpairedX,separated:false}, scope:{statistic:'p90'}, rings:0},
    {pair:{metric:pairedY,metric_x:unpairedX,separated:false}, scope:{metric_x:metrics[0]}, rings:0},
    {pair:{metric:pairedY,metric_x:unpairedX,separated:false}, scope:{metric:metrics[1]}, rings:0},
    {pair:{metric:pairedY,metric_x:unpairedX,separated:false}, scope:{grouped:true}, rings:0},
    {pair:{metric:pairedY,metric_x:unpairedX,separated:false}, legacy:true, rings:2},
  ];
  P.call = () => assert.fail('Reading the Benchmarks tab must not request work.');
  for (const {pair,context,rings,unbound,group,scope,legacy} of options) {
    const data = {...chart,unbound,group:group || null,series:[{group:group ? 'seen' : '',points}]};
    const main=new Node('main');
    main.clientWidth=930;main._view='benchmarks/';
    const reads=[];
    P.read = async op => {
      reads.push(op);
      if (op==='results_overview') return {benchmarks:[{benchmark,subjects_with_results:2}]};
      if (op==='definitions') return {definitions:[
        {kind:'benchmark',reference:'benchmarks/'+benchmark,title:'Compare bench'},
        {kind:'chart',reference,title:data.title,benchmark:'benchmarks/'+benchmark,form:data.form},
      ]};
      if (op==='results') return {document:{title:'Compare bench',metrics,subjects},rows,total:rows.length,historical_subjects:[]};
      assert.fail(op);
    };
    const frontier = {chart:reference,pairs:[{subjects:subjectPair,...pair}]};
    if (!legacy) Object.assign(frontier,{metric:data.metric,metric_x:data.metric_x,statistic:data.statistic,grouped:false},scope);
    P.peek = op => op==='chart' ? {data} : op==='intervals' ? {
      resamples:2000,seed:20261119,intervals:[{subject:'b',metric:'ms',median:[1.98,2.02]},
        {subject:'a',metric:'err',count:5},{subject:'b',metric:'err',count:4}],frontiers:[frontier],
    } : undefined;
    S.benchmarks(main,new Node('aside'),{sel:{},ui:{},cmp:[],benchmark},{},{map:{byId:new Map()}});
    await new Promise(resolve=>setImmediate(resolve));
    const nodes=flatPlot(main);
    const footer=only(nodes,node=>node.className?.includes('bench-iv'));
    assert.match(footer.text,/95% percentile bootstrap intervals use 2,000 resamples/);
    assert.match(footer.text,/assumes independent cases/);
    assert.match(footer.text,/A dashed ring means the comparison did not establish a difference from a neighbor on both metrics\./);
    assert.doesNotMatch(footer.text,/indistinguishable|equivalent/);
    assert.equal(nodes.filter(node=>node.getAttribute('class')==='nsig').length,rings);
    const panel = only(nodes,node=>node.dataset.series===(group ? 'seen' : ''));
    const svg = only(panel.children,node=>node.tagName==='SVG');
    panel.getBoundingClientRect = svg.getBoundingClientRect = () => ({left:0,top:0,width:700,height:340});
    svg.viewBox = {baseVal:{width:700,height:340}};
    for (const [id,title,y,x,other] of [['a','Subject A','0','10','Subject B'],['b','Subject B','5','2','Subject A']]) {
      const hit = only(flatPlot(svg),node=>node.getAttribute('data-id')==='subject:'+id);
      for (const event of ['pointerenter','focus']) {
        hit.listeners[event]();
        const tip = panel._tip.node;
        assert.equal(tip.hidden,false);
        const tipText = tip.text.replace(/ +/g, ' ');
        assert.ok(tipText.includes(y+' Error (plotted)'),tip.text);
        assert.ok(tipText.includes(x+' Time (ms) (plotted)'),tip.text);
        assert.match(tip.text,/5 measured Error values/);
        if (context) {
          assert.ok(tip.text.includes(title));
          assert.ok(tip.text.includes('Plotted values summarize each subject in this chart.'));
          assert.ok(tip.text.includes('Resampling can use a different set of measurements for each metric.'));
          assert.ok(tip.text.includes('Resampling vs '+other+': '+context[0]));
          for (const label of context.slice(1)) assert.ok(tip.text.includes(label));
          const omitted = pair.metric.count === 2 ? '5 unpaired measurements omitted' : '1 unpaired measurement omitted';
          assert.ok(tip.text.includes(omitted),tip.text);
          assert.doesNotMatch(tip.text,/Time: paired, 2 shared measurements ·/,'No inferred timing omissions');
          assert.doesNotMatch(tip.text,/not told apart from/);
        } else {
          assert.doesNotMatch(tip.text,/Resampling vs|shared measurements|smaller sample/);
          if (legacy) assert.match(tip.text,/not told apart from [ab]/);
          else assert.doesNotMatch(tip.text,/not told apart from/);
        }
        assert.doesNotMatch(tip.text,/independence|equivalence|significantly better/);
        hit.listeners[event==='focus'?'blur':'pointerleave']();
        assert.equal(tip.hidden,true);
      }
      assert.equal(hit.getAttribute('role'),unbound?.includes(id)?'img':'button');
      assert.equal(hit.getAttribute('tabindex'),0);
    }
    assert.deepEqual(reads.sort(),['definitions','definitions','definitions','results','results_overview']);
  }
}
async function allSubjectsMeasuredHeading() {
  const P = window.TuldokProject, S = window.LabScreens;
  const fixture = path.join(__dirname,'fixtures/tuldok_project/minimal');
  const json = name=>JSON.parse(fs.readFileSync(path.join(fixture,name),'utf8'));
  const document = json('project/benchmarks/rollout.json');
  const rmse = json('values/rollout-stepper-k1.json').values.filter(row=>row.metric==='rmse');
  assert.equal(rmse.length,8);
  assert.equal(new Set(rmse.map(row=>row.case)).size,document.cases.count);
  assert.equal(document.cases.count,4);
  // The existing results endpoint returns ungrouped summaries for this table.
  const rows = fs.readFileSync(path.join(fixture,'project/results/rollout.csv'),'utf8').trim().split('\n').slice(1)
    .map(line=>line.split(',')).filter(([, , group])=>!group).map(([subject,metric,,count,,,median])=>
      ({subject,metric,count:Number(count),median:Number(median),origin:'values'}));
  const reads=[], updates=[], routes=[], state={sel:{},ui:{},cmp:[],benchmark:'rollout'};
  const main=new Node('main'), aside=new Node('aside');
  main.clientWidth=930; main._view='benchmarks/'; aside.parentElement=new Node('section');
  identity=inspector;
  P.call = () => assert.fail('Sorting or opening a stock subject must not send a mutation.');
  P.peek = op => op==='intervals' ? null : undefined;
  P.read = async (op,args) => {
    reads.push([op,args && JSON.parse(JSON.stringify(args))]);
    if (op==='results_overview') return {benchmarks:[{benchmark:'rollout',subjects_with_results:3}]};
    if (op==='definitions') return {definitions:[{kind:'benchmark',reference:'benchmarks/rollout',title:document.title}]};
    if (op==='results') return {document,rows,total:rows.length,historical_subjects:[]};
    if (op==='inspect_cases') return new Promise(()=>{}); // Only the original explicit inspection read is observed.
    assert.fail(op);
  };
  const act={setUI:(key,value)=>{updates.push([key,value.key,value.dir]);state.ui[key]=value;},
    keepUI:(key,value)=>{state.ui[key]=value;},select:key=>{state.sel.benchmarks=key;},
    toggleCompare:key=>{state.cmp.push(key);},go:(...args)=>routes.push(args)};
  async function render() {
    S.benchmarks(main,aside,state,act,{map:{byId:new Map()}});
    await new Promise(resolve=>setImmediate(resolve));
    const section = only(flatPlot(main),node=>node.className==='bench-all');
    const table = only(flatPlot(section),node=>node.tagName==='TABLE');
    const header = only(table.buttons,node=>node.dataset.key==='sort-count');
    const columns = table.children[0].children[0].children;
    const index = columns.indexOf(header.parentNode);
    assert.equal(header.text,'Max measured per metric');
    assert.equal(header.title,'Largest measured-value count across this subject’s metrics');
    assert.equal(columns.at(-1).text,'Per case');
    return {header, rows:table.children[1].children, counts:table.children[1].children.map(row=>row.children[index].text)};
  }
  const initial=await render();
  assert.deepEqual(initial.rows.map(row=>row.dataset.subject),['stepper-k2','early-fit','stepper-k1']);
  assert.deepEqual(initial.counts,['8','4','8']);
  for (const name of ['stepper-k1','early-fit']) {
    const row=only(initial.rows,n=>n.dataset.subject===name);
    const compare=only(flatPlot(row),n=>n.dataset.key==='cmp-subject:'+name);
    compare.listeners.click({stopPropagation() {}});
  }
  const beforeInline=reads.length;
  await render();
  const inline=only(flatPlot(main),n=>n.className==='bench-cmp');
  const table=only(flatPlot(inline),n=>n.tagName==='TABLE');
  assert.deepEqual(table.children[0].children[0].children.map(n=>n.text),['','Stepper k1','Early fit (fit-0042)']);
  assert.deepEqual(table.children[1].children.slice(-2).map(row=>row.children.map(n=>n.text)),
    [['Max measured per metric','8','4'],['Per-case values here','yes','yes']]);
  assert.deepEqual(reads.slice(beforeInline).map(([op])=>op).sort(),
    ['definitions','definitions','definitions','results','results_overview']);
  const beforeOpen=reads.length;
  only(inline.buttons,n=>n.dataset.key==='bench-open-compare').listeners.click();
  assert.deepEqual(routes,[['compare']]);
  assert.equal(reads.length,beforeOpen);
  initial.header.listeners.click();
  const ascending=await render();
  assert.equal(ascending.header.parentNode.getAttribute('aria-sort'),'ascending');
  assert.deepEqual(ascending.counts,['4','8','8']);
  ascending.header.listeners.click();
  const descending=await render();
  assert.equal(descending.header.parentNode.getAttribute('aria-sort'),'descending');
  assert.deepEqual(descending.counts,['8','8','4']);
  assert.deepEqual(updates,[['sort','count',1],['sort','count',-1]]);
  assert.equal(reads.filter(([name])=>name==='inspect_cases').length,0);
  const row=only(descending.rows,n=>n.dataset.subject==='stepper-k1');
  only(row.buttons,n=>n.dataset.key==='open-subject:stepper-k1').listeners.click({stopPropagation() {}});
  await render();
  assert.deepEqual(reads.filter(([name])=>name==='inspect_cases'),
    [['inspect_cases',{benchmark:'rollout',subject:'stepper-k1',metric:'rmse',group:'',offset:0}]]);
  assert.ok(aside.buttons.some(button=>button.text==='Inspect cases'));
  assert.match(main.text,/Inspect cases · Stepper k1/);
  console.log('Benchmarks names the maximum measured count and preserves the separate case inspection.');
}
async function verifyCitedBuilds() {
  const P = window.TuldokProject;
  const run = hex=>hex.repeat(32), commit='d'.repeat(40), check='e'.repeat(64);
  const [trial, control] = ['steps/gpu-one','steps/gpu-two'];
  const cited = (reference, id, subject='')=>({reference,subject,run:run(id),producer:'cited-run',current:false});
  const plan = (id,...runs)=>({plan_id:run(id),commit,finished_at:'2026-12-20T15:00:00Z',runs});
  const first=plan('1',cited(trial,'a')), second=plan('2',cited(control,'b'));
  const newer=plan('3',{...cited(trial,'c'),run:run('a').slice(0,-1)+'c',producer:'different-run',current:true});
  const history=[newer,second,first], validation=[trial,control];
  const study={checksum:check,validation,question:'Did validation repeat?',outcome:'Review both.',
    limitation:'Only validation.',evidence:'See the receipts.',next_experiment:'Try another case.',
    cited_runs:{[trial]:{run:run('a'),commit},[control]:{run:run('b'),commit}}};
  const idle=()=>new Promise(resolve=>setImmediate(resolve));
  const nodeConnected=Object.getOwnPropertyDescriptor(Node.prototype,'isConnected');
  const nodeFocus=Object.getOwnPropertyDescriptor(Node.prototype,'focus');
  Node.prototype.isConnected=true;
  Node.prototype.focus=function(){};
  try {
    async function open(plans=history, refs=validation, original=study) {
      identity=inspector;
      const value={study:original,path:'validation-case.md'}, reads=[];
      const saved={owner:false,read:Promise.resolve(value),value};
      let answer, reply={history:plans,validation:refs};
      const noChange=()=>assert.fail('Verification is not a route, approval or write.');
      P.read=noChange;
      P.call=async (op,args)=>{
        assert.equal(op,'saved_case');
        reads.push(JSON.parse(JSON.stringify(args)));
        if (args.history) return reply;
        assert.ok(args.from_plans);
        return new Promise((resolve,reject)=>{answer={resolve,reject};});
      };
      const root=savedDecisionScreen({ui:{savedDecision:saved}},{go:noChange,select:noChange,keepUI:noChange});
      const panel=only(flatPlot(root),n=>n.className==='study-history');
      const button=key=>panel.buttons.find(n=>n.dataset.key===key);
      const boxes=()=>flatPlot(panel).filter(n=>n.type==='checkbox');
      assert.equal(reads.length,0,'Do not prefetch history.');
      panel.open=true; panel.listeners.toggle();
      await idle();
      assert.deepEqual(reads,[{check,history:true}]);
      return {panel,button,boxes,reads,saved,refresh: async next=>{
        reply=next; only(panel.buttons,n=>n.text==='Refresh build list').listeners.click(); await idle();
      },resolve:result=>answer.resolve(result),refuse:()=>answer.reject(new Error('Cited files changed.'))};
    }
    const shortcut='history-verify-cited', manual='history-verify';
    const opened=await open(), quick=opened.button(shortcut);
    assert.ok(quick,'Exact cited history offers one explicit verification.');
    assert.equal(quick.text,'Verify cited builds');
    assert.equal(opened.button(manual).disabled,true);
    assert.deepEqual(opened.boxes().map(box=>box.checked),[false,false,false]);
    quick.listeners.click();
    assert.deepEqual(opened.boxes().map(box=>box.checked),[false,true,true]);
    assert.deepEqual(opened.reads,[{check,history:true},{check,from_plans:[run('2'),run('1')]}]);
    assert.doesNotMatch(opened.panel.text,/outputs match the receipt/);
    quick.listeners.click();
    assert.equal(opened.reads.length,2,'No duplicate read while the check is outstanding.');
    opened.resolve({study:{...study,comparison:{state:'matched',plan:{steps:[],counts:{build:0}},files:[],assessments:[],
      from_plans:[run('2'),run('1')],runs:study.cited_runs}}});
    await idle();
    assert.match(opened.panel.text,/Selected evidence.*The local outputs match the receipt/);
    assert.equal(opened.button(manual).disabled,false);

    const score='benchmarks/score', alpha=cited(score,'a','fit-a'), beta=cited(score,'b','zero');
    const report={...study,validation:[score],view:{outcome:'regressed'},cited_runs:{[score+'#fit-a']:{run:run('a'),commit},
      [score+'#zero']:{run:run('b'),commit}}};
    const samePlan=await open([plan('1',alpha,beta)],[score],report);
    samePlan.button(shortcut).listeners.click();
    assert.deepEqual(samePlan.reads.at(-1),{check,from_plans:[run('1')],view:true});
    samePlan.refuse(); await idle();
    assert.match(samePlan.panel.text,/Cited files changed/);
    assert.doesNotMatch(samePlan.panel.text,/outputs match the receipt/);

    for (const [plans, refs, original] of [
      [[first,second,plan('4',cited(trial,'a'))],validation,study], // Duplicate producer in different plans.
      [[first,{...second,plan_id:first.plan_id}],validation,study], // Duplicate plan identity.
      [[first,second,plan('4',cited('steps/foreign','a'))],validation,study],
      [[first,second],['steps/foreign',control],study],
      [[first],validation,study],
      [[first,{...second,commit:'f'.repeat(40)}],validation,study],
      [[first,plan('2',{...cited(control,'b'),current:null})],validation,study],
      [[first,plan('2',cited(control,'b'),newer.runs[0])],validation,study], // A plan pulls in the extra run too.
      [[plan('1',alpha,{...beta,subject:'other'})],[score],report],
      [[first,second],validation,{...study,cited_runs:{[trial]:study.cited_runs[trial]}}],
    ]) {
      const omitted=await open(plans,refs,original);
      assert.equal(omitted.button(shortcut),undefined);
      assert.ok(omitted.button(manual),'Unproven coverage retains the existing manual selection.');
      assert.equal(omitted.reads.length,1);
    }

    const stale=await open(), old=stale.button(shortcut);
    const [firstManual]=stale.boxes();
    firstManual.checked=true; firstManual.listeners.change();
    assert.equal(old.disabled,true);
    old.listeners.click();
    assert.equal(stale.reads.length,1,'A stale shortcut never overrides manual selection.');
    firstManual.checked=false; firstManual.listeners.change();
    identity=null; old.listeners.click(); identity=inspector;
    assert.equal(stale.reads.length,1,'Click rechecks inspect access.');
    await stale.refresh({history:[first],validation});
    old.listeners.click();
    assert.equal(stale.button(shortcut),undefined);
    assert.equal(stale.reads.length,2,'Refresh supersedes an old rendered shortcut.');
    const manualRow=stale.boxes()[0];
    manualRow.checked=true; manualRow.listeners.change();
    stale.button(manual).listeners.click();
    assert.deepEqual(stale.reads.at(-1),{check,from_plans:[run('1')]});
    const changed=await open(), beforeChange=changed.button(shortcut);
    changed.saved.value={study:{...study,checksum:'f'.repeat(64)}};
    beforeChange.listeners.click();
    assert.equal(changed.reads.length,1,'A changed note cannot reuse its earlier selection.');
    const paired=await open(), beforePair=paired.button(shortcut);
    paired.button('history-mode').listeners.click(); await idle();
    beforePair.listeners.click();
    assert.equal(paired.button(shortcut),undefined);
    assert.equal(paired.reads.length,1,'The manual two-selection mode is unchanged.');
    console.log('Study history verifies an exact cited cover with one explicit inspect action and keeps manual fallback.');
  } finally {
    if (nodeConnected) Object.defineProperty(Node.prototype,'isConnected',nodeConnected);
    else delete Node.prototype.isConnected;
    if (nodeFocus) Object.defineProperty(Node.prototype,'focus',nodeFocus);
    else delete Node.prototype.focus;
  }
}
async function openCheckedHistoricalStudy() {
  // The case-notes displaced-products fixture has one old regression and two paired cases;
  // use its selected/control shape, with an additional page to exercise scope retention.
  const P=window.TuldokProject, S=window.LabScreens;
  const id=c=>c.repeat(32), check='a'.repeat(64), plan=id('b'), newer=id('c'), commit='d'.repeat(40);
  const refs=['steps/gpu-two','steps/gpu-one'], roles=['e','f'];
  const columns={key:'id',truth:'label',prediction:'new',baseline:'old'};
  const view={target:'gpu-two',output:'times',outcome:'regressed',compare:{target:'gpu-one',output:'times',...columns}};
  const study={checksum:check,validation:refs,view,question:'Better?',outcome:'One loss.',evidence:'Review the control.',
    limitation:'Two cases.',next_experiment:'Check a new sample.',
    cited_runs:Object.fromEntries(refs.map((ref,i)=>[ref,{run:id(roles[i]),commit}]))};
  const files=refs.map((target,i)=>({target,subject:'',run:id(roles[i]),name:'times',commit,sha256:'1'.repeat(64),
    state:'matched',producer:'cited-run',comparison:'bytes',original:{source:'receipt',run:id(roles[i]),commit}}));
  const [source, baseline]=files.map(f=>({reference:f.target,run:f.run,output:f.name,file_sha256:f.sha256,current:false}));
  function note(offset=0, selected=[plan]) {
    const table={source,baseline,columns:['case','reference','baseline','prediction','outcome'],
      summary:{columns,matched:22,selected_errors:21,baseline_errors:1,selected_rate:21/22,baseline_rate:1/22},
      counts:{improved:1,regressed:21,both_correct:0,both_wrong:0,unpaired:0},
      rows:offset ? [['21','label','label','changed','regressed']] : Array.from({length:20},(_,i)=>
        [String(i+1).padStart(2,'0'),'label','label','changed','regressed']),
      previous:offset ? 0 : null,next:offset ? null : 20,offset,total:21};
    return {...study,comparison:{state:'matched',plan:{steps:[],counts:{build:0}},files,assessments:[],
      from_plans:selected,validation:refs,table}};
  }
  const plans=[{plan_id:plan,commit,finished_at:'2026-12-20T15:00:00Z',
    runs:files.map(f=>({reference:f.target,subject:'',run:f.run,producer:'cited-run',current:false}))}];
  const value={study,path:'validation-case.md'}, saved={owner:false,value,read:Promise.resolve(value)};
  const state={screen:'overview',sel:{},ui:{savedDecision:saved}}, reads=[], routes=[];
  let settle;
  const act={go:(name,sel)=>{routes.push([name,sel]);state.screen=name;state.sel[name]=sel;},
    keepUI:(key,val)=>{state.ui[key]=val;}};
  P.read=()=>assert.fail('This history-only Train path must not read current runs, requests or plans.');
  P.call=async (op,args)=>{
    assert.equal(op,'saved_case','Only inspect the existing saved study.');
    reads.push(JSON.parse(JSON.stringify(args)));
    if (args.history) return {validation:refs,history:plans};
    if (!args.from_plans) return {study:{...study,comparison:{state:'needs-build'}}};
    if (args.offset !== undefined) return new Promise(resolve=>{settle=resolve;});
    return {study:note()};
  };
  const idle=()=>new Promise(resolve=>setImmediate(resolve));
  const savedProperties=['isConnected','focus','lastChild'].map(key=>[key,Object.getOwnPropertyDescriptor(Node.prototype,key)]);
  Node.prototype.isConnected=true; Node.prototype.focus=function(){};
  Object.defineProperty(Node.prototype,'lastChild',{configurable:true,get(){return this.children.at(-1);}});
  try {
    identity=inspector;
    const root=savedDecisionScreen(state,act), panel=only(flatPlot(root),n=>n.className==='study-history');
    const find=(root,key)=>root.buttons.find(n=>n.dataset.key===key);
    const openKey='open-checked-historical-study';
    panel.open=true; panel.listeners.toggle(); await idle();
    assert.equal(find(panel,openKey),undefined);
    find(panel,'history-verify-cited').listeners.click(); await idle();
    const open=find(panel,openKey);
    assert.match(panel.text,/Selected evidence.*The local outputs match the receipt/);
    assert.ok(open,'The checked historical study can continue without a current check.');
    assert.deepEqual(reads,[{check,history:true},{check,from_plans:[plan],view:true}]);
    identity=null; open.listeners.click(); identity=inspector;
    assert.deepEqual(routes,[],'A revoked inspector cannot reopen a carried check.');
    open.listeners.click();
    assert.equal(reads.length,2,'Opening the routed result does not check the receipt again.');
    assert.deepEqual(routes,[['train','history-study']]);
    const originalScope={...state.ui.historicalStudy};
    const route = state.sel.train;
    const mount=async()=>{
      const main = new Node('main'); main._view='train/'+route;
      assert.equal(S.train(main,new Node('aside'),state,act,{}),false);
      await idle(); return main;
    };
    let main=await mount();
    assert.equal(reads.length,2);
    assert.match(main.text,/Checked historical study.*Selected evidence.*01 label label changed regressed.*Check a new sample/);
    assert.deepEqual(main.buttons.map(b=>b.text),['Back to Overview','Next rows']);
    const oldNext=find(main,'csv-next'); oldNext.listeners.click(); oldNext.listeners.click();
    assert.deepEqual(reads.at(-1),{check,from_plans:[plan],view:true,offset:20});
    assert.equal(reads.length,3,'An already superseded paging control does not send a duplicate check.');
    for (const node of flatPlot(main)) node.isConnected=false;
    main=await mount();
    assert.match(main.text,/Reading the selected historical page/);
    assert.equal(reads.length,3,'Remount subscribes to the same historical read.');
    settle({study:note(20)}); await idle();
    assert.match(main.text,/21 label label changed regressed/);
    find(main,'csv-prev').listeners.click();
    assert.deepEqual(reads.at(-1),{check,from_plans:[plan],view:true,offset:0});
    const different=note(0,[newer]);
    different.comparison.table.rows[0][3]='newer-prediction';
    settle({study:different}); await idle();
    assert.match(main.text,/Could not check that page against the selected historical plans/);
    assert.doesNotMatch(main.text,/newer-prediction|outputs match the receipt/);
    assert.deepEqual(main.buttons.map(b=>b.text),['Back to Overview']);
    delete state.ui.historicalStudy;
    assert.match((await mount()).text,/Verify the historical selection on Overview/);
    assert.equal(reads.length,4,'The route alone never resolves a note or a run.');

    // Run the shell's actual session events and hash selection in a controlled DOM;
    // replace startup only so that there is no map or service access.
    const app=path.join(__dirname,'../static/project-workspace/app.js');
    const appSource=fs.readFileSync(app,'utf8');
    const hook="    window.addEventListener('tuldok-session-ended', sessionChanged);";
    assert.ok(appSource.includes(hook));
    const listeners={}, elements=new Map(), location={hash:'#train/history-study'};
    const appWindow={
      TuldokProject:{map:()=>new Promise(()=>{})}, LabActions:{connect() {}},
      LabScreens:{theme:{init() {}},icon:()=>new Node('svg')},
      addEventListener:(event,callback)=>{listeners[event]=callback;},
    };
    const appDocument={querySelector:()=>null,getElementById:key=>{
      if (!elements.has(key)) elements.set(key,new Node('div'));
      return elements.get(key);
    }};
    vm.runInNewContext(appSource.replace(hook,hook+'\n    data.map = {}; window.fixture = { state, parse }; return;'),
      {window:appWindow,document:appDocument,location},{filename:app});
    const shell=appWindow.fixture;
    shell.state.ui=state.ui; shell.parse();
    state.ui.historicalStudy=originalScope;
    main=await mount();
    find(main,'csv-next').listeners.click();
    assert.deepEqual(reads.at(-1),{check,from_plans:[plan],view:true,offset:20});
    identity={...inspector}; // A new session with the same inspect scope is still a new session.
    listeners['tuldok-session']();
    assert.equal(state.ui.historicalStudy,undefined);
    const clean=await mount();
    settle({study:note(20)}); await idle();
    assert.match(clean.text,/Verify the historical selection on Overview/);
    assert.doesNotMatch(clean.text,/outputs match the receipt|21 label label changed/);
    assert.equal(reads.length,5,'New session and direct fragment never prefetch evidence.');
    for (const event of ['tuldok-session-ended','hashchange']) {
      shell.state.ui.historicalStudy={};
      if (event==='hashchange') location.hash='#overview';
      if (event==='hashchange') shell.parse(); else listeners[event]();
      assert.equal(state.ui.historicalStudy,undefined,'Leaving or signing out retires the historical result.');
    }
    panel.open=false; open.listeners.click();
    assert.equal(routes.length,1,'A closed or superseded history control is inert.');
    only(root.buttons,b=>b.text==='Check validation study and show rows').listeners.click(); await idle();
    assert.deepEqual(reads.at(-1),{check,view:true},'The ordinary current-study route still checks current products.');
    assert.equal((await state.ui.openedCase.read).comparison.state,'needs-build');
    console.log('Historical Train reads the already checked study, preserves exact paging scope, and never enters current actions.');
  } finally {
    for (const [key,descriptor] of savedProperties) {
      if (descriptor) Object.defineProperty(Node.prototype,key,descriptor);
      else delete Node.prototype[key];
    }
  }
}
async function historicalSelectionReturn() {
  const P=window.TuldokProject, S=window.LabScreens;
  const descriptors=['isConnected','focus','lastChild','append','remove'].map(key=>
    [key,Object.getOwnPropertyDescriptor(Node.prototype,key)]);
  Node.prototype.isConnected=true; Node.prototype.focus=function(){};
  Node.prototype.remove=function(){
    const siblings=this.parentNode?.children;
    const index=siblings?.indexOf(this)??-1;
    if(index!==-1)siblings.splice(index,1);
  };
  Object.defineProperty(Node.prototype,'lastChild',{configurable:true,get(){return this.children.at(-1);}});
  const append=Node.prototype.append;
  Node.prototype.append=function(...items){
    append.call(this,...items.map(item=>typeof item==='string'?new Node('#text',item):item));
  };
  const code=fs.readFileSync(path.join(__dirname,'../static/project-workspace/app.js'),'utf8');
  const route=code.slice(code.indexOf('  function parse()'),code.indexOf('  function go('));
  const makeParse=vm.runInNewContext('(state,location,TABS)=>{'+route+';return parse;}');
  const id=c=>c.repeat(32), first=id('b'), second=id('c'), unrelated=id('d'), check='e'.repeat(64), commit='f'.repeat(40);
  const validation=['steps/control','steps/candidate'];
  const study={checksum:check,validation,question:'Did it repeat?',outcome:'Look at both.',
    evidence:'Pinned inputs.',limitation:'Validation only.',next_experiment:'Add a holdout.',
    cited_runs:{'steps/control':{run:id('1'),commit},'steps/candidate':{run:id('2'),commit}}};
  const build=(plan_id,reference,run,producer)=>({plan_id,commit,finished_at:'2026-12-20T12:00:00Z',
    runs:[{reference,run,subject:'',current:false,producer}]});
  const inventory=[build(unrelated,validation[0],id('1'),'cited-run'),build(first,validation[0],id('3'),'different-run'),
    build(second,validation[1],id('2'),'cited-run')];
  const files=[inventory[1],inventory[2]].map(({runs:[r]})=>({target:r.reference,run:r.run,subject:'',name:'times',commit,
    sha256:'1'.repeat(64),state:'matched',producer:r.producer,comparison:'bytes',original:{source:'receipt',run:r.run,commit}}));
  const note={...study,comparison:{state:'matched',from_plans:[second,first],plan:{steps:[],counts:{build:0}},files,assessments:[]}};
  const idle=()=>new Promise(ok=>setImmediate(ok));
  try {
    for (const mode of ['same','missing','ambiguous','new note','other session','other route']) {
      identity=inspector;
      const location={hash:'#train/history-study'};
      const args={check,from_plans:[second,first]};
      const state={screen:'train',sel:{train:'history-study'},ui:{
        historicalStudy:{args,actor:inspector,read:Promise.resolve(note)}}};
      const parse=makeParse(state,location,[['overview'],['train'],['benchmarks']]);
      const act={keepUI:(k,v)=>{state.ui[k]=v;},go:(screen,key)=>{location.hash='#'+screen+(key?'/'+key:'');parse();}};
      const reads=[];
      const shownStudy=mode==='new note'?{...study,checksum:'9'.repeat(64)}:study;
      const plans=mode==='missing'?inventory.slice(0,2):mode==='ambiguous'?[...inventory,inventory[2]]:inventory;
      P.read=()=>assert.fail('Do not prefetch current products or schedules.');
      P.call=async (op,args)=>{
        assert.equal(op,'saved_case');
        reads.push(JSON.parse(JSON.stringify(args)));
        if(args.history) return {history:plans,validation};
        if(args.from_plans) return {study:note};
        return {study:shownStudy,path:'validation-case.md'};
      };
      const train=new Node('main'); train._view='train/history-study';
      S.train(train,new Node('aside'),state,act,{});
      await idle();
      only(train.buttons,n=>n.textContent==='Back to Overview').listeners.click();
      assert.equal(state.ui.historicalStudy,undefined);
      assert.deepEqual(JSON.parse(JSON.stringify(state.ui.savedDecision)),
        {owner:false,historySelection:{check,plans:[second,first],actor:inspector}},mode);
      if(mode==='other route'){act.go('benchmarks');act.go('overview');}
      if(mode==='other session') identity={...inspector};
      const overview=savedDecisionScreen(state,act);
      await idle();
      assert.deepEqual(reads,[{}],mode);
      const panel=only(flatPlot(overview),n=>n.className==='study-history');
      assert.equal(panel.open,false);
      panel.open=true;panel.listeners.toggle();await idle();
      const choices=()=>flatPlot(panel).filter(n=>n.type==='checkbox'&&n.checked).map(n=>n.dataset.key);
      const verify=()=>only(panel.buttons,n=>n.dataset.key==='history-verify');
      assert.deepEqual(reads,[{},{check:shownStudy.checksum,history:true}],mode);
      assert.deepEqual(choices(),mode==='same'?['history-'+first,'history-'+second]:[],mode);
      assert.equal(verify().disabled,mode!=='same',mode);
      assert.equal(panel.text.includes('Previous build selection, not yet verified here.'),mode==='same',mode);
      if(mode==='same'){
        verify().listeners.click();await idle();
        assert.deepEqual(reads.at(-1),{check,from_plans:[second,first]},'Retain selection order only after explicit verification.');
        assert.doesNotMatch(panel.text,/Previous build selection, not yet verified here/);
        only(panel.buttons,n=>n.textContent==='Refresh build list').listeners.click();await idle();
        assert.deepEqual(choices(),[],'Refresh does not replay a consumed selection hint.');
        assert.equal(verify().disabled,true);
      }
    }
  } finally {
    for(const [key,value] of descriptors) {
      if(value) Object.defineProperty(Node.prototype,key,value); else delete Node.prototype[key];
    }
  }
  console.log('Historical Train returns only exact plan intent; fresh matching builds are unchecked until explicitly verified.');
}
async function historicalControlCaseFocus() {
  const P=window.TuldokProject, S=window.LabScreens;
  const id=c=>c.repeat(32), plan=id('b'), check='a'.repeat(64), commit='d'.repeat(40);
  const refs=['steps/gpu-two','steps/gpu-one'];
  const cols={key:'id',truth:'label',prediction:'new',baseline:'old'};
  const [source,baseline]=refs.map((reference,i)=>({reference,run:id(i?'f':'e'),output:'times',
    file_sha256:(i?'1':'2').repeat(64),current:false}));
  const files=[source,baseline].map(s=>({target:s.reference,subject:'',run:s.run,name:s.output,commit,sha256:s.file_sha256,
    state:'matched',producer:'cited-run',comparison:'bytes',original:{source:'receipt',run:s.run,commit}}));
  const view={target:'gpu-two',output:'times',outcome:'regressed',compare:{target:'gpu-one',output:'times',...cols},
    controls:{agreement:['vote']}};
  const row=['01','A','A','B','regressed'];
  const calls=[], focused=[];
  P.read=()=>assert.fail('Historical controls must not read current products.');
  P.call=()=>assert.fail('The already displayed case must not trigger another read.');
  const descriptors=['isConnected','focus','lastChild'].map(key=>[key,Object.getOwnPropertyDescriptor(Node.prototype,key)]);
  Node.prototype.isConnected=true;
  Node.prototype.focus=function(){focused.push(this);};
  Object.defineProperty(Node.prototype,'lastChild',{configurable:true,get(){return this.children.at(-1);}});
  try {
    for(const {label,first,rows=[row],modified={},noteEdit={},inPage=false,offPage=false} of [
      {label:'exact visible first exception',first:'01',inPage:true},
      {label:'different literal key with same numeric interpretation',first:'1',offPage:true},
      {label:'empty saved page',first:'01',rows:[],offPage:true},
      {label:'duplicate case key cannot select exactly one cell',first:'01',rows:[row,[...row]]},
      {label:'numeric id is not an exact case key',first:1},
      {label:'display projection not separately bound',first:'01',modified:{display:{rows:[row]}}},
      {label:'missing historical input digest',first:'01',modified:{source:{...source,file_sha256:undefined}}},
      {label:'different case column',first:'01',modified:{summary:{columns:{...cols,key:'row'}}}},
      {label:'authored text alone is not a check',first:'01',modified:{controls:[]}},
      {label:'returned column not selected by author',first:'01',noteEdit:{view:{...view,controls:{agreement:['old']}}}},
    ]) {
      identity=inspector;
      const control={column:'vote',checked:2,exceptions:1,first_exception:first,observed:{selected:'B',baseline:'Y'},
        description:'"vote" · 1 exception in 2 · first exception at case '+JSON.stringify(first)+' · selected "B", baseline "Y"'};
      const table={source,baseline,counts:{improved:1,regressed:1,both_correct:0,both_wrong:0,unpaired:1},
        controls:[control],columns:['case','reference','baseline','prediction','outcome'],
        summary:{columns:cols,matched:2,selected_errors:1,baseline_errors:1,selected_rate:.5,baseline_rate:.5},
        rows,offset:0,previous:null,next:null,total:rows.length,...modified};
      if (modified.display) table.display={...table,...modified.display,display:undefined};
      if (modified.summary) table.summary={...table.summary,matched:2,selected_errors:1,baseline_errors:1,
        selected_rate:.5,baseline_rate:.5};
      const note={checksum:check,validation:refs,view,question:'Better?',outcome:'One regression.',evidence:'Read the control.',
        limitation:'Two paired cases.',next_experiment:'Check a new sample.',
        comparison:{state:'matched',plan:{steps:[],counts:{build:0}},files,assessments:[],from_plans:[plan],validation:refs,table},
        ...noteEdit};
      const scope={args:{check,from_plans:[plan],view:true},actor:inspector,read:Promise.resolve(note)};
      const state={screen:'train',sel:{train:'history-study'},ui:{historicalStudy:scope}};
      const main=new Node('main'); main._view='train/history-study';
      S.train(main,new Node('aside'),state,{go:(...args)=>calls.push(args)},{});
      await new Promise(ok=>setImmediate(ok));
      assert.equal(focused.length,0,label);
      assert.match(main.text,/Selected evidence · read only/,label);
      const jump=main.buttons.find(b=>b.textContent==='Show first exception for vote · case 01');
      assert.equal(!!jump,inPage,label);
      assert.equal(main.text.includes('The first checked exception is not on this page.'),offPage,label);
      if(jump) {
        jump.listeners.click();
        assert.equal(focused.length,1,label);
        assert.equal(focused[0].tagName,'TD',label);
        assert.equal(focused[0].textContent,'01',label);
        assert.equal(focused[0].tabIndex,-1,label);
        focused.length=0;
        jump.listeners.click();
        focused.length=0;
        scope.read=Promise.resolve(note); // Old page control cannot focus after its read is replaced.
        jump.listeners.click();
        assert.equal(focused.length,0,label);
      }
      assert.deepEqual(calls,[],label);
    }
  } finally {
    for(const [key,value] of descriptors) {
      if(value) Object.defineProperty(Node.prototype,key,value); else delete Node.prototype[key];
    }
  }
  console.log('Historical control checks can focus one literal first exception only if it is already on the same checked page.');
}
async function checkPriorLinkedFollowup() {
  // Same distinct receipts and unlinked latest question as the CaseNotes CLI history fixture.
  const P=window.TuldokProject, check='e'.repeat(64);
  const previous={outcome:'Earlier',evidence:'See file',limitation:'One split.',next_experiment:'Test'};
  const linked=(outcome,name,id)=>({...previous,outcome,comparison:{path:name,sha256:id.repeat(64)}});
  const first=linked('Earlier','first.json','a'), second=linked('Later','next.json','b');
  const latest={...previous,outcome:'Pending',next_experiment:'Collect writer IDs.'};
  const initial={state:'unchecked',checksum:check,validation:['steps/gpu-two','steps/gpu-one'],
    selection:{case:'01',prediction:'new',baseline:'old',reasoning:'Review this miss.',limitation:'One split.',
      next_experiment:'Vary the neighbourhood.'},
    observation:{outcome:'regressed',paired:2,unpaired:0,baseline_errors:1,selected_errors:1}};
  const oldPrepend=Node.prototype.prepend, oldConnected=Object.getOwnPropertyDescriptor(Node.prototype,'isConnected');
  Node.prototype.prepend=function(...nodes){this.children.unshift(...nodes);};
  Node.prototype.isConnected=true;
  function open(followups, actor=inspector) {
    const current={...initial,followups}, value={path:'validation-case.md',decision:current};
    const saved={owner:false,value,read:Promise.resolve(value)};
    const state={screen:'overview',sel:{},ui:{savedDecision:saved}}, calls=[], routes=[];
    identity=actor;
    P.read=()=>assert.fail('Prior evidence does not fetch a new list or metadata.');
    P.call=async (name,args)=>{
      assert.equal(name,'saved_case','Only the existing read may be invoked.');
      calls.push(JSON.parse(JSON.stringify(args)));
      return {decision:current};
    };
    const card=savedDecisionScreen(state,{keepUI:(key,val)=>{state.ui[key]=val;},go:(...args)=>routes.push(args)});
    assert.deepEqual(calls,[]);
    return {card,calls,routes,saved,state,current,shortcuts:card.buttons.filter(b=>b.dataset.key?.startsWith('check-prior-followup-'))};
  }
  try {
    const shown=open([first,second,latest]), [prior]=shown.shortcuts;
    assert.equal(shown.shortcuts.length,1);
    assert.equal(prior.text,'Check prior evidence · follow-up 2');
    const recent=only(flatPlot(shown.card),n=>n.className==='followup-report' && n.firstChild.text==='Latest follow-up');
    assert.ok(recent.children.includes(prior),'The numbered prior check is visible beside the latest question.');
    assert.match(recent.text,/Pending.*Collect writer IDs.*latest report has no linked comparison.*earlier evidence only/i);
    assert.doesNotMatch(prior.text,/approve|request|promote/i);
    prior.listeners.click(); prior.listeners.click();
    assert.deepEqual(shown.calls,[{check,followup:2}]);
    assert.deepEqual(shown.routes,[['train']]);

    const skip=open([first,second,{...previous,outcome:'Not linked'},latest]);
    assert.deepEqual(skip.shortcuts.map(b=>b.dataset.key),['check-prior-followup-2']);
    const invalid={...second,comparison:{...second.comparison,sha256:'b'.repeat(63)+'\n'}};
    assert.deepEqual(open([first,invalid,latest]).shortcuts.map(b=>b.dataset.key),['check-prior-followup-1']);
    for (const followups of [[first,second],[latest],[previous,latest],[invalid,latest],[]]) {
      const unchanged=open(followups);
      assert.equal(unchanged.shortcuts.length,0);
    }
    const ordinary=open([first,second,latest]);
    only(ordinary.card.buttons,b=>b.dataset.key==='check-saved-case').listeners.click();
    assert.deepEqual(ordinary.calls,[{check}],'The original case still has its original read scope.');
    for (const stale of [
      value=>{identity={...inspector};},
      value=>{identity=null;},
      value=>{value.state.ui.savedDecision={...value.saved};},
      value=>{value.saved.value={decision:{...value.current,checksum:'f'.repeat(64)}};},
      value=>{value.saved.away=true;},
      value=>{value.state.sel.overview='report';},
      value=>{value.state.screen='train';},
      value=>{value.shortcuts[0].isConnected=false;},
    ]) {
      const old=open([first,second,latest]);
      stale(old); old.shortcuts[0].listeners.click();
      assert.deepEqual(old.calls,[]);
      assert.deepEqual(old.routes,[]);
    }
    assert.equal(open([first,second,latest],null).shortcuts.length,0);
    console.log('Overview can check the newest prior linked follow-up without checking the latest unlinked report.');
  } finally {
    if (oldPrepend) Node.prototype.prepend=oldPrepend; else delete Node.prototype.prepend;
    if (oldConnected) Object.defineProperty(Node.prototype,'isConnected',oldConnected); else delete Node.prototype.isConnected;
  }
}
async function sweepHistoricalBudget() {
  const file=path.join(__dirname,'../static/project-workspace/sweeps.js'), calls=[];
  const base={reference:'sweeps/grid',title:'Grid',recipe:'recipes/base',parameters:[],
    strategy:{kind:'grid'},objectives:[{metric:'loss',better:'lower'}],
    state:'not-built',changed:true,request:null,trials:[],frontier:[],budget:{trials:4,minutes:10},
    run:{id:'a'.repeat(32),state:'finished',started_at:'2026-12-20T00:00:00Z',
      finished_at:'2026-12-20T00:02:00Z',seconds:120,trials:2,counts:{completed:2},ended:'trials'}};
  let answer;
  const d={...document,location:{hash:'#sweeps'},getElementById:()=>({}),
    createTextNode:data=>Object.assign(new Node('#text'),{data})};
  function sect(title, summary) {
    const heading = window.LabScreens.parts.sect(title, summary);
    // The simulated DOM stores textContent directly. Expose its text node for live count updates.
    const sum = heading.children.find(child => child.className === 'sum');
    if (sum) {
      sum.appendChild(d.createTextNode(sum.textContent));
      sum.textContent = '';
    }
    heading.querySelector = selector => selector === '.sum' ? sum : null;
    return heading;
  }
  const S={parts:{sect,
    time:String,putInPlace:(host,fragment)=>host.replaceChildren(...fragment.children)},
    paint:(host,load,build)=>{host.pending=load().then(value=>build(host,value,540));}};
  const h=(tag,cls,text)=>Object.assign(new Node(tag,text),{className:cls,isConnected:false});
  const P={read:async op=>{assert.equal(op,'sweeps');calls.push([op]);return {sweeps:[answer]};},
    call:async (op,args)=>{assert.equal(op,'sweep');calls.push([op,args.sweep]);return answer;}};
  const local={LabScreens:S,LabCharts:{h,fmtSci:String},TuldokProject:P,
    LabActions:{may:()=>false,group:()=>new Node('section')}};
  let time=0;
  vm.runInNewContext(fs.readFileSync(file,'utf8'),{window:local,document:d,Date:{now:()=>time}},{filename:file});
  const text=node=>[node.textContent,node.data,...node.children.map(text)].filter(Boolean).join(' ').replace(/\s+/g,' ');
  const meter=host=>host.children.find(node=>node.dataset.key==='sw-state');
  const tracks=host=>meter(host).children[1].children
    .filter(node=>node.className==='sw-meter').map(node=>node.children[0]);
  const open=async data=>{
    answer=data;
    const host=new Node('main');
    S.sweeps(host,new Node('aside'),{sel:{},ui:{}},{},{map:{byId:new Map()}});
    await host.pending; host.isConnected=true;
    return host;
  };
  const isHistorical = host => {
    assert.match(text(meter(host)),/Recorded trial count 2 · original budget not shown here.*Recorded elapsed time 2.0 min · original budget not shown here/);
    assert.doesNotMatch(text(meter(host)),/2 of 4|of 10.0 min/);
    assert.ok(tracks(host).every(track=>track.hidden));
  };
  const archived=await open(base);
  assert.match(text(archived), /Trials 0 trials of this run/);
  assert.deepEqual(calls,[['sweeps'],['sweep',base.reference]]);
  assert.match(text(archived.children[0]),/Grid · previously run/);
  assert.match(text(archived.children[0]),/Current definition budget: 4 trials, 10 min/);
  assert.match(text(meter(archived)),/ended: its trials were spent/);
  isHistorical(archived);
  const edited=await open({...base,objectives:[{metric:'score',better:'higher'}],best:{number:2,value:0.2},
    run:{...base.run,objectives:base.objectives,strategy:base.strategy,recipe:base.recipe,budget:{trials:2},
      parameters:[{path:'width',values:[4,8,16]},{path:'rate',low:1,high:10,scale:'log'}]}});
  assert.match(text(meter(edited)),/width in 4, 8, 16.*rate from 1 to 10 \(log\)/);
  const legacy=await open({...base,run:{...base.run,objectives:base.objectives,strategy:base.strategy,
    recipe:base.recipe,parameters:null}});
  assert.match(text(meter(legacy)),/Original search space unavailable/);
  assert.match(text(meter(edited)),/Best so far Trial 2 · loss 0.2/);
  assert.match(text(meter(edited)),/loss .*lower is better/);
  assert.doesNotMatch(text(meter(edited)),/score|2 of 4/);
  assert.match(text(edited.children[0]),/score/);
  assert.match(text(edited),/loss by trial/);
  isHistorical(await open({...base,changed:undefined}));
  isHistorical(await open({...base,run:{...base.run,state:'running',finished_at:null,ended:null}}));
  const incomplete = await open({...base,run:{...base.run,trials:null,seconds:null}});
  assert.match(text(meter(incomplete)),/Recorded trial count Unknown.*Recorded elapsed time Unknown/);
  assert.ok(tracks(incomplete).every(track=>track.hidden));
  const same=await open({...base,changed:false});
  assert.match(text(meter(same)),/Budget, trials 2 of 4.*Budget, time 2.0 min of 10.0 min/);
  assert.deepEqual(tracks(same).map(track=>[track.hidden,track.children[0].style.width]),[[false,'50%'],[false,'20%']]);
  const future=await open({...base,run:null,changed:false,budget:{trials:4}});
  assert.match(text(future.children[0]),/Grid · not run yet/);
  assert.match(text(meter(future)),/0 of 4.*0 s, no limit/);

  const active={...base,state:'running',changed:false,
    run:{...base.run,state:'running',finished_at:null,ended:null}};
  const running=await open(active);
  const before=calls.length, bars=tracks(running);
  answer={...active,changed:true,budget:{trials:9,minutes:20}};
  time+=600; await S.tick();
  isHistorical(running);
  assert.match(text(running.children[0]),/Current definition budget: 9 trials, 20 min/);
  assert.doesNotMatch(text(running.children[0]),/4 trials|10 min/);
  assert.equal(tracks(running)[0],bars[0],'An in-place refresh preserves the status region nodes.');
  assert.deepEqual(calls.slice(before),[['sweep',base.reference]]);
  answer=active;
  time+=600; await S.tick();
  assert.deepEqual(tracks(running).map(track=>track.hidden),[false,false]);
  assert.match(text(running.children[0]),/Current definition budget: 4 trials, 10 min/);
  assert.match(text(meter(running)),/Budget, trials 2 of 4/);
  console.log('Sweep meters do not apply new trial or time budgets to a different recorded run.');
}
async function proposalStepEditorWiring() {
  const S = window.LabScreens, P = window.TuldokProject;
  const state = {screen:'overview',sel:{},ui:{}}, selected = [], routes = [], reads = [], originChanges = [];
  let mount, reviewMount, painting;
  const author = window.LabAuthor;
  window.LabAuthor = null; // Omit the unrelated study authoring panel.
  window.TuldokDecisionProposal = {mount: (...args) => { mount=args; return new Node('section'); }};
  window.TuldokDecisionReview = {mount: (...args) => { reviewMount=args; return new Node('section'); }};
  P.call = () => assert.fail('Overview only navigates; it must not request or plan work.');
  P.read = async name => {
    reads.push(name);
    return {definitions:{definitions:[]},environments:{environments:[]},activity:{items:[]},
      results_overview:{benchmarks:[]}}[name] ?? assert.fail(name);
  };
  S.paint = (node,load,build) => { painting=load().then(data=>build(node,data)); };
  S.savedDecision = () => new Node('section');
  const act = {select:id=>selected.push(id),go:(...args)=>routes.push(args),
    keepUI:(key,value)=>{originChanges.push([key,value]); state.ui[key]=value;}};
  async function draw(actor) {
    identity = actor; mount = reviewMount = null;
    S.overview(new Node('main'),new Node('aside'),state,act,
      {map:{byId:new Map()},summary:{kinds:{}},standing:{tone:'good'},needs:[]});
    await painting;
    return mount;
  }
  const [call, bucket, current, editorStep] = await draw(owner);
  assert.equal(call,P.call);
  assert.equal(bucket,state.ui.decisionProposal);
  assert.ok(current() && editorStep.allowed());
  assert.equal(selected.length,0);
  editorStep.open('steps/exact');
  assert.deepEqual(selected,['edit:steps/exact']);
  assert.deepEqual(reads,['definitions','environments','activity','results_overview']);
  for (const actor of [inspector, editor, {kind:'agent',scopes:['inspect','execute']}]) {
    const drawResult = await draw(actor);
    assert.equal(drawResult[3].allowed(),false);
  }
  assert.ok((await draw({kind:'agent',scopes:['inspect','edit','execute']}))[3].allowed());
  await draw(inspector);
  const [, callReview, reviewBucket, reviewCurrent, openRun] = reviewMount;
  const run = 'a'.repeat(31)+'1';
  assert.equal(callReview,P.call);
  assert.equal(reviewBucket,state.ui.decisionReview);
  const readBefore = reads.length;
  assert.ok(reviewCurrent());
  const formerCase={run,inspection:{case:'old-case',benchmark:'benchmarks/earlier'}};
  const unrelated={...formerCase,run:'b'.repeat(32)};
  state.ui.fromCase=unrelated;
  openRun(run);
  assert.equal(state.ui.fromCase,unrelated,'Do not alter another run’s case origin.');
  assert.deepEqual(originChanges,[]);
  state.ui.fromCase=formerCase;
  openRun(run);
  assert.deepEqual(routes,[['train','run:'+run],['train','run:'+run]]);
  assert.deepEqual(selected,['edit:steps/exact']);
  assert.deepEqual(originChanges,[['fromCase',null]]);
  assert.equal(state.ui.fromCase,null,'A Decision Review jump must not inherit Back to case for the same ID.');
  assert.equal(reads.length,readBefore,'Opening an exact run only navigates; the destination owns its reads.');
  const [, , , , proposalRun] = mount;
  const older = 'c'.repeat(32);
  state.ui.fromCase = unrelated;
  proposalRun(older);
  assert.equal(state.ui.fromCase,unrelated,'Another case origin stays untouched.');
  state.ui.fromCase = {...formerCase,run:older};
  proposalRun(older);
  assert.equal(state.ui.fromCase,null,'A proposal run jump must not inherit Back to case for the same ID.');
  assert.deepEqual(routes.slice(-2),[['train','run:'+older],['train','run:'+older]]);
  assert.equal(reads.length,readBefore,'Proposal navigation only selects the unchanged Train run route.');
  state.screen='train'; proposalRun(older); state.screen='overview';
  state.sel.overview='report'; proposalRun(older); delete state.sel.overview;
  identity=editor; proposalRun(older); identity=inspector;
  assert.equal(routes.length,4,'The proposal jump belongs to its actor and mounted Overview route.');
  assert.equal(await draw(null),null);
  assert.equal(reviewMount,null);
  assert.equal(reviewCurrent(),false);
  state.ui.fromCase=formerCase;
  openRun(run);
  assert.equal(state.ui.fromCase,formerCase,'A retired inspection must not consume another route’s origin.');
  proposalRun(older);
  assert.equal(routes.length,4);
  assert.equal(current(),false);
  state.ui.decisionProposal = {};
  identity = owner;
  assert.equal(current(),false,'Replacing the session bucket retires the previous editor shortcut.');
  delete window.TuldokDecisionProposal;
  delete window.TuldokDecisionReview;
  window.LabAuthor = author;
  console.log('Proposal editor and Decision Review run handoffs use existing navigation and scopes.');
}
pendingPreview().then(stopRequested).then(cancelledPlanReturn).then(runtimePlanRetirement).then(coldAssessment).then(savedStepPlan).then(exploratoryRecoveryPreview).then(checkedProducerLinks)
  .then(olderCheckpointServer).then(objectivePartialMeasurements)
  .then(declinedActivityRoute).then(terminalRequestCoverage).then(terminalPlannedReuse).then(currentBenchmarkRoute).then(truncatedObjectiveRoute)
  .then(pairedProducerProvenance).then(caseReturnContinuity).then(inspectExactPredictionRow).then(modelComparisonIntervals).then(frontierRingExplanation)
  .then(allSubjectsMeasuredHeading).then(verifyCitedBuilds).then(openCheckedHistoricalStudy).then(historicalSelectionReturn).then(historicalControlCaseFocus).then(checkPriorLinkedFollowup).then(sweepHistoricalBudget).then(proposalStepEditorWiring).catch(error => { console.error(error); process.exitCode = 1; });
