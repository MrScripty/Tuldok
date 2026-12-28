'use strict';
// Invoked by the shared project workspace browser harness in a disposable repository.
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');

module.exports = async function study(phase, {
  folder, CPU, api, open, hash, enc, byKey, until, evaluate, centre, press, replace, key, settled,
  shot, done, newestRequest, requestState, stripText
}) {
  // Open the panel containing the requested field, regardless of the order of the editor sections.
  const openPanel = field => press('details:has(' + byKey(field) + ') > summary');
  const choose = async (name,value) => {
    const select = byKey(name);
    await centre(select);
    await until(() => evaluate(`Array.from(document.querySelector(${JSON.stringify(select)}).options).some(option => option.value === ${JSON.stringify(value)})`), name + ' has ' + value);
    assert.ok(await evaluate("(() => { const e=document.querySelector("+JSON.stringify(select)+"); e.value="+JSON.stringify(value)+"; e.dispatchEvent(new Event('change',{bubbles:true})); return e.value==="+JSON.stringify(value)+"; })()"),name+' '+value);
  };

  async function create(kind, name, title, items, description='') {
    const ref=kind+'s/'+name;
    await press(byKey('new-definition'));
    await choose('new:kind',kind);
    await replace(byKey('new:name'),name);
    await replace(byKey('new:title'),title);
    if(description)await replace(byKey('new:description'),description);
    for (const [field,value] of Object.entries(items)) {
      const name='new:'+kind+':'+field;
      if(Array.isArray(value))await choose(name,value[0]); else await replace(byKey(name),value);
    }
    if (phase === 'cuda-author' && kind === 'step' && name === 'fit') {
      const status = () => evaluate("document.querySelector('#aside .author-fields [role=status]')?.innerText || ''");
      await until(async () => (await status()).includes('Reserves the shared GPU'), 'selected CUDA environment');
      await choose('new:step:environment','environments/cpu');
      assert.match(await status(), /CUDA is hidden/);
      await choose('new:step:environment','environments/cuda');
      assert.match(await status(), /Reserves the shared GPU/);
      await openPanel('new:properties');
      await replace(byKey('new:step:seconds'), '0');
      await press('#aside .author-fields details button');
      assert.match(await evaluate("document.querySelector('#aside .author-fields [role=alert]').innerText"), /seconds/);
      await replace(byKey('new:step:seconds'), '45');
      await press('#aside .author-fields details button');
      const text = await evaluate("document.querySelector('[data-key=\"new:properties\"]').value");
      assert.deepEqual(JSON.parse(text).run.resources, {gpu:true, wall_hours:45/3600, disk_gb:2});
      await replace(byKey('new:properties'), '');
      await shot('cuda-step');
    }
    if(kind==='benchmark'||kind==='environment')await shot(kind+'-creation');
    await press('[data-key^="new:"][data-key$=":create"]');
    await until(async()=>{const message=await evaluate("document.querySelector('#aside .refusal')?.innerText"); if(message) throw Error(message); return (await evaluate("location.hash")).includes('edit');},ref,120);
    await settled(ref);
    assert.equal((await api('definition',{reference:ref})).title,title);
    done('Created '+ref+' in the workspace');
    await hash('overview');
  }

  if (phase === 'cuda-author') {
    // Authoring only. Never connect an interpreter, submit a build or inspect a physical device.
    await open('overview');
    await create('environment','cpu','Standard library',{packages:'stdlib'});
    await create('environment','cuda','Fixture CUDA',{device:['cuda'], packages:'torch==2.5.1'});
    await create('step','fit','Bounded fit',{environment:['environments/cuda'], disk:'2',
      command:'python\nfit.py\n{output}', sources:'fit.py', output:'metrics.json'});
    await create('recipe','train','CUDA training',{environment:['environments/cuda'],
      command:'python\nfit.py\n{output}', sources:'fit.py', output:'weights.safetensors'});
    await create('environment','jax','JAX CUDA',{device:['cuda'], packages:'jax==0.12.2\njaxlib==0.12.2'});
    await create('step','jax-fit','JAX fit',{environment:['environments/jax'],
      command:'python\nfit.py\n{output}', sources:'fit.py', output:'metrics.json'});
    await press(byKey('save:save'));
    await until(async()=>!(await api('status')).unsaved.length,'Save CUDA definitions');
    const read = ref => JSON.parse(fs.readFileSync(path.join(folder, ref + '.json'), 'utf8'));
    assert.deepEqual(read('steps/fit').run.resources, {gpu:true, wall_hours:45/3600, disk_gb:2});
    assert.deepEqual(read('recipes/train').run.resources, {gpu:true, wall_hours:60/3600});
    assert.deepEqual(read('environments/jax').packages, {jax:'0.12.2', jaxlib:'0.12.2'});
    assert.deepEqual(read('steps/jax-fit').run.resources, {gpu:true, wall_hours:60/3600});
    assert.equal((await api('runs')).runs.length,0);
    done('Saved GPU scheduling and explicit and default limits without starting work');
    return;
  }
  if (phase === 'author') {
    await open('overview');
    await shot('overview');
    const rights='Authored for this example and available under the repository license.';
    await create('environment','cpu','NumPy on CPU',{packages:'numpy==2.3.5'});
    for(const source of ['training','evaluation']) await create('dataset',source,source==='training'?'Training requests':'Evaluation requests',{source,rights,lines:['line']});
    await create('annotation','review','Review training examples',{dataset:['datasets/training']});
    await create('step','check-model','Test class probabilities',{dataset:['datasets/training'],
      command:'python\ncheck_model.py\n{inputs.data}\n{output}',sources:'check_model.py\nclassify.py',output:'checks.json'});
    await create('model','naive-bayes','Multinomial Naive Bayes',{entry:'classify.py'});
    await create('recipe','laplace','Laplace smoothing',{model:['models/naive-bayes'],settings:'smoothing=1',dataset:['datasets/training'],command:'python\nclassify.py\nfit\n--data\n{inputs.data}\n--out\n{output}\n--settings\n{settings}',sources:'classify.py',output:'model.json'},'Learn a token distribution per intent using add-one smoothing.');
    await create('benchmark','routing','Held-out message routing',{argument:'{recipe}/model.json',metric:'log_loss',count:'9',absolute:'1e-12',relative:'1e-9',target:'1',dataset:['datasets/evaluation'],command:'python\nclassify.py\nevaluate\n--data\n{inputs.data}\n--out\n{output}\n--model\n{subject}\n--subject\n{subject.name}\n--benchmark\nrouting',sources:'classify.py',output:'values.json'},'Can a classifier assign the correct intent more than exp(-1) probability on every evaluation message?');
    await create('chart','loss','Log loss by model',{metric:['log_loss'],statistic:['mean']});
    await create('chart','loss-table','Worst log loss',{metric:['log_loss'],statistic:['max'],form:['comparison']});
    await shot('created');
    if((await api('status')).unsaved.length) {
      await press(byKey('save:save'));
      await until(async()=>!(await api('status')).unsaved.length,'Save project');
    }
    done('Saved all project definitions');
    return;
  }
  if (phase === 'cuda-scratch' || phase === 'cuda-replay') {
    const scratch = phase === 'cuda-scratch', ref = 'environments/cuda', target = 'steps/fit';
    assert.equal(process.env.CUDA_VISIBLE_DEVICES, 'fixture-only');
    assert.equal(path.basename(CPU), 'fixture-interpreter');
    if (scratch) {
      await open('train/env:' + enc(ref));
      await replace(byKey('envconnect:' + ref + ':field:interpreter'), CPU);
      await press(byKey('envconnect:' + ref + ':connect'));
      await until(async () => (await api('environment', {reference:ref})).state === 'ready', 'fixture connection');
    }
    await open('overview');
    await choose('study:target', target);
    await press(byKey('study:plan'));
    if (scratch) await press(byKey('request:plan:' + target + ':scratch'));
    else await press(byKey('plan-compare-recovery'));
    const submit = byKey('request:plan:' + (scratch ? '' : 'recover:') + target + ':request');
    await settled('plan');
    const plan = await until(() => evaluate(`document.querySelector(${JSON.stringify(submit)})?.closest('.plan-view')?.innerText`), 'approval form');
    assert.match(plan, /GPU/);
    assert.match(plan, /3000 MiB/);
    assert.match(plan, /6000 MiB/);
    assert.match(plan, /45 s/);
    assert.match(plan, /torch==2.5.1/);
    await shot(phase);
    const previous = await newestRequest();
    await press(submit);
    const request = await until(async () => {
      const current = await newestRequest();
      return current && current.id !== previous?.id ? current : null;
    }, 'new request');
    await until(async () => ['succeeded','failed','cancelled'].includes(await requestState(request.id)), 'fixture run');
    const end = await api('build_request', {request:request.id});
    assert.equal(end.state, 'succeeded', JSON.stringify(end));
    assert.equal(end.runs.length, 1);
    const row = await api('run', {run:end.runs[0].id});
    assert.equal(row.scratch, scratch);
    assert.equal(row.environment.found.cuda.device, 'Fixture GPU');
    assert.equal(row.gpu_report.peak_compute_bytes, 512 * 1048576);
    assert.equal(row.gpu_report.stop, null);
    await until(async () => (await stripText()).trim().startsWith('Idle'), 'fixture worker idle');
    await hash('train/' + enc('run:' + row.id));
    await until(() => evaluate("document.querySelector('#aside').innerText.includes('Peak compute memory 512 MiB')"), 'GPU readings');
    assert.match(await evaluate("document.querySelector('#aside').innerText"), /Peak device utilization 41%/);
    assert.equal(row.work_report.window.units, 8);
    const details = await evaluate("document.querySelector('#aside').innerText");
    assert.match(details, /No metrics, histograms or samples to display/);
    assert.match(details, /8 images over 1 step · [\d.]+ images\/s/);
    assert.match(details, /8 h estimate · \d+ images/);
    assert.match(details, /validation every 1 step · 1 observed in [\d.]+ s · Retained 0 B/);
    assert.match(details, /in whole scheduled steps/);
    assert.match(details, /Training estimate · 27021597764222979 FLOPs · fixture-v1/);
    assert.match(details, /9007199254740993 FLOPs\/update · Includes 2 warmup updates/);
    assert.match(details, /cuda:0 · 452.0 MB observed/);
    assert.match(details, /Peak allocated 480.0 MB/);
    assert.equal(await evaluate("document.querySelectorAll('#aside .memory-reading meter').length"), 6);
    await choose('memory-phase', '1');
    const observed = await evaluate("document.querySelector('#aside .memory-reading').innerText");
    assert.match(observed, /1 tensor skipped/);
    assert.match(observed, /cuda:0 · 516.0 MB observed/);
    assert.match(observed, /allocator readings unavailable/);
    assert.doesNotMatch(observed, /480.0 MB/);
    await evaluate("document.querySelector('#aside .memory-reading').scrollIntoView({block:'center'})");
    assert.ok(await evaluate("Array.from(document.querySelectorAll('#aside .memory-reading .tv-wrap')).every(e => e.scrollWidth <= e.clientWidth)"));
    await shot(phase + '-storage');
    assert.equal(fs.readFileSync(path.join(row.product.directory, 'metrics.json'), 'utf8'), '{"loss":0.125}');
    done('Verified ' + phase + ' approval, runtime evidence and exact fixture result');
    return;
  }
  assert.ok(['cancel', 'debug', 'branch', 'publish', 'peer'].includes(phase));
  await open('overview');
  if (phase === 'peer') {
    const before = await api('assess',{benchmark:'routing'});
    assert.equal(before.reproduction,'pending');
    assert.equal((await api('runs')).runs.length,0);
    assert.ok((await api('results',{benchmark:'routing'})).rows.every(r=>r.origin==='file'));
    await hash('benchmarks');
    await until(()=>evaluate("document.querySelector('#main').innerText.includes('delivery case')"),'committed finding');
    await until(() => evaluate("document.querySelectorAll('.bench-chart').length === 2"), 'both saved charts');
    await shot('finding-before-running');
    await press('.bench-chart .hit[data-id="recipes/laplace"]');
    await until(() => evaluate(`!!document.querySelector('${byKey('cases:plan')}')`), 'offer a committed rebuild');
    assert.match(await evaluate("document.querySelector('.case-inspection').innerText"), /No current measurement from committed code/);
    await shot('pending-cases');
  }
  const ref='environments/cpu';
  if ((await api('environment',{reference:ref})).state!=='ready') {
    await hash('train/env:'+enc(ref));
    await replace(byKey('envconnect:'+ref+':field:interpreter'),CPU);
    await press(byKey('envconnect:'+ref+':connect'));
    await until(async()=>(await api('environment',{reference:ref})).state==='ready','connected');
    done('Connected the CPU interpreter');
  }
  const build = async (target, count) => {
    if (target === '*') {
      await hash('train');
      await press(byKey('train:every:plan'));
    } else {
      await hash('overview');
      await choose('study:target', target);
      await press(byKey('study:plan'));
    }
    const submit = byKey('request:plan:'+target+':request');
    // A route change can still be queued when the previous page reports idle.
    const plan = await until(() => evaluate(`document.querySelector(${JSON.stringify(submit)})?.closest('.plan-view')?.innerText`),
      'rendered plan for '+target);
    assert.match(plan, /Product disk has/);
    assert.match(plan, /numpy==2.3.5/);
    await shot('cpu-plan');
    const previous=await newestRequest();
    await press(submit);
    const request=await until(async()=>{const current=await newestRequest();return current&&current.id!==previous?.id?current:null;},'Requested work');
    if (phase === 'cancel') {
      const run = await until(async() => (await api('build_request',{request:request.id})).runs
        .find(r => r.reference===target && r.state==='running'), 'test running');
      await press(byKey('open-run:'+run.id));
      await until(() => evaluate("document.querySelector('#aside').innerText.includes('free on the product disk') && !!document.querySelector('#aside [role=progressbar]')"), 'live progress and disk');
      await shot('live-check');
      await press(byKey('open-request:'+request.id));
      const stop = 'request:'+request.id+':cancel';
      await press(byKey(stop)); await press(byKey(stop+':confirm'));
    }
    await until(async()=>['succeeded','failed','cancelled'].includes(await requestState(request.id)),'training and evaluation',600,250);
    const end=await api('build_request',{request:request.id});
    if (phase==='cancel' || phase==='debug') {
      assert.equal(end.state, phase==='cancel'?'cancelled':'failed',JSON.stringify(end));
      assert.equal(end.runs.length,count);
      assert.equal((await api('products',{reference:target})).products.length,0);
      if(phase==='debug') {
        await press(byKey('open-run:'+end.runs.at(-1).id));
        await until(() => evaluate("document.querySelector('#aside [data-log=stderr]')?.innerText.includes('AssertionError')"),'failing assertion');
        await shot('assertion');
        await press(byKey('open-request:'+request.id));
      }
      await press(byKey('replan:'+request.id));
      await until(() => evaluate("document.querySelector('#aside').innerText.includes('1 step to build')"),'training import reused');
      done('Inspected '+end.state+' test and reviewed recovery plan');
      return;
    }
    assert.equal(end.state,'succeeded',JSON.stringify(end));
    assert.equal(end.runs.length, count);
    done('Built '+end.runs.length+' jobs');
    await until(async()=>(await stripText()).trim().startsWith('Idle'),'idle');
  };
  if (phase === 'cancel' || phase === 'debug') return build('steps/check-model',phase==='cancel'?2:1);
  if (phase === 'branch') {
    await build('steps/check-model', 1);
    const tests = (await api('products', {reference:'steps/check-model'})).products;
    const report = JSON.parse(fs.readFileSync(path.join(tests[0].directory,'checks.json')));
    assert.equal(report.examples, 18);
    assert.equal(report.classes, 3);
    assert.equal((await api('runs')).runs.some(r => r.reference.startsWith('recipes/')), false);
    done('Tested the imported training data and conditional probabilities before training');
  }
  await build('*', {branch:3,publish:3,peer:8}[phase]);
  if (phase !== 'branch') {
    const [curated] = (await api('products',{reference:'datasets/reviewed'})).products;
    const record = JSON.parse(fs.readFileSync(path.join(curated.directory,'records.jsonl')));
    const annotation = JSON.parse(fs.readFileSync(path.join(folder,'annotations','review.jsonl')));
    assert.equal(record.id,annotation.record);
    assert.equal(record.split,'reviewed');
    done('Reconstructed the curated record from its committed annotation');
  }

  if (phase === 'branch') {
    const saved = async()=>{await press(byKey('save:save')); await settled('saved');};
    await hash('benchmarks');
    await until(()=>evaluate("!!document.querySelector('.assessment')"),'assessment');
    await shot('before-branch');
    const report=await api('assess',{benchmark:'routing'});
    assert.equal(report.objectives[0].passed,8);
    await hash('annotate');
    await press(byKey('ann:decide-accepted'));
    await replace(byKey('ann:note'),'The first column is a training label. Only the request text is a feature.');
    await shot('review');
    await press(byKey('annotate:form:keep')); await settled('annotated');
    await saved();
    assert.ok(fs.existsSync(path.join(folder,'annotations','review.jsonl')));
    done('Reviewed and saved one training record');
    await hash('overview');
    await create('dataset','reviewed','Reviewed requests',{mode:['freeze'],dataset:['datasets/training'],
      annotation:['annotations/review'],split:'reviewed'});
    await saved();
    const parent='recipes/laplace', child='recipes/light-smoothing';
    await hash('map/'+enc(parent));
    await press(byKey('modelact:'+parent+':branch'));
    await replace(byKey('branch:'+parent+':field:title'),'Light smoothing');
    await press(byKey('branch:'+parent+':change-training-policy'));
    await replace(byKey('branch:'+parent+':field:description'),'Test whether reducing the added token count from one to a tenth lowers mean log loss.');
    await press(byKey('branch:'+parent+':create'));
    await replace(byKey('editor:'+child+':setting-smoothing'),'0.1'); await key('Tab','Tab',9);
    await shot('branch');
    await press(byKey('draft:'+child+':keep'));await settled('kept');
    await press(byKey('model:'+child+':save'));await settled('saved branch');
    assert.equal((await api('definition',{reference:child})).document.run.settings.smoothing,0.1);
    await hash('overview');
    await press(byKey('open-edit:benchmarks/routing'));
    await openPanel('subject:benchmarks/routing:recipe');
    await choose('subject:benchmarks/routing:recipe',child);
    await shot('add-subject');
    await press(byKey('subject:benchmarks/routing:add'));
    await until(()=>evaluate("document.querySelector('#aside textarea.code')?.value.includes('light-smoothing')"),'add subject');
    await press(byKey('edit:benchmarks/routing:keep'));await settled('kept benchmark');
    await saved();
    done('Saved the branch and added to benchmark');
    return;
  }
  await hash('benchmarks');
  await until(()=>evaluate("!!document.querySelector('.assessment')"),'assessment');
  await choose('stat','mean');
  await settled('means');
  await press('.bench-chart .hit[data-id="recipes/light-smoothing"]');
  await until(() => evaluate("!!document.querySelector('.trace-scroll')"),'misclassified case');
  const trace = await evaluate("document.querySelector('.trace-detail').innerText");
  assert.match(trace,/messages.txt__6/);
  assert.match(trace,/delivery\s+access\s+7.45/);
  await press('.trace-source summary');
  const lineage = await evaluate("document.querySelector('.trace-source').innerText");
  for (const item of ['classify.py','datasets/training','datasets/evaluation','"smoothing":0.1']) assert.ok(lineage.includes(item),lineage);
  await shot('delivery-mistake');
  done('Traced the worst plotted loss to the delivery message, predicted access, smoothing and both input splits');
  if (phase === 'publish') {
    const metrics=await api('intervals',{benchmark:'routing'});
    assert.equal(metrics.intervals.length,2);
    const rows=(await api('results',{benchmark:'routing'})).rows;
    assert.ok(rows.every(r=>r.count===9));
    assert.equal(rows.length,2);
    const publish = 'publish:routing:summary';
    await press(byKey(publish)); await press(byKey(publish+':confirm'));
    await until(()=>fs.existsSync(path.join(folder,'results','routing.csv')),'published');
    await settled('published');
    assert.equal((await api('assess',{benchmark:'routing'})).reproduction,'unavailable');
    await hash('map');
    await shot('map');
    await hash('analysis');
    await shot('analysis');
    await hash('overview');
    const editor = 'benchmarks/routing';
    await press(byKey('open-edit:'+editor));
    await openPanel('finding:'+editor+':text');
    const note = 'Can the model keep log loss at or below 1 on all nine messages? Laplace smoothing met this target on eight. Both models routed delivery message 6 to account access. Reducing smoothing from 1 to 0.1 lowered the median loss from 0.288 to 0.012 but raised the mean from 0.500 to 0.897. The failed delivery case became more costly. These nine authored messages support an exploratory comparison only.';
    await replace(byKey('finding:'+editor+':text'),note);
    await press(byKey('finding:'+editor+':apply'));
    await until(()=>evaluate("document.querySelector('#aside textarea.code')?.value.includes('delivery case')"),'finding');
    await press(byKey('edit:'+editor+':keep')); await settled('kept finding');
    await press(byKey('save:save')); await settled('saved finding');
    assert.equal((await api('plan',{every:true,targets:[]})).counts.build,0);
    return;
  }
  const result=await api('assess',{benchmark:'routing'});
  assert.equal(result.reproduction,'matched');
  assert.equal(result.metrics[0].comparisons,12);
  assert.equal(result.objectives[0].passed,8);
  assert.equal((await api('plan',{every:true,targets:[]})).counts.build,0);
  await until(()=>evaluate("document.querySelector('#main').innerText.includes('Local measurements match the published statistics')"),'matched report');
  await shot('matched-peer');
  await hash('annotate');
  await until(()=>evaluate("document.querySelector('#main').innerText.includes('1 of 18')"),'reviewed record');
  await shot('reviewed-peer');
  done('Verified second installation with no existing runs. Matched both subjects and the saved review.');

};
