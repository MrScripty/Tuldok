'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
class Node {
 constructor(tag){this.tagName=tag;this.children=[];this.attributes={};this.listeners={};this.textContent='';this.value='';}
 append(...nodes){this.children.push(...nodes)}
 setAttribute(k,v){this.attributes[k]=v}
 addEventListener(k,v){this.listeners[k]=v}
 replaceChildren(...n){this.children=n}
 get text(){return this.textContent+this.children.map(n=>n.text).join(' ')}
}
const context={window:{},document:{createElement:t=>new Node(t)}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/project-workspace/decision-review.js'),'utf8'),context);
const view=context.window.TuldokDecisionReview;
const record={format:'tuldok_decision_review_v1',scientific_verification:false,retained:{state:'recorded',producer:{run:'a'.repeat(32),commit:'b'.repeat(40)},output:{name:'cases',verification:'not-read'}},latest_attempt:{state:'failed',run:'c'.repeat(32),commit:'d'.repeat(40),exit_status:1},relation:'different-attempt',input_check:{state:'not-requested'},proposed_next_step:{state:'authored',text:'<img src=x onerror=alert(1)>'},notice:'Metadata only'};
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
 const currentView=view.mount(choices,async()=>newer,raced).children.slice(2);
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
 console.log('Decision Review view: all assertions passed');
})().catch(e=>{console.error(e);process.exitCode=1});
