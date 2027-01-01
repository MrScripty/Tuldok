'use strict';
// Browser-only snapshots. Each file has its own namespace for study IDs.
// A recipe reference is meaningful only inside one study.
window.LabLibrary = (() => {
  const format = 'tuldok_research_map_v1', marker = '<script id="data" type="application/json">';
  let saved = [], desktop = [], dialog, loading = false, failed = false, generation = 0;
  const configured = new URLSearchParams(location.search).get('library') === '1';

  const replaySearch = new WeakMap();
  function indexPreparations(study, require) {
    if (study.preparations === undefined) return;
    const terms = ['replayed inputs'], sources = new Map();
    const digest = s => typeof s==='string' && /^[0-9a-f]{64}$/.test(s);
    const id = s => typeof s==='string' && /^[0-9a-f]{32}$/.test(s);
    const revision = s => typeof s==='string' && (/^[0-9a-f]{40}$/.test(s) || digest(s));
    require(Array.isArray(study.preparations) && study.preparations.length && Array.isArray(study.inventorySources));
    for (const source of study.inventorySources) {
      require(digest(source.sha256) && id(source.project) && Array.isArray(source.revisions));
      sources.set(source.sha256,new Set(source.revisions));
    }
    let count = 0;
    for (const record of study.preparations) {
      require(record && Object.keys(record).length===7 && id(record.project) && record.project===study.project
        && revision(record.revision) && record.revision===study.revision
        && digest(record.analysisDigest) && record.analysisDigest===study.analysisDigest
        && digest(record.sha256) && digest(record.scriptSha256)
        && typeof record.step==='string' && /^steps\/[a-z0-9][a-z0-9._-]{0,119}$/.test(record.step)
        && Array.isArray(record.runs) && record.runs.length);
      terms.push(record.sha256,record.scriptSha256,record.step);
      const seen = new Set();
      for (const row of record.runs) {
        require(row && Object.keys(row).length===5 && id(row.run) && revision(row.revision)
          && sources.get(row.inventory)?.has(row.revision)
          && typeof row.reference==='string' && /^(datasets|models|recipes|benchmarks|steps|environments|charts|annotations|sweeps)\/[a-z0-9][a-z0-9._-]{0,119}$/.test(row.reference)
          && typeof row.subject==='string' && (!row.subject || /^[a-z0-9][a-z0-9._-]{0,119}$/.test(row.subject)));
        const key = row.inventory+'/'+row.run;
        require(!seen.has(key) && ++count<=4096);
        seen.add(key);
        terms.push(row.inventory,row.run,row.reference,row.subject);
      }
    }
    replaySearch.set(study,terms.join(' '));
  }

  const resultSearch = new WeakMap();
  function matches(m,q) {
    if (q && (resultSearch.get(m)?.includes(q) || replaySearch.get(m)?.includes(q))) return true;
    const src = m.origin || m.savedOrigin;
    const review = reviews.get(m);
    if (review && (review.label+' '+review.reason).toLowerCase().includes(q)) return true;
    return !q || [m.id,m.title,m.project,m.revision,m.branchLabel,m.backupDigests,m.seed == null ? '' : 'seed '+m.seed,
      src?.reference,src?.run_id,src?.import_run_id].join(' ').toLowerCase().includes(q);
  }

  function label(button, query) {
    if (!button) return;
    button.disabled = loading;
    const input = button.closest('.filters')?.querySelector('input[type=search]');
    if (input) input.placeholder = desktop.length ? 'Find a model or study' : 'Find a model';
    if (loading) button.textContent = 'Loading research library…';
    else if (failed) button.textContent = 'Research library · check saved map';
    else if (desktop.length) {
      const q = query.trim().toLowerCase();
      const count = desktop.filter(s => matches(s,q) || [...s.models.values()].some(m => matches(m,q))).length;
      button.textContent = q ? 'Search library · ' + count + ' matching ' + (count === 1 ? 'study' : 'studies')
                             : 'Research library · ' + count + ' studies';
      button.classList.toggle('primary', !q || count > 0);
    } else button.textContent = 'Research library';
  }

  function refreshButton() {
    const button = document.getElementById('open-library');
    if (button) {
      button.classList.remove('primary');
      label(button,button.closest('.filters')?.querySelector('input[type=search]')?.value || '');
    }
  }

  function clear() {
    generation++;
    saved = []; desktop = []; loading = failed = false;
    dialog?.close();
    refreshButton();
  }
  async function loadSession(kind) {
    clear();
    if (!configured || kind !== 'owner') return;
    const current = generation;
    loading = true; refreshButton();
    try {
      const response = await window.TuldokAuth.fetch('/api/desktop/research-library', {cache:'no-store'});
      if (!response.ok) throw Error('Unavailable');
      const data = await response.json();
      if (current !== generation) return;
      if (data.format !== format) throw Error('Unknown map');
      desktop = index(data.studies,'Desktop collection');
    } catch {
      if (current === generation) failed = true;
    } finally {
      if (current === generation) { loading = false; refreshButton(); }
    }
  }
  window.addEventListener('tuldok-session', event => loadSession(event.detail?.kind));
  window.addEventListener('tuldok-session-ended', clear);
  // On reload the session check can finish before this deferred script runs.
  if (configured) loadSession(window.TuldokAuth.identity()?.kind);

  function snapshot({summary, map}) {
    const rows = new Map();
    for (const m of map.models) {
      if (!m.draft) rows.set(m.id, {id:m.id, title:m.title, links:{}, unsaved:m.unsaved, savedOrigin:m.savedOrigin});
    }
    for (const {from,to,kind} of map.edges) {
      if (rows.has(from) && rows.has(to)) (rows.get(from).links[to] ??= []).push(kind === 'derived' ? 'Design' : 'Input');
    }
    // Comparison notes can contain private results. Persist only the declared references.
    for (const {from,to} of map.comparisons) {
      if (rows.has(from) && rows.has(to)) (rows.get(from).comparedWith ??= []).push(to);
    }
    return {id:summary.project_id, project:summary.project_id, title:summary.name,
      captured:new Date().toISOString(), links:{}, models:[...rows.values()]};
  }

  // A Git checkout can have two new tips and no branch left at their fork.
  // Group otherwise disconnected starts within this file only. A shared
  // commit describes code history and never creates a study or a model.
  function findForks(studies, revisions) {
    const paths = new Map(), ancestors = new Map();
    const commit = /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/;
    for (const s of studies) {
      s.gitFork = null;
      if (s.gitEarlier.length || revisions.get(s.revision) !== s || !commit.test(s.revision)) continue;
      const path = s.gitFirstParentPath || [];
      paths.set(s,path);
      for (const hash of path) {
        if (revisions.has(hash) || !commit.test(hash)) break;
        if (!ancestors.has(hash)) ancestors.set(hash,{hash,first:s,shared:false});
        const ancestor = ancestors.get(hash);
        if (ancestor.first !== s) ancestor.shared = true;
      }
    }
    for (const [s,path] of paths) {
      for (const [i,hash] of path.entries()) {
        if (revisions.has(hash) || !commit.test(hash)) break;
        const ancestor = ancestors.get(hash);
        if (ancestor.shared) {
          s.gitFork = {ancestor,distance:i+1};
          break;
        }
      }
    }
  }

  function inputSearch(study, require) {
    const report = study.inputMatches;
    const id = x => typeof x === 'string' && /^[a-f0-9]{32}$/.test(x);
    const digest = x => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x);
    const commit = x => typeof x === 'string' && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(x);
    const integer = x => Number.isSafeInteger(x) && x>=0 && x<=4096;
    require(report && Object.keys(report).length===7 && id(report.project) && report.project===study.project
      && commit(report.revision) && report.revision===study.revision
      && digest(report.analysisDigest) && report.analysisDigest===study.analysisDigest
      && [report.files,report.matched,report.ambiguous].every(integer) && report.matched<=report.files
      && Array.isArray(report.matches) && Array.isArray(study.inventorySources) && study.inventorySources.length);
    const sources = new Map(), files = new Set(), terms = ['matched inputs'];
    for (const source of study.inventorySources) {
      require(id(source.project) && digest(source.sha256) && Array.isArray(source.revisions) && source.revisions.every(commit));
      if (!sources.has(source.project)) sources.set(source.project,new Set());
      for (const revision of source.revisions) sources.get(source.project).add(revision);
    }
    let matched = 0, ambiguous = 0, count = 0;
    for (const file of report.matches) {
      require(file && Object.keys(file).length===3 && digest(file.sha256) && !files.has(file.sha256)
        && integer(file.copies) && file.copies && Array.isArray(file.runs) && file.runs.length);
      files.add(file.sha256);
      terms.push(file.sha256);
      matched += file.copies;
      if (file.runs.length>1) ambiguous += file.copies;
      const seen = new Set();
      for (const row of file.runs) {
        require(row && Object.keys(row).length===5 && id(row.run) && sources.has(row.project)
          && (row.revision==='' || sources.get(row.project).has(row.revision))
          && typeof row.reference==='string' && /^(datasets|models|recipes|benchmarks|steps|environments|charts|annotations|sweeps)\/[a-z0-9][a-z0-9._-]{0,119}$/.test(row.reference)
          && typeof row.subject==='string' && (!row.subject || /^[a-z0-9][a-z0-9._-]{0,119}$/.test(row.subject)));
        const key = row.project+'/'+row.run;
        require(!seen.has(key) && ++count<=4096);
        seen.add(key);
        terms.push(row.run,row.reference,row.subject);
      }
    }
    require(matched===report.matched && ambiguous===report.ambiguous);
    return terms.join(' ');
  }

  const recorded = new WeakMap();
  function indexRuns(study, receipts, identities, require) {
    const object = o => o && typeof o === 'object' && !Array.isArray(o);
    const hex = (s,n) => typeof s === 'string' && s.length===n && /^[0-9a-f]+$/.test(s);
    const name = s => typeof s === 'string' && /^[a-z0-9][a-z0-9._-]{0,119}$/.test(s);
    const role = s => typeof s === 'string' && /^[a-z][a-z0-9_]{0,31}$/.test(s);
    const terms = [], all = new Map();
    require(object(study.runGraphs));
    for (const [digest,graph] of Object.entries(study.runGraphs)) {
      const receipt = receipts.find(r=>r.sha256===digest);
      require(receipt && object(graph) && Object.keys(graph).length===4 && graph.format==='tuldok_saved_products_v2'
        && graph.project_id===study.project && Array.isArray(graph.products) && object(graph.inputs)
        && Object.keys(graph.inputs).length===graph.products.length);
      const runs = new Map(), subjects = new Set(), counts = {recipes:0,benchmarks:0,other:0};
      for (const r of graph.products) {
        require(object(r) && Object.keys(r).length===7 && hex(r.run_id,32) && !runs.has(r.run_id)
          && r.scratch===false && r.adopted===false && hex(r.content_sha256,64)
          && (hex(r.commit,40) || hex(r.commit,64)) && typeof r.reference==='string'
          && /^(recipes|benchmarks|datasets|steps)\//.test(r.reference) && name(r.reference.slice(r.reference.indexOf('/')+1))
          && (r.subject==='' || name(r.subject)) && object(graph.inputs[r.run_id]));
        const key = r.reference+' '+r.subject;
        require(!subjects.has(key));
        subjects.add(key);
        runs.set(r.run_id,r);
        if (r.commit===study.revision) {
          const kind = r.reference.split('/')[0];
          counts[kind==='recipes'||kind==='benchmarks' ? kind : 'other']++;
          terms.push(r.run_id,r.reference,r.subject,r.content_sha256);
        }
      }
      require(Object.keys(counts).every(k=>counts[k]===receipt[k]));
      for (const [id,row] of runs) {
        const inputs = Object.entries(graph.inputs[id]).sort(([a],[b])=>
          Number(b==='{recipe}')-Number(a==='{recipe}') || (a<b ? -1 : a>b ? 1 : 0));
        require(inputs.length<=32+Number(Object.hasOwn(graph.inputs[id],'{recipe}')));
        for (const [key,e] of inputs) {
          require(object(e) && Object.keys(e).length===3 && runs.has(e.run_id) && runs.get(e.run_id).reference===e.reference
            && /^(recipes|datasets|steps)\//.test(e.reference) && (e.output===null || role(e.output)));
          require(key==='{recipe}' ? row.subject && row.reference.startsWith('benchmarks/')
            && e.reference.startsWith('recipes/') && e.output===null : role(key));
        }
        const identity = study.project+' '+id;
        const signature = JSON.stringify([row.reference,row.subject,row.commit,row.content_sha256,
          inputs.map(([key,e])=>[key,e.run_id,e.output])]);
        // Inventories overlap. Share one consistent record within this file and project,
        // but keep each study's own choices for search and the run selector.
        if (!identities.has(identity)) {
          identities.set(identity,{project:study.project,signature,row,inputs,consumers:[],copies:new Set()});
        }
        const run = identities.get(identity);
        require(run.signature===signature);
        run.copies.add(digest);
        all.set(id,run);
      }
    }
    const local = [...all.values()].filter(item=>item.row.commit===study.revision);
    if (local.length) {
      terms.push('recorded runs');
      recorded.set(study,{all,local});
      for (const item of local) item.producer = item.producer===undefined ? study : null;
    }
    return terms.join(' ');
  }

  function connectRuns(identities, require) {
    // Traverse from sources without recursing through user-supplied paths.
    const pending = [], remaining = new Map();
    for (const run of identities.values()) {
      remaining.set(run,run.inputs.length);
      if (!run.inputs.length) pending.push(run);
      for (const [key,e] of run.inputs) {
        const input = identities.get(run.project+' '+e.run_id);
        input.consumers.push({key,run,output:e.output});
      }
    }
    for (const item of pending) for (const {run} of item.consumers) {
      remaining.set(run,remaining.get(run)-1);
      if (!remaining.get(run)) pending.push(run);
    }
    require(pending.length===identities.size);
  }

  function indexSources(studies, require, text) {
    const owners = new Map(), remaining = new Map();
    const key = (s,id) => s.project+' '+id;
    for (const study of studies.values()) {
      for (const item of recorded.get(study)?.local || []) {
        if (!item.row.subject || !item.row.reference.startsWith('benchmarks/')) continue;
        const id = key(study,item.row.run_id);
        owners.set(id,owners.has(id) ? null : {study,item});
      }
    }
    let count = 0;
    for (const study of studies.values()) {
      if (study.sourceLinks === undefined) continue;
      require(Array.isArray(study.sourceLinks));
      const seen = new Set();
      for (const link of study.sourceLinks) {
        require(link && Object.keys(link).length===3 && text(link.run) && text(link.sha256)
          && /^[a-f0-9]{64}$/.test(link.sha256) && Array.isArray(link.sources) && link.sources.length);
        const consumer = owners.get(key(study,link.run));
        const pair = link.run+' '+link.sha256;
        count += link.sources.length;
        require(count<=4096 && consumer?.study===study && !seen.has(pair)
          && new Set(link.sources).size===link.sources.length);
        seen.add(pair);
        for (const id of link.sources) {
          require(text(id));
          const source = owners.get(key(study,id));
          require(source && source!==consumer);
          (consumer.item.declaredSources ??= []).push({target:source,digest:link.sha256});
          (source.item.derivedUses ??= []).push({target:consumer,digest:link.sha256});
          if (!remaining.has(source)) remaining.set(source,0);
          remaining.set(consumer,(remaining.get(consumer) || 0)+1);
        }
      }
    }
    const ready = [...remaining.keys()].filter(node=>!remaining.get(node));
    for (const node of ready) for (const {target} of node.item.derivedUses || []) {
      remaining.set(target,remaining.get(target)-1);
      if (!remaining.get(target)) ready.push(target);
    }
    require(ready.length===remaining.size);
  }

  function index(rows, filename) {
    function require(value) { if (!value) throw Error('Incomplete map'); }
    function text(s) { return typeof s === 'string' && s.length > 0; }
    function named(items) {
      require(Array.isArray(items));
      const byId = new Map();
      for (const item of items) {
        require(text(item.id) && text(item.title) && !byId.has(item.id));
        byId.set(item.id, {...item, parents:[], children:[], peers:new Set()});
      }
      return byId;
    }
    function link(parent, child, label, reverse = label) {
      require(parent && parent !== child);
      child.parents.push({other:parent, label});
      parent.children.push({other:child, label:reverse});
    }
    function local(items) {
      for (const item of items.values()) {
        for (const [id,kinds] of Object.entries(item.links)) {
          require(Array.isArray(kinds) && kinds.length && kinds.every(text));
          link(items.get(id), item, kinds.join(' + '));
        }
        if (item.comparedWith === undefined) continue;
        require(Array.isArray(item.comparedWith) && item.comparedWith.length <= 50);
        for (const id of item.comparedWith) {
          const peer = items.get(id);
          require(peer && peer !== item);
          item.peers.add(peer);
          peer.peers.add(item);
        }
      }
    }
    const studies = named(rows);
    require(studies.size);
    indexReviews(studies,require);
    local(studies);
    const revisions = new Map(), identities = new Map();
    for (const s of studies.values()) {
      const results = s.savedResults === undefined ? [] : s.savedResults;
      require(Array.isArray(results));
      const inventories = new Set();
      for (const r of results) {
        require(r && Object.keys(r).length === 6 && text(r.project) && /^[a-f0-9]{32}$/.test(r.project)
          && r.project === s.project && text(r.revision) && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(r.revision)
          && r.revision === s.revision && text(r.sha256) && /^[a-f0-9]{64}$/.test(r.sha256)
          && !inventories.has(r.sha256) && (r.recipes || r.benchmarks || r.other)
          && [r.recipes,r.benchmarks,r.other].every(n=>Number.isSafeInteger(n) && n>=0 && n<=16777216));
        inventories.add(r.sha256);
      }
      const terms = [];
      if (inventories.size) terms.push('saved results', [...inventories].join(' '));
      if (s.runGraphs !== undefined) terms.push(indexRuns(s,results,identities,require));
      if (s.inputMatches !== undefined) terms.push(inputSearch(s,require));
      if (terms.length) resultSearch.set(s,terms.join(' '));
      s.gitEarlier = []; s.gitLater = [];
      for (const key of ['gitBranches','gitParents','gitFirstParentPath']) {
        if (s[key] !== undefined) require(Array.isArray(s[key]) && s[key].every(text));
      }
      const records = s.projectBackups === undefined ? [] : s.projectBackups;
      require(Array.isArray(records));
      const digests = new Set();
      for (const r of records) {
        require(r && Object.keys(r).length === 6 && text(r.project) && /^[a-f0-9]{32}$/.test(r.project)
          && r.project === s.project && text(r.revision) && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(r.revision)
          && r.revision === s.revision && text(r.sha256) && /^[a-f0-9]{64}$/.test(r.sha256)
          && !digests.has(r.sha256) && [r.runs,r.products,r.checkpoints].every(n=>Number.isSafeInteger(n) && n>=0)
          && r.products <= r.runs);
        digests.add(r.sha256);
      }
      const totals = s.publishedCheckpoints === undefined ? {} : s.publishedCheckpoints;
      require(totals && typeof totals === 'object' && !Array.isArray(totals)
        && Object.keys(totals).every(key=>digests.has(key)));
      for (const r of records) {
        if (Object.hasOwn(totals,r.sha256)) {
          require(Number.isSafeInteger(totals[r.sha256]) && totals[r.sha256] >= r.checkpoints);
        }
      }
      indexPreparations(s, require);
      s.projectBackups = records;
      s.backupDigests = [...digests].join(' ');
      s.hasCheckpoint = records.some(r=>(totals[r.sha256] ?? r.checkpoints) > 0);
      s.branchLabel = s.gitBranches?.join(', ');
      // A single repository revision can contain multiple studies.
      if (text(s.revision)) revisions.set(s.revision,revisions.has(s.revision) ? null : s);
    }
    for (const s of studies.values()) {
      function related(hash, distance) {
        const other = revisions.get(hash);
        if (!other || other === s) return;
        s.gitEarlier.push({other,label:distance === 1 ? 'Parent' : distance+' commits earlier'});
        other.gitLater.push({other:s,label:distance === 1 ? 'Child' : distance+' commits later'});
      }
      for (const parent of s.gitParents || []) related(parent,1);
      const path = s.gitFirstParentPath || [];
      const i = path.findIndex(hash => revisions.has(hash));
      if (i > 0 && !s.gitParents?.includes(path[i])) related(path[i],i+1);
    }
    findForks(studies.values(), revisions);
    for (const study of studies.values()) {
      study.filename = filename;
      study.models = named(study.models);
      local(study.models);
      for (const model of study.models.values()) model.study = study;
    }
    connectRuns(identities,require);
    indexSources(studies,require,text);
    // Resolve a recipe only within this file, project and producing revision.
    const producers = new Map();
    for (const s of studies.values()) for (const m of s.models.values()) {
      const key = [s.project,s.revision,m.id].join(' ');
      producers.set(key,producers.has(key) ? null : m);
    }
    for (const run of identities.values()) {
      run.owner = producers.get([run.project,run.row.commit,run.row.reference].join(' '));
    }
    for (const study of studies.values()) for (const m of study.models.values()) {
      const src = m.origin;
      if (!src) continue;
      const supplier = studies.get(src.study);
      require(supplier && text(src.project_id) && supplier.project === src.project_id &&
        text(src.run_id) && text(src.import_run_id));
      link(supplier.models.get(src.reference), m, 'Imported from', 'Copied to');
    }
    return [...studies.values()];
  }

  async function read(file) {
    // Read the data block as plain text. Never parse markup, follow paths or execute the page.
    const raw = await file.text(), start = raw.indexOf(marker);
    if (start >= 0 && raw.trimStart().startsWith('<')) {
      const first = start + marker.length, end = raw.indexOf('</script>', first);
      if (end < 0) throw Error('Missing data');
      return index(JSON.parse(raw.slice(first, end)), file.name);
    }
    const data = JSON.parse(raw);
    if (data.format !== format) throw Error('Unknown map');
    return index(data.studies, file.name);
  }

  // Group by the first visible local parent. The inspector retains all roles.
  // A filtered list or overlapping relationships must never hide a model.
  function* branches(list) {
    const visible = new Set(list), groups = new Map(), seen = new Set();
    for (const m of list) {
      const parent = m.parents.find(edge => visible.has(edge.other))?.other;
      if (!groups.has(parent)) groups.set(parent, []);
      groups.get(parent).push(m);
    }
    const stack = (groups.get(undefined) || []).concat(list).reverse().map(m => [m,0]);
    while (stack.length) {
      const [m,depth] = stack.pop();
      if (seen.has(m)) continue;
      seen.add(m);
      yield [m,depth];
      const children = groups.get(m) || [];
      for (let i = children.length-1; i >= 0; i--) stack.push([children[i],depth+1]);
    }
  }

  // Only exact inventory references carry a warning. History and comparisons stay independent.
  const reviews = new WeakMap();
  function indexReviews(studies, require) {
    const affected = new Map(), consumers = new Map(), queue = [];
    const identity = (project,revision) => {
      require(typeof project === 'string' && /^[a-f0-9]{32}$/.test(project) &&
        typeof revision === 'string' && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(revision));
      return project+'/'+revision;
    };
    for (const study of studies.values()) {
      const record = study.exclusion;
      if (record === undefined) continue;
      require(record && Object.keys(record).length === 3 && record.project === study.project &&
        record.revision === study.revision && typeof record.reason === 'string' && record.reason.trim() &&
        [...record.reason].length <= 500 && !/[\p{C}\p{Z}]/u.test(record.reason.replaceAll(' ','')));
      const key = identity(study.project,study.revision);
      if (affected.has(key)) require(affected.get(key).reason === record.reason);
      else {
        affected.set(key,{source:study,reason:record.reason,distance:0});
        queue.push(key);
      }
    }
    if (!queue.length) return;
    for (const study of studies.values()) {
      if (!study.revision || study.inventorySources === undefined) continue;
      require(Array.isArray(study.inventorySources));
      for (const input of study.inventorySources) {
        require(Array.isArray(input?.revisions));
        for (const revision of input.revisions) {
          const key = identity(input.project,revision);
          if (!consumers.has(key)) consumers.set(key,[]);
          consumers.get(key).push(identity(study.project,study.revision));
        }
      }
    }
    for (const key of queue) {
      const parent = affected.get(key);
      for (const child of consumers.get(key) || []) {
        if (affected.has(child)) continue;
        affected.set(child,{...parent,distance:parent.distance+1});
        queue.push(child);
      }
    }
    for (const study of studies.values()) {
      const alert = affected.get(study.project+'/'+study.revision);
      if (alert) reviews.set(study,{...alert,label:alert.distance ? 'Review excluded source' : 'Excluded from conclusions'});
    }
  }

  function download(study) {
    const json = JSON.stringify({format,studies:[study]}, null, 2);
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([json], {type:'application/json'}));
    a.download = study.title + '.map.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }

  // The diagram is local to one saved study. Imports stay explicit links to other studies.
  function diagram(host, study, model, pick) {
    host.replaceChildren();
    if (!model) return;
    if (study.models.size > 256) {
      host.textContent = 'Large study · Select a model in the list to trace its family.';
      return;
    }
    const models = [], inputs = [], comparisons = [];
    const names = [...study.models.keys()].map(id=>id.replace(/^recipes\//,''));
    const short = name => {
      if (name.length <= 16) return name;
      const suffix = name.split('-').slice(-2).join('-');
      if (suffix.length <= 16 && names.filter(n=>n.endsWith(suffix)).length === 1) return suffix;
      return name.slice(0,7)+'…'+name.slice(-8);
    };
    for (const [m] of branches([...study.models.values()])) {
      const links = Object.entries(m.links);
      const parent = links.find(([,roles])=>roles.includes('Design') || roles.includes('Checkpoint'))?.[0];
      for (const [from] of links) if (from !== parent) inputs.push({from,to:m.id});
      for (const peer of m.peers) if (m.id < peer.id) comparisons.push({from:m.id,to:peer.id});
      const name = m.id.replace(/^recipes\//,'');
      models.push({id:m.id,title:m.title,parent,kind:window.TuldokProject.UNSET,
        short:short(name)});
    }
    const graph = window.LabTree.build({models,sections:[{title:study.title,models,up:[]}],inputs,comparisons});
    const canvas = document.createElement('div');
    canvas.className = 'tree-map';
    host.append(canvas);
    const view = window.LabTree.renderMap(canvas,graph,{selected:model.id,onSelect:id=>pick(study,study.models.get(id))});
    canvas.querySelector('svg').setAttribute('aria-label','Saved branches and inputs for '+study.title);
    view.scrollTo(model.id,false);
  }

  function open(data, selected, go, query = '') {
    const box = dialog = document.createElement('dialog');
    box.id = 'research-library';
    box.setAttribute('aria-labelledby','library-title');
    const add = (parent,tag,cls,value) => {
      const node = document.createElement(tag);
      if (cls) node.className = cls;
      if (value != null) node.textContent = value;
      parent.append(node);
      return node;
    };
    const button = (parent,label,action,cls = 'btn sm') => {
      const b = add(parent,'button',cls,label);
      b.type = 'button';
      b.addEventListener('click', action);
      return b;
    };
    const header = add(box,'div','library-head');
    add(header,'h2',null,'Research library').id = 'library-title';
    const file = add(header,'input');
    file.type = 'file'; file.accept = '.html,.json'; file.multiple = true; file.hidden = true;
    const choose = button(header,'Open maps…',()=>file.click());
    const current = snapshot(data);
    const [here] = index([current], 'Open project');
    button(header,'Save project map',()=>download(current));
    const returnToProject = () => pick(here,liveModel,false);
    const forget = button(header,'Clear files',()=>{ saved = []; returnToProject(); });
    const back = button(header,'Back to open project',returnToProject,'btn sm library-return');
    button(header,'Close',()=>box.close());
    const intro = add(box,'p');
    intro.textContent = desktop.length ? 'Read-only collection · Choose a study to see its family tree. Solid branches show designs or checkpoints. Select a model for its inputs, comparisons and imports.'
      : 'Open Research map.html or select saved project maps together. Files stay in this tab. Save the open project’s names, IDs, relationships and import records as seen here. Includes unsaved edits. Excludes drafts and comparison notes.';
    if (desktop.some(s=>s.savedResults?.length)) intro.textContent += ' Search “Saved results” for archived outputs or “Recorded runs” for input links.';
    const error = add(box,'p','failure'); error.setAttribute('role','alert');
    if (failed) error.textContent = 'Cannot read the desktop collection. Open a saved map here or check the launcher’s JSON file.';
    const tools = add(box,'div','library-tools');
    let overview;
    const branchButton = button(tools,'Study branches',()=>toggleBranches('study'),'btn sm library-show-branches');
    const gitButton = button(tools,'Git branches',()=>toggleBranches('git'),'btn sm library-show-git');
    const coverage = add(tools,'select','library-backups');
    coverage.setAttribute('aria-label','Filter studies by recorded backups');
    for (const [key,label] of [['','All studies'],['backup','Backup recorded'],
        ['checkpoint','With checkpoints'],['missing','No backup listed']]) {
      add(coverage,'option',null,label).value = key;
    }
    coverage.addEventListener('change',()=>{ preferFamily = false; paint(); });
    const search = add(tools,'input');
    if (desktop.length) search.value = query;
    search.type = 'search'; search.placeholder = 'Find a study, model, seed or run ID';
    search.setAttribute('aria-label',search.placeholder);
    const outline = add(box,'div','library-outline');
    const tree = add(box,'div','library-tree');
    const grid = add(box,'div','library-grid');
    const studies = add(grid,'div','library-studies');
    const explorer = add(grid,'div','library-explorer');
    const switcher = add(explorer,'div','library-switch');
    const models = add(explorer,'div','library-models');
    const family = add(explorer,'div','library-family');
    const versions = add(explorer,'div');
    const detail = add(grid,'div','library-detail'); detail.tabIndex = -1;
    let study = here, model = here.models.get(selected) || here.models.values().next().value;
    let liveModel = model, preferFamily = false, branchSource;
    function switchView(show) {
      preferFamily = show;
      paint();
      switcher.querySelector('[aria-pressed=true]').focus();
    }
    const showModels = button(switcher,'Models',()=>switchView(false),'btn sm library-show-models');
    const showFamily = button(switcher,'Study family',()=>switchView(true),'btn sm library-show-family');

    function pick(s,m,focusModel = !!m,follow = false,runQuery = '') {
      preferFamily = follow;
      if (s !== study) branchSource = undefined;
      study = s; model = m || s.models.values().next().value;
      search.value = runQuery; error.textContent = '';
      if (!included(s) || s === here) coverage.value = '';
      paint();
      const panel = versions.childElementCount || family.childElementCount ? explorer : focusModel ? detail : models;
      (panel.querySelector('[aria-current]') || versions.querySelector('button') || panel).focus();
      if (window.innerWidth < 760) {
        (panel === detail ? detail : explorer).scrollIntoView({block:'start'});
        const row = models.querySelector('[aria-current]');
        if (panel === detail && row) {
          // Leave the selected recipe immediately above its details on small screens.
          explorer.scrollTop -= explorer.getBoundingClientRect().bottom - row.getBoundingClientRect().bottom - 8;
          box.scrollTop -= Math.max(0, box.getBoundingClientRect().top + 8 - row.getBoundingClientRect().top);
        }
      }
    }

    function currentStudy() {
      const current = add(family,'div','library-focus',study.title);
      current.tabIndex = -1;
      current.setAttribute('aria-current','true');
      add(current,'small',null,'Selected study');
    }

    function studyReference(other) {
      return typeof other.revision === 'string' && other.revision ? other.revision.slice(0,10) : other.id;
    }

    function studyFamily(gitOnly) {
      const visit = other => pick(other,undefined,false,!gitOnly || preferFamily);
      const group = (title,cls,edges) => {
        if (!edges.length) return;
        const section = add(family,'section',cls);
        add(section,'h3',null,title);
        for (const {other,label} of edges) {
          const row = button(section,other.title,()=>visit(other),'library-row');
          add(row,'small',null,studyReference(other));
          if (label) add(row,'small','library-role',label);
        }
      };
      if (gitOnly) {
        add(family,'h3',null,'Git history');
        add(family,'p',null,'These revisions share source history. Check model inputs for weight transfers.');
        group('Earlier Git revisions','library-git-earlier',study.gitEarlier);
        currentStudy();
        group('Later Git revisions','library-git-later',study.gitLater);
        return;
      }
      // Work backwards until the path forks. Keep all alternatives visible
      // instead of turning an arbitrary source into a primary ancestor.
      const chain = [], seen = new Set([study]);
      let head = study;
      while (head.parents.length === 1 && !seen.has(head.parents[0].other)) {
        const edge = head.parents[0];
        chain.push(edge);
        head = edge.other;
        seen.add(head);
      }
      add(family,'h3',null,'Study family');
      add(family,'p',null,'These links describe research history. Check model inputs for weight transfers.');
      if (head.parents.some(e=>seen.has(e.other))) add(family,'p','failure','Cycle in the saved study links.');
      group('Earlier sources','library-earlier library-fork',head.parents);
      group('Study path','library-earlier library-chain',chain.reverse());
      currentStudy();
      if (!study.parents.length && !study.children.length && !study.peers.size) {
        add(family,'p',null,'No source, follow-up or comparison recorded for this study.');
      }
      group('Follow-ups · '+study.children.length,'library-later',study.children);
      group('Compared studies','library-peers',Array.from(study.peers,other=>({other})));
    }

    function projectStudies(entries) {
      const group = add(versions,'div','library-project-studies');
      add(group,'h3',null,'Saved studies for this project');
      add(group,'p',null,'These entries share the open project ID. Choose one to see its recorded history.');
      for (const entry of entries) {
        const row = button(group,entry.title,()=>pick(entry,undefined,false,true),'library-row');
        const revision = typeof entry.revision === 'string' && entry.revision.slice(0,10);
        const captured = typeof entry.captured === 'string' && entry.captured;
        add(row,'small',null,[entry.branchLabel,revision || captured || entry.id].filter(Boolean).join(' · '));
        add(row,'small',null,entry.filename);
      }
    }

    function studyBranches(git) {
      const entries = [...saved,...desktop];
      const parents = s => git ? s.gitEarlier : s.parents;
      const children = s => git ? s.gitLater : s.children;
      const starts = entries.filter(s=>!parents(s).length);
      const groups = new Map(), isolated = [];
      for (const s of starts) {
        const key = git && s.gitFork ? s.gitFork.ancestor : s;
        if (!groups.has(key)) groups.set(key,[]);
        groups.get(key).push(s);
      }
      for (const [key,group] of groups) {
        if (group.length === 1 && !children(group[0]).length) {
          groups.delete(key);
          isolated.push(group[0]);
        }
      }
      const count = entries.length === 1 ? '1 saved study' : entries.length+' saved studies';
      const points = groups.size === 1 ? '1 starting point' : groups.size+' starting points';
      add(outline,'h3',null,(git ? 'Git branches · ' : '')+count+' · '+points);
      add(outline,'p',null,git
        ? 'Expand a revision to see where the code branched. A shared Git ancestor is a commit without a saved study. Check model inputs for weight transfers.'
        : 'Expand a starting point to see follow-ups. Choose a study to inspect its sources and models. Check model inputs for weight transfers.');

      const seen = new Set(isolated);
      let selectedRow;
      function row(host,s,depth,source,role) {
        const b = button(host,s.title,()=>{
          pick(s,undefined,false,true);
          branchSource = {git,source};
        },'library-row');
        if (s === study && !selectedRow && (!branchSource || git !== branchSource.git || source === branchSource.source)) {
          selectedRow = b;
          b.setAttribute('aria-current','true');
          host.open = true;
        }
        if (depth) {
          b.classList.add('library-branch');
          b.style.setProperty('--depth',String(Math.min(depth,5)));
          add(b,'small','library-source','From '+source.title+' · '+role);
        }
        const identity = typeof s.revision === 'string' && s.revision.slice(0,10);
        const count = s.models.size;
        const info = [count+' model'+(count === 1 ? '' : 's'), identity || s.id, s.filename];
        if (git && s.branchLabel) info.unshift('Seen on '+s.branchLabel);
        if (git && !source && s.gitFork && groups.get(s.gitFork.ancestor)?.length > 1) {
          const n = s.gitFork.distance;
          info.unshift(n === 1 ? '1 commit later' : n+' commits later');
        }
        if (parents(s).length > 1) info.unshift(parents(s).length+(git ? ' earlier revisions' : ' sources'));
        if (seen.has(s) && children(s).length) info.unshift(git ? 'Later revisions shown above' : 'Follow-ups shown above');
        add(b,'small',null,info.join(' · '));
      }

      function section(title,preview) {
        const group = add(outline,'details');
        const summary = add(group,'summary',null,title);
        if (preview) add(summary,'small',null,preview);
        return group;
      }

      function walk(group,start) {
        // Show every edge, including additional sources of a shared study.
        // Expand each study once so joins and cycles cannot multiply paths.
        const stack = [{other:start,depth:0}];
        while (stack.length) {
          const {other,depth,source,label} = stack.pop();
          row(group,other,depth,source,label);
          if (seen.has(other)) continue;
          seen.add(other);
          const edges = children(other);
          for (let i = edges.length-1; i >= 0; i--) {
            stack.push({...edges[i],source:other,depth:depth+1});
          }
        }
      }

      for (const [key,group] of groups) {
        const fork = group.length > 1;
        const title = fork ? 'Shared Git ancestor · '+key.hash : group[0].title;
        const next = fork ? group : children(group[0]).map(edge=>edge.other);
        const preview = next.slice(0,3).map(s=>s.title);
        if (next.length > 3) preview.push('+'+(next.length-3)+' more');
        const host = section(title,preview.join(' · '));
        for (const root of group) walk(host,root);
      }
      if (seen.size < entries.length) {
        const group = section('No starting point','Check the saved links for cycles');
        for (const s of entries) if (!seen.has(s)) walk(group,s);
      }
      if (isolated.length) {
        const group = git ? section('No Git links · '+isolated.length,'Check study branches and model inputs separately.')
          : section('No study links · '+isolated.length,'These studies may still have Git history or model inputs.');
        for (const s of isolated) row(group,s,0);
      }
      return selectedRow || outline.querySelector('summary');
    }

    function toggleBranches(view) {
      showBranches(view === overview ? null : view);
    }

    function showBranches(view) {
      overview = view;
      const show = !!view;
      for (const [control,key,title] of [[branchButton,'study','Study branches'],[gitButton,'git','Git branches']]) {
        control.textContent = key === view ? 'Back to study list' : title;
        control.setAttribute('aria-expanded',String(key === view));
      }
      intro.hidden = show;
      outline.hidden = !show;
      coverage.hidden = show || ![...saved,...desktop].some(s=>s.projectBackups.length);
      grid.hidden = tree.hidden = search.hidden = show;
      outline.replaceChildren();
      if (show) {
        outline.scrollTop = 0;
        studyBranches(view === 'git').focus();
      }
    }

    function included(s) {
      if (coverage.value === 'backup') return s.projectBackups.length > 0;
      if (coverage.value === 'checkpoint') return s.hasCheckpoint;
      if (coverage.value === 'missing') return s !== here && !s.projectBackups.length;
      return true;
    }

    function runPanel(index, query, selectedModel) {
      const {all,local} = index;
      const label = r => [r.reference,r.subject].filter(Boolean).join(' · ');
      const target = local.find(r=>r.row.run_id===query || r.row.content_sha256===query)
        || local.find(r=>r.row.reference===selectedModel?.id) || local[0];
      const block = add(detail,'section','library-runs');
      add(block,'h4',null,'Recorded runs · '+local.length+' at this revision');
      const choose = add(block,'select','library-row');
      choose.setAttribute('aria-label','Inspect a recorded run');
      const info = add(block,'div','library-run-details');
      for (const item of [...local,...[...all.values()].filter(r=>r.row.commit!==study.revision)]) {
        const r = item.row;
        const option = add(choose,'option',null,label(r)+' · '+r.run_id.slice(0,10)
          +(r.commit===study.revision ? '' : ' · revision '+r.commit.slice(0,8)));
        option.value = r.run_id;
      }
      choose.addEventListener('change',()=>show(all.get(choose.value)));
      function openRun(destination,item) {
        pick(destination,null,false,false,item.row.run_id);
        const selector = detail.querySelector('.library-runs select');
        selector.focus();
        selector.scrollIntoView({block:'nearest'});
      }
      function show(item, focus=false) {
        const {row,inputs,consumers,copies,owner,producer} = item;
        info.replaceChildren();
        choose.value = row.run_id;
        add(info,'strong','library-run-label',label(row));
        add(info,'code','library-run-id',row.run_id);
        add(info,'small',null,row.commit===study.revision ? 'This revision' : 'Another revision');
        add(info,'code','library-run-commit',row.commit);
        if (owner && owner!==selectedModel && owner.study===producer) {
          const b = button(info,'Open recipe · '+owner.title,()=>openRun(owner.study,item),'library-row library-run-model');
          if (owner.study!==study) add(b,'small',null,owner.study.title);
        } else if (producer && producer!==study) {
          button(info,'Open producing study · '+producer.title,()=>openRun(producer,item),'library-row library-run-study');
        } else if (owner && owner!==selectedModel) {
          button(info,'View recipe design · '+owner.title,()=>pick(owner.study,owner),'library-row library-run-model');
        }
        function edge(other,key,output,direction) {
          const role = key==='{recipe}' ? 'Subject model' : key+(output ? ' · '+output : '');
          const title = role+' → '+label(other.row), cls = 'library-row library-run-'+direction;
          const destination = direction==='consumer' ? other.producer : null;
          let b;
          if (destination && destination!==study) {
            b = button(info,title,()=>openRun(destination,other),cls);
            add(b,'small',null,destination.title);
          } else if (all.has(other.row.run_id)) {
            b = button(info,title,()=>show(other,true),cls);
          } else {
            b = add(info,'div',cls,title);
            add(b,'small',null,'No unique producing study · revision '+other.row.commit.slice(0,8));
          }
          add(b,'small',null,other.row.run_id);
        }
        add(info,'h4',null,inputs.length ? 'Inputs · '+inputs.length : 'No recorded inputs');
        for (const [key,e] of inputs) edge(all.get(e.run_id),key,e.output,'input');
        if (consumers.length) {
          add(info,'h4',null,'Used by · '+consumers.length);
          for (const {key,run,output} of consumers) edge(run,key,output,'consumer');
        }
        function declared(links,title,kind) {
          if (!links) return;
          add(info,'h4',null,title+' · '+links.length);
          add(info,'p',null,'Declared by the researcher. Verify the transformation separately.');
          for (const {target,digest} of links) {
            const r = target.item.row;
            const b = button(info,label(r),()=>openRun(target.study,target.item),'library-row library-run-'+kind);
            add(b,'small',null,target.study.title);
            add(b,'small',null,r.run_id);
            const file = add(info,'details');
            add(file,'summary',null,'Committed file SHA-256');
            add(file,'code',null,digest);
          }
        }
        declared(item.declaredSources,'Declared source evaluations','declared-source');
        declared(item.derivedUses,'Declared uses in later evaluations','derived');
        const evidence = add(info,'details');
        add(evidence,'summary',null,'Output and inventory digests');
        add(evidence,'small',null,'Output tree SHA-256');
        add(evidence,'code',null,row.content_sha256);
        add(evidence,'small',null,'products.json SHA-256 · '+copies.size+' in this Map');
        for (const digest of copies) add(evidence,'code',null,digest);
        add(evidence,'p',null,'These links record product use at export. Verify the files again before use. Checkpoint continuation requires separate evidence.');
        if (focus) {
          choose.focus();
          block.scrollIntoView({block:'nearest'});
        }
      }
      show(target);
    }

    function paint() {
      branchButton.hidden = !(saved.length || desktop.length);
      gitButton.hidden = ![...saved,...desktop].some(s=>s.gitEarlier.length || s.gitFork || s.branchLabel);
      showBranches(null);
      forget.hidden = !saved.length;
      tree.replaceChildren(); studies.replaceChildren(); models.replaceChildren(); detail.replaceChildren();
      family.replaceChildren(); versions.replaceChildren(); switcher.hidden = true;
      const q = search.value.trim().toLowerCase();
      const options = new Map();
      for (const s of [here,...saved,...desktop]) {
        if (!included(s)) continue;
        const all = matches(s,q), list = [...s.models.values()].filter(m => all || matches(m,q));
        if (all || list.length) options.set(s,list);
      }
      add(studies,'h3',null,!q && !coverage.value && options.size > 1 ? 'Open project + '+(options.size-1)+' saved' : 'Study entries · '+options.size);
      if (!options.size) {
        back.hidden = false;
        add(studies,'p',null,'No matches. Clear the search or change the filter.');
        return;
      }
      const producers = [...options.keys()].filter(s=>recorded.get(s)?.all.get(q)?.row.commit === s.revision && s.revision);
      if (producers.length && !producers.includes(study)) {
        study = producers[0];
        branchSource = undefined;
      }
      if (!options.has(study)) {
        study = options.keys().next().value;
        branchSource = undefined;
      }
      back.hidden = study === here;
      for (const [s,visible] of options) {
        const producer = producers.includes(s);
        const b = button(studies,s.title,()=>pick(s,visible[0],producer,false,producer ? q : ''),'library-row');
        if (producer) add(b,'small','library-run-source','Produced the searched run');
        if (reviews.has(s)) add(b,'small','library-review',reviews.get(s).label);
        add(b,'small',null,s.filename);
        if (recorded.has(s)) add(b,'small',null,'Recorded runs · '+recorded.get(s).local.length);
        else if (s.savedResults?.length) add(b,'small',null,'Saved results');
        if (s.inputMatches) add(b,'small',null,'Matched inputs · '+s.inputMatches.matched+' of '+s.inputMatches.files);
        if (s.branchLabel) add(b,'small',null,'Seen on '+s.branchLabel);
        if (s.projectBackups.length) add(b,'small',null,s.hasCheckpoint ? 'Backup with checkpoints' : 'Backup recorded');
        if (s === study) b.setAttribute('aria-current','true');
      }
      const list = options.get(study);
      if (!list.includes(model)) model = list[0];
      const index = recorded.get(study);
      const hit = index?.local.find(r=>r.row.run_id===q || r.row.content_sha256===q);
      if (hit) {
        const subject = hit.inputs.find(([key])=>key==='{recipe}');
        const fit = subject ? index.all.get(subject[1].run_id) : hit;
        model = fit.owner?.study===study ? fit.owner : undefined;
      }
      const linked = !!(study.parents.length || study.children.length || study.peers.size);
      const gitOnly = !linked && !!(study.gitEarlier?.length || study.gitLater?.length);
      // Shared project identity is a way to find records, never a source or weight edge.
      if (study === here) liveModel = model;
      const entries = study === here && here.project
        ? [...saved,...desktop].filter(s=>s.project === here.project) : [];
      const hasHistory = linked || gitOnly || entries.length > 0;
      const history = !model || (!hit && preferFamily && hasHistory);
      switcher.hidden = !model || !hasHistory;
      showFamily.textContent = entries.length ? 'Saved studies · '+entries.length
        : gitOnly ? 'Git history' : 'Study family';
      showModels.textContent = 'Models · '+list.length;
      showFamily.setAttribute('aria-pressed',String(!!history));
      showModels.setAttribute('aria-pressed',String(!history));
      if (history) {
        if (entries.length) projectStudies(entries);
        else studyFamily(gitOnly);
      } else {
        if (study !== here) diagram(tree,study,model,pick);
        add(models,'h3',null,'Models and checkpoints · '+list.length);
        for (const [m,depth] of branches(list)) {
          const b = button(models,m.title,()=>pick(study,m),'library-row');
          if (depth) {
            b.classList.add('library-branch');
            b.style.setProperty('--depth', String(Math.min(depth, 5)));
          }
          add(b,'small',null,m.id);
          if (m === model) b.setAttribute('aria-current','true');
        }
      }
      const fact = (label,value) => {
        if (typeof value === 'string' && value) {
          add(detail,'h4',null,label); add(detail,'code',null,value);
        }
      };
      const relatives = (title,edges,cls) => {
        if (!edges.length) return;
        // The family panel already shows both groups, including all source roles.
        if (history && (edges === study.parents || edges === study.children)) return;
        const group = add(detail,'div',cls);
        add(group,'h4',null,title);
        for (const {other,label} of edges) {
          const target = other.study || other;
          const title = label === other.title || label === 'recipes/'+other.title ? label : label+' · '+other.title;
          const visit = () => other.study ? pick(target,other) : pick(target,undefined,false,history && preferFamily);
          const b = button(group,title,visit,'library-row');
          if (target !== study && other.study) add(b,'small',null,target.title);
        }
      };
      const review = reviews.get(study);
      if (review) {
        const notice = add(detail,'div','library-focus library-review');
        add(notice,'strong',null,review.label);
        add(notice,'p',null,review.reason);
        if (review.distance) {
          add(notice,'p',null,'An inventory path leads to this revision. Check which inputs were actually used.');
          button(notice,review.source.title,()=>pick(review.source,undefined,false,true),'library-row');
        }
      }
      add(detail,'small',null,history ? 'Study details' : study.title);
      add(detail,'h3',null,history ? study.title : model ? model.title : 'Study details');
      if (history) {
        const counts = [[study.models.size,'indexed model or checkpoint','indexed models and checkpoints'],
          [study.parents.length,'source'], [study.children.length,'follow-up'], [study.peers.size,'comparison']];
        const summary = counts.filter(([n])=>n).map(([n,label,many=label+'s'])=>
          n+' '+(n===1 ? label : many)).join(' · ');
        if (summary) add(detail,'p',null,summary);
        fact('Source relationships',[...new Set(study.parents.map(edge=>edge.label))].join(' · '));
      } else if (model) {
        add(detail,'code',null,model.id);
        if (model.unsaved) add(detail,'p',null,'Unsaved changes at capture');
        relatives('Parents and inputs',model.parents,'library-parents');
        if (!model.parents.length) add(detail,'p',null,'No model parent or input recorded.');
        relatives('Branches and uses',model.children,'library-children');
        relatives('Compared with',Array.from(model.peers,other=>({other,label:other.id})),'library-comparisons');
        if (study.project === here.project && here.models.has(model.id)) {
          button(detail,'Show current recipe on Map',()=>{
            if (data.summary?.project_id !== study.project || !data.map?.byId.has(model.id)) {
              error.textContent = 'The recipe changed. Close and reopen the library.'; return;
            }
            box.close(); go('map',model.id);
          },'btn sm primary library-current');
        }
        const src = model.origin || model.savedOrigin;
        if (src) {
          fact('Source project',src.project_id); fact('Source recipe',src.reference);
          fact('Source run',src.run_id); fact('Source revision',src.commit);
          fact('Import run',src.import_run_id); fact('Source product SHA-256',src.content_sha256);
        }
        if (Number.isInteger(model.seed)) fact('Seed',String(model.seed));
        if (model.settingsSha256) fact('Settings file SHA-256',model.settingsSha256);
        for (const [key,value] of Object.entries(model.fields || {})) {
          if (['string','number','boolean'].includes(typeof value)) fact(key,String(value));
        }
        fact('Local source',model.source);
        fact(model.id.startsWith('recipes/') ? 'Recipe SHA-256' : 'Checkpoint SHA-256',model.sha256);
      }
      if (recorded.has(study)) runPanel(recorded.get(study),q,history ? null : model);
      if (!history && study.peers.size) {
        const group = add(detail,'div','library-study-comparisons');
        add(group,'h4',null,'Compared studies');
        for (const other of study.peers) {
          const row = button(group,other.title,()=>pick(other),'library-row');
          add(row,'small',null,studyReference(other));
        }
      }
      relatives('Earlier studies',study.parents);
      relatives('Follow-up studies',study.children);
      if (study.branchLabel) fact('Observed Git branches',study.branchLabel);
      if (!(history && gitOnly) && (study.gitEarlier?.length || study.gitLater?.length)) {
        add(detail,'p',null,'Git history tracks source changes. It does not establish which weights were used.');
        relatives('Earlier Git revisions',study.gitEarlier,'library-git-earlier');
        relatives('Later Git revisions',study.gitLater,'library-git-later');
      }
      if (study.savedResults?.length) {
        add(detail,'h4',null,'Saved results for this revision');
        add(detail,'p',null,'Each inventory lists outputs from this project and commit. Copies can overlap. Verify the files before use. Run history requires a separate project backup.');
        const count = (n,word) => n+' '+word+(n===1 ? '' : 's');
        for (const r of study.savedResults) {
          const block = add(detail,'div','library-results');
          add(block,'p',null,[count(r.recipes,'recipe output'),count(r.benchmarks,'benchmark output'),
            count(r.other,'other output')].join(' · '));
          add(block,'small',null,'products.json SHA-256');
          add(block,'code',null,r.sha256);
        }
      }
      for (const hash of study.gitParents || []) fact('Git parent commit',hash);
      fact('Report in the collection',study.report);
      fact('Project ID',study.project); fact('Indexed revision',study.revision);
      fact('Captured',study.captured);
      if (study.preparations?.length) {
        add(detail,'h4',null,'Replayed inputs');
        add(detail,'p',null,'Preparation reproduced these committed files byte for byte. The runs below were requested during replay. The original execution and any other inputs remain unverified.');
        for (const record of study.preparations) {
          const panel = add(detail,'details','library-preparation');
          add(panel,'summary',null,record.step+' · '+record.sha256.slice(0,12)+' · '+record.runs.length+' run requests');
          panel.open = q.length>=8 && (record.sha256.includes(q) || record.scriptSha256.includes(q));
          for (const [label,digest] of [['Rebuilt file SHA-256',record.sha256],['Preparation file SHA-256',record.scriptSha256]]) {
            add(panel,'small',null,label);
            add(panel,'code',null,digest);
          }
          for (const row of record.runs) {
            const part = add(panel,'details','library-request');
            if (q.length>=8 && (row.run.includes(q) || row.reference===q || row.subject===q)) panel.open = part.open = true;
            add(part,'summary',null,[row.reference,row.subject,row.run.slice(0,10)].filter(Boolean).join(' · '));
            add(part,'code',null,'Run '+row.run);
            add(part,'code',null,'Inventory '+row.inventory);
            add(part,'code',null,'Revision '+row.revision);
            const source = study.inventorySources.find(s=>s.sha256===row.inventory);
            const links = study.parents.filter(({other})=>other.project===source.project && other.revision===row.revision);
            if (links.length===1) {
              const target = links[0].other, model = target.models.get(row.reference);
              button(part,'Open '+target.title,()=>pick(target,model,!!model,!model),'library-row');
            }
          }
        }
      }
      if (study.projectBackups.length) {
        add(detail,'h4',null,'Recorded project backups');
        add(detail,'p',null,'Snapshots can overlap and include runs from other revisions. Match the SHA-256 to your private records and verify the backup before recovery.');
        for (const r of study.projectBackups) {
          const block = add(detail,'div','library-backup');
          const count = (n,word) => n+' '+word+(n===1 ? '' : 's');
          add(block,'p',null,[count(r.runs,'run'),count(r.products,'product')].join(' · '));
          const total = study.publishedCheckpoints?.[r.sha256];
          const interrupted = count(r.checkpoints,'checkpoint')+' from interrupted runs';
          add(block,'p',null,total === undefined ? interrupted+'. Total across all outputs unchecked.'
            : count(total,'published checkpoint')+' in all outputs, including '+r.checkpoints+' from interrupted runs.');
          add(block,'code',null,r.sha256);
        }
      } else if (!coverage.hidden && study !== here) {
        add(detail,'p',null,'No backup listed for this entry. Other copies may exist.');
      }
      if (study.inputMatches) {
        const report = study.inputMatches;
        add(detail,'h4',null,'Matched inputs');
        add(detail,'p',null,report.matched+' of '+report.files+' committed files match saved outputs. '+
          report.ambiguous+' match multiple runs. Counts include scripts and exclude inventories.');
        add(detail,'p',null,'Equal bytes cannot establish which files the analysis read or whether it ran.');
        for (const file of report.matches) {
          const block = add(detail,'details','library-input-match');
          block.open = q.length>=8 && (file.sha256.includes(q) || file.runs.some(r=>r.run.includes(q) || r.reference===q));
          const label = file.runs.length===1 ? file.runs[0].reference : file.runs.length+' possible runs';
          add(block,'summary',null,label+' · '+file.sha256.slice(0,12)+(file.copies>1 ? ' · '+file.copies+' copies' : ''));
          add(block,'small',null,'File SHA-256');
          add(block,'code',null,file.sha256);
          for (const row of file.runs) {
            add(block,'p',null,[row.reference,row.subject].filter(Boolean).join(' · '));
            add(block,'code',null,'Run '+row.run);
            add(block,'code',null,'Project '+row.project);
            add(block,'code',null,row.revision ? 'Revision '+row.revision : 'Scratch or adopted run');
            if (!row.revision) continue;
            const sources = study.parents.filter(({other})=>other.project===row.project && other.revision===row.revision);
            if (sources.length===1) {
              const source = sources[0].other, recipe = source.models.get(row.reference);
              button(block,(recipe ? 'Open recipe in ' : 'Open source study · ')+source.title,
                ()=>pick(source,recipe,!!recipe,!recipe),'library-row');
            }
          }
        }
      }
      if (Array.isArray(study.inventorySources) && study.inventorySources.length) {
        add(detail,'p',null,'A listed inventory identifies a source project. It cannot establish which runs were used.');
        for (const source of study.inventorySources) {
          fact('Inventory project',source?.project);
          if (Array.isArray(source?.revisions)) {
            for (const revision of source.revisions) fact('Recorded revision',revision);
          }
          fact('Inventory SHA-256',source?.sha256);
        }
      }
      detail.scrollTop = 0;
      for (const panel of [studies,explorer]) {
        const row = panel.querySelector('[aria-current]');
        if (!row) continue;
        const top = row.getBoundingClientRect().top - panel.getBoundingClientRect().top;
        const inset = panel === explorer ? switcher.offsetHeight : 0;
        if (top < inset || top + row.offsetHeight > panel.clientHeight) {
          panel.scrollTop += top - inset - (panel.clientHeight - inset)/3;
        }
      }
    }

    file.addEventListener('change',async () => {
      const files = Array.from(file.files); file.value = '';
      if (!files.length) return;
      if (files.length > 64 || files.reduce((n,f)=>n+f.size,0) > 8*1024*1024) {
        error.textContent = 'Select up to 64 maps totalling at most 8 MiB.'; return;
      }
      choose.disabled = forget.disabled = true;
      try {
        const next = (await Promise.all(files.map(read))).flat();
        if (!box.open || dialog !== box) return;
        saved = next; coverage.value = '';
        const match = saved.find(s=>s.project === here.project && s.models.has(selected));
        pick(match || saved[0], match?.models.get(selected));
      } catch {
        error.textContent = 'Could not read the selection. Choose complete Tuldok project maps or Research map.html.';
      } finally { choose.disabled = forget.disabled = false; }
    });
    box.addEventListener('close',()=>{ box.remove(); if (dialog === box) dialog = null; });
    box.addEventListener('keydown',e=>{ if (e.key === 'Escape') e.stopPropagation(); });
    search.addEventListener('input',()=>{ preferFamily = false; paint(); });
    document.body.append(box);
    box.showModal(); paint(); search.focus();
  }
  return {open,label,configured};
})();
