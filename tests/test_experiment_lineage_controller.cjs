'use strict';
// Controlled delivery and navigation tests; actual CPU + UI evidence lives in browser_model_development.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto');
const source=['experiment-graph.js','experiment-lineage.js'].map(file=>fs.readFileSync(require('node:path').join(__dirname,'../static',file),'utf8')).join('\n');
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const catalog='c'.repeat(32),trial=id=>({trial:{id,material:{catalog_id:catalog,sha256:'a'.repeat(64)}},study:{id:'s',name:'Finite study'},recipe:{id:'g',revision:1},lineage:null,attempt_count:0,runs:[]});
function fixture(saved=null){
  let actor={actor_id:'owner',credential_id:'session1',kind:'owner',scopes:['inspect','edit']},intent=0,handler=async()=>({revision:'r',nodes:[],related:[],next_cursor:null});
  const elements=new Map(),calls=[],history={state:{experimentBranches:{[catalog+':owner']:saved}},replaceState(value){this.state=structuredClone(value);}};
  const document={activeElement:null};
  let html='';
  const root={get innerHTML(){return html;},set innerHTML(value){html=value;elements.clear();},contains:()=>false,
    querySelector(selector){if(!selector.startsWith('#'))return null;const id=selector.slice(1);if(!this.innerHTML.includes('id="'+id+'"'))return null;if(!elements.has(id))elements.set(id,{id,addEventListener(event,fn){this[event]=fn;},focus(){document.activeElement=this;}});return elements.get(id);},
    querySelectorAll(selector){return selector==='[data-lineage-node]'?[...html.matchAll(/data-lineage-node="([^"]+)"/g)].map(([,lineageNode])=>{
      const key='node:'+lineageNode;
      if(!elements.has(key))elements.set(key,{dataset:{lineageNode}});
      return elements.get(key);
    }):[];} };
  const window={WorkspaceModelContracts:{},workspaceEscape:value=>String(value??''),TuldokAuth:{identity:()=>actor}};
  vm.runInNewContext(source,{window,history,crypto,structuredClone,URLSearchParams,document,CSS:{escape:value=>value},Map,Set,Event});
  const ui=window.WorkspaceExperimentLineage({api:async(route,body)=>{calls.push({route,body:structuredClone(body)});return handler(route,body);},announce:()=>{},getIntent:()=>intent,getView:()=> 'pipeline',getGraph:()=>null,isDirty:()=>false,openRecipe:async()=>{},openRun:async()=>{},compare:async()=>{}});
  return {window,root,ui,calls,history,setHandler:value=>handler=value,mount(){elements.clear();ui.mount(root,{dataset_id:catalog});},navigate(){intent++;ui.invalidate();},session(){actor={...actor,credential_id:'session2'};ui.sessionChanged();},other(){actor={...actor,actor_id:'other',credential_id:'otherSession'};ui.sessionChanged();},click(id){const button=root.querySelector('#'+id);assert.ok(button,id+' exists');button.click();},submit(){root.querySelector('#lineage-filter-form').submit({preventDefault(){}});}};
}
(async()=>{
  for(const change of ['navigate','session','other']){
    const g=fixture(),held=deferred();g.setHandler(()=>held.promise);g.mount();g[change]();held.resolve({revision:'r',nodes:[trial('secret')],related:[],next_cursor:null});await tick();
    assert.ok(!g.root.innerHTML.includes('data-lineage-node="secret"'),'late page after '+change+' must not publish');
  }
  const raced=fixture(),old=deferred(),fresh=deferred();let request=0;raced.setHandler(()=>++request===1?old.promise:fresh.promise);raced.mount();raced.session();raced.mount();old.resolve({revision:'old',nodes:[],related:[],next_cursor:null});await tick();
  assert.match(raced.root.innerHTML,/id="lineage-refresh" disabled/,'old finalizer must not clear newer busy state');fresh.resolve({revision:'new',nodes:[],related:[],next_cursor:null});await tick();assert.doesNotMatch(raced.root.innerHTML,/id="lineage-refresh" disabled/);
  const body={request_key:'exact-key',name:'Neutral',intent:{}},pending=fixture({body}),lost=deferred();pending.setHandler(route=>route.startsWith('experiment-lineage?')?Promise.resolve({revision:'r',nodes:[],related:[],next_cursor:null}):lost.promise);pending.mount();await tick();pending.click('lineage-reconcile');pending.other();pending.mount();lost.resolve({request_key:'exact-key',graph:{id:'durable'}});await tick();
  assert.equal(pending.history.state.experimentBranches[catalog+':owner'].branch.graph.id,'durable','origin actor retains acknowledged write');assert.ok(!pending.root.innerHTML.includes('durable'),'new actor cannot display prior actor branch');assert.equal(pending.history.state.experimentBranches[catalog+':other'],undefined);
  const uncertain=fixture({body});let writes=0;uncertain.setHandler(route=>route.startsWith('experiment-lineage?')?Promise.resolve({revision:'r',nodes:[],related:[],next_cursor:null}):(++writes===1?Promise.reject(Error('lost acknowledgement')):Promise.resolve({request_key:'exact-key',graph:{id:'durable',recipe:'external_recipe'},parent:{trial_id:'p'}})));uncertain.mount();await tick();uncertain.click('lineage-reconcile');await tick();assert.equal(uncertain.history.state.experimentBranches[catalog+':owner'].body.request_key,'exact-key');uncertain.click('lineage-reconcile');await tick();assert.deepEqual(uncertain.calls.filter(call=>call.body).map(call=>call.body),[body,body]);
  const workflow={body:{request_key:'branch-key'},branch:{graph:{id:'graph',recipe:'external_recipe'},study_id:'study',parent:{trial_id:'parent'}},trial:{id:'child',material:{sha256:'a'.repeat(64)}}};
  const approval=fixture(structuredClone(workflow)),heldApproval=deferred();approval.setHandler(route=>route.startsWith('experiment-lineage?')?Promise.resolve({revision:'r',nodes:[],related:[],next_cursor:null}):heldApproval.promise);approval.mount();await tick();approval.click('lineage-approve');approval.other();approval.history.state.experimentBranches[catalog+':other']={body:{request_key:'unrelated'}};approval.mount();heldApproval.resolve({id:'approved'});await tick();
  assert.equal(approval.history.state.experimentBranches[catalog+':owner'].approval.id,'approved');assert.equal(approval.history.state.experimentBranches[catalog+':owner'].approvalUnknown,undefined);assert.equal(approval.history.state.experimentBranches[catalog+':other'].approvalUnknown,undefined,'late known approval cannot poison new actor workflow');
  const remounted=fixture({...structuredClone(workflow),trial:undefined}),heldPrepare=deferred();remounted.setHandler(route=>route.startsWith('experiment-lineage?')?Promise.resolve({revision:'r',nodes:[],related:[],next_cursor:null}):route==='graphs/graph'?Promise.resolve({revision:2}):route==='studies/study'?Promise.resolve({study:{revision:1}}):route.endsWith('prepare-branch')?heldPrepare.promise:Promise.resolve(trial('child')));remounted.mount();await tick();remounted.click('lineage-prepare');await tick();assert.doesNotMatch(remounted.root.innerHTML,/id="lineage-finish"/,'pending prepare must retain its workflow');remounted.mount();heldPrepare.resolve({id:'child',material:{sha256:'b'.repeat(64)}});await tick();await tick();
  assert.equal(remounted.history.state.experimentBranches[catalog+':owner'].trial.id,'child');assert.match(remounted.root.innerHTML,/Branch Trial prepared with immutable intent/);assert.doesNotMatch(remounted.root.innerHTML,/Cannot read/);
  const completed=fixture({...structuredClone(workflow),admission:{request_key:'admit-key'},run:{id:'finished'}});completed.mount();await tick();completed.click('lineage-finish');assert.equal(completed.history.state.experimentBranches[catalog+':owner'],null,'acknowledged Run workflow can close without losing its durable Run');
  const admitted=fixture({...structuredClone(workflow),approval:{id:'grant'},admission:{request_key:'original-admission',revision:2,admission_epoch:1,trial_id:'child'}});let admissions=0;admitted.setHandler(route=>route.startsWith('experiment-lineage?')?Promise.resolve({revision:'r',nodes:[],related:[],next_cursor:null}):++admissions===1?Promise.reject(Object.assign(Error('postcommit Run read unavailable'),{status:409,code:'unavailable'})):Promise.resolve({run:{id:'durable-run'}}));admitted.mount();await tick();admitted.click('lineage-start');await tick();assert.equal(admitted.history.state.experimentBranches[catalog+':owner'].admission.request_key,'original-admission');admitted.click('lineage-start');await tick();assert.deepEqual(admitted.calls.filter(call=>call.route.endsWith('/admit')).map(call=>call.body),[workflowAdmission(),workflowAdmission()]);
  function workflowAdmission(){return {request_key:'original-admission',revision:2,admission_epoch:1,trial_id:'child'};}
  const filters=fixture();let pages=0;filters.setHandler(route=>Promise.resolve({revision:'r',nodes:[trial('page'+(++pages))],related:[],next_cursor:pages<3?'cursor':null}));filters.mount();await tick();filters.root.querySelector('#lineage-filter').input({target:{value:'cohort-a'}});filters.submit();await tick();filters.root.querySelector('#lineage-filter').input({target:{value:'cohort-b'}});filters.click('lineage-more');await tick();
  assert.match(filters.calls.at(-1).route,/cohort=cohort-a/);assert.doesNotMatch(filters.calls.at(-1).route,/cohort-b/);assert.match(filters.root.innerHTML,/applied cohort: cohort-a/);
  const authored=fixture(),a=trial('candidate'),b=trial('recorded-control'),c=trial('another-control');
  const changed={...b,trial:{...b.trial,material:{...b.trial.material,sha256:'b'.repeat(64)}}};
  authored.setHandler((route,body)=>{
    assert.equal(body,undefined,'The controlled graph never writes or submits intent.');
    const cohort = new URLSearchParams(route.split('?')[1]).get('cohort');
    return Promise.resolve({revision:'current',nodes:cohort==='without-control'?[a,c]:
      cohort==='changed-material'?[a,changed,c]:[a,b,c],related:[],next_cursor:null});
  });
  const chooseTrial = () => authored.root.querySelectorAll('[data-lineage-node]').find(n=>n.dataset.lineageNode===a.trial.id).onclick();
  const selectBaseline = value => authored.root.querySelector('#lineage-baseline').change({target:{value}});
  const refresh = async value => {
    authored.root.querySelector('#lineage-filter').input({target:{value}});
    authored.submit();
    await tick();
  };
  const ready = () => assert.match(authored.root.innerHTML,/id="lineage-intent-submit">/);
  const unavailable = () => {
    assert.match(authored.root.innerHTML,/id="lineage-intent-submit" disabled/);
    assert.match(authored.root.innerHTML,/Previously selected: recorded-control/);
    assert.match(authored.root.innerHTML,/not available with its recorded material/);
  };
  const submitIntent = selector => selector.submit({preventDefault(){}});
  authored.mount();await tick();chooseTrial();authored.click('lineage-record');
  ready();assert.doesNotMatch(authored.root.innerHTML,/Previously selected/);
  authored.root.querySelector('#lineage-hypothesis').input({target:{value:'Compare against the saved control'}});
  selectBaseline(b.trial.id);
  const oldSelector=authored.root.querySelector('#lineage-baseline'),oldForm=authored.root.querySelector('#lineage-intent-form');
  await refresh('without-control');
  unavailable();
  assert.match(authored.root.innerHTML,/Compare against the saved control/);
  oldSelector.change({target:{value:''}});submitIntent(oldForm); // detached controls do nothing
  submitIntent(authored.root.querySelector('#lineage-intent-form')); // even a submitted form event cannot write
  unavailable();
  await refresh('');
  ready();assert.match(authored.root.innerHTML,/value="recorded-control" selected/,'same exact material becomes selectable again');
  await refresh('changed-material');
  unavailable();assert.doesNotMatch(authored.root.innerHTML,/value="recorded-control" selected/);
  selectBaseline(b.trial.id); // deliberately accept the visible current material
  ready();assert.match(authored.root.innerHTML,/value="recorded-control" selected/);
  await refresh('');
  unavailable(); // the explicitly reselected material differs from the original even with the same ID
  selectBaseline('');
  ready();assert.doesNotMatch(authored.root.innerHTML,/Previously selected|value="recorded-control" selected/);
  selectBaseline(b.trial.id);
  await refresh('without-control');
  unavailable();selectBaseline(c.trial.id);
  ready();assert.match(authored.root.innerHTML,/value="another-control" selected/);
  const previousActorForm=authored.root.querySelector('#lineage-intent-form');
  authored.other();authored.mount();await tick();chooseTrial();authored.click('lineage-branch');
  ready();assert.match(authored.root.innerHTML,/value="candidate" selected/,'new branch still defaults to its selected parent');
  submitIntent(previousActorForm);
  assert.ok(authored.calls.every(call=>call.route.startsWith('experiment-lineage?')&&!call.body));
  assert.equal(authored.history.state.experimentBranches[catalog+':owner'],null);
  assert.equal(authored.history.state.experimentBranches[catalog+':other'],undefined);
  console.log('PASS lineage read fences, busy ownership, actor-isolated writes, approval acknowledgement, remount retention and applied cohort pagination');
  console.log('PASS authored baseline survives graph filters with exact material, explicit choices and no request');
})().catch(error=>{console.error(error);process.exitCode=1;});
