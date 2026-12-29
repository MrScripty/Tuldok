'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
class Node {
 constructor(tag){this.tagName=tag;this.children=[];this.attributes={};this.listeners={};this.textContent='';this.value='';this.isConnected=true;this.dataset={};}
 append(...nodes){this.children.push(...nodes)}
 insertBefore(node,anchor){this.children.splice(this.children.indexOf(anchor),0,node)}
 setAttribute(k,v){this.attributes[k]=v}
 addEventListener(k,v){this.listeners[k]=v}
 replaceChildren(...n){this.children=n}
 get text(){return this.textContent+this.children.map(n=>n.text).join(' ')}
}
const context={window:{},document:{createElement:t=>new Node(t)}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/project-workspace/decision-review.js'),'utf8'),context);
const view=context.window.TuldokDecisionReview;
const record={format:'tuldok_decision_review_v1',scientific_verification:false,reference:'steps/test',retained:{state:'recorded',producer:{run:'a'.repeat(32),commit:'b'.repeat(40)},output:{name:'cases',verification:'not-read'}},latest_attempt:{state:'failed',run:'c'.repeat(32),commit:'d'.repeat(40),exit_status:1},relation:'different-attempt',input_check:{state:'not-requested'},proposed_next_step:{state:'authored',text:'<img src=x onerror=alert(1)>'},notice:'Metadata only'};
let box=view.render(record);assert.match(box.text,/Output bytes were not verified/);assert.match(box.text,/latest attempt and the retained producer are different/);assert.match(box.text,/No input check/);assert.match(box.text,/Author-proposed/);assert.match(box.text,/<img/);assert.ok(!JSON.stringify(box).includes('innerHTML'));
assert.match(view.render({...record,scientific_verification:true}).text,/unsupported response/);
assert.match(view.mount([],()=>{}).text,/Declare a step/);
// Read just the visible retained/attempt cards, not the collapsed exact response.
const producer = record.retained.producer;
const committed = {...record,retained:{...record.retained,producer:{...producer,scratch:false}}};
const scratch = {...committed,retained:{...committed.retained,producer:{...producer,scratch:true}}};
const [committedCard, distinctAttempt] = view.render(committed).children[1].children.map(card => card.text);
assert.equal(committedCard, 'What is retained recorded Run ' + producer.run + ' Source revision ' + producer.commit +
  ' Output: cases · bytes not read by this review');
assert.match(distinctAttempt,/Recorded revision/);
assert.doesNotMatch(distinctAttempt,/Source revision|Recorded Git HEAD/);
const scratchGrid = view.render(scratch).children[1].children;
assert.match(scratchGrid[0].text,/Working-tree run\. The Git HEAD does not identify the exact code used\./);
assert.match(scratchGrid[0].text,/Recorded Git HEAD/);
assert.doesNotMatch(scratchGrid[0].text,/Source revision/);
assert.equal(scratchGrid[1].text,distinctAttempt,'Retained source information does not qualify a different attempt.');
for (const [value,label] of [[scratch,'Recorded Git HEAD'],[committed,'Source revision']]) {
 const same = {...value,relation:'retained-is-latest',latest_attempt:{
   ...record.latest_attempt,run:producer.run,commit:producer.commit,state:'succeeded',exit_status:0,same_as_producer:true
 }};
 const box = view.render(same);
 assert.ok(box.children[1].children.every(card => card.text.includes(label)),'Both cards use the known provenance for one exact run.');
 assert.match(box.children[2].text,/retained result comes from the latest attempt/);
 const conflicting = {...same,latest_attempt:{...same.latest_attempt,commit:record.latest_attempt.commit}};
 assert.match(view.render(conflicting).children[1].children[1].text,/Recorded revision/);
}
// Native adoption has an exact run ID but no built Git revision. Show that on
// the retained card, not just in the collapsed diagnostics or a second read.
const adoptedPrior = {...record, retained:{...record.retained,producer:{
  run:producer.run,commit:null,scratch:false,adopted:true}},latest_attempt:{
  ...record.latest_attempt,commit:null,same_as_producer:false}};
const adoptedCue = /Adopted product\. Supplied externally, not built by Tuldok in this workspace\./;
const adoptedRelation = /latest record is the adoption of the retained product, not a build/;
const adoptedBox = view.render(adoptedPrior);
assert.match(adoptedBox.children[1].children[0].text,adoptedCue);
assert.doesNotMatch(adoptedBox.children[1].children[1].text,/Adopted product|Working-tree|Recorded revision/);
assert.match(adoptedBox.children[2].text,/Do not treat one as evidence for the other/);
assert.match(adoptedBox.text,/Output bytes were not verified/);
assert.match(adoptedBox.text,/not verified or approved. Nothing has been launched/);
const adoptedCurrent = {...adoptedPrior,relation:'retained-is-latest',latest_attempt:{
  run:producer.run,commit:null,state:'adopted',exit_status:null,same_as_producer:true}};
const sameAdopted = view.render(adoptedCurrent);
assert.match(sameAdopted.children[2].text,adoptedRelation);
assert.doesNotMatch(sameAdopted.children[1].children[0].text,/Source revision|Working-tree/);
for (const flags of [{adopted:false},{adopted:'true'},{scratch:true},{scratch:'false'},{run:'short'},{commit:'invalid'}]) {
  const malformed = {...adoptedCurrent,retained:{...adoptedCurrent.retained,producer:{
    ...adoptedCurrent.retained.producer,...flags}}};
  const card = view.render(malformed);
  assert.doesNotMatch(card.children[1].children[0].text,adoptedCue);
  assert.doesNotMatch(card.children[2].text,adoptedRelation);
  if (flags.scratch === true) assert.match(card.children[1].children[0].text,/Working-tree run/);
}
for (const latest of [{same_as_producer:false},{same_as_producer:'true'},{run:'e'.repeat(32)},
  {commit:'f'.repeat(40)},{state:'failed'}]) {
  const mismatched = view.render({...adoptedCurrent,latest_attempt:{...adoptedCurrent.latest_attempt,...latest}});
  assert.match(mismatched.children[1].children[0].text,adoptedCue);
  assert.doesNotMatch(mismatched.children[2].text,adoptedRelation);
}
(async()=>{
 let calls=[],resolve;let s={};const root=view.mount([{kind:'step',reference:'steps/test',title:'Test'}],(...args)=>{calls.push(args);return new Promise(r=>resolve=r)},s);
 const [select,textarea,button,status,output]=root.children.slice(2);assert.equal(calls.length,0);assert.equal(select.attributes['aria-label'],'Target to review');assert.equal(textarea.maxLength,2000);select.value='steps/test';textarea.value='Review held-out evidence';
 const pending=button.listeners.click();assert.equal(calls[0][0],'decision_review');assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1])),{reference:'steps/test',next_step:'Review held-out evidence'});
 textarea.value='Changed proposal';textarea.listeners.input();resolve(record);await pending;assert.equal(output.children.length,0);assert.match(status.text,/Proposal changed/);
 const rejected=view.mount([{kind:'step',reference:'steps/test'}],()=>Promise.reject({code:'stale',message:'SECRET/local/path'}));const c=rejected.children.slice(2);c[0].value='steps/test';await c[2].listeners.click();assert.match(c[3].text,/stale/);assert.ok(!c[3].text.includes('SECRET'));
 const choices=[{kind:'step',reference:'steps/test'}, {kind:'step',reference:'steps/other'}];
 const newer={...record,retained:{...record.retained,producer:{...producer,run:'e'.repeat(32)}}};
 const stale={code:'stale',message:'SECRET/local/path'};
 const reviewState={};
 let reviewCalls=0, failReread;
 const answer=async()=>{
  switch (++reviewCalls) {
   case 1: return record;
   case 2: return new Promise((_,reject)=>{failReread=reject;});
   case 3: throw {code:'unavailable'};
   default: return newer;
  }
 };
 const controls=()=>view.mount(choices,answer,reviewState).children.slice(2);
 let [target,nextText,read,statusNode,body]=controls();
 target.value='steps/test';
 await read.listeners.click();
 assert.match(body.text,new RegExp(producer.run));
 const pendingReread=read.listeners.click();
 [target,nextText,read,statusNode,body]=controls();
 assert.match(statusNode.text,/Reading current evidence/);
 assert.ok(read.disabled,'The remounted view uses the already pending request.');
 assert.equal(body.children.length,0,'Do not show cached evidence while the reread is pending.');
 failReread(stale);
 await pendingReread;
 assert.match(statusNode.text,/Review is stale/,'The attached view receives the stale outcome.');
 assert.equal(body.children.length,0);
 assert.ok(!read.disabled);
 assert.doesNotMatch(statusNode.text,/SECRET/);
 [target,nextText,read,statusNode,body]=controls();
 assert.equal(reviewCalls,2,'Remount must not request a review.');
 assert.match(statusNode.text,/Review is stale/);
 assert.equal(body.children.length,0,'A known stale read must not restore the prior producer.');
 nextText.value='New authored note';nextText.listeners.input();
 assert.match(statusNode.text,/Review is stale/,'Editing notes does not change the target evidence.');
 await read.listeners.click();
 assert.match(statusNode.text,/Review unavailable.*Reason: unavailable/);
 assert.match(statusNode.text,/Review is stale/);
 await read.listeners.click();
 assert.doesNotMatch(statusNode.text,/stale/);
 assert.match(body.text,new RegExp(newer.retained.producer.run));
 assert.doesNotMatch(body.text,new RegExp(producer.run));
 [, , , statusNode, body]=controls();
 assert.match(statusNode.text,/Previously read evidence/);
 assert.match(body.text,new RegExp(newer.retained.producer.run));

 const raced={reference:'steps/test'};
 let failOld;
 const olderView=view.mount(choices,()=>new Promise((_,reject)=>{failOld=reject;}),raced).children.slice(2);
 const late=olderView[2].listeners.click();
 const currentView=view.mount(choices,async()=>({...newer,reference:'steps/other'}),raced).children.slice(2);
 currentView[0].value='steps/other';currentView[0].listeners.change();
 await currentView[2].listeners.click();
 failOld(stale);await late;
 const afterRace=view.mount(choices,async()=>{assert.fail('Remount starts no read.');},raced).children.slice(2);
 assert.match(afterRace[4].text,new RegExp(newer.retained.producer.run));
 assert.doesNotMatch(afterRace[3].text,/stale/,'A retired request cannot overrule a newer successful read.');
 const staleTarget=view.mount(choices,async()=>{throw stale;},raced).children.slice(2);
 await staleTarget[2].listeners.click();
 staleTarget[0].value='steps/other';staleTarget[0].listeners.change();
 const other=view.mount(choices,async()=>{assert.fail('Selection starts no read.');},raced).children.slice(2);
 assert.equal(other[0].value,'steps/other');
 assert.doesNotMatch(other[3].text,/stale/);
 assert.equal(other[4].children.length,0);
 let live={}, allow=true, checkCount=0; const old=live;
 const opened=view.mount([{kind:'step',reference:'steps/test'}],()=>{checkCount++;return new Promise(r=>resolve=r)},old,()=>live===old&&allow);
 const retired=opened.children.slice(2); retired[0].value='steps/test'; const authPending=retired[2].listeners.click();
 live={}; allow=false; resolve(record); await authPending; assert.equal(old.value,undefined); assert.equal(retired[4].children.length,0);
 await retired[2].listeners.click(); assert.equal(checkCount,1);
 {
  // A retained producer may predate Train's latest 100 while a newer attempt is running.
  const id='a'.repeat(31)+'1', later='a'.repeat(31)+'2', ref='steps/test';
  const runView={...record,reference:ref,retained:{...record.retained,producer:{
    run:id,commit:producer.commit,scratch:false,adopted:false}},
    latest_attempt:{run:later,commit:record.latest_attempt.commit,state:'running',exit_status:null,same_as_producer:false}};
  const nav=[], sent=[];
  let visible=true;
  const make=(load=async()=>runView, contextState={})=>view.mount(choices,(op,args)=>{
    sent.push([op,args]); return load();
  },contextState,()=>visible,run=>nav.push(['train','run:'+run])).children.slice(2);
  const buttons=card=>card[4].children[0]?.children[1]?.children.flatMap(section=>
    section.children.filter(node=>node.tagName==='button'))||[];
  async function readRuns(value=runView) {
    const c=make(async()=>value);
    c[0].value=ref;
    assert.equal(buttons(c).length,0);
    await c[2].listeners.click();
    return c;
  }
  const routeState={};
  const liveReview=make(undefined,routeState);
  liveReview[0].value=ref;
  assert.deepEqual(sent,[]);
  await liveReview[2].listeners.click();
  const [old,attempt]=buttons(liveReview);
  assert.deepEqual(buttons(liveReview).map(b=>[b.type,b.textContent,b.attributes['aria-label']]),[
    ['button','Open retained run','Open retained run: '+id],
    ['button','Open latest attempt','Open latest attempt: '+later],
  ]);
  assert.deepEqual(nav,[]);
  old.listeners.click(); attempt.listeners.click();
  assert.deepEqual(nav,[['train','run:'+id],['train','run:'+later]]);
  assert.deepEqual(JSON.parse(JSON.stringify(sent)),[['decision_review',{reference:ref}]]);
  visible=false; old.listeners.click(); visible=true;
  attempt.isConnected=false; attempt.listeners.click();
  assert.equal(nav.length,2,'No navigation after a lost session or removed control.');
  const cached=make(undefined,routeState);
  assert.match(cached[3].text,/Previously read evidence/);
  assert.equal(buttons(cached).length,0,'A cached read does not arm navigation.');
  assert.equal(sent.length,1);
  cached[0].value='steps/other'; cached[0].listeners.change();
  old.listeners.click(); assert.equal(nav.length,2,'Changing the target retires the prior control.');

  const states=JSON.parse(require('node:child_process').execFileSync('python3',[
    '-c','import json; from tuldok_project.run_states import PERSISTED; print(json.dumps(PERSISTED))',
  ],{cwd:path.join(__dirname,'..'),encoding:'utf8'}));
  for (const state of states) {
    const review=await readRuns({...runView,latest_attempt:{...runView.latest_attempt,state}});
    assert.equal(buttons(review).length,2,`Review must recognize the persisted run state ${state}`);
  }
  const same={...runView,relation:'retained-is-latest',latest_attempt:{run:id,commit:producer.commit,
    state:'succeeded',exit_status:0,same_as_producer:true}};
  assert.deepEqual(buttons(await readRuns(same)).map(b=>b.textContent),['Open retained run']);
  const absent={...runView,relation:'no-product',retained:{state:'absent',producer:null,output:null}};
  assert.deepEqual(buttons(await readRuns(absent)).map(b=>b.textContent),['Open latest attempt']);
  for (const response of [
    {...runView,reference:'steps/other'},
    {...runView,scientific_verification:true},
    {...runView,retained:{...runView.retained,producer:{...runView.retained.producer,run:{value:id}}}},
    {...runView,latest_attempt:{...runView.latest_attempt,run:later+'\n'}},
    {...runView,latest_attempt:{...runView.latest_attempt,run:id}},
    {...runView,latest_attempt:{...runView.latest_attempt,state:'pending'}},
    {...same,latest_attempt:{...same.latest_attempt,commit:'e'.repeat(40)}},
    {...absent,latest_attempt:{...absent.latest_attempt,run:null,state:'absent'}},
    null,
  ]) assert.equal(buttons(await readRuns(response)).length,0);
  let replace;
  const inFlight=make(()=>new Promise(resolve=>{replace=resolve;}));
  inFlight[0].value=ref;
  const olderRead=inFlight[2].listeners.click();
  inFlight[0].value='steps/other'; inFlight[0].listeners.change();
  replace(runView); await olderRead;
  assert.equal(buttons(inFlight).length,0);
  assert.equal(nav.length,2);
 }
 {
  // Production adapter plus renderer; the injected responses are inert, and
  // the independent Python suite proves these registered contract hashes.
  const headers = {1:'a0a3c8048e23f149e399cffd5234cf9c0ec0ed9624378e3332726cb62603fa8d',
    2:'ca014259be661a7b2af6e1a0a152b304a2aca98e5d6af01607aa22166905c67b',
    3:'038aaf8669251c3d2bed2057c6f990c3c83ebe8885ff811988f33556bd5bdba5',4:'e'.repeat(64)};
  const ref='steps/test', a='a'.repeat(32), b='b'.repeat(32), c='c'.repeat(32);
  const old={...record,reference:ref,retained:{...record.retained,producer:{run:a,commit:producer.commit,scratch:false,adopted:false}},
    latest_attempt:{run:b,commit:record.latest_attempt.commit,state:'failed',same_as_producer:false,exit_status:17},
    proposed_next_step:{state:'authored',text:'Check the failed preflight.'}};
  const newer={...old,latest_attempt:{...old.latest_attempt,run:c,state:'succeeded',exit_status:0}};
  function transport(start, answer=old) {
   let versions=start, result=answer, failure=null, calls=[];
   const response=(value,status=200)=>({ok:status===200,status,json:async()=>value});
   const env={window:{TuldokAuth:{fetch:async(url, options)=>{
    if (url==='/api/agent/capabilities') {
     calls.push(['capabilities']);
     return response({operations:[{id:'project.summary',contracts:[{version:1,sha256:'d'.repeat(64)}]},
       {id:'project.decision_review',contracts:versions.map(version=>({version,sha256:headers[version]}))}]});
    }
    calls.push([url,options.headers['Tuldok-Operation-Contract'],JSON.parse(options.body)]);
    if (url==='/api/project/summary') return response({});
    assert.equal(url,'/api/project/decision_review');
    if (failure) return response({error:'No project record was read.',code:failure},409);
    return response(result);
   }}},document:context.document};
   for (const file of ['adapter.js','decision-review.js']) vm.runInNewContext(
     fs.readFileSync(path.join(__dirname,'../static/project-workspace',file),'utf8'),env);
   const P=env.window.TuldokProject, V=env.window.TuldokDecisionReview;
   const nav=[];
   const mount=(state={reference:ref})=>V.mount([{kind:'recipe',name:'test'}, {kind:'step',reference:ref},
     {kind:'recipe',name:'gone',removed:true}, {kind:'benchmark',name:'other'}],P.call,state,()=>true,run=>nav.push(run),
     P.decisionReviewRunGuards);
   return {P,calls,nav,mount,change:next=>{versions=next},answer:value=>{result=value},fail:code=>{failure=code}};
  }
  const tick=()=>new Promise(resolve=>setImmediate(resolve));
  const inspect=card=>card.children.find(node=>node.tagName==='button');
  const folded=card=>card.children.find(node=>node.tagName==='details');
  const input=(box,role)=>box.children.flatMap(node=>node.children)
    .find(node=>node.dataset.key==='decision-review-expected_'+role);
  const contentOf=card=>card.children.at(-1);
  const choose=(box,role,value)=>{const field=input(box,role);field.value=value;field.listeners.input();};
  const recipe='recipes/test';
  const modern=transport([1,2,3],{...old,reference:recipe});
  await modern.P.call('summary');
  const recipeCard=modern.mount({reference:recipe});
  await tick();
  const targets=recipeCard.children.find(node=>node.tagName==='select');
  assert.deepEqual(targets.children.map(node=>node.value),[ref,recipe]);
  assert.match(targets.children[1].text,/recipes\/test/);
  choose(folded(recipeCard),'producer',a);
  choose(folded(recipeCard),'latest',b);
  await inspect(recipeCard).listeners.click();
  assert.deepEqual(modern.calls.at(-1),['/api/project/decision_review','project.decision_review/3/'+headers[3],
    {reference:recipe,expected_producer:a,expected_latest:b}]);
  assert.match(contentOf(recipeCard).text,/Latest attempt failed/);
  for (const version of [1,2,4]) {
    const server=transport([version]);
    await server.P.call('summary');
    const unsupported=server.mount({reference:recipe});
    await tick();
    await inspect(unsupported).listeners.click();
    assert.match(unsupported.text,/Recipe review requires/);
    assert.equal(server.calls.length,2,'Never post a recipe under an incompatible contract.');
  }
  const transport2=transport([1,2]);
  const empty=transport2.mount();
  await tick();
  assert.deepEqual(transport2.calls,[],'Mount must not negotiate a second, or even first, capabilities request.');
  assert.equal(folded(empty),undefined);
  await transport2.P.call('summary'); // existing workspace startup, not part of the feature
  const draft={reference:ref,next:old.proposed_next_step.text}, card=transport2.mount(draft);
  await tick();
  const fields=folded(card); assert.equal(fields.open,false);
  assert.deepEqual(fields.children.filter(node=>node.tagName==='label').map(node=>node.textContent.trim()),
    ['Expected retained producer ID','Expected latest attempt ID']);
  assert.equal(transport2.calls.filter(call=>call[0]==='capabilities').length,1);
  choose(fields,'producer',a); choose(fields,'latest',b+'\n');
  await inspect(card).listeners.click();
  assert.match(card.text,/Use full lowercase 32-character run IDs/);
  assert.equal(transport2.calls.length,2,'Invalid local IDs cannot reach the operation.');
  choose(fields,'latest',b);
  await inspect(card).listeners.click();
  assert.deepEqual(transport2.calls.at(-1),['/api/project/decision_review','project.decision_review/2/'+headers[2],
    {reference:ref,next_step:old.proposed_next_step.text,expected_producer:a,expected_latest:b}]);
  assert.match(contentOf(card).text,new RegExp('Latest attempt failed.*Run '+b+'.*Exit status: 17'));
  const [retained,failed]=contentOf(card).children[0].children[1].children;
  retained.children.find(n=>n.tagName==='button').listeners.click();
  failed.children.find(n=>n.tagName==='button').listeners.click();
  assert.deepEqual(transport2.nav,[a,b]);
  transport2.fail('stale');
  await inspect(card).listeners.click();
  assert.match(card.text,/Review is stale/);
  assert.equal(contentOf(card).children.length,0);
  assert.equal(input(fields,'latest').value,b,'Stale preserves the author’s exact selection, not an obsolete result.');
  failed.children.find(n=>n.tagName==='button').listeners.click();
  assert.deepEqual(transport2.nav,[a,b]);
  // Even if a same-v2 response is inconsistent, never show a replacement next to the authored proposal.
  transport2.fail(null); transport2.answer(newer);
  await inspect(card).listeners.click();
  assert.match(card.text,/Review is stale/);
  assert.doesNotMatch(contentOf(card).text,new RegExp(c));
  choose(fields,'producer',''); choose(fields,'latest','');
  await inspect(card).listeners.click();
  assert.deepEqual(transport2.calls.at(-1).at(-1),{reference:ref,next_step:old.proposed_next_step.text});
  assert.match(contentOf(card).text,new RegExp(c));
  const legacy=transport([1],newer);
  await legacy.P.call('summary');
  const legacyCard=legacy.mount();
  await tick();
  assert.equal(folded(legacyCard),undefined);
  await inspect(legacyCard).listeners.click();
  assert.deepEqual(legacy.calls.at(-1),['/api/project/decision_review','project.decision_review/1/'+headers[1],{reference:ref}]);
  const legacyBound=legacy.mount({reference:ref,expected_latest:b});
  await tick();
  const count=legacy.calls.length;
  await inspect(legacyBound).listeners.click();
  assert.match(legacyBound.text,/does not offer exact run checks/);
  assert.equal(legacy.calls.length,count,'Stored explicit pins must not fall back to a v1 read.');
  await assert.rejects(legacy.P.call('decision_review',{reference:ref,expected_latest:b}),
    {code:'run-guards-unavailable'});
  assert.equal(legacy.calls.length,count,'Actual v1 adapter must stop the POST even if the browser already supplied a pin.');
  // A downgrade after the checked fields have mounted cannot strip a pin or retry unpinned.
  transport2.fail('contract_mismatch'); transport2.change([1]);
  choose(fields,'latest',b);
  await inspect(card).listeners.click(); // existing error handling forgets the obsolete v2 capability once
  const posted=transport2.calls.filter(call=>call[0]==='/api/project/decision_review').length;
  await inspect(card).listeners.click();
  assert.match(card.text,/does not offer exact run checks/);
  assert.equal(transport2.calls.filter(call=>call[0]==='/api/project/decision_review').length,posted);
  assert.equal(input(fields,'latest').value,b);
  const remounted = transport2.mount(draft);
  await tick();
  const copy = folded(remounted);
  assert.equal(input(copy,'latest').value,b);
  choose(fields,'latest',c); // retained old DOM handlers cannot change a mounted selection
  assert.equal(draft.expected_latest,b);
  const obsoleteCalls = transport2.calls.length;
  await inspect(card).listeners.click();
  assert.equal(transport2.calls.length,obsoleteCalls);
  input(copy,'latest').isConnected=false; choose(copy,'latest',c);
  assert.equal(draft.expected_latest,b);
 }
 {
  const ref='steps/test', a='1'.repeat(32), b='2'.repeat(32);
  const checked={...record, reference:ref, retained:{...record.retained,producer:{...record.retained.producer,run:a,scratch:false,adopted:true}},
    latest_attempt:{...record.latest_attempt,run:b,state:'failed',same_as_producer:false},proposed_next_step:{state:'authored',text:'Earlier agent note'}};
  const draft={reference:ref,expected_producer:a,expected_latest:b,next:checked.proposed_next_step.text};
  const calls=[],navigation=[];
  let scope=true, reply=async () => checked;
  const draw=()=>view.mount([{kind:'step',reference:ref},{kind:'step',reference:'steps/other'}],(op,args)=>{
    calls.push([op,args]);return reply();
  },draft,()=>true,id=>navigation.push(id),async()=>true,()=>scope);
  const at=(card,tag)=>card.children.find(node=>node.tagName===tag);
  const body=card=>card.children.at(-1);
  const actions=card=>body(card).children[0]?.children[1]?.children.flatMap(section=>
     section.children.filter(child=>child.tagName==='button')) || [];
  const type=(card,text)=>{ const field=at(card,'textarea'); field.value=text; field.listeners.input(); };
  const prior=card=>{
    assert.match(body(card).text,new RegExp('Retained at last read.*Run '+a));
    assert.match(body(card).text,new RegExp('Latest attempt at last read failed.*Run '+b));
    assert.match(body(card).text,/Previously read metadata, not checked again for this draft/);
    assert.doesNotMatch(body(card).text,/Earlier agent note|Input evidence|Limits and exact response|Proposed next step/);
    assert.deepEqual(actions(card),[]);
  };
  let card=draw(); await Promise.resolve();
  await at(card,'button').listeners.click();
  const [oldRetained,oldFailed]=actions(card);
  assert.ok(oldRetained && oldFailed);
  assert.match(body(card).text,/Earlier agent note/);
  type(card,'Check a corrected split before retrying.');
  prior(card);
  assert.equal(draft.value,checked,'Preserve the already observed metadata, not another snapshot.');
  assert.equal(draft.expected_latest,b);
  assert.equal(calls.length,1);
  oldRetained.listeners.click(); oldFailed.listeners.click();
  assert.deepEqual(navigation,[],'Even retained old node references are inert after typing.');
  const old=card;
  card=draw(); await Promise.resolve();
  prior(card);
  assert.equal(at(card,'textarea').value,'Check a corrected split before retrying.');
  type(old,'Retired mount typed');
  assert.equal(draft.next,'Check a corrected split before retrying.');
  scope=false; type(card,'Different actor typed');
  assert.equal(draft.next,'Check a corrected split before retrying.');
  assert.equal(body(draw()).children.length,0,'A previous actor or other route cannot display the cached metadata.');
  scope=true; card=draw(); await Promise.resolve();
  assert.equal(calls.length,1,'Drafting and remounting do not read at all.');
  let release; reply=()=>new Promise(resolve=>{release=resolve;});
  const pending=at(card,'button').listeners.click();
  assert.equal(body(card).children.length,0,'Explicit reread clears previous metadata.');
  assert.equal(draft.value,undefined);
  assert.deepEqual(JSON.parse(JSON.stringify(calls.at(-1))),['decision_review',{reference:ref,
    next_step:'Check a corrected split before retrying.',expected_producer:a,expected_latest:b}]);
  type(card,'A different edit while the newer read waits.');
  release(checked); await pending;
  assert.equal(body(card).children.length,0,'Old pending response cannot become drafting context after an edit.');
  reply=async()=>{throw {code:'stale'};};
  await at(card,'button').listeners.click();
  type(card,'Current evidence still stale.');
  assert.equal(body(card).children.length,0);
  assert.match(card.text,/Review is stale/);
  reply=async()=>checked;
  await at(card,'button').listeners.click();
  const pinField=at(card,'details').children.flatMap(node=>node.children)
    .find(node=>node.dataset.key==='decision-review-expected_latest');
  pinField.value='3'.repeat(32); pinField.listeners.input();
  type(card,'Changed pin, old evidence unavailable.');
  assert.equal(body(card).children.length,0);
  const selector=at(card,'select'); selector.value='steps/other'; selector.listeners.change();
  type(card,'Different target.');
  assert.equal(body(card).children.length,0);
 }
 console.log('Decision Review view: all assertions passed');
})().catch(e=>{console.error(e);process.exitCode=1});
