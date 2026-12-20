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
(async()=>{
 let calls=[],resolve;let s={};const root=view.mount([{kind:'step',reference:'steps/test',title:'Test'}],(...args)=>{calls.push(args);return new Promise(r=>resolve=r)},s);
 const [select,textarea,button,status,output]=root.children.slice(2);assert.equal(calls.length,0);assert.equal(select.attributes['aria-label'],'Target to review');assert.equal(textarea.maxLength,2000);select.value='steps/test';textarea.value='Review held-out evidence';
 const pending=button.listeners.click();assert.equal(calls[0][0],'decision_review');assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1])),{reference:'steps/test',next_step:'Review held-out evidence'});
 textarea.value='Changed proposal';textarea.listeners.input();resolve(record);await pending;assert.equal(output.children.length,0);assert.match(status.text,/Proposal changed/);
 const rejected=view.mount([{kind:'step',reference:'steps/test'}],()=>Promise.reject({code:'stale',message:'SECRET/local/path'}));const c=rejected.children.slice(2);c[0].value='steps/test';await c[2].listeners.click();assert.match(c[3].text,/stale/);assert.ok(!c[3].text.includes('SECRET'));
 let live={}, allow=true, checkCount=0; const old=live;
 const opened=view.mount([{kind:'step',reference:'steps/test'}],()=>{checkCount++;return new Promise(r=>resolve=r)},old,()=>live===old&&allow);
 const retired=opened.children.slice(2); retired[0].value='steps/test'; const authPending=retired[2].listeners.click();
 live={}; allow=false; resolve(record); await authPending; assert.equal(old.value,undefined); assert.equal(retired[4].children.length,0);
 await retired[2].listeners.click(); assert.equal(checkCount,1);
 console.log('Decision Review view: all assertions passed');
})().catch(e=>{console.error(e);process.exitCode=1});
