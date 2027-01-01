'use strict';
// The page's one way to the project. It calls the project's operations
// (POST /api/project/<name>) with the contract the server publishes at
// /api/agent/capabilities (never pinned here), keeps each answer until it is
// read again, and shapes what the screens read: the map's sections, models
// and lines, the sentence of where the project stands, and what needs the
// person. It reads on its own; an operation that changes the project is
// called only by a control the person pressed (actions.js). Reading again
// (poll()) compares each answer's text with the kept one, so the page can
// leave alone what did not change; what is not watched is forgotten when
// something changed (forgetBut()). A refusal is thrown as an Error carrying
// the server's code, problems, references and files.
window.TuldokProject = (() => {
  // Kinds of change, by the project format's names, with the brief's labels.
  const KINDS = [
    { id: 'training-policy', label: 'Training policy' },
    { id: 'architecture', label: 'Architecture' },
    { id: 'refinement', label: 'Refinement' },
    { id: 'component', label: 'Component' },
    { id: 'sweep-trial', label: 'Sweep trial' }   // a trial a sweep made (spec-t7)
  ];
  const UNSET = 'unset';   // the class and filter key of a model without a kind of change
  const kindLabel = id => (KINDS.find(k => k.id === id) || { label: 'Kind not set' }).label;
  // A model's state, as a word and the tone of its mark.
  const STATES = {
    built: ['built', 'good'], running: ['running', 'pending'], 'out-of-date': ['out of date', 'warn'],
    failed: ['failed', 'serious'], 'not-built': ['not built', 'neutral'], 'needs-work': ['needs work', 'warn'],
    'cannot-rebuild': ['cannot be rebuilt', 'neutral'], none: ['nothing to build', 'neutral'],
    ready: ['ready', 'good'], failing: ['failing', 'serious'], 'not-set-up': ['not set up', 'warn']
  };
  const stateWord = s => (STATES[s] || [s || 'unknown', 'neutral']);
  const ENDED_BADLY = { failed: 'failed', 'timed-out': 'ran out of time', 'over-disk': 'went over its disk budget', unknown: 'ended in an unknown state' };

  // ---- Calls --------------------------------------------------------------
  let contracts = null;
  async function json(response) {
    let value;
    try { value = await response.json(); } catch (e) { throw Error('The server answered ' + response.status + ' without JSON.'); }
    if (!response.ok) throw Object.assign(Error(value.error || 'The request was refused.'), { code: value.code, status: response.status,
      problems: Array.isArray(value.problems) ? value.problems : [], references: Array.isArray(value.references) ? value.references : [], files: Array.isArray(value.files) ? value.files : [] });
    return value;
  }
  async function capabilities() {
    const manifest = await json(await window.TuldokAuth.fetch('/api/agent/capabilities', { cache: 'no-store' }));
    return new Map(manifest.operations.map(operation => {
      const newest = operation.contracts.reduce((a, b) => (b.version > a.version ? b : a));
      return [operation.id, operation.id + '/' + newest.version + '/' + newest.sha256];
    }));
  }
  async function selection(name) {
    // Overview can read the decision and workspace together on first paint.
    if (!contracts) contracts = capabilities();
    const available = await contracts;
    if (!available.has(name)) throw Error('This Tuldok does not offer ' + name + '.');
    return available.get(name);
  }
  const supportsDecisionRunGuards = header => typeof header === 'string' &&
    /^project\.decision_review\/[23]\/[0-9a-f]{64}(?![\s\S])/.test(header);
  // Read only the same capabilities promise already used by ordinary workspace calls.
  function decisionReviewRunGuards() {
    const offered = contracts;
    return offered ? offered.then(available => offered === contracts &&
      supportsDecisionRunGuards(available.get('project.decision_review')), () => false) : Promise.resolve(false);
  }
  async function call(name, body = {}) {
    try {
      const selected = await selection('project.' + name);
      if (name === 'run' && body.verify_checkpoints && !selected.startsWith('project.run/2/')) {
        throw Error('Checking checkpoint files requires project.run version 2. Update the project server.');
      }
      if (name === 'draft_script' && (Object.hasOwn(body, 'preview') || Object.hasOwn(body, 'device')) &&
          !selected.startsWith('project.draft_script/2/')) {
        throw Error('Importing a capture requires draft_script version 2. Update the project server.');
      }
      if ((name === 'plan' || name === 'request_build') && Object.hasOwn(body, 'continuation')) {
        const original = Object.hasOwn(body.continuation || {}, 'parent_commit');
        if (original && !selected.startsWith('project.' + name + '/3/')) {
          throw Error('This server needs version 3 of ' + name + ' to use the original trainer commit.');
        }
        if (!['2','3'].some(v => selected.startsWith('project.' + name + '/' + v + '/'))) {
          throw Error('This server needs version 2 or 3 of ' + name + ' for checkpoint continuation.');
        }
      }
      if (name === 'inspect_cases' && (Object.hasOwn(body, 'also_metrics') || Object.hasOwn(body, 'limit')) &&
          !selected.startsWith('project.inspect_cases/3/')) {
        throw Error('This server needs inspect_cases version 3 for additional metrics or a row limit.');
      }
      if (name === 'inspect_cases' && body.rank && ![2, 3].some(v => selected.startsWith('project.inspect_cases/' + v + '/'))) {
        throw Error('This server needs inspect_cases version 2 or 3 to rank changes. Choose score order to continue.');
      }
      if (name === 'weights_compare' && (body.select_layers || body.sample_per_tensor) &&
          !selected.startsWith('project.weights_compare/3/')) {
        throw Error('This server needs weights_compare version 3 for layer selection or sampling.');
      }
      if (name === 'decision_review' && body.reference?.startsWith('recipes/') &&
          !(supportsDecisionRunGuards(selected) && selected.startsWith('project.decision_review/3/'))) {
        throw Object.assign(Error('Recipe review requires decision_review version 3.'), {code:'recipe-review-unavailable'});
      }
      if (name === 'decision_review' && (Object.hasOwn(body, 'expected_producer') || Object.hasOwn(body, 'expected_latest')) &&
          !supportsDecisionRunGuards(selected)) throw Object.assign(Error('Exact Decision Review run checks are not supported.'),
                                                            {code:'run-guards-unavailable'});
      const response = await window.TuldokAuth.fetch('/api/project/' + name, {
        method: 'POST', cache: 'no-store',
        headers: { 'Content-Type': 'application/json', 'Tuldok-Operation-Contract': selected },
        body: JSON.stringify(body)
      });
      return await json(response);
    } catch (error) { contracts = null; throw error; }
  }

  // Answers are kept by operation and arguments until forgotten, each with its text, so a reading
  // again can tell an answer that changed from one that did not.
  const kept = new Map();   // key -> { answer: promise, text: the answer as JSON once it came }
  const keyOf = (name, args) => name + ' ' + JSON.stringify(args);
  // Each projection lives under the same key as its individual operation.
  const SOURCES = ['runs', 'build_requests', 'status', 'environments'];
  const WATCHED = ['summary', 'map', ...SOURCES];
  const active = state => state === 'queued' || state === 'running';
  const INSPECTION_MS = 15000;
  const workspace = screen => screen === 'overview' ? 'overview' : 'map';
  let latest, loading;

  // The server owns history. Never infer publication from a live state or date.
  const history = new Map([
    ['none', { planned: true, published: false, adopted: false }],
    ['built', { planned: false, published: true, adopted: false }],
    ['adopted', { planned: false, published: false, adopted: true }],
    ['declared', { planned: false, published: false, adopted: false }]
  ]);
  const trainingLabel = m => m.trainedAt ? 'trained ' + day(m.trainedAt) : m.planned ? 'never built' : 'no training date';

  // Validate and serialize the whole answer before changing any kept value.
  function publish(values, names) {
    const entries = names.map(name => {
      const value = values[name];
      if (!value || typeof value !== 'object') throw Error('Incomplete workspace response: ' + name);
      if (name === 'map' && !value.models?.every(m => history.has(m.build_history))) {
        throw Error('Incomplete model build history.');
      }
      return { name, value, key: keyOf(name, {}), text: JSON.stringify(value) };
    });
    const changed = [];
    for (const { name, key, value, text } of entries) {
      if (kept.get(key)?.text === text) continue;
      kept.set(key, { answer: Promise.resolve(value), text, value });
      changed.push(name);
    }
    return changed;
  }
  function views(screen) {
    return screen === 'overview' ? ['summary', 'map', 'definitions'] : ['summary', 'map'];
  }
  async function opening(screen) {
    const { map, definitions, ...summary } = await call('summary', { workspace: workspace(screen), known_view: '' });
    publish({ summary, map, definitions: definitions && { definitions } }, views(screen));
    latest = null;
    return read('summary');
  }

  // First paint can use the opening answer. Every consumer of an unfiltered
  // source joins the same background read, including an already open tab.
  function loadSources() {
    if (!loading) {
      const mine = call('workspace_refresh', { mode: 'sources' }).then(result => {
        if (loading === mine) accept(result, SOURCES);
        return result.reads;
      }).finally(() => { if (loading === mine) loading = null; });
      loading = mine;
    }
    return loading;
  }
  function read(name, args = {}) {
    const key = keyOf(name, args);
    if (!kept.has(key)) {
      if (SOURCES.includes(name) && !Object.keys(args).length) return loadSources().then(reads => reads[name]);
      const entry = { text: null };
      const release = () => { if (kept.get(key) === entry) kept.delete(key); };
      entry.answer = call(name, args).then(value => {
        // An interval redraw can join a pending inspection. Later visits must recheck local products.
        if (name === 'inspect_cases') release();
        else { entry.text = JSON.stringify(value); entry.value = value; }
        return value;
      }, error => { release(); throw error; });
      kept.set(key, entry);
    }
    return kept.get(key).answer;
  }
  function accept(result, names) {
    if (!result.activity_key || !result.sources_key) throw Error('Missing workspace keys.');
    const changed = publish(result.reads, names);
    // A CSV replacement outside the plotted metric can change a detail
    // panel even if the watched projections have identical display text.
    if (!changed.length && latest && latest.sources !== result.sources_key) changed.push('sources');
    // Only a single inspection can bind a view to its sources. The
    // background read may already reflect an edit after first paint.
    latest = { activity: result.activity_key, sources: result.sources_key,
      view: result.inspected ? result.reads.summary.view_key : null };
    return changed;
  }
  // A missing elapsed time requests an unconditional focus or control refresh.
  async function poll(screen, elapsed) {
    if (loading) await loading;
    const args = { mode: 'inspect', workspace: workspace(screen) };
    const ready = SOURCES.every(name => peek(name) !== undefined);
    if (ready && latest && elapsed >= 0 && elapsed < INSPECTION_MS) {
      args.mode = 'activity';
      args.known_activity = latest.activity;
    } else if (ready && latest?.view && elapsed !== undefined && views(screen).every(name => peek(name) !== undefined)) {
      args.known_sources = latest.sources;
      args.known_view = latest.view;
    }
    const result = await call('workspace_refresh', args);
    if (!result.inspected) {
      if (args.mode !== 'activity' || result.activity_key !== args.known_activity) throw Error('Missing inspection.');
      return { changed: [], inspected: false, keep: WATCHED };
    }
    const unchanged = args.known_view && result.sources_key === args.known_sources &&
      result.reads.summary?.view_key === args.known_view && !result.reads.map;
    const names = [...(unchanged ? ['summary'] : views(screen)), ...SOURCES];
    return { changed: accept(result, names), inspected: true, keep: names.includes('definitions') ? names : WATCHED };
  }
  /** The kept answer of a read when it has arrived, else undefined; asks nothing (the Benchmarks tab's intervals, spec-t3 section 5.2). */
  function peek(name, args = {}) { const entry = kept.get(keyOf(name, args)); return entry && entry.text !== null ? (entry.value !== undefined ? entry.value : JSON.parse(entry.text)) : undefined; }
  function forget(names) { for (const key of [...kept.keys()]) if (names.includes(key.split(' ')[0])) kept.delete(key); }
  // Refresh covers exactly the default arguments. A model's runs, for
  // example, can include older records outside the global list.
  function forgetBut(names) {
    const refreshed = new Set(names.map(name => keyOf(name, {})));
    for (const key of kept.keys()) if (!refreshed.has(key)) kept.delete(key);
  }
  function forgetAll() { kept.clear(); loading = latest = null; }

  // ---- Looking inside a product (spec-d1.md, inside.js) -----------------------------
  // The five reads of a finished run's product. Their answers are kept like any other until a reading
  // finds something changed (they are not watched, so forgetBut() drops them); the slice the viewer draws
  // as a slider moves is asked for each time and not kept, so the kept answers do not grow with every move.
  const defined = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== null));
  const product = {
    records: (run, { offset, limit, kind, split } = {}) => read('records', defined({ run, offset, limit, kind, split })),
    record: (run, id) => read('record', { run, id }),
    /** Any file of the product, or a member of an archive in it, read as a record by its address. */
    recordAt: (run, path) => read('record', { run, path }),
    inside: (run, { path, offset, limit } = {}) => read('inside', defined({ run, path: path || null, offset, limit })),
    /** A slice; kept unless fresh (the viewer's slider). */
    slice: (run, { path, array, axes, index, most }, fresh = false) => (fresh ? call : read)('array_slice', defined({ run, path, array, axes, index, most })),
    summary: (run, { path, array, bins }) => read('array_summary', defined({ run, path, array, bins })),
    // A model's weights (spec-d2.md, weights.js): its weights files, a comparison of two, and tiles of a tensor
    // of three or more axes (asked for each time the person moves through them unless kept).
    weights: run => read('weights', { run }),
    compare: (run, path, otherRun, otherPath, scope) => read('weights_compare', { run, path, other_run: otherRun, other_path: otherPath, ...scope }),
    tiles: (run, { path, array, across, axes, index, first, most }, fresh = false) => (fresh ? call : read)('array_tiles', defined({ run, path, array, across, axes, index, first, most })),
    // The fields a run kept (spec-d6.md, fields.js): its cases, and one slice of a case's native field, prediction
    // and signed error with the error's figures (asked for each time the person moves through it unless kept).
    fields: run => read('fields', { run }),
    fieldCompare: (run, { entry, case: one, axis, index, mean_free }, fresh = false) => (fresh ? call : read)('field_compare', defined({ run, entry, case: one, axis, index, mean_free })),
    // A model's structure (spec-t2.md, structure.js): its graph folded by the person's choices, a number per module
    // and operation, and the matching of two graphs' modules. Kept like the rest until a reading finds a change.
    graph: (run, { depth, open, close } = {}) => read('model_graph', defined({ run, depth, open: open && open.length ? open : null, close: close && close.length ? close : null })),
    graphOverlay: (run, { kind, against, other_run, path, other_path }) => read('model_graph_overlay', defined({ run, kind, against, other_run, path, other_path })),
    graphCompare: (run, otherRun) => read('model_graph_compare', { run, other_run: otherRun }),
    /** The address of an image's or a sound's bytes (GET /api/project/file), as the record operation gives it. */
    fileUrl: (run, path) => '/api/project/file?run=' + encodeURIComponent(run) + '&path=' + encodeURIComponent(path)
  };

  // ---- Annotating (spec-d4.md, annotate.js) --------------------------------------------------
  // The three reads of annotations, kept like any other answer until a reading finds something changed (they are
  // not watched, so forgetBut() drops them). The two changes (set_annotation, revert_annotations) are called by
  // controls (actions.js) by their names.
  const annotations = {
    tasks: () => read('annotation_tasks'),
    /** A page of a task's records with their annotations; state one of the counts' names, or none for all. */
    records: (task, { state, kind, offset, limit } = {}) => read('annotated_records', defined({ task, state, kind, offset, limit })),
    one: (task, record) => read('annotation', { task, record })
  };
  /** How many records have an unsaved annotation, in all, from a status answer. */
  const annotationsUnsaved = status => ((status && status.annotations_unsaved) || []).reduce((n, t) => n + t.records, 0);

  // ---- The map ------------------------------------------------------------
  /**
   * What the Map tab and the drawer read, from the answer of `map`:
   * sections (one per group that has models, the group tree read depth
   * first in authored order, then one section "Not in a group" when a model
   * names no group), models in section order and, within a section, in the
   * map's order (training date, then those without one) except that one
   * without a date naming a parent comes right after it (placed()), inputs
   * as lines, comparisons and the track with its scale. The page's drafts
   * (editor.js) are models too, marked draft.
   */
  function shapeMap(raw, drafts = []) {
    const groups = new Map(raw.groups.map(g => [g.id, g]));
    const children = new Map(), roots = [];
    for (const g of raw.groups) {
      if (g.parent && groups.has(g.parent)) { if (!children.has(g.parent)) children.set(g.parent, []); children.get(g.parent).push(g); }
      else roots.push(g);
    }
    const order = [], seen = new Set();
    const visit = (g, up) => { if (seen.has(g.id)) return; seen.add(g.id); order.push({ group: g, up }); for (const c of children.get(g.id) || []) visit(c, up.concat([g.title])); };
    roots.forEach(g => visit(g, []));
    const kinds = new Set(KINDS.map(k => k.id));
    const models = raw.models.map(m => ({
      id: m.reference, title: m.title, short: m.short, description: m.description || '',
      group: groups.has(m.group) ? m.group : null, kind: kinds.has(m.change) ? m.change : UNSET,
      parent: m.derived_from || null, trainedAt: m.trained_at, state: m.state, card: m.card,
      savedOrigin: m.build_history === 'adopted' ? m.saved_origin : null,
      value: m.value, count: m.count, trackSubject: m.track_subject, benchmarks: m.benchmarks, unsaved: !!m.unsaved,
      generation: m.generation || null,   // its data generation, when it has one (spec-generations.md)
      // Never built: drawn hollow and dashed (spec-w3 section 3.2).
      ...history.get(m.build_history),
      failedRun: m.failed_run || null,
      needsBuild: ['not-built', 'out-of-date', 'failed'].includes(m.state)
    }));
    // A draft (editor.js) is a model of the page only, after its parent's models.
    for (const d of drafts) models.push({
      id: d.reference, title: d.title, short: d.short || null, description: d.description || '',
      group: groups.has(d.group) ? d.group : null, kind: kinds.has(d.change) ? d.change : UNSET,
      parent: d.parent, trainedAt: null, state: 'draft', adopted: false, card: null,
      value: null, count: null, benchmarks: 0, unsaved: false, planned: true, draft: true, generation: null
    });
    const byId = new Map(models.map(m => [m.id, m]));
    for (const m of models) if (m.parent && !byId.has(m.parent)) m.parent = null;
    const sections = [];
    for (const { group, up } of order) {
      const list = placed(models.filter(m => m.group === group.id));
      if (list.length) sections.push({ id: group.id, title: group.title, up, description: group.description, models: list });
    }
    const loose = placed(models.filter(m => m.group === null));
    if (loose.length) sections.push({ id: null, title: 'Not in a group', up: [], loose: true, models: loose });
    for (const s of sections) for (const m of s.models) m.groupTitle = s.title;
    const derived = new Set(raw.edges.filter(e => e.kind === 'derived').map(e => e.from + ' ' + e.to));
    // Draw one branch line, but keep both relationships for the inspector.
    for (const e of raw.edges) {
      const child = byId.get(e.from);
      if (e.kind === 'input' && child && child.parent === e.to) child.parentIsInput = true;
    }
    const inputs = raw.edges.filter(e => e.kind === 'input' && !derived.has(e.from + ' ' + e.to) && byId.has(e.from) && byId.has(e.to))
      .map(e => ({ from: e.to, to: e.from }));   // drawn from the input to the model that uses it
    const comparisons = raw.comparisons.filter(c => byId.has(c.from) && byId.has(c.to));
    const track = raw.track;
    const trackScale = track ? window.LabCharts.scale(models.map(m => m.value), track.metric.better) : null;
    // Keep all recorded edges for library snapshots, even where two share a line.
    return { sections, models: sections.flatMap(s => s.models), byId, inputs, comparisons, track, trackScale,
      groups: raw.groups, edges: raw.edges };
  }
  /**
   * One section's models in the map's order, except that a model without a
   * date naming a parent in the same section comes right after that parent,
   * after the parent's earlier such children (spec-w3 section 3.2). Linear.
   */
  function placed(list) {
    const here = new Set(list.map(m => m.id)), after = new Map(), moved = new Set();
    for (const m of list) if (!m.trainedAt && m.parent && m.parent !== m.id && here.has(m.parent)) {
      if (!after.has(m.parent)) after.set(m.parent, []);
      after.get(m.parent).push(m); moved.add(m.id);
    }
    if (!moved.size) return list;
    const out = [], seen = new Set();
    const emit = m => { if (seen.has(m.id)) return; seen.add(m.id); out.push(m); for (const c of after.get(m.id) || []) emit(c); };
    for (const m of list) if (!moved.has(m.id)) emit(m);
    for (const m of list) emit(m);   // a loop of parents without dates (never stored): kept, in the map's order
    return out;
  }
  // The drafts of the page (editor.js): drawn on the map, never sent anywhere. A draft
  // whose parent is gone, or whose reference the project now has, is dropped
  // (onDrop tells editor.js); a session that may not edit draws none.
  let drafts = [], draftsVersion = 0, onDrop = () => {};
  function setDrafts(list, dropped) { drafts = list.slice(); draftsVersion++; if (dropped) onDrop = dropped; }
  let mapRaw = null, mapShaped = null, mapKey = '';
  async function map() {
    const raw = await read('map');
    const editing = !!(window.LabActions && window.LabActions.may('edit')), key = draftsVersion + ' ' + editing;
    if (raw !== mapRaw || key !== mapKey) {
      const refs = new Set(raw.models.map(m => m.reference));
      const gone = drafts.filter(d => !refs.has(d.parent) || refs.has(d.reference));
      const shown = editing ? drafts.filter(d => !gone.includes(d)) : [];
      mapRaw = raw; mapKey = key; mapShaped = shapeMap(raw, shown);
      if (gone.length) onDrop(gone);
    }
    return mapShaped;
  }
  const trackName = track => track ? track.metric.title + ' · ' + track.statistic : '';
  const better = track => track && track.metric.better === 'higher' ? 'higher is better' : 'lower is better';
  const units = track => track && track.metric.units && track.metric.units !== '1' ? ' ' + track.metric.units : '';

  // ---- Where the project stands -------------------------------------------
  const plural = (n, one, many) => n + ' ' + (n === 1 ? one : many);
  function titleOf(shaped, reference) { const m = shaped && shaped.byId.get(reference); return m ? (m.short ? m.short + ' · ' : '') + m.title : reference; }
  /**
   * {tone, word, text}: the one sentence of the status strip. Reads the map's
   * model states and, once read, the runs and build requests.
   */
  function standing(shaped, runs, requests) {
    const models = shaped.models.filter(m => !m.draft), count = s => models.filter(m => s.includes(m.state)).length;
    const built = count(['built']), toBuild = models.filter(m => m.needsBuild).length, cannot = count(['cannot-rebuild']), work = count(['needs-work']);
    const parts = [(built ? built : 'none') + ' built', toBuild + ' to build', cannot + ' cannot be rebuilt'];
    if (work) parts.push(work + (work === 1 ? ' needs' : ' need') + ' work');
    let text = models.length ? plural(models.length, 'model', 'models') + ': ' + parts.join(', ') + '.' : '';
    if (!runs || !requests) return { tone: 'pending', word: 'Checking activity…', text };
    const running = runs.filter(r => r.state === 'running'), queued = requests.filter(r => active(r.state));
    let tone = 'good', word = 'Idle';
    if (running.length) { tone = 'pending'; word = 'Building'; text += ' Running ' + running.map(r => titleOf(shaped, r.reference) + (r.subject ? ' (' + r.subject + ')' : '')).join(', ') + '.'; }
    else if (queued.some(r => r.state === 'running')) { tone = 'pending'; word = 'Building'; text += ' A build is between two of its steps.'; }   // a request runs, none of its runs does at this moment
    else if (queued.length) { tone = 'pending'; word = 'Queued'; text += ' ' + plural(queued.length, 'build request is', 'build requests are') + ' queued.'; }
    else text += ' Nothing is running.';
    return { tone, word, text: text.trim() };
  }

  const day = iso => iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
  const listed = (items, most = 3) => items.slice(0, most).join(', ') + (items.length > most ? ' and ' + (items.length - most) + ' more' : '');
  /**
   * What needs the person, each a sentence with a kind ('approval', 'changed'
   * or 'missing', which sets its mark): build requests awaiting approval,
   * unsaved edits and files changed on disk, environments not ready, the
   * definitions whose last run ended badly, a build worker stopped or elsewhere.
   */
  function needs({ summary, status, requests, environments, runs, shaped }) {
    const out = [], matchingSummaries = new Map();
    for (const r of requests) if (r.state === 'awaiting-approval') {
      const who = r.requested_by && (r.requested_by.label || r.requested_by.kind) || 'someone';
      const targets = r.targets, limit = 3;
      // Unexpected or non-explicit targets belong in the exact request view, not in a quick decision.
      const exact = r.every === false && Array.isArray(targets) && targets.length >= 1 && targets.length <= 50 &&
        new Set(targets).size === targets.length && targets.every(target => typeof target === 'string' &&
          /^(?:datasets|models|recipes|benchmarks|steps|environments|charts|annotations|sweeps)\/[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/.test(target));
      const targetReviewCount = exact && targets.length > limit ? targets.length : 0;
      const continuing = Object.hasOwn(r, 'continuation');
      const canDecideFromSummary = exact && !targetReviewCount && !continuing;
      const description = exact ? 'A build of ' + listed(targets, limit) :
        r.every === true ? 'A build of everything buildable' : 'A build request';
      const text = description + ', asked by ' + who + ' on ' + day(r.requested_at) + ', awaits your approval.';
      const note = continuing ? ' Review the selected checkpoint on Train.' :
        targetReviewCount ? ' Not all targets are shown here.' : ' Review the request’s scope on Train.';
      const card = { kind: 'approval', key: 'request:' + r.id, request: r, canDecideFromSummary, targetReviewCount,
        text: canDecideFromSummary ? text : text + ' Request ' + r.id + '.' + note };
      out.push(card);
      if (canDecideFromSummary) {
        // The summary's normal whitespace collapses; its literal authored label stays unchanged.
        const visible = text.replace(/[\t\n\f\r ]+/g, ' ');
        const matches = matchingSummaries.get(visible) || [];
        matches.push(card);
        matchingSummaries.set(visible, matches);
      }
    }
    // Distinct requests with the same visible summary need exact review, not a position-based decision.
    for (const cards of matchingSummaries.values()) if (new Set(cards.map(card => card.request.id)).size > 1) {
      for (const card of cards) {
        const { id, scratch } = card.request;
        const mode = scratch === true ? ' Working files (scratch).' : scratch === false ? ' Committed code.' : '';
        card.canDecideFromSummary = false;
        card.text += ' Request ' + id + '.' + mode + ' Another pending request has the same summary. Review this request on Train.';
      }
    }
    if (status.unsaved.length) out.push({ kind: 'changed', key: 'unsaved', save: true, references: status.unsaved.map(String), text: plural(status.unsaved.length, 'definition has', 'definitions have') + ' unsaved edits: ' + listed(status.unsaved.map(String)) + '.' });
    const typed = annotationsUnsaved(status);
    if (typed) out.push({ kind: 'changed', key: 'annotations-unsaved', save: true, references: status.annotations_unsaved.map(t => t.task), text: plural(typed, 'annotation is', 'annotations are') + ' unsaved: ' + listed(status.annotations_unsaved.map(t => t.task + ' (' + t.records + ')')) + '.' });
    if (status.removed.length) out.push({ kind: 'changed', key: 'removed', save: true, references: status.removed.map(String), text: plural(status.removed.length, 'definition is', 'definitions are') + ' marked removed and not yet saved: ' + listed(status.removed.map(String)) + '.' });
    const disk = [].concat(status.added, status.changed, status.missing, status.annotations_changed || []).map(String);
    if (disk.length) out.push({ kind: 'changed', text: plural(disk.length, 'file changed', 'files changed') + ' on disk since the project was last read: ' + listed(disk) + '.' });
    if (status.irregular.length) out.push({ kind: 'missing', text: plural(status.irregular.length, 'file is', 'files are') + ' not regular files and are not read: ' + listed(status.irregular.map(String)) + '.' });
    // A pending summary and a disk edit can coexist. Neither checks the producing files.
    const summaries = status.results_unsaved || [], resultFiles = status.results_changed || [];
    if (summaries.length) out.push({ kind: 'changed', text: plural(summaries.length, 'unsaved benchmark summary', 'unsaved benchmark summaries')
      + ' · ' + listed(summaries) + '.' });
    if (resultFiles.length) out.push({ kind: 'changed', text: plural(resultFiles.length, 'result file changed', 'result files changed')
      + ' on disk since import or save · ' + listed(resultFiles) + '.' });
    for (const e of environments) if (e.state !== 'ready') out.push({ kind: e.state === 'failing' ? 'missing' : 'changed', key: 'env:' + e.reference, environment: e, text: 'The environment ' + e.title + (e.state === 'failing' ? ' failed its last check.' : ' is not set up on this machine.') });
    const last = new Map();
    for (const r of runs) if (!last.has(r.reference)) last.set(r.reference, r);   // runs come newest first
    for (const [reference, r] of last) if (ENDED_BADLY[r.state]) out.push({ kind: 'missing', key: 'run:' + r.id, run: r, reference, text: 'The last run of ' + titleOf(shaped, reference) + ' ' + ENDED_BADLY[r.state] + (r.finished_at ? ' on ' + day(r.finished_at) : '') + '.' });
    if (summary.worker === 'stopped') out.push({ kind: 'changed', text: 'The build worker is stopped: queued builds will not start.' });
    if (summary.worker === 'elsewhere') out.push({ kind: 'changed', text: 'Another Tuldok process runs the builds of this project.' });
    return out;
  }

  return { KINDS, UNSET, WATCHED, poll, INSPECTION_MS, active, kindLabel, stateWord, call, decisionReviewRunGuards, opening, read, peek, forget, forgetBut, forgetAll, map, setDrafts, trackName, better, units, standing, needs, titleOf, day, trainingLabel, product, annotations, annotationsUnsaved };
})();
