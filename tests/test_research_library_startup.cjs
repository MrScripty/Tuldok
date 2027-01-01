'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

async function verifyLibraryStartup() {
  const script = fs.readFileSync(path.join(__dirname,'../static/project-workspace/library.js'),'utf8');
  function start(kind, search = '?library=1') {
    const listeners = {}, requests = [];
    const window = {
      addEventListener(name, fn) { listeners[name] = fn; },
      TuldokAuth: {
        identity: () => kind ? {kind} : null,
        fetch: url => new Promise(resolve => requests.push({url,resolve}))
      }
    };
    vm.runInNewContext(script,{window,document:{getElementById:()=>null},location:{search},URLSearchParams});
    function label(q='JEPA') {
      const button = {closest:()=>null,classList:{toggle(){}}};
      window.LabLibrary.label(button,q);
      return button.textContent;
    }
    return {listeners,requests,label};
  }

  for (const view of [start(null), start('agent'), start('owner','')]) assert.equal(view.requests.length,0);
  const project = 'a'.repeat(32), revision = 'b'.repeat(40), sha256 = 'c'.repeat(64);
  const request = {run:'8'.repeat(32),inventory:sha256,reference:'benchmarks/test',subject:'arm',revision};
  const receipt = {project,revision,analysisDigest:sha256,step:'steps/prepare',runs:[request],
    sha256:'9'.repeat(64),scriptSha256:'7'.repeat(64)};
  for (const entry of [receipt,null,{...receipt,runs:[]},{...receipt,runs:[request,request]},
      {...receipt,project:'b'.repeat(32)},{...receipt,runs:[{...request,inventory:'a'.repeat(64)}]}]) {
    const view = start('owner');
    const study = {id:'one',title:'Replay',links:{},models:[],project,revision,analysisDigest:sha256,
      inventorySources:[{project,sha256,revisions:[revision]}],preparations:[entry]};
    view.requests[0].resolve({ok:true,json:async()=>({format:'tuldok_research_map_v1',studies:[study]})});
    await new Promise(resolve=>setImmediate(resolve));
    for (const query of ['replayed inputs',request.run,receipt.sha256,receipt.scriptSha256]) {
      assert.equal(view.label(query),entry===receipt
        ? 'Search library · 1 matching study' : 'Research library · check saved map');
    }
  }
  const row = {project,revision,sha256,recipes:2,benchmarks:3,other:0};
  for (const savedResults of [[row],[row,row],[{...row,recipes:-1}],[{...row,revision:'e'.repeat(40)}],
      [{...row,path:'private'}],[{...row,other:true}],null]) {
    const view = start('owner');
    const study = {id:'one',title:'Probe',links:{},models:[],project,revision,savedResults};
    view.requests[0].resolve({ok:true,json:async()=>({format:'tuldok_research_map_v1',studies:[study]})});
    await new Promise(resolve=>setImmediate(resolve));
    for (const query of ['saved results',sha256]) {
      assert.equal(view.label(query),savedResults?.length===1 && savedResults[0]===row
        ? 'Search library · 1 matching study' : 'Research library · check saved map');
    }
  }
  const run = {project,revision,run:'d'.repeat(32),reference:'recipes/probe',subject:''};
  const file = {sha256,copies:2,runs:[run]};
  const inputs = {project,revision,analysisDigest:sha256,files:3,matched:2,ambiguous:0,matches:[file]};
  for (const inputMatches of [inputs,null,{...inputs,matched:0},{...inputs,ambiguous:2},{...inputs,path:'private'},
      {...inputs,matches:[{...file,runs:[run,run]}]},{...inputs,matches:[{...file,runs:[{...run,revision:'e'.repeat(40)}]}]}]) {
    const view = start('owner');
    const study = {id:'one',title:'Probe',links:{},models:[],project,revision,analysisDigest:sha256,inputMatches,
      inventorySources:[{project,revisions:[revision],sha256}],savedResults:[{...row,sha256:'f'.repeat(64)}]};
    view.requests[0].resolve({ok:true,json:async()=>({format:'tuldok_research_map_v1',studies:[study]})});
    await new Promise(resolve=>setImmediate(resolve));
    for (const query of ['saved results','matched inputs',sha256,run.run,run.reference]) {
      assert.equal(view.label(query),inputMatches===inputs
        ? 'Search library · 1 matching study' : 'Research library · check saved map');
    }
  }
  const dataId='2'.repeat(32), fitId='3'.repeat(32);
  const source = {run_id:dataId,reference:'datasets/plumes',subject:'',commit:revision,
    content_sha256:sha256,scratch:false,adopted:false};
  const fit = {...source,run_id:fitId,reference:'recipes/fitted'};
  const edge = {run_id:dataId,reference:source.reference,output:'train'};
  const graph = {format:'tuldok_saved_products_v2',project_id:project,products:[source,fit],
    inputs:{[dataId]:{},[fitId]:{data:edge}}};
  const graphReceipt = {...row,recipes:1,benchmarks:0,other:1};
  for (const g of [graph,null,{...graph,path:'private'},{...graph,project_id:'1'.repeat(32)},
      {...graph,products:[fit]},{...graph,inputs:{...graph.inputs,[dataId]:{cycle:{...edge,run_id:fitId,reference:fit.reference}}}},
      {...graph,inputs:{...graph.inputs,[fitId]:{data:{...edge,run_id:'5'.repeat(32)}}}}]) {
    const view = start('owner');
    const study = {id:'one',title:'New study',links:{},models:[],project,revision,savedResults:[graphReceipt],runGraphs:{[sha256]:g}};
    view.requests[0].resolve({ok:true,json:async()=>({format:'tuldok_research_map_v1',studies:[study]})});
    await new Promise(resolve=>setImmediate(resolve));
    for (const query of ['recorded runs',fitId,source.reference,fit.reference]) {
      assert.equal(view.label(query),g===graph ? 'Search library · 1 matching study' : 'Research library · check saved map');
    }
  }
  // Each inventory is valid alone. Copies must agree on outputs and input roles.
  for (const copy of [graph,{...graph,products:[source,{...fit,content_sha256:'b'.repeat(64)}]},
      {...graph,inputs:{...graph.inputs,[fitId]:{validation:edge}}}]) {
    const view = start('owner');
    const studies = [graph,copy].map((g,i)=>{
      const digest = String(i).repeat(64);
      return {id:'run-'+i,title:'Fit '+i,links:{},models:[],project,revision,
        savedResults:[{...graphReceipt,sha256:digest}],runGraphs:{[digest]:g}};
    });
    view.requests[0].resolve({ok:true,json:async()=>({format:'tuldok_research_map_v1',studies})});
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(view.label(fitId),copy===graph ? 'Search library · 2 matching studies' : 'Research library · check saved map');
  }
  const prior = {...source,reference:'benchmarks/earlier',subject:'left'};
  const later = {...fit,reference:'benchmarks/later',subject:'right'};
  const evaluations = {...graph,products:[prior,later],inputs:{[dataId]:{},[fitId]:{}}};
  const valid = {run:fitId,sha256,sources:[dataId]};
  const cycle = {run:dataId,sha256,sources:[fitId]};
  for (const sourceLinks of [[valid],null,[valid,cycle],[valid,valid],[{...valid,extra:true}],
      [{...valid,sources:[]}],[{...valid,sources:[fitId]}],[{...valid,sources:[dataId,dataId]}],
      [{...valid,sha256:'broken'}],[{...valid,sources:['7'.repeat(32)]}]]) {
    const view = start('owner');
    const study = {id:'panel',title:'Panel',links:{},models:[],project,revision,sourceLinks,
      savedResults:[{...row,recipes:0,benchmarks:2}],runGraphs:{[sha256]:evaluations}};
    view.requests[0].resolve({ok:true,json:async()=>({format:'tuldok_research_map_v1',studies:[study]})});
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(view.label(fitId),sourceLinks?.length===1 && sourceLinks[0]===valid
      ? 'Search library · 1 matching study' : 'Research library · check saved map');
  }
  const {listeners,requests,label} = start('owner');
  assert.deepEqual(requests.map(r=>r.url),['/api/desktop/research-library']);
  const reply = {ok:true,json:async()=>({format:'tuldok_research_map_v1',
    studies:[{id:'exchange',title:'JEPA exchange',links:{},models:[]}]})};
  requests[0].resolve(reply);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(label(),'Search library · 1 matching study');
  const pending = listeners['tuldok-session']({detail:{kind:'owner'}});
  listeners['tuldok-session-ended']();
  requests[1].resolve(reply);
  await pending;
  assert.equal(label(),'Research library');
}
module.exports = {verifyLibraryStartup};
if (require.main === module) verifyLibraryStartup();
