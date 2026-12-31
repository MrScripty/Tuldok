'use strict';
// A response to an earlier opening of the same drawer must never replace a fresh form.
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('an earlier definitions failure cannot replace a reopened chart form', async () => {
  const requests = [];
  const window = {
    TuldokProject: {read: () => new Promise((resolve, reject) => requests.push({resolve, reject}))},
    LabCharts: {h() {}}, LabActions: {refusal: e => e.message},
    LabScreens: {parts: {turn: aside => ++aside._turn}}
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/author.js'), 'utf8'), {window});
  const aside = {_turn: 0, replaceChildren(node) { this.display = node; }};
  const open = () => window.LabAuthor.create(aside, {}, {summary: {project_id: 'current'}}, () => {});
  open();
  aside._for = null;
  open();
  requests[1].reject(Error('new request'));
  await Promise.resolve();
  assert.equal(aside.display, 'new request');
  requests[0].reject(Error('old request'));
  await Promise.resolve();
  assert.equal(aside.display, 'new request');
});

function variant(globals = {}) {
  const window = {LabCharts: {}, TuldokProject: {}, LabActions: {}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/author.js'), 'utf8'),
    {window, structuredClone, ...globals});
  return window.LabAuthor;
}

test('editing a recipe keeps exact numeric settings in the same parser as study controls', () => {
  const {parseDefinition, numeric, numberText} = variant();
  const doc = parseDefinition('{"seed":9007199254740993,"schedule":[-0,1.00,0.123456789123456789],"rate":0}');
  assert.equal(numberText(doc.seed), '9007199254740993');
  doc.seed = numeric('9007199254740995', 'seed');
  doc.rate = numeric('.5', 'rate');
  assert.equal(JSON.stringify(doc), '{"seed":9007199254740995,"schedule":[-0,1.00,0.123456789123456789],"rate":0.5}');
});

test('branch retains execution and replay rules but starts with no published claims', () => {
  const {branchValues, branchDocument} = variant();
  const parent = {kind: 'benchmark', title: 'A', evidence: {}, card: 'notes/a', description: 'prior',
    run: {command: ['python', 'check', '', ' x '], resources: {cpu_threads: 1}, inputs: {data: 'datasets/train'}},
    cases: {count: 2, split: 'test'}, subjects: [{name: 'one', recipe: 'recipes/one'}, {name: 'control'}],
    metrics: [{id: 'loss', title: 'Loss', better: 'lower', units: 'ratio'}],
    assessment: {tolerances: {loss: {observations: 2, absolute: 0, relative: 0.1}},
      objectives: [{title: 'Match', subject: 'one', baseline: 'control', metric: 'loss', at_most: 1}]}};
  const before = structuredClone(parent);
  const draft = branchValues(parent);
  draft.question = 'Will this help?';
  draft.subjects[0].recipe = 'recipes/other';
  draft.metrics.push({id: 'runtime', title: 'Runtime', better: 'lower', absolute: '', relative: ''});
  const doc = JSON.parse(JSON.stringify(branchDocument(draft, 'benchmarks/a')));
  assert.deepEqual(doc.run, parent.run);
  assert.deepEqual(doc.assessment, parent.assessment);
  assert.deepEqual(doc.cases, parent.cases);
  assert.equal(doc.subjects[0].recipe, 'recipes/other');
  assert.deepEqual(doc.subjects[1], {name: 'control'});
  assert.equal(doc.description, 'Derived from benchmarks/a.\nWill this help?');
  assert.ok(!doc.card && !doc.evidence);
  draft.metrics[1].absolute = '0';
  assert.throws(() => branchDocument(draft, 'benchmarks/a'), /relative tolerance/);
  assert.deepEqual(parent, before);
});

test('an ID or title wins over mentions in the findings of earlier work', () => {
  const window = {LabCharts: {}, TuldokProject: {}, LabTree: {}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/screens.js'), 'utf8'), {window});
  const search = window.LabScreens.parts.studyMatches;
  const studies = [
    {reference: 'benchmarks/original', title: 'Original', description: 'Compare short-run on a held-out split.'},
    {reference: 'benchmarks/short-run-v2', title: 'Short-run follow-up'},
    {reference: 'benchmarks/short-run', title: 'Held-out split'}
  ];
  assert.equal(search(studies, 'short-run')[0], studies[2]);
  assert.deepEqual(search(studies, 'HELD-out split'), [studies[2], studies[0]]);
  assert.deepEqual(search(studies, ''), studies);
  assert.equal(search(studies, 'absent').length, 0);
});

function workspaceParts() {
  const window = {LabCharts: {}, TuldokProject: {}, LabTree: {}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/screens.js'), 'utf8'), {window});
  return window.LabScreens.parts;
}

test('receipt summaries share the study labels and leave absent comparisons out', () => {
  const {summaryLabel} = workspaceParts();
  for (const [reproduction, label] of Object.entries({
    matched: 'Registered statistics match', different: 'Registered statistics differ',
    pending: 'Git summary comparison pending', unavailable: 'Git summary comparison unavailable'
  })) assert.equal(summaryLabel({reproduction}), label);
  assert.equal(summaryLabel({reproduction:'undeclared'}), undefined);
  assert.equal(summaryLabel(undefined), undefined);
});

test('a file difference alone cannot decide agreement or a scientific target', () => {
  const {studyEvidence} = workspaceParts();
  const counts = {subjects_with_values: 3, differs_from_file: true};
  assert.match(studyEvidence(counts, true), /Assessment outcomes not checked here. Open the study to inspect them/);
  assert.doesNotMatch(studyEvidence(counts, false), /match|registered/);
  const checked = status => studyEvidence(counts, true, {reproduction:status,objectives:[]});
  assert.match(checked('matched'), /Registered statistics match.*Unsaved local summary/i);
  assert.match(studyEvidence(counts, true, {reproduction:'matched',
    objectives:[{status:'missed'}, {status:'met'}, {status:'incomplete'}, {status:'incomplete'}]}),
    /statistics match · 1 objective missed · 2 objectives incomplete/);
  assert.match(checked('different'), /statistics differ/);
  assert.match(checked('unavailable'), /Git summary comparison unavailable.*Unsaved local summary/);
  assert.doesNotMatch(checked('pending'), /match|passed/);
  assert.match(studyEvidence({rows_file:4}, true), /^Shared summary · Assessment outcomes not checked here/);
  assert.equal(studyEvidence({rows_file:4}, false), 'Shared summary');
});

test('tensor storage shows category coverage separately from allocator peaks', () => {
  const {memoryReading} = workspaceParts();
  const seen = memoryReading('cpu', {tensor_bytes:80, weights_bytes:60, gradients_bytes:0, temporary_bytes:20});
  assert.equal(seen.rows[0].share, 0.75);
  assert.equal(seen.rows[2].amount, '0 B');
  assert.equal(seen.rows[5].amount, 'Unreported');
  assert.equal(seen.rows[5].share, null);
  assert.equal(seen.allocator, null);
  const empty = memoryReading('cuda:0', {tensor_bytes:0, inputs_bytes:0});
  assert.match(empty.allocator, /unavailable/);
  assert.equal(empty.rows[4].share, null);
  const stats = {allocated_bytes:60, reserved_bytes:100, peak_allocated_bytes:90, peak_reserved_bytes:110};
  assert.match(memoryReading('cuda:0', {tensor_bytes:60, allocator:stats}).allocator, /Peak allocated 90 B/);
});

test('a selected checkpoint alone cannot imply confirmation and missing times stay unknown', () => {
  const {restorationReading} = workspaceParts();
  const choice = {run:'abc', step:8, identity:'1234'};
  assert.match(restorationReading(choice), /No verification result/);
  const shown = restorationReading(choice, {status:'confirmed', last_logged_step:10,
    logged_step_gap:2, staging_seconds:0, restore_seconds:0.01234, verification_seconds:null});
  assert.match(shown, /Parent run abc · Step 8/);
  assert.match(shown, /Trainer confirmed restoration/);
  assert.match(shown, /Logged step gap 2/);
  assert.match(shown, /Staging 0 s · Trainer-reported restore 0.01234 s · Post-run verification unknown/);
  assert.doesNotMatch(shown, /First log seen|First metric/);
  const logged = restorationReading(choice, {status:'confirmed',
    first_logged_after_checkpoint:{step:9,log_seconds:0.01}, first_logged_after_parent:null,
    first_after_checkpoint:{step:15, seconds:3.24}});
  assert.match(logged, /First metric past checkpoint · step 9 at 0.01 s on trainer log clock/);
  assert.match(logged, /First metric past parent · unknown/);
  assert.match(logged, /First log seen past checkpoint · step 15 at 3.24 s from staging/);
  const timed = restorationReading(choice, {status:'confirmed', first_after_checkpoint:{step:9, seconds:3.24},
    first_after_parent:null});
  assert.match(timed, /First log seen past checkpoint · step 9 at 3.24 s from staging/);
  assert.match(timed, /First log seen past parent · unknown/);
  for (const status of ['unconfirmed', 'not-staged', 'damaged']) {
    const rejected = restorationReading(choice, {status});
    assert.match(rejected, /earlier verified attempt/);
    assert.doesNotMatch(rejected, /Trainer confirmed restoration/);
    assert.match(rejected, /Logged step gap unknown/);
  }
});

test('work readings label measured phases and distinguish the projected work', () => {
  const {workReading} = workspaceParts();
  const window = {workload:'tiny', timing:'host', steps:2, units:8, unit:'images',
    data_wait_ns:2e8, compute_ns:7e8, elapsed_ns:1e9};
  const shown = workReading({status:'measured', window, device:'cpu', outside_ns:1e9,
    units_per_second:8, overnight_units:230392});
  assert.match(shown, /8 images over 2 steps · 8 images\/s/);
  assert.match(shown, /Input wait 0.2 s · Compute 0.7 s · Between steps 0.1 s/);
  assert.match(shown, /8 h estimate · 230392 images.*1 s outside/);
  window.phases = {validation:{every:2, count:1, elapsed_ns:9e7, retained_bytes:0},
    snapshot:{every:4, count:0, elapsed_ns:0, retained_bytes:null}};
  const scheduled = workReading({status:'measured', window, device:'cpu', outside_ns:1e9,
    units_per_second:8, overnight_units:null});
  assert.match(scheduled, /Other gaps 0.01 s/);
  assert.match(scheduled, /validation every 2 steps · 1 observed in 0.09 s · Retained 0 B/);
  assert.match(scheduled, /snapshot every 4 steps · Extend the pilot/);
  assert.match(scheduled, /8 h estimate · unavailable/);
  window.training = {variant:'small', convention:'dense-v1', flops_per_step:'9007199254740993',
    total_flops:'27021597764222979', warmup_steps:1};
  const cost = workReading({status:'measured', window, device:'cpu', outside_ns:1e9,
    units_per_second:8, overnight_units:null});
  assert.match(cost, /Training estimate · 27021597764222979 FLOPs · dense-v1/);
  assert.match(cost, /small · 9007199254740993 FLOPs\/update · Includes 1 warmup update\n/);
  assert.match(workReading({status:'unsynchronized'}), /unavailable.*synchronization/);
  assert.match(workReading({status:'invalid'}), /unavailable/);
});

test('GPU readings distinguish missing peaks from zero usage', () => {
  const {gpuReading} = workspaceParts();
  const report = {policy:{reserve_mib:3000, limit_mib:6000}, samples:0, min_free_bytes:8192 * 1048576};
  const short = gpuReading(report);
  assert.match(short, /reserve 3000 MiB.*limit 6000 MiB/);
  assert.match(short, /Minimum free 8192 MiB/);
  assert.match(short, /0 samples.*compute memory unavailable.*utilization unavailable/);
  const measured = gpuReading({...report, samples:1, peak_compute_bytes:512 * 1048576, peak_utilization_pct:0});
  assert.match(measured, /1 sample during.*512 MiB.*utilization 0%/);
  assert.doesNotMatch(measured, /Background limit/);
  const shared = gpuReading({...report, policy:{...report.policy, background_mib:128},
    peak_background_bytes:61 * 1048576});
  assert.match(shared, /Background limit 128 MiB.*Peak background memory 61 MiB/);
});

test('only a structured event can supply a progress fraction', () => {
  const {progressReading} = workspaceParts();
  const logs = {stdout:{size:0}, stderr:{size:763, text:'private output'}};
  assert.match(progressReading(logs).activity, /763 B.*Standard error/);
  assert.doesNotMatch(progressReading(logs).activity, /private|%/);
  assert.ok(!progressReading(logs).event);
  const event = {stage:'checking', completed:1, total:2, metrics:{}};
  assert.equal(progressReading({...logs,event}).event,event);
  assert.match(progressReading({}).activity,/Waiting/);
  assert.equal(progressReading({run:{waiting_for_gpu:true}}).activity, 'Waiting for the GPU');
  assert.match(progressReading(null).activity,/unavailable/);
});

test('a capture never falls back to the CPU-only draft contract', async () => {
  const window = {TuldokAuth: {fetch(url) {
    assert.ok(url.endsWith('/capabilities'));
    return {ok: true, json: () => ({
      operations: [{id: 'project.draft_script', contracts: [{version: 1, sha256: 'sha'}]}]})};
  }}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/adapter.js'), 'utf8'), {window});
  await assert.rejects(window.TuldokProject.call('draft_script', {preview: '{}'}), /draft_script version 2/);
  await assert.rejects(window.TuldokProject.call('draft_script', {device: 'cuda'}), /draft_script version 2/);
});

test('regression ordering cannot silently fall back to a legacy case page', async () => {
  const window = {TuldokAuth: {fetch(url) {
    assert.ok(url.endsWith('/capabilities'));
    return {ok: true, json: () => ({
      operations: [{id: 'project.inspect_cases', contracts: [{version: 1, sha256: 'sha'}]}]})};
  }}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/adapter.js'), 'utf8'), {window});
  await assert.rejects(window.TuldokProject.read('inspect_cases', {baseline:'zero', rank:'regression'}),
    /inspect_cases version 2.*score order/);
});

test('ranking uses either supported contract and only sends additional metrics over v3', async () => {
  for (const version of [2, 3]) {
    const sent = [];
    const window = {TuldokAuth: {fetch(url, options) {
      if (url.endsWith('/capabilities')) return {ok: true, json: () => ({
        operations: [{id: 'project.inspect_cases', contracts: [{version, sha256: 'sha'}]}]})};
      sent.push(options.headers['Tuldok-Operation-Contract']);
      return {ok: true, json: () => ({rows: []})};
    }}};
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/adapter.js'), 'utf8'), {window});
    const inspect = extra => window.TuldokProject.read('inspect_cases', {baseline:'zero', rank:'regression', ...extra});
    await inspect({});
    const more = inspect({also_metrics:['seconds'], limit:1});
    if (version === 2) await assert.rejects(more, /version 3/);
    else await more;
    assert.deepEqual(sent, Array(version - 1).fill('project.inspect_cases/' + version + '/sha'));
  }
});

test('only concurrent inspections share work and invalidation isolates a new request', async () => {
  const pending = [];
  let manifests = 0;
  const window = {TuldokAuth: {fetch(url) {
    if (url.endsWith('/capabilities')) manifests++;
    if (url.endsWith('/capabilities')) return {ok: true, json: () => ({
      operations: [{id: 'project.inspect_cases', contracts: [{version: 1, sha256: 'sha'}]}]})};
    return new Promise(resolve => pending.push(value => resolve({ok: true, json: () => value})));
  }}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/project-workspace/adapter.js'), 'utf8'), {window});
  const project = window.TuldokProject;
  const inspect = () => project.read('inspect_cases', {subject:'first'});
  const first = inspect();
  assert.equal(inspect(), first);
  project.forgetBut(project.WATCHED);
  const next = inspect();
  assert.notEqual(first, next);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(manifests, 1);
  pending.shift()('original');
  assert.equal(await first, 'original');
  assert.equal(inspect(), next);
  pending.shift()('changed');
  assert.equal(await next, 'changed');
  assert.equal(project.peek('inspect_cases', {subject:'first'}), undefined);
  const fresh = inspect();
  assert.notEqual(fresh, next);
  await new Promise(resolve => setImmediate(resolve));
  pending.shift()('rechecked');
  assert.equal(await fresh, 'rechecked');
});

test('a copy distinguishes missing, empty and multiline subject arguments', () => {
  const {branchValues, branchDocument} = variant();
  const subjects = [{name:'missing'}, {name:'empty', argument:''}, {name:'lines', argument:' x\r\ny\nz\r '}];
  const v = branchValues({title:'Input check', run:{command:['python', 'a\nb', '']}, subjects, metrics:[]});
  v.question = 'One change';
  const doc = JSON.parse(JSON.stringify(branchDocument(v, 'benchmarks/check')));
  assert.deepEqual(doc.subjects, subjects);
  assert.deepEqual(doc.run.command, ['python', 'a\nb', '']);
  assert.equal(Object.hasOwn(doc, 'cases'), false);
  v.subjects[0].whenBlank = 'empty';
  v.subjects[1].whenBlank = 'name';
  v.command = JSON.stringify(['python', 'a\nb', '', 'copy']);
  const edited = JSON.parse(JSON.stringify(branchDocument(v, 'benchmarks/check')));
  assert.deepEqual(edited.subjects, [{name:'missing', argument:''}, {name:'empty'}, subjects[2]]);
  assert.deepEqual(edited.run.command, ['python', 'a\nb', '', 'copy']);
  v.command = '["python", 2]';
  assert.throws(() => branchDocument(v, 'benchmarks/check'), /array of strings/);
});

test('browsers without lossless numeric parsing refuse a numeric study before Keep', () => {
  const {parseDefinition} = variant({JSON: {parse: JSON.parse}});
  assert.equal(parseDefinition('{"note":"9007199254740993"}').note, '9007199254740993');
  assert.throws(() => parseDefinition('{"seed":9007199254740993}'), /exact JSON number support/);
});

test('numeric control tokens survive copying, redrawing and a deliberate change', () => {
  const {parseDefinition, branchValues, branchDocument} = variant();
  const text = `{"title":"A","run":{"command":["python","score"],"settings":{"seed":9007199254740993,
    "nested":[-9007199254740995,1.0,0.123456789123456789,"9007199254740993"]}},
    "cases":{"count":9007199254740993},"subjects":[{"name":"fit"}],
    "metrics":[{"id":"err","title":"Error","better":"lower","units":""}],
    "assessment":{"tolerances":{"err":{"absolute":1e-12,"relative":0,"observations":9007199254740993}},
      "objectives":[{"title":"Limit","subject":"fit","metric":"err","at_most":9007199254740995}]}}`;
  const draft = branchValues(parseDefinition(text));
  draft.question = 'Trial';
  const copy = () => JSON.stringify(branchDocument(draft, 'benchmarks/a'));
  const first = copy();
  assert.match(first, /"seed":9007199254740993,/);
  assert.match(first, /"nested":\[-9007199254740995,1\.0,0\.123456789123456789,"9007199254740993"\]/);
  assert.match(first, /"count":9007199254740993/);
  assert.match(first, /"observations":9007199254740993/);
  assert.match(first, /"at_most":9007199254740995/);
  assert.match(first, /"units":""/);
  draft.objectives[0].limit = '9007199254740997';
  assert.equal(copy(), first.replace('"at_most":9007199254740995', '"at_most":9007199254740997'));
});

test('the CPU form distinguishes an explicit standard library from an unfinished field', () => {
  const {packagePins} = variant();
  assert.throws(() => packagePins('  '), /stdlib/);
  assert.equal(JSON.stringify(packagePins(' stdlib ')), '{}');
  assert.equal(JSON.stringify(packagePins('numpy==2.3.5')), '{"numpy":"2.3.5"}');
  assert.throws(() => packagePins('stdlib\nnumpy==2.3.5'), /Pin each package/);
  assert.throws(() => packagePins('numpy==1\nnumpy==2'), /once/);
});

test('runtime selection keeps CPU defaults and bounds CUDA commands', () => {
  const {commandResources, packagePins} = variant();
  const cpu = {device: 'cpu', packages: {}};
  const cuda = {device: 'cuda', packages: {torch: '2.5.1'}};
  assert.equal(commandResources(cpu, '', ''), null);
  assert.equal(commandResources(cuda, '', '').gpu, true);
  assert.equal(commandResources(cuda, '', '').wall_hours * 3600, 60);
  assert.equal(commandResources(cpu, '30', '').wall_hours * 3600, 30);
  assert.equal(commandResources(cuda, '120', '2.5').disk_gb, 2.5);
  assert.throws(() => commandResources(null, '', ''), /runtime/i);
  assert.throws(() => commandResources({device: 'cuda', packages: {}}, '', ''), /torch/);
  assert.throws(() => packagePins('stdlib', 'cuda'), /torch/);
  for (const seconds of ['1.5','0','-1','Infinity','1e309','0x10']) {
    assert.throws(() => commandResources(cuda, seconds, ''), /seconds/);
  }
  for (const disk of ['-1','0','NaN','1e309','1e-14','1e307']) {
    assert.throws(() => commandResources(cuda, '', disk), /disk/);
  }
});
