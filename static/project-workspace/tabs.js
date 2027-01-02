'use strict';
// The Data, Train, Benchmarks and Analysis screens, from the mockup's
// screens.js, added to window.LabScreens. Each is a screen like the others
// (main, aside, state, act, data): it shows "Reading…" the first time, reads
// what it needs through window.TuldokProject, then builds its content off the
// page and puts it in place in one step, so a re-render (a sort, a filter, a
// reading that found something changed) keeps the scroll, inside tables too,
// and the focus; a drawer read again for its subject stays on screen until
// its new content replaces it whole (spec-w4.md). Benchmarks can stage paired
// studies. Analysis shows, below the per-case values, the fields the subject's
// run kept (fields.js, spec-d6.md). Train draws the controls of spec-w3.md section 3.1 (actions.js):
// Plan build, a build request's Approve, Decline and Cancel, a run's Cancel
// run and Stop, an environment's Check again, Connect and Disconnect, and it
// shows a running run live, the models served (serving.js), and the machine's Pumas endpoint beside the environments (generate.js);
// it lists first what is planned (the page's drafts
// and the models never built, spec-w3 section 3.2). Data's drawer has Edit;
// the editor itself is editor.js's. Rule: the chrome holds no project words; titles,
// metrics and text come from the project.
(() => {
  const S = window.LabScreens, P = window.TuldokProject, Tree = window.LabTree, C = window.LabCharts, h = C.h, A = window.LabActions;
  const { plural, sect, cell, block, time, bytes, failure, modelState, graphFor, putInPlace, putDrawer, turn } = S.parts;
  const fmt = C.fmtSci;
  const STATISTICS = ['median', 'mean', 'p10', 'p90', 'min', 'max'];
  const COMPARE_MOST = 4;   // models in the compare set (app.js keeps the same bound; spec-t3 section 5.1)
  const nameOfRef = ref => ref.slice(ref.indexOf('/') + 1);
  const seconds = s => s == null ? '' : s < 1 ? '<1 s' : s < 90 ? Math.round(s) + ' s' : s < 5400 ? Math.round(s / 60) + ' min' : (s / 3600).toFixed(1) + ' h';
  const button = (cls, text, onClick) => { const b = h('button', cls, text); b.type = 'button'; if (onClick) b.addEventListener('click', onClick); return b; };
  const better = m => m.better === 'higher' ? 'higher is better' : m.better === 'lower' ? 'lower is better' : 'no better direction';
  const units = m => m.units && m.units !== '1' ? ' (' + m.units + ')' : '';

  /**
   * The pixel width the main area gives its content, for charts drawn before
   * they are on the page: from the drawer's class, not the padding, which may
   * be mid-transition.
   */
  function contentWidth(main) { const left = parseFloat(getComputedStyle(main).paddingLeft) || 20; return Math.max(360, main.clientWidth - left - (main.classList.contains('with-drawer') ? Math.min(420, 0.92 * innerWidth) + 20 : left)); }

  /**
   * Fills main from load() (a promise of what build reads): "Reading…" only
   * when this view has not been painted, the content built off the page and
   * put in place in one step when it is still the newest render of the same
   * view, keeping what spec-w4 R4 lists (screens.js's putInPlace): the scroll
   * of main and of every scrolled element in it, and the focused control (by
   * data-key) with its caret.
   */
  function paint(main, load, build, preview) {
    const view = main._view, mine = main._paint = (main._paint || 0) + 1;
    if (main._painted !== view) {
      const initial = preview?.();
      main.replaceChildren(initial || h('p', 'note', 'Reading…'));
      if (initial) main._painted = view;   // retain an interactive preview while later reads are pending
    }
    main.setAttribute('aria-busy', 'true');
    const done = () => { if (main._paint === mine) main.removeAttribute('aria-busy'); };
    load().then(value => {
      done(); if (main._paint !== mine || main._view !== view) return;
      const width = contentWidth(main), frag = document.createDocumentFragment();
      try { build(frag, value, width); } catch (error) { frag.textContent = ''; failure(frag, error); console.error(error); }
      swap(main, frag); main._painted = view;
    }, error => {
      done(); if (main._paint !== mine || main._view !== view) return;
      const frag = document.createDocumentFragment(); failure(frag, error); swap(main, frag); main._painted = view;
    });
  }
  const swap = (main, frag) => putInPlace(main, frag);
  /**
   * Fills the drawer from load() for the subject id; build(ins, value). Once
   * per id; read again for the subject on screen (app.js marks the drawer
   * with _again after a change), what is on screen stays until the new
   * content is built off the page, then is replaced in one step with the
   * drawer's scroll kept. "Reading…" only for a subject not on screen yet.
   */
  function drawer(aside, id, load, build) {
    if (aside._for === id && !aside._again) return;
    const same = aside._for === id && !!aside.firstChild, mine = turn(aside);
    aside._for = id;
    if (!same) { aside.textContent = ''; aside.appendChild(h('p', 'note', 'Reading…')); }
    const live = () => aside._turn === mine && aside._for === id;
    load().then(value => { if (!live()) return; const ins = h('div', 'inspector'); try { build(ins, value); } catch (error) { failure(ins, error); } putDrawer(aside, ins); },
      error => { if (!live()) return; const frag = document.createDocumentFragment(); failure(frag, error); putDrawer(aside, frag); });
  }
  const closeDrawer = aside => { aside.textContent = ''; aside._for = null; return false; };
  const setup = () => { const dl = h('dl', 'setup'); return { dl, put(k, v, cls) { dl.appendChild(h('dt', null, k)); const dd = h('dd', cls || null); if (typeof v === 'string') dd.textContent = v; else if (v) dd.appendChild(v); dl.appendChild(dd); } }; };
  const searchBox = (state, act, placeholder) => { const q = h('input'); q.type = 'search'; q.placeholder = placeholder; q.value = state.query || ''; q.dataset.key = 'search'; q.setAttribute('aria-label', placeholder); q.addEventListener('input', () => act.setQuery(q.value)); return q; };
  function kindChips(state, act, present) {
    const kinds = P.KINDS.map(k => k.id).concat(present.includes(P.UNSET) ? [P.UNSET] : []);
    const grp = h('div', 'grp'); grp.setAttribute('role', 'group'); grp.setAttribute('aria-label', 'Kind of change');
    for (const k of kinds) { const b = button('btn sm chip ' + k, P.kindLabel(k), () => act.toggleKind(k, kinds)); b.dataset.kind = k; b.dataset.key = 'kind-' + k; b.setAttribute('aria-pressed', String(!state.kinds || state.kinds.has(k))); grp.appendChild(b); }
    return grp;
  }
  const toggle = (label, on, onClick, key) => { const b = button('btn sm', label, onClick); b.dataset.key = key; b.setAttribute('aria-pressed', String(!!on)); return b; };
  const select = (label, options, value, onChange, key) => {
    const s = h('select'); s.setAttribute('aria-label', label); s.dataset.key = key;
    for (const [v, t] of options) { const o = h('option', null, t); o.value = v; o.selected = v === value; s.appendChild(o); }
    s.addEventListener('change', () => onChange(s.value)); return s;
  };
  const wrapTable = t => { const d = h('div', 'tv-wrap'); d.appendChild(t); return d; };
  function headRow(cols) { const thead = h('thead'), tr = h('tr'); for (const [t, cls] of cols) tr.appendChild(h('th', cls || null, t)); thead.appendChild(tr); return thead; }

  // ---- Benchmarks: what is read --------------------------------------------
  async function allResults(name) {
    const rows = []; let offset = 0;
    const history = [];
    let problem = null, doc;
    for (;;) {
      const page = await P.read('results', { benchmark: name, group: '', offset, limit: 2000, include_document: offset === 0 });
      if (!offset) doc = page.document;
      problem ||= page.comparison_problem;
      const historical = new Set(page.historical_subjects);
      for (const row of page.rows) (historical.has(row.subject) ? history : rows).push(row);
      offset += page.rows.length;
      if (!page.rows.length || offset >= page.total) return { rows, history, problem, doc };
    }
  }
  /** Each chart definition's benchmark and form, read once. */
  async function chartIndex() {
    const defs = (await P.read('definitions')).definitions.filter(d => d.kind === 'chart' && !d.removed);
    return defs.map(d => ({ reference: d.reference, title: d.title, benchmark: nameOfRef(d.benchmark), form: d.form }));
  }
  async function benchmarkList() {
    const [overview, defs, charts] = await Promise.all([P.read('results_overview'), P.read('definitions'), chartIndex()]);
    const titles = new Map(defs.definitions.filter(d => d.kind === 'benchmark').map(d => [nameOfRef(d.reference), d]));
    return overview.benchmarks.map(b => ({ ...b, title: titles.has(b.benchmark) ? titles.get(b.benchmark).title : b.benchmark, state: titles.has(b.benchmark) ? titles.get(b.benchmark).state : null,
      forms: charts.filter(c => c.benchmark === b.benchmark).map(c => c.form) }));
  }
  /**
   * The benchmark the tab shows: the one asked for; else, among those with
   * results, the first with an accuracy-against-time chart, then the first
   * with any chart, then the first; else the first of all.
   */
  const pickBenchmark = (list, wanted) => {
    const withResults = list.filter(b => b.subjects_with_results > 0);
    return list.find(b => b.benchmark === wanted) || withResults.find(b => (b.forms || []).includes('tradeoff'))
      || withResults.find(b => (b.forms || []).length) || withResults[0] || list[0] || null;
  };
  /**
   * One benchmark as the tab shows it: its metrics, its subjects (each with
   * the model of its recipe from the map, its values per metric for every
   * statistic, and whether its summaries come from per-case values held
   * here), and the charts it defines. The Analysis tab needs no plots or assessment.
   */
  async function benchmarkView(name, mapShaped) {
    const [{ rows, history, problem, doc }, charts] = await Promise.all([allResults(name), chartIndex()]);
    const metrics = (doc.metrics || []).map(m => ({ id: m.id, title: m.title || m.id, units: m.units, better: m.better || 'none' }));
    const subjects = (doc.subjects || []).map(s => {
      const model = s.recipe && mapShaped.byId.get(s.recipe) || null;
      return { name: s.name, title: s.title || s.name, argument: s.argument, recipe: s.recipe || null, model, key: model ? model.id : 'subject:' + s.name,
        short: model ? Tree.refName(model) : s.name, full: model ? Tree.nameOf(model) : s.title || s.name, kind: model ? model.kind : 'other',
        group: model ? model.groupTitle || '' : '', values: {}, count: null, perCase: false };
    });
    // Multiple benchmark subjects can use the same recipe with different arguments.
    const seen = new Set(), shared = new Set();
    for (const s of subjects) { if (seen.has(s.key)) shared.add(s.key); seen.add(s.key); }
    for (const s of subjects) if (shared.has(s.key)) {
      s.key = 'subject:' + s.name; s.full = s.title; s.short = s.name;
    }
    const byName = new Map(subjects.map(s => [s.name, s]));
    for (const r of rows) { const s = byName.get(r.subject); if (!s) continue; s.values[r.metric] = r; s.count = Math.max(s.count || 0, r.count); if (r.origin === 'values') s.perCase = true; }
    const ORDER = ['tradeoff', 'progression', 'ranking', 'comparison'];   // the mockup leads with accuracy against time
    const mine = charts.filter(c => c.benchmark === name).sort((a, b) => ORDER.indexOf(a.form) - ORDER.indexOf(b.form) || a.title.localeCompare(b.title));
    const required = doc.summary?.statistics;
    const defaultStat = required?.length === 1 && STATISTICS.includes(required[0]) ? required[0] : 'median';
    return { name, problem, history, defaultStat, runnable: !!doc.run?.command, title: doc.title || name, description: doc.description || '', metrics, subjects, byName, byKey: new Map(subjects.map(s => [s.key, s])), charts: mine, cases: doc.cases || null, evidence: doc.evidence || null, assessed: !!doc.assessment };
  }
  const valueOf = (s, metric, stat) => { const r = s.values[metric]; return r && r.count > 0 && r[stat] != null ? r[stat] : null; };
  const visibleSubject = (state) => s => (!state.kinds || state.kinds.has(s.kind)) && (!state.query || [s.full, s.name, s.title, s.recipe].some(t => t && t.toLowerCase().includes(state.query.toLowerCase())));

  // ---- Benchmarks: the screen -------------------------------------------------
  function benchmarks(main, aside, state, act, data) {
    const sel = state.sel.benchmarks || null, ui = state.ui;
    const intent = ui.inspection;
    const fromObjective = !!intent?.currentObjective && sel === 'subject:' + intent.subject &&
      intent.benchmark === state.benchmark;
    const objectiveScope = fromObjective && intent.metric === intent.currentObjective.metric &&
      (intent.baseline || '') === intent.currentObjective.baseline;
    const reading = (async () => {
      const list = await benchmarkList(), b = fromObjective ? list.find(item => item.benchmark === intent.benchmark)
        : pickBenchmark(list, state.benchmark);
      if (!b) return { list, view: null, picked: b };
      const view = await benchmarkView(b.benchmark, data.map);
      const stat = STATISTICS.includes(ui.stat) ? ui.stat : view.defaultStat;
      let objectiveSubject = null;
      if (fromObjective) {
        const subjects = view.subjects.filter(s => s.name === intent.subject);
        if (subjects.length === 1 && view.metrics.filter(m => m.id === intent.metric).length === 1 &&
            (!intent.baseline || (intent.baseline !== intent.subject &&
              view.subjects.filter(s => s.name === intent.baseline).length === 1))) objectiveSubject = subjects[0];
      }
      return { list, view, picked: b, stat, objectiveSubject };
    })();
    if (main._benchmark !== state.benchmark) main._painted = null;
    main._benchmark = state.benchmark;
    paint(main, () => reading, (frag, { list, view, picked, stat, objectiveSubject }, width) => {
      if (!view) {
        frag.appendChild(h('p', 'empty', fromObjective ? 'This objective’s benchmark is not available in the current project.'
          : 'This project defines no benchmark.'));
        return;
      }
      const cmp = state.cmp.filter(k => view.byKey.has(k));
      const generation = main._paint, benchmark = view.name;
      const current = () => main._paint === generation && main._view === 'benchmarks/';
      // Share in-flight reads across redraws. Only replace this section in the
      // current render, leaving the table, selection and keyboard focus intact.
      const panels = [];
      function section(operation, args, message, render) {
        const ready = P.peek(operation, args);
        if (ready !== undefined) return render(ready);
        const pending = h('div', 'note', message);
        pending.setAttribute('role', 'status');
        const reading = P.read(operation, args);
        panels.push(reading);
        reading.then(value => {
          if (!current() || !pending.isConnected || P.peek(operation, args) !== value) return;
          pending.replaceWith(render(value));
          if (operation !== 'assess') window.LabParallel?.apply(main, view, state);
        }).catch(error => {
          if (!current() || !pending.isConnected) return;
          pending.textContent = message.replace('…', '') + ' failed. ';
          failure(pending, error);
        });
        return pending;
      }
      const iv = view.problem ? null : P.peek('intervals', { benchmark });
      const ivs = intervalIndex(iv);
      const bar = h('div', 'filters');
      bar.appendChild(select('Benchmark', list.map(b => [b.benchmark, b.title + ' · ' + plural(b.subjects_with_results, 'subject') + ' with results']), view.name, v => act.setBenchmark(v), 'benchmark'));
      bar.appendChild(kindChips(state, act, view.subjects.map(s => s.kind)));
      bar.appendChild(select('Statistic', STATISTICS.map(s => [s, s.charAt(0).toUpperCase() + s.slice(1)]), stat, v => act.setUI('stat', v), 'stat'));
      const subjects = button('btn sm', 'All subjects · ' + stat, () => window.LabCases.focus(main.querySelector('.bench-all')));
      subjects.dataset.key = 'all-subjects';
      bar.appendChild(subjects);
      if (view.charts.some(c => c.form === 'tradeoff')) bar.appendChild(toggle('Frontier only', ui.frontierOnly, () => act.setUI('frontierOnly', !ui.frontierOnly), 'frontier'));
      bar.appendChild(toggle('With results only', ui.resultsOnly, () => act.setUI('resultsOnly', !ui.resultsOnly), 'results-only'));
      bar.appendChild(toggle('Table view', ui.chartTables, () => act.setUI('chartTables', !ui.chartTables), 'tables'));
      bar.appendChild(searchBox(state, act, 'Find a subject'));
      frag.appendChild(bar);
      if (view.charts.length) frag.appendChild(h('p', 'small bench-note',
        'Statistic applies to the subject summary and comparisons. Each chart and its table use the statistic in the chart definition.'));
      const heading = h('div', 'study-heading');
      heading.appendChild(h('h2', null, view.title));
      if (A.may('request')) {
        const plan = button('btn sm primary', 'Review study plan', () => act.go('train', 'plan:benchmarks/' + view.name));
        plan.dataset.key = 'benchmark:plan';
        heading.appendChild(plan);
      }
      if (A.may('edit') && view.runnable) heading.appendChild(button('btn sm', 'Branch study', () => act.go('overview', 'derive:benchmarks/' + view.name)));
      if (A.may('edit')) heading.appendChild(button('btn sm', 'Edit study', () => act.go('overview', 'edit:benchmarks/' + view.name)));
      frag.appendChild(heading);
      if (A.may('inspect')) {
        if (view.runnable && view.subjects.length && view.metrics.length)
          frag.appendChild(window.LabCases.matching(view, current));
        window.LabMatrix.append(frag, view, current, act, list);
        if (A.may('edit')) window.LabMatrix.prepare(frag, act, current);
      }
      // Coverage: how many subjects have a result here, so the smaller plotted counts are explained.
      const every = view.subjects.filter(s => view.metrics.length && view.metrics.every(m => valueOf(s, m.id, stat) != null)).length;
      const some = view.subjects.filter(s => view.metrics.some(m => valueOf(s, m.id, stat) != null)).length - every;
      const none = view.subjects.length - every - some, perCase = view.subjects.filter(s => s.perCase).length;
      const cov = h('div', 'coverage'); const add = (n, t) => { const sp = h('span'); sp.appendChild(h('b', null, n.toLocaleString('en-GB'))); sp.appendChild(document.createTextNode(' ' + t)); cov.appendChild(sp); };
      add(view.subjects.length, view.subjects.length === 1 ? 'subject' : 'subjects'); if (every) add(every, view.metrics.length === 1 ? 'with a result' : 'with every metric'); if (some) add(some, 'with some metrics'); if (none) add(none, view.problem ? 'without comparable results' : 'with no result'); add(perCase, 'with per-case values on this machine');
      frag.appendChild(cov);
      if (view.description) frag.appendChild(h('p', 'study-description', view.description));
      if (view.history.length) {
        const archive = h('details', 'study-history');
        archive.append(h('summary', null, 'Historical measurements · ' + view.history.length + ' summaries'),
          h('p', null, 'Charts can include these recorded values. The comparison table excludes unverified measurements. Review the plan to rebuild them.'));
        const table = h('table', 'tv');
        table.appendChild(headRow([['Subject'], ['Metric'], [stat], ['Source commit']]));
        const body = h('tbody');
        for (const row of view.history) {
          const metric = view.metrics.find(m => m.id === row.metric);
          const tr = h('tr');
          tr.append(h('td', null, row.subject), h('td', null, metric ? metric.title + units(metric) : row.metric),
            h('td', 'mono', fmt(row[stat])), h('td', 'mono', row.commit || 'Unknown'));
          body.appendChild(tr);
        }
        table.appendChild(body);
        archive.appendChild(wrapTable(table));
        frag.appendChild(archive);
      }
      if (view.problem) frag.appendChild(h('p', 'bench-note comparison-problem', 'Historical results. ' + view.problem));
      if (view.assessed) frag.appendChild(section('assess', { benchmark }, 'Checking the note and local evidence…',
        report => assessmentSection(view, picked.differs_from_file, report)));
      else if (picked.differs_from_file) frag.appendChild(h('p', 'small muted bench-note', 'The local summary has unsaved changes.'));
      const show = visibleSubject(state);
      const inspect = (key, metric, group, statistic) => {
        act.keepUI('fromCase', null);
        act.keepUI('focusCase', true);
        act.keepUI('inspection', {benchmark: view.name, subject: view.byKey.get(key).name, metric, group, statistic});
        act.select(key);
      };
      // Charts, by their form.
      if (!view.charts.length) frag.appendChild(h('p', 'empty bench-note', 'No chart is defined for this benchmark; every value is in the table below.'));
      const pickedSubject = fromObjective ? objectiveSubject : view.byKey.get(sel);
      const displaySelection = pickedSubject?.key || sel;
      if (fromObjective && !pickedSubject) frag.appendChild(h('p', 'note', 'The selected subject, metric or control is not available in the current benchmark.'));
      else if (!pickedSubject && view.subjects.length) frag.appendChild(h('p', 'small muted', 'Select a point or table row to inspect individual cases and their source runs.'));
      for (const c of view.charts) {
        frag.appendChild(section('chart', { chart: c.reference }, 'Loading ' + c.title + '…',
          result => chartSection({ ...c, data: result.data }, view, {
            width, sel: displaySelection, inspect, group: ui.inspection?.group || '', show,
            frontierOnly: !!ui.frontierOnly, tables: !!ui.chartTables, ivs
          })));
      }
      if (pickedSubject && view.metrics.length) {
        if (fromObjective) frag.appendChild(h('p', 'note', (objectiveScope ? 'Current cases for this objective.' :
          'Current cases with your selected metric or control.') + ' The checked study is unchanged.'));
        frag.appendChild(window.LabCases.section(view, pickedSubject, ui, act, fromObjective));
      }
      if (ivs.available) {
        const frontier = view.charts.some(c => c.form === 'tradeoff')
          ? ' A dashed ring means the comparison did not establish a difference from a neighbor on both metrics.' : '';
        frag.appendChild(h('p', 'small muted bench-desc bench-iv', '95% percentile bootstrap intervals use '
          + iv.resamples.toLocaleString('en-GB') + ' resamples of each subject’s local case values (seed ' + iv.seed + '). '
          + 'This assumes independent cases. Repeated measurements of one fit or timing session can understate uncertainty.'
          + frontier));
      }
      // Parallel coordinates over the metrics and the recipe settings that vary (parallel.js, spec-t3 section 5.2).
      if (!view.problem && window.LabParallel && view.subjects.length >= 2) {
        frag.appendChild(section('benchmark_axes', { benchmark, statistic: stat }, 'Loading settings and metrics…',
          axes => window.LabParallel.section(axes, view, state, act, width)));
      }
      // The compare set.
      if (cmp.length) frag.appendChild(compareSection(view, cmp, stat, act));
      // Every subject.
      frag.appendChild(subjectTable(view, state, act, stat, displaySelection, cmp, ivs, inspect));
      if (view.evidence) frag.appendChild(benchmarkEvidence(view, act, pickedSubject?.name));
      if (window.LabParallel) window.LabParallel.apply(frag, view, state);
      // Bootstrap resampling shares the project reader. Queue it last and
      // avoid redrawing a refused assessment or starting it after navigation.
      if (iv === undefined && perCase) Promise.all(panels).then(async () => {
        if (!current()) return;
        await P.read('intervals', { benchmark });
        // Repainting would discard a selected design file or an active review.
        function showIntervals() {
          if (!current()) return;
          const review = main.querySelector('.matrix-review[open]:not(.matrix-review *)');
          if (review) review.addEventListener('toggle', showIntervals, { once: true });
          else act.setUI('ivFor', benchmark);
        }
        showIntervals();
      }).catch(() => { /* the table remains usable without intervals */ });
    }, () => {
      const saved = P.peek('definitions')?.definitions.find(d => d.reference === 'benchmarks/' + state.benchmark && !d.removed);
      if (!saved) return null;
      const preview = h('section', 'study-preview');
      preview.append(h('h2', null, saved.title), h('p', 'note', 'Saved study · Loading local measurements…'));
      if (saved.description) preview.appendChild(h('p', 'study-description', saved.description));
      return preview;
    });
    if (!sel) return closeDrawer(aside);
    benchmarkDrawer(aside, sel, state, act, reading, fromObjective);
    return true;
  }
  function statisticTable(view, metrics) {
    const table = h('table', 'tv');
    table.setAttribute('aria-label', 'Compared values');
    const body = h('tbody');
    table.append(headRow([['Metric'], ['Published', 'n'], ['Local', 'n']]), body);
    for (const metric of metrics) {
      const def = view.metrics.find(m => m.id === metric.metric);
      const value = metric.statistic;
      const row = h('tr');
      const title = h('th', null, def.title + units(def));
      title.scope = 'row';
      title.appendChild(h('span', 'muted', ' · ' + [value.subject, value.group, value.field].filter(Boolean).join(' · ')));
      row.append(title, h('td', 'n', String(value.published)), h('td', 'n', String(value.local)));
      body.appendChild(row);
    }
    return wrapTable(table);
  }

  function objectiveScore(row) {
    const counts = row.passed == null ? '' : row.passed + '/' + row.cases;
    const label = row.misses != null && row.cases > 1
      ? counts + ' passed · ' + row.misses + ' missed'
      : (counts ? counts + ' · ' : '') + row.status;
    return h('strong', 'score ' + row.status, label);
  }

  const expandedObjectives = new WeakSet();
  function showObjectives(box, report, view, {controlAction, currentCasesAction} = {}) {
    for (const [i, row] of report.objectives.entries()) {
      const rule = row.rule, line = h('div', 'objective'), info = h('div');
      info.appendChild(h('strong', null, rule.title));
      if (view) {
        const def = view.metrics.find(m => m.id === rule.metric);
        const target = rule.at_most != null ? ' ≤ ' + rule.at_most : ' ≥ ' + rule.at_least;
        info.appendChild(h('p', 'muted', rule.subject + ' · ' + def.title + units(def) + target + (rule.baseline ? ' × ' + rule.baseline : '')));
      }
      if (row.limiting_case) {
        const sample = row.limiting_case;
        const label = (sample.kind === 'maximum' ? 'Maximum' : 'Minimum') + ' ' + sample.value
          + ' · limit ' + sample.target + ' · ' + sample.case;
        window.LabCases.checkedCase(info, label, sample.selection, 'limit:' + report.benchmark + ':' + i);
      } else if (row.examples.length) {
        const single = row.cases === 1 && ['met', 'missed'].includes(row.status);
        const cases = h(single ? 'div' : 'details');
        if (!single) {
          const examples = row.misses > row.examples.length
            ? row.examples.length + ' of ' + row.misses + ' misses' : plural(row.examples.length, 'case');
          const toggle = h('summary', null, 'Inspect ' + examples);
          toggle.dataset.key = 'examples:' + (view ? view.name : 'receipt:' + report.benchmark) + ':' + i;
          cases.appendChild(toggle);
          cases.open = expandedObjectives.has(row);
          cases.addEventListener('toggle', () => {
            if (!cases.isConnected) return;
            if (cases.open) expandedObjectives.add(row);
            else expandedObjectives.delete(row);
          });
        }
        for (const [index, e] of row.examples.entries()) {
          const measured = Number.isFinite(e.value) ? ' · measured ' + fmt(e.value) : '';
          const limit = e.target == null ? ' · limit unavailable' : ' · limit ' + fmt(e.target);
          const label = e.case + (measured ? measured + limit : ' · unavailable');
          window.LabCases.checkedCase(cases, label, e.selection, 'example:' + report.benchmark + ':' + i + ':' + index);
        }
        info.appendChild(cases);
      }
      const control = controlAction?.(row);
      if (control) {
        control.dataset.key = 'objective-control:' + report.benchmark + ':' + i;
        info.appendChild(control);
      }
      const currentCases = currentCasesAction?.(report.benchmark, row);
      if (currentCases) {
        currentCases.dataset.key = 'objective-current-cases:' + report.benchmark + ':' + i;
        info.appendChild(currentCases);
      }
      const score = objectiveScore(row);
      line.append(info, score);
      box.appendChild(line);
    }
  }

  function assessmentSection(view, changed, report, objectiveActions) {
    const box = h('section', 'assessment');
    box.setAttribute('aria-label', 'Research assessment');
    const heading = h('h3', null, S.parts.summaryLabel(report, true) || 'Research objectives');
    box.appendChild(heading);
    if (report.reason) box.appendChild(h('p', 'small', report.reason));
    if (report.metrics.length) {
      const summary = h('details'), checked = report.metrics.reduce((n, m) => n + m.comparisons, 0);
      const differences = report.metrics.reduce((n, m) => n + m.mismatches, 0);
      const toggle = h('summary', null, plural(checked, 'statistic') + ' compared with ' + report.commit.slice(0, 12)
        + (report.statistics?.length ? ' · ' + report.statistics.join(', ') : '')
        + ' · ' + report.metrics.length + ' of ' + plural(view.metrics.length, 'metric')
        + ' · ' + plural(differences, 'difference') + ' · View tolerances');
      toggle.dataset.key = 'tolerances:' + view.name;
      summary.appendChild(toggle);
      for (const metric of report.metrics) {
        const def = view.metrics.find(m => m.id === metric.metric);
        summary.appendChild(h('p', null, def.title + units(def) + ' · absolute ' + metric.absolute +
          ' · relative ' + metric.relative +
          (metric.observations ? ' · ' + plural(metric.observations, 'observation') + ' per subject' : '') +
          ' · ' + plural(metric.mismatches, 'difference')));
        for (const e of metric.examples) summary.appendChild(h('p', 'mono', [e.subject, e.group, e.field].filter(Boolean).join(' · ')
          + ' · published ' + e.published + ' · local ' + e.local));
      }
      box.appendChild(summary);
      if (report.metrics.every(m => m.statistic)) box.appendChild(statisticTable(view, report.metrics));
      const unchecked = view.metrics.filter(m => !report.metrics.some(check => check.metric === m.id));
      if (unchecked.length) box.appendChild(h('p', 'small', 'Outside the statistical comparison · ' +
        unchecked.map(m => m.title).join(', ')));
    }
    showObjectives(box, report, view, objectiveActions);
    if (changed) {
      const difference = report.reproduction === 'matched'
        ? 'The registered statistics agree within tolerance. The files can still differ in timestamps, source revisions or untested metrics.'
        : 'The local summary has unsaved changes.';
      box.appendChild(h('p', 'muted', difference + ' Save keeps this benchmark’s published summary intact.'));
      if (report.reproduction !== 'pending' && !report.objectives.some(r => ['pending', 'incomplete'].includes(r.status))) {
        box.appendChild(A.group('publish:' + view.name, [{ id: 'summary', label: 'Write summary for Git', who: 'owner', op: 'save',
          confirm: 'Save project edits and write the current summary for ' + view.title + ' to the project folder. Review the changes before committing.',
          args: () => ({ publish_results: view.name }), busy: 'Saving…' }]));
      }
    }
    return box;
  }
  /** The plot and drawer must describe the same subject, even for two arguments of one recipe. */
  function benchmarkDrawer(aside, sel, state, act, reading, fromObjective) {
    const key = 'benchmark:' + (state.benchmark || '') + ':' + (state.ui.stat || '') + ':' + sel;
    const where = sel.startsWith('subject:') ? 'subject' : 'benchmarks';
    drawer(aside, key, () => reading, (ins, {view, stat, objectiveSubject}) => {
      const s = fromObjective ? objectiveSubject : view?.byKey.get(sel);
      if (!s) { ins.appendChild(h('p', 'empty', 'Choose a subject in this benchmark.')); return; }
      const hd = h('header');
      hd.append(h('span', 'kicker', 'benchmark subject · ' + s.name), h('h2', null, s.title));
      ins.appendChild(hd);
      if (s.model && where === 'subject') ins.appendChild(button('btn sm', 'View ' + s.recipe, () => act.go('map', s.recipe)));
      else ins.appendChild(h('p', 'note', s.recipe || 'No recipe specified.'));
      if (view.metrics.length) {
        ins.appendChild(button('btn sm primary', 'Inspect cases', () => window.LabCases.focus()));
        const dl = h('dl', 'metrics');
        for (const m of view.metrics) {
          const value = valueOf(s, m.id, stat);
          if (value != null) dl.appendChild(cell(m.title, fmt(value), units(m) + ' · ' + plural(s.values[m.id].count, 'case')));
        }
        if (dl.children.length) ins.append(h('h3', null, stat[0].toUpperCase() + stat.slice(1) + ' · ' + view.title), dl);
        else ins.appendChild(h('p', 'note', 'No comparable measurements for this subject.'));
      }
      compareActs(ins, sel, state, act, where);
    });
    const ins = aside.querySelector('.inspector');
    if (ins?.querySelector('header')) compareActs(ins, sel, state, act, where);
  }
  /**
   * Compare, kept current on every render (a drawer is built once per selection), in a model's drawer on the
   * Benchmarks tab, the Map and the Compare tab (where: 'benchmarks', 'subject', 'map', 'compare'): adds the model
   * to the compare set or takes it out, opens the Compare tab once the set holds two, and On the map.
   */
  function compareActs(ins, sel, state, act, where) {
    const old = ins.querySelector('.bench-acts'); if (old) old.remove();
    const acts = h('div', 'actions bench-acts'), on = state.cmp.includes(sel);
    const b = button('btn', on ? 'Remove from compare' : 'Compare', () => act.toggleCompare(sel)); b.disabled = !on && state.cmp.length >= COMPARE_MOST; b.dataset.key = 'cmp-toggle-' + sel; acts.appendChild(b);
    if (where !== 'compare' && state.cmp.length >= 2) { const o = button('btn ghost', 'Open Compare · ' + state.cmp.length, () => act.go('compare')); o.dataset.key = 'cmp-open'; acts.appendChild(o); }
    if (where !== 'map' && where !== 'subject') acts.appendChild(button('btn ghost', 'On the map', () => act.go('map', sel)));
    const head = ins.querySelector('header'); head.after(acts);
  }
  S.compareActs = compareActs;

  /**
   * The intervals answer (spec-t3 section 4) as the tab looks it up: of(subject, metric, statistic) gives [low, high]
   * or null, frontiers by chart reference; rows is how many there are (0 while they have not arrived).
   */
  function intervalIndex(iv) {
    const by = new Map(), frontiers = new Map();
    if (iv) { for (const r of iv.intervals) by.set(r.subject + '\u0000' + r.metric, r); for (const f of iv.frontiers) frontiers.set(f.chart, f); }
    const available = iv?.intervals.some(row => STATISTICS.some(stat => row[stat] != null));
    const entry = (subject, metric) => by.get(subject + '\u0000' + metric);
    return { available, frontiers, count: (subject, metric) => entry(subject, metric)?.count,
      of: (subject, metric, stat) => entry(subject, metric)?.[stat] || null };
  }
  const noProducer = 'Some summaries for this subject lack producer evidence.';
  function frontierPairRows(pair, neighbor, chart, ivs) {
    const population = (sample, metric) => {
      if (!(Number.isSafeInteger(sample?.count) && sample.count >= 2)) return null;
      if (sample.paired === true) {
        const counts = pair.subjects.map(name => ivs.count(name, metric.id));
        const label = 'paired, ' + plural(sample.count, 'shared measurement');
        if (!counts.every(n => Number.isSafeInteger(n) && n >= sample.count)) return label;
        const omitted = counts[0] + counts[1] - 2 * sample.count;
        return omitted ? label + ' · ' + plural(omitted, 'unpaired measurement') + ' omitted' : label;
      }
      if (sample.paired === false) return 'unpaired, smaller sample: ' + plural(sample.count, 'measurement');
      return null;
    };
    const y = population(pair.metric, chart.metric), x = population(pair.metric_x, chart.metric_x);
    const outcome = pair.separated == null || !y || !x ? 'comparison unavailable on one or both metrics'
      : pair.separated ? 'difference on both metrics' : 'difference not established on both metrics';
    return [{ l: 'Resampling vs ' + neighbor + ': ' + outcome },
      { l: chart.metric.title + ': ' + (y || 'comparison unavailable') },
      { l: chart.metric_x.title + ': ' + (x || 'comparison unavailable') }];
  }
  /** One chart: its heading and population in words, the drawing by form (a panel per group value), and its table when asked. */
  function chartSection(c, view, o) {
    const sec = h('section', 'bench-chart'); sec.dataset.chart = c.reference;
    const d = c.data, series = d.series || [];
    const plotted = d.form === 'comparison' ? new Set(d.rows.map(r => r.subject)).size : new Set(series.flatMap(s => s.points.map(p => p.subject))).size;
    const words = [plotted + ' of ' + plural(d.subject_count, 'subject') + ' drawn', d.statistic + ' over each subject\'s cases'];
    if (d.form === 'tradeoff') words.push(series.reduce((n, s) => n + s.points.filter(p => p.frontier).length, 0) + ' on the frontier');
    if (d.missing.length) words.push(d.missing.length + ' without a value not drawn');
    sec.appendChild(sect(c.title, words.join(' · ')));
    if (d.description) sec.appendChild(h('p', 'small muted bench-desc', d.description));
    const unbound = new Set(Array.isArray(d.unbound) ? d.unbound : []);
    const subjectOf = p => unbound.has(p.subject) ? undefined : view.byName.get(p.subject);
    const point = p => {
      const s = subjectOf(p), selectable = !!s?.key;
      return { id: selectable ? s.key : 'subject:' + p.subject, name: s ? s.full : p.title, short: s ? s.short : p.subject,
        kind: s ? s.kind : 'other', dim: s ? !o.show(s) : false, selectable, notice: unbound.has(p.subject) ? noProducer : null };
    };
    const tipRows = (p, extra) => () => {
      const s = subjectOf(p), tradeoff = d.form === 'tradeoff';
      const metricLabel = d.metric.title + units(d.metric) + (tradeoff ? ' (plotted)' : '');
      return [{ b: s ? s.full : p.title }, { v: fmt(p.value), l: metricLabel }]
        .concat(extra || []).concat([{ v: unbound.has(p.subject) ? noProducer : s && s.model ? P.kindLabel(s.kind) : 'not a model of the map',
          l: p.count == null ? '' : tradeoff ? '· ' + plural(p.count, 'measured ' + d.metric.title + ' value')
            : '· ' + plural(p.count, 'case') }]);
    };
    const panels = series.length > 1 || d.group;
    if (d.form === 'comparison') { sec.appendChild(comparisonTable(d, view, o)); return sec; }
    if (!series.some(s => s.points.length)) { sec.appendChild(h('p', 'empty', 'No subject has a value for this chart yet.')); return sec; }
    for (const s of series) {
      const group = d.group ? d.group + '=' + s.group : '';
      const selected = group === o.group ? o.sel : null;
      const onSelect = (key, metric = d.metric.id) => o.inspect(key, metric, group, d.statistic);
      const host = h('div'); host.dataset.series = s.group;
      if (panels) sec.appendChild(h('h3', 'panel', d.group + ' = ' + s.group));
      if (!s.points.length) { sec.appendChild(h('p', 'empty', 'No subject has a value here.')); continue; }
      sec.appendChild(host);
      if (d.form === 'tradeoff') {
        const front = !d.group && o.ivs.frontiers.get(c.reference);
        // An explicitly different chart scope cannot support this ring or detail; retain older payloads with no scope.
        const mismatched = front?.grouped === true || (STATISTICS.includes(front?.statistic) && front.statistic !== d.statistic)
          || (typeof front?.metric?.id === 'string' && front.metric.id !== d.metric.id)
          || (typeof front?.metric_x?.id === 'string' && front.metric_x.id !== d.metric_x.id);
        const pairs = !mismatched && Array.isArray(front?.pairs) ? front.pairs.filter(q => Array.isArray(q?.subjects)
          && q.subjects.length === 2 && q.subjects[0] !== q.subjects[1] && !q.subjects.some(name => unbound.has(name))) : [];
        const canDescribe = front?.grouped === false && front.statistic === d.statistic
          && front.metric?.id === d.metric.id && front.metric_x?.id === d.metric_x.id;
        const drawn = new Map(s.points.filter(p => p.frontier && subjectOf(p)?.key).map(p => [p.subject, subjectOf(p)]));
        const pts = s.points.map(p => {
          const touching = p.frontier ? pairs.filter(q => q.subjects.includes(p.subject)) : [];
          const other = q => q.subjects.find(name => name !== p.subject);
          const described = canDescribe && drawn.has(p.subject)
            ? touching.filter(q => [true, false, null].includes(q.separated) && drawn.has(other(q))).slice(0, 2) : [];
          const details = described.flatMap(q => frontierPairRows(q, drawn.get(other(q)).full, d, o.ivs));
          const legacyAway = touching.filter(q => q.separated === false && !described.includes(q)).map(other);
          const rows = [{ v: fmt(p.x), l: d.metric_x.title + units(d.metric_x) + ' (plotted)' }];
          if (p.frontier) rows.push({ l: 'on the frontier' + (legacyAway.length ? ', not told apart from ' + legacyAway.join(', ') : '') });
          if (details.length) rows.push({ l: 'Plotted values summarize each subject in this chart. Resampling can use a different set of measurements for each metric.' }, ...details);
          return { ...point(p), x: p.x, y: p.value, frontier: p.frontier, nsig: touching.some(q => q.separated === false), rows: tipRows(p, rows) };
        });
        C.scatter(host, pts, { width: o.width, height: 340, xTitle: d.metric_x.title + units(d.metric_x), yTitle: d.metric.title + units(d.metric), xName: d.metric_x.title, yName: d.metric.title, xBetter: d.metric_x.better, yBetter: d.metric.better, selected, onSelect, dimOff: o.frontierOnly });
        if (s.points.length <= 6) {
          const choices = h('div', 'point-choices');
          const hits = new Map(Array.from(host.querySelectorAll('.hit'), hit => [hit.dataset.id, hit]));
          choices.appendChild(h('span', 'small', 'Inspect cases'));
          for (const p of s.points) {
            const subject = subjectOf(p);
            if (!subject) continue;
            const pick = toggle(subject.title, subject.key === selected, () => onSelect(subject.key),
              'point:' + c.reference + ':' + group + ':' + subject.name);
            pick.setAttribute('aria-label', 'Inspect cases for ' + subject.title);
            pick.classList.add('chip', subject.kind);
            const hit = hits.get(subject.key);
            if (hit) {
              pick.title = hit.getAttribute('aria-label');
              const highlight = () => hit.classList.toggle('highlight', pick.matches(':hover, :focus'));
              for (const event of ['focus', 'blur', 'mouseenter', 'mouseleave']) pick.addEventListener(event, highlight);
            }
            choices.appendChild(pick);
          }
          if (choices.childElementCount > 1) host.before(choices);
        }
        host.appendChild(legend(pts, 'Line: the frontier, where no other subject is at least as good on both and better on one' + (pts.some(p => p.nsig) ? '; dashed ring: not told apart from a neighbour by the per-case values' : '')));
      } else if (d.form === 'progression') {
        const pts = s.points.map(p => ({ ...point(p), y: p.value, best: p.best_so_far, rows: tipRows(p, [{ v: fmt(p.best_so_far), l: 'best so far' }, { l: p.trained_at ? 'trained ' + P.day(p.trained_at) : 'no training date' }]) }));
        C.progression(host, pts, { width: o.width, height: 240, yTitle: d.metric.title + units(d.metric), selected, onSelect });
        host.appendChild(legend(pts, 'Step line: the best so far, ' + better(d.metric)));
      } else {
        const ci = p => !d.group && subjectOf(p)?.key && o.ivs.of(p.subject, d.metric.id, d.statistic);
        const pts = s.points.map(p => { const e = ci(p); return { ...point(p), y: p.value, lo: e ? e[0] : null, hi: e ? e[1] : null, rows: tipRows(p, e ? [{ v: fmt(e[0]) + ' – ' + fmt(e[1]), l: '95 % interval' }] : []) }; });
        C.ranking(host, pts, { width: o.width, yTitle: d.metric.title + units(d.metric), selected, onSelect });
        host.appendChild(legend(pts, 'Best first, ' + better(d.metric)));
      }
      if (o.tables) sec.appendChild(pointsTable(d, s, view, selected, onSelect, unbound));
    }
    return sec;
  }
  function legend(points, line) {
    const ul = h('ul', 'legend'), kinds = new Set(points.map(p => p.kind));
    for (const k of P.KINDS.map(x => x.id).concat([P.UNSET, 'other'])) if (kinds.has(k)) ul.appendChild(h('li', 'chip ' + k, k === 'other' ? 'Not a model of the map' : P.kindLabel(k)));
    ul.appendChild(h('li', null, line)); return ul;
  }
  /** The table view of one chart panel: every drawn value as text. */
  function pointsTable(d, s, view, selected, onSelect, unbound) {
    const cols = [['Subject'], [d.metric.title + units(d.metric), 'n']];
    if (d.form === 'tradeoff') cols.push([d.metric_x.title + units(d.metric_x), 'n'], ['Frontier']);
    if (d.form === 'progression') cols.push(['Best so far', 'n'], ['Trained']);
    cols.push(['Cases', 'n']);
    const t = h('table', 'tv pts'); t.setAttribute('aria-label', d.title + (s.group ? ', ' + d.group + ' = ' + s.group : '') + ', as a table'); t.appendChild(headRow(cols));
    const tb = h('tbody');
    for (const p of s.points) {
      const lacksProducer = unbound.has(p.subject), key = lacksProducer ? null : view.byName.get(p.subject)?.key;
      const tr = h('tr', key ? 'rowbtn' + (key === selected ? ' is-sel' : '') : null);
      const name = h('td');
      if (key) { tr.addEventListener('click', () => onSelect(key)); name.appendChild(button('linkish', p.title)); }
      else {
        name.appendChild(h('span', null, p.title));
        if (lacksProducer) name.appendChild(h('span', 'small muted', ' · ' + noProducer));
      }
      tr.append(name, h('td', 'n', fmt(p.value)));
      if (d.form === 'tradeoff') {
        tr.append(key ? metricCell(d.metric_x, p.x, () => onSelect(key, d.metric_x.id)) : h('td', 'n', fmt(p.x)),
          h('td', null, p.frontier ? 'yes' : ''));
      }
      if (d.form === 'progression') { tr.appendChild(h('td', 'n', fmt(p.best_so_far))); tr.appendChild(h('td', 'small faint nowrap', p.trained_at ? P.day(p.trained_at) : '—')); }
      tr.appendChild(h('td', 'n', String(p.count))); tb.appendChild(tr);
    }
    t.appendChild(tb); return wrapTable(t);
  }
  function metricCell(metric, value, select) {
    const cell = h('td', 'n');
    if (value == null) { cell.textContent = fmt(value); return cell; }
    const pick = button('linkish', fmt(value), event => { event.stopPropagation(); select(); });
    pick.setAttribute('aria-label', metric.title + ' ' + fmt(value));
    cell.appendChild(pick);
    return cell;
  }
  /** A comparison chart: every metric per subject, the best of each column marked. */
  function comparisonTable(d, view, o) {
    if (!d.rows.length) return h('p', 'empty', 'No subject has a value for this chart yet.');
    const best = {}, unbound = new Set(Array.isArray(d.unbound) ? d.unbound : []);
    for (const m of d.metrics) { const xs = d.rows.map(r => r.values[m.id]).filter(v => v != null); if (xs.length && m.better !== 'none') best[m.id] = m.better === 'higher' ? Math.max(...xs) : Math.min(...xs); }
    const cols = [['Subject']].concat(d.group ? [[d.group]] : []).concat(d.metrics.map(m => [m.title + units(m), 'n']));
    const t = h('table', 'tv cmpgrid'); t.appendChild(headRow(cols)); const tb = h('tbody');
    for (const r of d.rows) {
      // The subject flag is not a per-row binding. Do not take these scores to the current recipe.
      const lacksProducerEvidence = unbound.has(r.subject);
      const s = lacksProducerEvidence ? null : view.byName.get(r.subject);
      const key = s ? s.key : 'subject:' + r.subject;
      const group = d.group ? d.group + '=' + r.group : '';
      const choose = metric => o.inspect(key, metric, group, d.statistic);
      const tr = h('tr', lacksProducerEvidence ? null : 'rowbtn' + (key === o.sel && group === o.group ? ' is-sel' : ''));
      if (!lacksProducerEvidence) {
        tr.dataset.key = 'cmpgrid-' + key + '-' + r.group;
        tr.addEventListener('click', () => choose(d.metric.id));
      }
      const name = h('td');
      if (lacksProducerEvidence) {
        name.append(h('span', null, r.title), h('span', 'small muted', ' · Some summaries for this subject lack producer evidence.'));
      } else name.appendChild(button('linkish', s ? s.full : r.title));
      tr.appendChild(name);
      if (d.group) tr.appendChild(h('td', 'small faint', r.group));
      for (const m of d.metrics) {
        const v = r.values[m.id];
        const td = lacksProducerEvidence ? h('td', 'n', fmt(v)) : metricCell(m, v, () => choose(m.id));
        if (v != null && v === best[m.id]) { td.classList.add('best'); td.title = 'Best of the column, ' + better(m); }
        tr.appendChild(td);
      }
      tb.appendChild(tr);
    }
    t.appendChild(tb); const w = wrapTable(t);
    const foot = h('p', 'small faint bench-desc', 'Marked: the best value of each column.'); const box = h('div'); box.appendChild(w); box.appendChild(foot); return box;
  }
  /** Up to four subjects side by side: every metric, with the change from the first. */
  function compareSection(view, cmp, stat, act) {
    const sec = h('section', 'bench-cmp'); sec.appendChild(sect('Compare', cmp.length + ' of ' + COMPARE_MOST));
    const list = cmp.map(k => view.byKey.get(k));
    const chips = h('div', 'cmp-chips');
    list.forEach((s, i) => { const c = h('span', 'c s' + (i + 1)); c.appendChild(h('i')); c.appendChild(document.createTextNode(s.full)); const x = button(null, '×', () => act.toggleCompare(s.key)); x.setAttribute('aria-label', 'Remove ' + s.full); c.appendChild(x); chips.appendChild(c); });
    chips.appendChild(button('btn sm ghost', 'Clear', () => act.clearCompare()));
    if (cmp.length >= 2) { const o = button('btn sm', 'Open Compare', () => act.go('compare')); o.dataset.key = 'bench-open-compare'; chips.appendChild(o); }
    sec.appendChild(chips);
    const t = h('table', 'tv cmpt'); t.appendChild(headRow([['']].concat(list.map(s => [s.full, 'n'])))); const tb = h('tbody'), base = list[0];
    for (const m of view.metrics) {
      const tr = h('tr'); tr.appendChild(h('td', null, m.title + units(m) + ' · ' + stat));
      list.forEach((s, i) => {
        const v = valueOf(s, m.id, stat), td = h('td', 'n', fmt(v)), b0 = valueOf(base, m.id, stat);
        if (i > 0 && v != null && b0 != null && b0 !== 0) { const d = (v - b0) / Math.abs(b0), good = m.better === 'higher' ? d > 0 : m.better === 'lower' ? d < 0 : null; td.appendChild(h('span', 'd' + (d === 0 || good === null ? '' : good ? ' better' : ' worse'), ' ' + (d > 0 ? '+' : '') + (Math.abs(d) >= 10 ? (d * 100).toFixed(0) : (d * 100).toFixed(1)) + '%')); }
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    }
    const cr = h('tr'); cr.appendChild(h('td', null, 'Max measured per metric')); list.forEach(s => cr.appendChild(h('td', 'n', s.count == null ? '—' : String(s.count)))); tb.appendChild(cr);
    const vr = h('tr'); vr.appendChild(h('td', null, 'Per-case values here')); list.forEach(s => vr.appendChild(h('td', 'n', s.perCase ? 'yes' : 'no'))); tb.appendChild(vr);
    t.appendChild(tb); sec.appendChild(wrapTable(t));
    sec.appendChild(h('p', 'small faint bench-desc', 'The change is from ' + base.full + '; it is coloured only for metrics with a better direction.'));
    return sec;
  }
  /** Every subject of the benchmark, sortable by any column; a row opens the subject, its box adds it to the compare set. */
  function subjectTable(view, state, act, stat, sel, cmp, ivs, inspect) {
    const sec = h('section', 'bench-all'), show = visibleSubject(state);
    const rows = view.subjects.filter(s => show(s) && (!state.ui.resultsOnly || view.metrics.some(m => valueOf(s, m.id, stat) != null)));
    const sort = state.ui.sort || { key: view.metrics.length ? 'm:' + view.metrics[0].id : 'full', dir: 1 };
    const keyOf = (s, k) => k === 'short' ? (s.model && s.model.short) || null : k === 'full' ? (s.model ? s.model.title : s.title) : k === 'kind' ? (s.model ? P.kindLabel(s.kind) : null) : k === 'group' ? s.group || null : k === 'count' ? s.count : k === 'perCase' ? (s.perCase ? 1 : null) : k.startsWith('m:') ? valueOf(s, k.slice(2), stat) : null;
    const metricOf = k => k.startsWith('m:') ? view.metrics.find(m => m.id === k.slice(2)) : null;
    const flip = (metricOf(sort.key) || {}).better === 'higher' ? -1 : 1;   // a metric column sorts best first
    rows.sort((a, b) => { const ka = keyOf(a, sort.key), kb = keyOf(b, sort.key); if (ka == null && kb == null) return a.full.localeCompare(b.full); if (ka == null) return 1; if (kb == null) return -1; return (typeof ka === 'number' ? (ka - kb) * flip : String(ka).localeCompare(String(kb))) * sort.dir; });
    sec.appendChild(sect('All subjects', rows.length + ' of ' + view.subjects.length + ' · ' + stat + ' of each metric'));
    const cols = [['', 'cmp'], ['', 'short', 'ck'], ['Subject', 'full'], ['Kind', 'kind'], ['Group', 'group']].concat(view.metrics.map(m => [m.title + units(m), 'm:' + m.id, 'n'])).concat([['Max measured per metric', 'count', 'n'], ['Per case', 'perCase']]);
    const t = h('table', 'tv all'), thead = h('thead'), tr = h('tr');
    for (const [label, key, cls] of cols) {
      const th = h('th', cls === 'n' ? 'n' : null);
      if (key === 'cmp') { th.appendChild(h('span', 'sr-only', 'Compare')); tr.appendChild(th); continue; }
      const b = button(null, label || 'Short name', () => act.setUI('sort', sort.key === key ? { key, dir: -sort.dir } : { key, dir: 1 })); b.dataset.key = 'sort-' + key;
      if (key === 'count') b.title = 'Largest measured-value count across this subject’s metrics';
      if (!label) { b.textContent = ''; b.appendChild(h('span', 'sr-only', 'Short name')); b.appendChild(document.createTextNode('#')); }
      if (sort.key === key) { b.setAttribute('aria-sort', sort.dir > 0 ? 'ascending' : 'descending'); th.setAttribute('aria-sort', sort.dir > 0 ? 'ascending' : 'descending'); }
      th.appendChild(b); tr.appendChild(th);
    }
    thead.appendChild(tr); t.appendChild(thead);
    const tb = h('tbody');
    for (const s of rows) {
      const open = () => inspect(s.key, view.metrics[0]?.id, '', stat);
      const row = h('tr', 'rowbtn' + (s.key === sel ? ' is-sel' : ''));
      row.dataset.subject = s.name;
      row.addEventListener('click', open);
      const tdc = h('td'), cb = h('input'); cb.type = 'checkbox'; cb.checked = cmp.includes(s.key); cb.disabled = !cb.checked && state.cmp.length >= COMPARE_MOST; cb.dataset.key = 'cmp-' + s.key; cb.setAttribute('aria-label', 'Compare ' + s.full);
      cb.addEventListener('click', ev => { ev.stopPropagation(); act.toggleCompare(s.key); }); tdc.appendChild(cb); row.appendChild(tdc);
      row.appendChild(h('td', 'ck', s.model && s.model.short ? s.model.short : ''));
      const nt = h('td'); const nb = button('linkish', s.model ? s.model.title : s.title, ev => { ev.stopPropagation(); open(); }); nb.dataset.key = 'open-' + s.key; nt.appendChild(nb); row.appendChild(nt);
      const kt = h('td'); kt.appendChild(s.model ? h('span', 'chip ' + s.kind, P.kindLabel(s.kind)) : h('span', 'small faint', 'not on the map')); row.appendChild(kt);
      row.appendChild(h('td', 'small faint nowrap grp', s.group));
      for (const m of view.metrics) {
        const v = valueOf(s, m.id, stat), td = metricCell(m, v, () => inspect(s.key, m.id, '', stat)), e = v == null ? null : ivs.of(s.name, m.id, stat);
        if (e) { const ci = h('span', 'ci', fmt(e[0]) + ' – ' + fmt(e[1])); ci.title = 'The 95 % interval of the ' + stat + ' from the per-case values'; td.appendChild(ci); td.dataset.low = String(e[0]); td.dataset.high = String(e[1]); }
        row.appendChild(td);
      }
      row.appendChild(h('td', 'n', s.count == null ? '' : String(s.count))); row.appendChild(h('td', 'small faint', s.perCase ? 'held here' : ''));
      tb.appendChild(row);
    }
    t.appendChild(tb); sec.appendChild(wrapTable(t));
    if (!rows.length) sec.appendChild(h('p', 'empty', 'No subject matches the filters.'));
    return sec;
  }

  function benchmarkEvidence(view, act, initialSubject) {
    const box = h('section', 'fld benchmark-evidence');
    box.appendChild(sect(view.evidence.local ? 'Benchmark evidence' : 'Frozen benchmark evidence'));
    const explanation = h('p', 'small muted');
    box.appendChild(explanation);
    const body = h('div'), status = h('p', 'note');
    status.setAttribute('role', 'status');
    const args = { benchmark: view.name, result_sha256: view.evidence.sha256 };
    let request = 0;
    let subject = initialSubject, chosenCase, field, plane;
    if (view.evidence.local) {
      box.appendChild(select('Evidence source', [['published', 'Published cases'], ['local', 'Local results']],
        'published', value => {
          args.local = value === 'local';
          chosenCase = field = plane = undefined;
          showCase();
        }, 'evidence-source'));
    }
    box.append(status, body);

    function facts(title, data) {
      const list = setup();
      for (const [key, value] of Object.entries(data)) {
        if (value != null) list.put(key.replaceAll('_', ' '), typeof value === 'object' ? JSON.stringify(value) : String(value));
      }
      const details = h('details');
      details.append(h('summary', null, title), list.dl);
      return details;
    }

    async function showCase() {
      const mine = ++request, focused = document.activeElement?.dataset.key;
      explanation.textContent = args.local ? 'Inspect the current managed output on this machine. A new fit may differ from the published case.'
        : 'This saved result supplies the cases and fields below. Benchmark summaries above can change when results are rebuilt or imported.';
      status.textContent = 'Reading case…';
      body.replaceChildren();
      try {
        const { evidence: e } = await P.call('benchmark_evidence', { ...args, subject, case: chosenCase });
        if (!box.isConnected || mine !== request) return;
        subject = e.subject.id;
        chosenCase = e.case?.id;
        const controls = h('div', 'filters');
        controls.appendChild(select(args.local ? 'Local subject' : 'Retained subject', e.subjects.map(s => [s.id, s.title]), subject, value => {
          subject = value; chosenCase = undefined; field = undefined; plane = undefined; showCase();
        }, 'retained-subject'));
        if (e.cases.length) controls.appendChild(select(args.local ? 'Local case' : 'Retained case', e.cases.map(c => [c.id,
          (e.worst_case === c.id ? 'Worst · ' : '') + c.id + (c.score != null ? ' · ' + fmt(c.score) : c.failure ? ' · failed' : '')]),
          chosenCase, value => { chosenCase = value; plane = undefined; showCase(); }, 'retained-case'));
        body.appendChild(controls);
        const current = e.cases.find(c => c.id === chosenCase);
        status.textContent = current ? e.metric.title + units(e.metric) + ' · ' + (current.score == null ? 'unavailable' : fmt(current.score)) :
          'This subject has no retained cases.';
        if (current?.failure) body.appendChild(h('p', 'warnline', current.failure));
        if (e.case) body.append(facts('Case provenance', e.case), facts('Case measurements', e.observations));
        if (e.recipe) {
          const recipe = h('a', 'mono', e.recipe);
          recipe.href = '#train/' + encodeURIComponent(e.recipe);
          recipe.addEventListener('click', event => { event.preventDefault(); act.go('train', e.recipe); });
          body.appendChild(recipe);
        }
        const { checkpoint_sha256: checkpoint, ...subjectFacts } = e.subject;
        body.appendChild(h('p', 'small muted', 'Produced ' + (e.produced || 'at an unrecorded time')));
        if (checkpoint) body.appendChild(h('p', 'small muted retained-checkpoint', 'Checkpoint SHA-256 ' + checkpoint));
        body.appendChild(facts('Subject and result provenance', { ...subjectFacts, suite: e.suite, git_commit: e.git_commit,
          git_dirty: e.git_dirty, result_sha256: e.result_sha256, run_id: e.run_id }));
        const replay = h('details');
        replay.appendChild(h('summary', null, e.replay_scope === 'case' ? 'Replay this subject and case' :
          e.replay_scope === 'benchmark' ? 'Replay the benchmark' : 'Replay'));
        replay.appendChild(e.replay ? h('pre', null, JSON.stringify(e.replay, null, 2)) :
          h('p', 'note', 'No replay command was retained for this result.'));
        body.appendChild(replay);
        if (!e.fields) {
          body.appendChild(h('p', 'note', 'No field output was retained for this case.'));
        } else if (!e.fields.components.length) {
          body.appendChild(h('p', 'note', e.fields.problem || 'No declared prediction/reference pair was retained.'));
        } else {
          field = e.fields.components.some(item => item.id === field) ? field : e.fields.components[0].id;
          const visual = h('div', 'retained-field-view');
          body.append(h('h4', null, (args.local ? 'Local output ' : 'Retained output ') + e.fields.output),
            facts(args.local ? 'Local field provenance' : 'Retained field provenance', { sha256: e.fields.sha256 }),
            select('Field component', e.fields.components.map(item => [item.id, item.title]), field,
              value => { field = value; plane = undefined; showSlice(); }, 'retained-component'), visual);
          async function showSlice() {
            const sliceRequest = ++request, focusPlane = document.activeElement?.dataset.key === 'retained-plane';
            visual.replaceChildren(h('p', 'note', 'Reading field output…'));
            visual.setAttribute('aria-busy', 'true');
            try {
              const { evidence } = await P.call('benchmark_evidence', { ...args, subject, case: chosenCase, component: field, plane,
                local_sha256: args.local ? e.result_sha256 : undefined });
              if (!visual.isConnected || sliceRequest !== request) return;
              const slice = evidence.slice, at = slice.index[0], max = slice.shape[0] - 1;
              const position = h('input');
              position.type = 'range'; position.min = '0'; position.max = String(max); position.value = String(at);
              position.dataset.key = 'retained-plane';
              position.addEventListener('change', () => { plane = Number(position.value); showSlice(); });
              const label = h('label', 'iv-field iv-slider', 'Plane on ' + e.axes[0] + ' · ' + at + ' of ' + max);
              label.appendChild(position);
              visual.replaceChildren(label, window.LabFields.retainedPanels(slice, e.axes));
              if (focusPlane) position.focus({ preventScroll: true });
            } catch (error) {
              if (visual.isConnected && sliceRequest === request) { visual.replaceChildren(); failure(visual, error); }
            } finally {
              if (sliceRequest === request) visual.removeAttribute('aria-busy');
            }
          }
          showSlice();
        }
        if (focused) body.querySelector('[data-key="' + CSS.escape(focused) + '"]')?.focus({ preventScroll: true });
      } catch (error) {
        if (box.isConnected && mine === request) {
          status.textContent = args.local ? 'Local cases unavailable.' : 'Retained cases unavailable.';
          failure(body, error);
          body.appendChild(button('btn sm', 'Retry', showCase));
        }
      }
    }
    showCase();
    return box;
  }

  // ---- Train --------------------------------------------------------------------
  const RUN_TONE = { succeeded: 'good', adopted: 'good', running: 'pending', queued: 'pending', failed: 'serious', 'timed-out': 'serious', 'over-disk': 'serious', unknown: 'warn', cancelled: 'neutral' };
  const REQUEST_TONE = { 'awaiting-approval': 'pending', queued: 'pending', running: 'pending', succeeded: 'good', failed: 'serious', cancelled: 'neutral', declined: 'neutral', expired: 'neutral' };
  const runState = st => S.stateEl(RUN_TONE[st] || 'neutral', st === 'timed-out' ? 'ran out of time' : st === 'over-disk' ? 'over its disk budget' : st);
  const requestState = ({ state, cancel_requested }) => S.stateEl(REQUEST_TONE[state] || 'neutral',
    state === 'running' && cancel_requested === true ? 'Stop requested' :
      state === 'awaiting-approval' ? 'awaiting approval' : state);
  const who = r => r && (r.label || r.kind) || 'someone';
  const covering = r => r.every ? 'everything buildable' : (r.targets || []).join(', ') || 'nothing named';
  // A CSV read belongs to its run. Column changes stay local until the researcher asks for a comparison.
  function outputTable(main, id, state, act) {
    const [, run, ...rest] = id.split(':'), output = rest.join(':');
    const ui = state.ui.outputTable?.id === id ? state.ui.outputTable : { id };
    const actor = window.TuldokAuth?.identity();
    const change = patch => {
      const current = state.ui.outputTable, next = { ...(current?.id === id ? current : ui), ...patch };
      delete next.exactCase;
      act.setUI('outputTable', next);
    };
    const request = { run, output, offset: ui.offset || 0 };
    if (ui.compare) request.compare = ui.compare;
    if (ui.where?.length) request.where = ui.where;
    if (ui.outcome) request.outcome = ui.outcome;
    if (ui.case) request.case = ui.case;
    const back = () => button('btn sm', 'Back to run', () => act.select('run:' + run));
    paint(main, async () => {
      try {
        const [page, list] = await Promise.all([
          readOutputTable(request, ui.evidence, ui.exactCase?.pair), ui.evidence ? null : P.read('products')
        ]);
        if (ui.exactCase && (!committedPredictionPair(page) || !Array.isArray(page.rows) ||
            page.rows.length !== 1 || page.total !== 1 || !measuredDisagreement(page.rows[0]) ||
            page.rows[0].some((value, i) => value !== ui.exactCase.row[i]))) {
          throw new Error('The selected case no longer matches the displayed comparison. Open the comparison again.');
        }
        const choices = ui.evidence?.choices || list.products.flatMap(product =>
          (product.csv_outputs || []).map(output => ({ run: product.run_id, output, reference: product.reference })));
        return { page, choices };
      } catch (error) { return { error }; }
    }, (frag, { page, choices, error }) => {
      if (ui.exactCase && (!A.may('inspect') || actor !== window.TuldokAuth?.identity())) return;
      const top = h('div', 'filters');
      if (ui.evidence) {
        top.appendChild(button('btn sm primary', 'Back to ' + ui.evidence.kind, () => act.go(ui.evidence.screen)));
      }
      top.append(back(), h('span', 'kicker', 'Exploratory · local CSV'));
      frag.appendChild(top);
      if (error) {
        failure(frag, error);
        if (ui.compare || ui.where?.length) frag.appendChild(button('btn', 'Return to preview', () => act.setUI('outputTable', { id, evidence: ui.evidence })));
        return;
      }
      const a = page.source, b = page.baseline;
      const title = h('h2', null, a.reference + ' · ' + a.output);
      if (ui.exactCase) title.appendChild(document.createTextNode(' · case ' + ui.exactCase.row[0]));
      const sources = h('div', 'filters');
      for (const source of b ? [a, b] : [a]) {
        const label = (source === a ? 'Selected' : 'Baseline') + ' · ' + source.reference + ' · ' + source.output
          + ' · ' + source.run.slice(0, 8) + (source.scratch ? ' · working files' : source.adopted ? ' · adopted' : '')
          + (source.current ? '' : ' · previous product');
        const link = button('btn sm', label, () => act.select('run:' + source.run));
        link.title = source.run;
        sources.appendChild(link);
      }
      frag.append(title, sources, h('p', 'small csv-explain', 'Files match their recorded runs. Check current inputs and the study criteria separately.'));
      if (a.scratch && !a.adopted && !b?.adopted && (!b || b.run === a.run || b.reference !== a.reference)) {
        const review = button('btn sm', b ? 'Check comparison against Git' : 'Check trial against Git', () => {
          const args = { run: a.run };
          if (b && b.run !== a.run) args.control = b.run;
          const original = { ...ui, id: 'table:' + a.run + ':' + a.output, draft: null };
          if (b) original.compare = { ...ui.compare, run: b.run };
          startCase(act, async () => {
            try {
              return { trialTable: original, comparison: await P.call('check_trials', args) };
            } catch (error) {
              return { trialTable: original, error };
            }
          });
          act.select(null);
        });
        sources.appendChild(review);
      }
      if (ui.evidence) {
        frag.appendChild(h('p', 'note', 'Baseline choices are limited to the checked validation files.'));
      }
      const host = frag.appendChild(h('div'));
      const compare = () => predictionControls(host, page, choices, ui, act, change);
      if (!page.counts) frag.appendChild(rowFilters(a, ui.where || [], page.total, change));
      if (ui.where?.length) {
        host.appendChild(h('p', 'small muted', 'Clear filters to compare classification predictions across the full file.'));
      } else if (!ui.evidence || ui.compare || ui.draft) compare();
      else {
        // A linked CSV can also contain aggregates. Show pairing controls only on request.
        host.appendChild(button('btn sm', 'Compare classification predictions', () => {
          host.replaceChildren();
          compare();
          host.querySelector('select').focus();
        }));
      }
      const results = h('div', 'filters csv-results'), counts = page.counts;
      if (counts) {
        classificationRates(frag, page.summary);
        results.appendChild(predictionFilters(counts, change, ui));
      }
      tablePaging(results, page, offset => change({ offset }));
      frag.appendChild(results);
      const eligible = counts && [a, b].every(s => s.current && !s.scratch && !s.adopted);
      if (eligible && !ui.case) studyHandoff(frag, page, ui, state.drafts);
      const canInspect = !ui.case && !ui.evidence && A.may('inspect') && actor === window.TuldokAuth?.identity() &&
        committedPredictionPair(page) && a.run === run && a.output === output;
      const generation = main._paint, currentView = main._view;
      const displayed = canInspect ? {...predictionPairView(page), pair: pairKey(page)} : null;
      const inspect = displayed && ((row, button) => {
        if (!button.isConnected || main._paint !== generation || main._view !== currentView ||
            state.sel.train !== id || (state.screen && state.screen !== 'train') ||
            !A.may('inspect') || actor !== window.TuldokAuth?.identity()) return;
        act.setUI('outputTable', {
          id, compare: displayed.compare, offset: 0, case: row[0],
          exactCase: {pair: displayed.pair, row}
        });
      });
      frag.appendChild(outputRows(page, inspect));
      if (counts && !eligible) {
        frag.appendChild(h('p', 'note csv-explain', 'A handoff needs current files built from Git. Choose one run per step and check the trial, or open the committed runs.'));
      } else if (ui.exactCase) {
        const draft = button('btn sm', 'Draft a validation note', () => {
          if (!draft.isConnected || main._paint !== generation || main._view !== currentView ||
              state.sel.train !== id || (state.screen && state.screen !== 'train') ||
              !A.may('inspect') || actor !== window.TuldokAuth?.identity()) return;
          const editor = draftCaseNote(page, state);
          draft.replaceWith(editor);
          editor.querySelector('textarea')?.focus();
        });
        frag.appendChild(draft);
      } else if (counts && ui.case && page.rows.length && page.rows[0].at(-1) !== 'unpaired') {
        frag.appendChild(draftCaseNote(page, state));
      } else if (counts) {
        frag.appendChild(h('p', 'note csv-explain', 'Find one shared case by exact ID to prepare a validation note.'));
      }
    });
  }

  // Draft conditions stay local. The CSV reader resolves each one against the entire file.
  function rowFilters(source, rules, total, change) {
    const box = h('section', 'csv-form'), conditions = h('div', 'filters csv-conditions');
    box.appendChild(h('h3', null, 'Filter rows'));
    const apply = where => {
      status.focus({ preventScroll: true });
      change({ where, offset: 0 });
    };
    if (rules.length) {
      rules.forEach((rule, index) => {
        const label = rule.column + ('value' in rule ? ' = ' + JSON.stringify(rule.value) : ' ≠ ' + rule.different_from);
        const remove = button('btn sm', label + ' ×', () => apply(rules.filter(item => item !== rule)));
        remove.setAttribute('aria-label', 'Remove filter ' + (index + 1) + ' · ' + label);
        remove.title = 'Remove ' + label;
        conditions.appendChild(remove);
      });
      conditions.appendChild(button('btn sm ghost', 'Clear filters', () => apply([])));
      box.appendChild(conditions);
    }
    const status = h('p', 'small csv-explain', rules.length
      ? 'Matching rows · ' + total + ' of ' + source.rows + ' · All filters apply. Repeated IDs are shown separately.'
      : 'Search all ' + source.rows + ' rows by exact text' + (source.columns.length > 1 ? ' or find differences between columns.' : '.'));
    status.setAttribute('role', 'status');
    status.tabIndex = -1;
    status.dataset.key = 'csv-filter-result';
    box.appendChild(status);
    if (rules.length >= 16) return box;
    const form = h('form', 'csv-fields csv-filter');
    const choices = [['', 'Choose…'], ...source.columns.map(name => [name, name])];
    const column = select('Filter column', choices, '', enable, 'csv-filter-column');
    const kinds = [['value', 'Equals text']];
    if (source.columns.length > 1) kinds.push(['different_from', 'Differs from column']);
    const kind = select('Condition', kinds, 'value', draw, 'csv-filter-kind');
    const other = select('Other column', choices, '', enable, 'csv-filter-other');
    const text = h('input');
    text.type = 'text';
    text.placeholder = 'Blank matches empty cells';
    text.maxLength = 1024;
    text.dataset.key = 'csv-filter-value';
    const submit = h('button', 'btn primary', 'Add filter');
    submit.dataset.key = 'csv-filter-add';
    const field = (title, control) => {
      const label = h('label', null, title);
      label.appendChild(control);
      return label;
    };
    function enable() {
      submit.disabled = !column.value || (kind.value === 'different_from' && (!other.value || column.value === other.value));
    }
    form.append(field('Filter column', column), field('Condition', kind), submit);
    const literal = field('Exact text', text), comparison = field('Other column', other);
    function draw() {
      const exact = kind.value === 'value';
      (exact ? comparison : literal).remove();
      submit.before(exact ? literal : comparison);
      enable();
    }
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (submit.disabled) return;
      const value = kind.value === 'value' ? text.value : other.value;
      apply([...rules, { column: column.value, [kind.value]: value }]);
    });
    draw();
    box.appendChild(form);
    return box;
  }

  // Saved studies open an exploratory table. Only the table itself owns active filters.
  function predictionFilters(counts, change, ui) {
    const filters = document.createDocumentFragment();
    const labels = { improved: 'Improved', regressed: 'Regressed', both_correct: 'Both correct', both_wrong: 'Both wrong', unpaired: 'Unpaired' };
    const total = Object.values(counts).reduce((x, y) => x + y, 0);
    for (const [key, label] of Object.entries({ '': 'All', ...labels })) {
      const title = label + ' · ' + (key ? counts[key] : total);
      const select = () => change({ outcome: key, offset: 0, case: '' });
      const tab = ui ? toggle(title, (ui.outcome || '') === key, select, 'csv-' + (key || 'all'))
        : button('btn sm', title, select);
      tab.classList.add('csv-count');
      filters.appendChild(tab);
    }
    const find = h('form', 'csv-find'), input = h('input'), go = h('button', 'btn sm', 'Find');
    input.type = 'search'; input.placeholder = 'Exact case ID'; input.setAttribute('aria-label', input.placeholder);
    input.dataset.key = 'csv-case'; input.value = ui?.case || '';
    find.addEventListener('submit', e => { e.preventDefault(); change({ case: input.value, offset: 0, outcome: '' }); });
    find.append(input, go);
    filters.appendChild(find);
    return filters;
  }

  const outputLabel = c => c.reference + ' · ' + c.output + ' · ' + c.run.slice(0, 8);

  function predictionControls(host, page, available, ui, act, change) {
    const { source: a, baseline: b } = page;
    const { run, output } = a;
    const choices = [{ run, output, reference: a.reference },
      ...available.filter(c => c.run !== run || c.output !== output)];
    const selected = ui.draft || ui.compare;
    if (!ui.evidence && selected && !choices.some(c => c.run === selected.run && c.output === selected.output)) {
      choices.push({ ...selected, reference: 'Previous selection' });
    }
    const form = h('div', 'csv-form');
    const hint = h('p', 'note csv-explain', 'Match cases by ID. Both files must share the ID and reference columns. Predictions are compared as exact text.');
    const controls = h('div', 'csv-fields'), alerts = h('div');
    alerts.setAttribute('role', 'status');
    const field = (name, label, options, value, changed) => {
      const box = h('label', null, label);
      const input = select(label, [['', 'Choose…'], ...options], value || '', changed, 'csv-' + name);
      box.appendChild(input); controls.appendChild(box); return input;
    };
    const draft = { ...selected };
    let revision = 0;
    const other = field('output', 'Baseline output', choices.map((c, i) => [String(i),
      i ? outputLabel(c) : 'Same output']),
      String(choices.findIndex(c => c.run === draft.run && c.output === draft.output)), loadColumns);
    const draw = columns => {
      controls.replaceChildren(other.parentElement);
      if (!columns) return;
      const common = a.columns.filter(name => columns.includes(name));
      const chosen = {};
      for (const [name, label, values] of [['key', 'Case ID', common], ['truth', 'Reference', common],
        ['prediction', 'Selected prediction', a.columns], ['baseline', 'Baseline prediction', columns]]) {
        chosen[name] = field(name, label, values.map(v => [v, v]), draft[name], value => {
          draft[name] = value; enable();
        });
      }
      const apply = button('btn primary', 'Compare predictions', () => change({ compare: { ...draft }, draft: null, offset: 0, outcome: '', case: '' }));
      apply.dataset.key = 'csv-compare';
      function enable() {
        apply.disabled = Object.values(chosen).some(s => !s.value);
        const modified = b && Object.keys(ui.compare).some(k => draft[k] !== ui.compare[k]);
        alerts.textContent = modified ? 'Results below still use the previous selection. Press Compare predictions to update them.' : '';
        act.keepUI('outputTable', { ...ui, draft: b && !modified ? null : { ...draft } });
      }
      controls.appendChild(apply); enable();
    };
    async function loadColumns(value, restore = false) {
      const token = ++revision;
      draw(null); alerts.replaceChildren();
      if (!value) { act.keepUI('outputTable', { ...ui, draft: null }); return; }
      const c = choices[Number(value)];
      draft.run = c.run; draft.output = c.output;
      if (!restore) delete draft.baseline;
      if (c.run === run && c.output === output) return draw(a.columns);
      if (c.columns) return draw(c.columns);
      alerts.textContent = 'Checking the baseline…';
      try {
        const baseline = await readOutputTable({ run: c.run, output: c.output }, ui.evidence);
        if (revision !== token || !form.isConnected) return;
        alerts.replaceChildren(); draw(baseline.source.columns);
      } catch (error) {
        if (revision === token && form.isConnected) { alerts.replaceChildren(); failure(alerts, error); }
      }
    }
    form.append(h('h3', null, 'Compare classification predictions'), hint, controls, alerts);
    host.appendChild(form);
    if (b && b.run === draft.run && b.output === draft.output) draw(b.columns);
    else if (selected) loadColumns(other.value, true);
  }

  function classificationRates(frag, summary) {
    const cols = summary.columns;
    const header = sect('Classification errors', summary.matched + ' paired cases · ID ' + cols.key + ' · reference ' + cols.truth);
    frag.appendChild(header);
    if (summary.matched) {
      const bands = h('div', 'csv-rates');
      for (const [side, name] of [['baseline', cols.baseline], ['selected', cols.prediction]]) {
        const errors = summary[side + '_errors'], rate = summary[side + '_rate'];
        const row = h('div', 'csv-rate ' + side), track = h('span', 'csv-track'), bar = h('span');
        bar.style.width = (100 * rate) + '%';
        track.appendChild(bar); track.setAttribute('aria-hidden', 'true');
        row.append(h('span', null, name + ' · ' + side), track, h('strong', null, (100 * rate).toFixed(2) + '%'),
          h('span', 'small', errors + ' of ' + summary.matched));
        bands.appendChild(row);
      }
      frag.appendChild(bands);
    } else frag.appendChild(h('p', 'note', 'No shared case IDs. Check the selected columns and split before comparing error rates.'));
  }

  function outputRows(page, inspect, indexCase) {
    const table = h('table', 'tv csv-table');
    table.setAttribute('aria-label', page.counts ? 'Paired predictions' : 'Output preview');
    table.appendChild(headRow(page.columns.map(value => [value, null])));
    const body = h('tbody');
    for (const row of page.rows) {
      const tr = h('tr');
      for (const [j, value] of row.entries()) {
        const td = h('td', null, value === null ? '—' : value);
        if (j === 0 && inspect && measuredDisagreement(row)) {
          const selected = [...row];
          const open = button('btn sm', 'Inspect case ' + value, () => inspect(selected, open));
          open.dataset.key = 'inspect-csv-case:' + value;
          td.textContent = '';
          td.appendChild(open);
        }
        tr.appendChild(td);
      }
      if (indexCase && tr.firstChild) indexCase(row[0], tr.firstChild);
      if (page.counts) {
        tr.lastChild.textContent = row.at(-1).replace('_', ' ');
        tr.lastChild.className = row.at(-1);
      }
      body.appendChild(tr);
    }
    table.appendChild(body); return wrapTable(table);
  }

  const nextFields = [['limitation', 'Limitation'], ['next_experiment', 'Next experiment']];
  const decisionFields = [['reasoning', 'Decision and reasoning'], ...nextFields];

  const followupFields = [['outcome', 'What happened'], ['evidence', 'Evidence and run references'],
    ['limitation', 'Limitation'], ['next_experiment', 'Next question'],
    ['comparison', 'Validation receipt path from the code root (optional)', { required: false, maxLength: 512 }]];

  // A redraw subscribes to the current read. Editing or selecting another note supersedes it.
  function noteResult(result, owner, message, show, action) {
    const read = owner.read, mine = turn(result);
    if (action) action.disabled = !!read;
    result.textContent = read ? message : '';
    if (!read) return;
    const current = () => result.isConnected && result._turn === mine && read === owner.read;
    read.then(value => {
      if (current()) show(value);
    }).catch(error => {
      if (current()) { result.replaceChildren(); failure(result, error); }
    }).finally(() => {
      if (action && current()) action.disabled = false;
    });
  }

  // Only a returned pair describes the displayed rows. The selectors may have unapplied edits.
  function predictionPairView({ source, baseline, summary }) {
    const { key, truth, prediction, baseline: control } = summary.columns;
    const compare = { run: baseline.run, output: baseline.output, key, truth, prediction, baseline: control };
    return { run: source.run, output: source.output, compare };
  }

  function pairKey(page) {
    return JSON.stringify([predictionPairView(page), page.source.file_sha256, page.baseline.file_sha256]);
  }

  function committedPredictionPair(page) {
    const fullRun = value => typeof value === 'string' && /^[a-f0-9]{32}(?![\s\S])/.test(value);
    const fileHash = value => typeof value === 'string' && /^[a-f0-9]{64}(?![\s\S])/.test(value);
    const gitCommit = value => typeof value === 'string' && /^(?:[a-f0-9]{40}|[a-f0-9]{64})(?![\s\S])/.test(value);
    if (!page?.counts || ![page.source, page.baseline].every(file =>
      file?.current === true && file.scratch === false && file.adopted === false && fullRun(file.run) &&
      gitCommit(file.commit) && fileHash(file.file_sha256) && typeof file.output === 'string' && file.output &&
      Array.isArray(file.columns))) return false;
    const cols = page.summary?.columns;
    if (!cols || !['key', 'truth', 'prediction', 'baseline'].every(key =>
      typeof cols[key] === 'string' && cols[key] && cols[key].length <= 200)) return false;
    return [cols.key, cols.truth, cols.prediction].every(column => page.source.columns.includes(column)) &&
      [cols.key, cols.truth, cols.baseline].every(column => page.baseline.columns.includes(column));
  }

  function measuredDisagreement(row) {
    return Array.isArray(row) && row.length === 5 &&
      row.slice(0, 4).every(value => typeof value === 'string' && value.trim()) &&
      (row[4] === 'improved' || row[4] === 'regressed');
  }

  function studyHandoff(frag, page, ui, drafts) {
    const pair = pairKey(page), prior = ui.evidence?.study;
    const same = prior?.pair === pair;
    const request = { ...predictionPairView(page), review: true };
    if (ui.outcome) request.outcome = ui.outcome;
    if (same) Object.assign(request, { include: prior.validation, controls: prior.controls });
    const variables = same ? prior.variables : [];
    const key = JSON.stringify([pair, request, variables]);
    const saved = drafts.studyReview;
    const owner = saved?.key === key ? saved : { key };
    const bar = h('div', 'filters'), panel = h('div');
    panel.setAttribute('aria-live', 'polite');
    const prepare = button('btn sm', 'Prepare validation study', () => {
      owner.read = readOutputTable(request, ui.evidence, pair);
      drafts.studyReview = owner;
      display(true);
    });
    const scope = prior && !same
      ? 'New comparison · only these steps. Prior controls and author input hints are excluded.'
      : 'Use the displayed predictions and filter across all pages. Validation data only.';
    bar.append(prepare, h('span', 'small muted', scope));
    frag.append(bar, panel);
    const display = focus => noteResult(panel, owner, 'Checking the full comparison…', checked => {
      const { review, source, baseline, summary, counts } = checked;
      const box = h('section', 'csv-form case-note study-editor');
      box.setAttribute('aria-label', 'Validation study draft');
      const { prediction, baseline: control, key: id, truth } = summary.columns;
      const file = (s, column) => s.reference + ' · ' + s.output + ' · ' + column + ' · ' + s.run.slice(0, 8);
      box.append(h('h3', null, 'Validation study'),
        h('p', 'small', 'Selected · ' + file(source, prediction)),
        h('p', 'small', 'Baseline · ' + file(baseline, control)),
        h('p', 'small', 'ID ' + id + ' · reference ' + truth + ' · ' + summary.matched + ' paired · '
          + counts.improved + ' improved · ' + counts.regressed + ' regressed · ' + counts.unpaired
          + ' unpaired · show ' + (review.view.outcome || 'all').replace('_', ' ')));
      if (review.validation.some(t => t !== source.reference && t !== baseline.reference)) {
        box.appendChild(h('p', 'small', 'Validation targets · ' + review.validation.join(', ')));
      }
      if (variables.length) box.appendChild(h('p', 'small', 'Required input names from the author · ' + variables.join(', ')));
      showTableControls(box, checked);
      box.appendChild(h('p', 'note csv-explain', 'Review your text and column names for sensitive details. Raw rows stay local. Choose a new lowercase .md filename.'));
      if (checked.study_filename) {
        box.appendChild(h('p', 'small', 'Keep the suggested name to link this study in Experiment notes.'));
      }
      panel.replaceChildren(studyEditor(box, drafts, review, checked.study_filename, { variables }));
      if (focus) box.querySelector('input').focus();
    }, prepare);
    display(false);
  }

  function studyEditor(box, drafts, review, filename, { variables = [], source } = {}) {
    const inputs = [['note', 'Study filename', { single: true }], ['question', 'Research question'],
      ['outcome', 'What happened'], ['evidence', 'Evidence'], ...nextFields];
    return noteEditor(box, drafts, {
      key: JSON.stringify([review.checksum, variables, source]), slot: source ? 'decisionDraft' : 'studyDraft',
      inputs, initial: { note: filename }, label: 'Preview validation study',
      busy: 'Rechecking the reviewed evidence…', download: 'Download study',
      submit: async ({ note, ...study }) => {
        const { markdown } = await P.call('handoff', { review, study, note, variables });
        return { markdown, path: note };
      }
    });
  }

  function benchmarkDecision(note, workspace) {
    const box = h('details', 'csv-form case-note study-editor');
    const saved = workspace.ui.savedDecision?.value;
    const filename = saved && !saved.error && !saved.study && !saved.decision ? saved.path : '';
    box.append(h('summary', null, 'Record a decision'),
      h('p', 'small', 'What should change and why? Cite the cases and values you checked. Include your prediction, controls, stopping rule and any review needed before execution.'),
      h('p', 'small', 'Preview rechecks these validation runs and counts. It won’t save files or request work.'),
      h('p', 'note csv-explain', filename
        ? 'Keep the suggested name to show the decision on Overview after committing it. Check for sensitive details and keep the original report.'
        : 'Choose a new lowercase .md filename and reopen it with Choose file. Keep existing decisions and check for sensitive details.'));
    return studyEditor(box, workspace.drafts, note.comparison.study_review, filename, { source: note.checksum });
  }

  function draftCaseNote(page, state) {
    const { drafts } = state;
    const box = h('div', 'csv-form case-note');
    const targets = [page.source.reference, page.baseline.reference];
    const studies = (state.ui.experimentNotes?.value?.notes || []).filter(note =>
      note.study?.validation.some(ref => targets.includes(ref)));
    const [id] = page.rows[0];
    const view = { ...predictionPairView(page), case: id };
    const key = JSON.stringify(view);
    box.append(h('h3', null, 'Handoff · case ' + id),
      h('p', 'note csv-explain', 'Use only for validation data. Review the case ID, column names and your text for sensitive information. Raw predictions stay local.'));
    return noteEditor(box, drafts, {
      key, view, slot: 'caseDraft', op: 'case_note', inputs: decisionFields, studies,
      label: 'Preview validation note', busy: 'Checking committed validation evidence…'
    });
  }

  function followupSource(box, form, draft, sources, invalidate) {
    const controls = h('div', 'followup-source'), choices = h('div');
    choices.setAttribute('aria-live', 'polite');
    const select = button('btn sm', 'Choose a completed study', async () => {
      select.disabled = true;
      choices.textContent = 'Reading committed studies…';
      try {
        const studies = await sources();
        if (!controls.isConnected) return;
        choices.replaceChildren();
        for (const { path, study } of studies) {
          const name = path.split('/').pop();
          const pick = button('btn report-choice', study.question, () => {
            invalidate();
            draft.source = { name, study };
            display();
            manual.focus();
          });
          choices.append(pick, h('div', 'small muted', name));
        }
        if (!studies.length) choices.textContent = 'No committed validation studies listed. Check Experiment notes.';
        else choices.querySelector('button').focus();
      } catch (error) {
        choices.replaceChildren();
        failure(choices, error);
      } finally {
        select.disabled = false;
      }
    });
    const manual = button('btn sm', 'Write my own report', () => {
      invalidate();
      delete draft.source;
      display();
      form.querySelector('textarea').focus();
    });
    function display() {
      const source = draft.source;
      for (const input of form.querySelectorAll('label > textarea, label > input')) {
        input.disabled = input.parentElement.hidden = !!source;
      }
      manual.hidden = !source;
      select.hidden = !!source;
      choices.replaceChildren();
      if (source) {
        choices.append(h('h3', null, source.study.question), h('p', 'note', source.name + ' · Local evidence unchecked'),
          studyFindings(source.study).grid);
      }
    }
    controls.append(select, choices, manual);
    box.appendChild(controls);
    display();
  }

  function followupEditor(note, drafts, sources) {
    const box = h('details', 'case-followup');
    box.append(h('summary', null, 'Record a follow-up'),
      h('p', 'note', sources ? 'Choose a study to include its findings and link the evidence, or write your own report.'
        : 'Cite the study, revision and runs. You can link a committed validation receipt.'));
    const key = note.receipt;
    return noteEditor(box, drafts, {
      key, view: { receipt: key }, slot: 'followupDraft', op: 'case_followup', inputs: followupFields,
      label: 'Preview follow-up', busy: 'Preparing an updated note…', sources
    });
  }

  function noteEditor(box, drafts, { key, view, slot, op, inputs, label, busy, pick, studies, sources, initial = {},
    download = 'Download case note', submit = fields => P.call(op, { ...view, ...fields }) }) {
    const saved = drafts[slot];
    const draft = saved?.key === key ? saved : { key, fields: initial };
    const fields = draft.fields;
    if (box.tagName === 'DETAILS') {
      box.open = !!draft.open;
      box.addEventListener('toggle', () => {
        if (box.isConnected) {
          draft.open = box.open;
          drafts[slot] = draft;
        }
      });
    }
    const result = h('div');
    result.setAttribute('role', 'status');
    const form = h('form');
    const action = h('button', 'btn primary', label);
    function invalidate() {
      draft.read = null; action.disabled = false; result.replaceChildren();
      drafts[slot] = draft;
    }
    function change(name, value) {
      invalidate();
      if (value) fields[name] = value;
      else delete fields[name];
    }
    if (pick) {
      fields.followup = Number(pick.value);
      pick.addEventListener('change', () => change('followup', Number(pick.value)));
    }
    for (const [name, label, { single, required = true, maxLength = 2000 } = {}] of inputs) {
      const field = h('label', null, label), input = h(single ? 'input' : 'textarea');
      input.dataset.key = 'decision-' + name; input.required = required; input.maxLength = maxLength;
      if (!single) input.rows = 2;
      input.value = fields[name] || '';
      input.addEventListener('input', () => change(name, input.value));
      field.appendChild(input); form.appendChild(field);
    }
    if (sources) followupSource(box, form, draft, sources, invalidate);
    if (studies?.length || fields.studies?.length) {
      const group = h('fieldset', 'case-studies');
      group.append(h('legend', null, 'Supporting studies · optional'), h('p', 'small',
        'Link the saved reports by checksum. Readers check each study separately. Runs may differ.'));
      const options = studies.map(({ path, study }) => ({
        label: study.question, note: path.split('/').pop(), check: study.checksum
      }));
      // Keep a previously selected checksum visible if a refresh replaces or removes its report.
      for (const pin of fields.studies || []) {
        if (!options.some(item => item.note === pin.note && item.check === pin.check)) {
          options.push({ ...pin, label: 'Previous selection · ' + pin.note + ' · ' + pin.check.slice(0, 10) });
        }
      }
      const choices = options.map(({ label, note, check }) => {
        const line = h('label'), input = h('input');
        input.type = 'checkbox';
        input.checked = !!fields.studies?.some(pin => pin.note === note && pin.check === check);
        line.append(input, h('span', null, 'Cite study · ' + label));
        group.appendChild(line);
        return { input, pin: { note, check } };
      });
      group.addEventListener('change', () => {
        const pins = choices.filter(item => item.input.checked).map(item => item.pin);
        change('studies', pins.length ? pins : null);
      });
      form.appendChild(group);
    }
    form.appendChild(action);
    const display = focus => noteResult(result, draft, busy, ({ markdown, path, validation }) => {
      const preview = h('textarea');
      preview.setAttribute('aria-label', 'Markdown preview');
      preview.rows = 9; preview.readOnly = true; preview.value = markdown;
      const save = button('btn', download, () => {
        const a = h('a');
        a.href = URL.createObjectURL(new Blob([markdown], { type: 'text/markdown' }));
        a.download = path; a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      });
      const destination = op ? ' to show this decision in Overview.' : ' inside the project.';
      result.replaceChildren(h('p', 'note', 'Review before adding to Git. Save as notes/' + path
        + destination + ' Nothing has been saved.'), preview, save);
      if (validation) result.prepend(h('p', 'small', 'Linked validation targets · ' + validation.join(', ')));
      if (focus) {
        preview.focus();
        if (op === 'case_followup' || op === 'case_link') preview.scrollTop = preview.scrollHeight;
      }
    }, action);
    form.addEventListener('submit', e => {
      e.preventDefault();
      const source = sources && draft.source;
      draft.read = submit(source ? { from_study: source.name, check: source.study.checksum } : fields);
      drafts[slot] = draft;
      display(true);
    });
    display(false);
    box.append(form, result);
    return box;
  }

  function caseVariant(opened, note, act) {
    const panel = h('div', 'case-variant');
    const start = button('btn sm', 'Propose a variant', () => {
      opened.variant = { command: [...note.command], name: '', question: '' };
      draw(); panel.querySelector('input')?.focus();
    });
    function draw() {
      const v = opened.variant;
      if (!v) { panel.replaceChildren(start); return; }
      const form = h('form'), review = h('div'), args = h('div', 'variant-args');
      const preview = h('button', 'btn primary', 'Review variant');
      const discard = button('btn ghost', 'Discard proposal', () => {
        opened.variant = null; draw(); start.focus();
      });
      const key = 'keep-variant:' + note.checksum;
      const invalidate = () => {
        v.read = null; preview.disabled = false; review.replaceChildren();
        A.slot(key).refusal = null;
      };
      function field(label, value, changed, multiline = false) {
        const wrap = h('label', null, label), input = h(multiline ? 'textarea' : 'input');
        input.value = value; input.dataset.key = 'variant-' + label;
        input.addEventListener('input', () => { invalidate(); changed(input.value); });
        wrap.appendChild(input); return wrap;
      }
      function argumentsList() {
        args.replaceChildren();
        v.command.forEach((word, i) => {
          const row = h('div');
          const remove = button('btn sm ghost', '×', () => {
            invalidate(); v.command.splice(i, 1); argumentsList();
            (args.children[Math.min(i, v.command.length - 1)]?.querySelector('input,textarea') || add).focus();
          });
          remove.title = 'Remove argument ' + i; remove.setAttribute('aria-label', remove.title);
          row.append(field('Argument ' + i, word, value => { v.command[i] = value; }, /[\r\n]/.test(word)), remove);
          args.appendChild(row);
        });
      }
      const add = button('btn sm', 'Add argument', () => {
        invalidate(); v.command.push(''); argumentsList(); args.lastChild.querySelector('input').focus();
      });
      argumentsList();
      const actions = h('div', 'filters');
      actions.append(preview, discard);
      form.append(h('h3', null, 'Branch ' + note.page.source.reference),
        h('p', 'note', 'Keep the control and use the same sources, inputs, runtime, settings, limits and outputs. Change the arguments for a new validation question.'),
        field('New step ID', v.name, value => { v.name = value; }),
        field('Question and prediction', v.question, value => { v.question = value; }, true),
        args, add, actions);
      function show(focus) {
        noteResult(review, v, 'Checking the original comparison and proposed step…', proposal => {
          const heading = h('h3', null, 'Review ' + proposal.reference);
          heading.tabIndex = -1;
          const parent = proposal.parent, control = proposal.control;
          review.replaceChildren(heading,
            h('p', null, 'From ' + parent.reference + ' · ' + parent.run.slice(0, 8)
              + ' with control ' + control.reference + ' · ' + control.run.slice(0, 8)),
            h('p', 'decision-text', v.question));
          const literal = word => word === null ? '(absent)' : JSON.stringify(word);
          for (const change of proposal.changes) {
            review.appendChild(h('pre', 'variant-change', 'Argument ' + change.index + '   ' + literal(change.before) + ' → ' + literal(change.after)));
          }
          for (const warning of proposal.warnings) review.appendChild(h('p', 'note', warning.message));
          const detail = h('details');
          detail.append(h('summary', null, 'Exact definition and inherited inputs'), h('pre', null, proposal.text));
          review.append(detail, h('p', 'note', A.may('edit')
            ? 'Keep creates an unsaved step. Review pending edits and save before committing and planning. No build is requested.'
            : 'You can review this proposal. Keeping it requires edit access.'));
          const request = v.request;
          form.inert = !!A.slot(key).busy;
          review.appendChild(A.group(key, [{ id: 'keep', label: 'Keep new step', who: 'edit', cls: 'btn primary',
            busy: 'Checking…', run: async () => {
              form.inert = true;
              try { return await P.call('keep_case_variant', { ...request, review: proposal.review }); }
              finally { form.inert = false; }
            },
            done: result => {
              if (opened.variant !== v) return;
              opened.variant = null;
              if (panel.isConnected) act.go('overview', 'edit:' + result.reference);
            }
          }]));
          if (focus) heading.focus();
        }, preview);
      }
      form.addEventListener('submit', event => {
        event.preventDefault();
        v.request = { receipt: note.receipt, reference: 'steps/' + v.name.trim(), question: v.question, command: [...v.command] };
        v.read = P.call('draft_case_variant', v.request);
        show(true);
      });
      review.setAttribute('role', 'status');
      panel.replaceChildren(form, review);
      show(false);
    }
    draw(); return panel;
  }

  function followupReport(entry, number, latest, inspect) {
    const panel = h('section', 'followup-report');
    panel.append(h('h3', null, latest ? 'Latest follow-up' : 'Earlier follow-up ' + number),
      h('p', 'small muted', 'Author report · check the cited evidence separately'),
      h('p', 'decision-text', entry.outcome),
      h('strong', null, 'Limitation'), h('p', 'decision-text', entry.limitation),
      h('strong', null, latest ? 'Next question' : 'Question at the time'), h('p', 'decision-text', entry.next_experiment));
    const citation = h('details');
    citation.append(h('summary', null, latest ? 'Evidence and run references' : 'Evidence for follow-up ' + number),
      h('p', 'decision-text', entry.evidence));
    panel.appendChild(citation);
    if (entry.comparison) {
      const check = button('btn sm', 'Check follow-up ' + number, () => inspect(number));
      check.dataset.key = 'check-followup-' + number;
      panel.append(check, h('span', 'small muted', entry.comparison.path));
    }
    return panel;
  }

  function priorLinkedFollowup(followups) {
    if (followups.at(-1)?.comparison != null) return 0;
    for (let i = followups.length - 2; i >= 0; --i) {
      const link = followups[i]?.comparison;
      if (typeof link?.path === 'string' && link.path.length > 0 &&
          typeof link.sha256 === 'string' && /^[0-9a-f]{64}(?![\s\S])/.test(link.sha256)) return i + 1;
    }
    return 0;
  }

  function decisionCard({ selection: s, observation: o, validation, followups = [] }, inspect, checkStudy, checkPrior) {
    const card = h('div', 'csv-form decision-card');
    const grid = h('div', 'decision-grid'), comparison = h('div'), prose = h('div');
    comparison.append(h('h3', null, 'Case ' + s.case + ' · ' + o.outcome.replace('_', ' ') + ' · exploratory'),
      h('p', 'small muted', 'Recorded errors · ' + o.paired + ' paired cases · ' + o.unpaired + ' unpaired'));
    const scores = h('dl', 'decision-scores');
    for (const [label, step, column, errors] of [['Control', validation.at(-1), s.baseline, o.baseline_errors],
      ['Selected', validation[0], s.prediction, o.selected_errors]]) {
      const name = h('dt', null, label + ' · ' + column);
      name.appendChild(h('span', 'small muted', step));
      scores.append(name, h('dd', 'num', errors));
    }
    comparison.appendChild(scores);
    if (s.studies) {
      comparison.appendChild(h('p', 'small', 'Cited studies · check each separately'));
      for (const ref of s.studies) {
        const action = button('btn sm', 'Check study · ' + ref.note, () => checkStudy(ref));
        action.title = 'Study checksum · ' + ref.check;
        comparison.appendChild(action);
      }
    }
    for (const [name, label] of decisionFields) {
      const heading = name === 'next_experiment' ? (followups.length ? 'Original proposal' : 'Proposed next experiment') : label;
      prose.append(h('strong', null, heading), h('p', 'decision-text', s[name]));
    }
    grid.append(comparison, prose);
    if (followups.length) {
      grid.classList.add('has-followup');
      const latest = followupReport(followups.at(-1), followups.length, true, inspect);
      const prior = checkPrior && priorLinkedFollowup(followups);
      if (prior) {
        const label = 'Check prior evidence · follow-up ' + prior;
        const open = button('btn sm', label, () => {
          if (open.isConnected && !open.disabled && checkPrior(prior)) open.disabled = true;
        });
        open.dataset.key = 'check-prior-followup-' + prior;
        latest.append(h('p', 'small muted', 'The latest report has no linked comparison. This checks the earlier evidence only.'), open);
      }
      if (followups.length > 1) {
        const earlier = h('details');
        earlier.appendChild(h('summary', null, 'Earlier reports (' + (followups.length - 1) + ')'));
        followups.slice(0, -1).forEach((entry, i) => earlier.appendChild(followupReport(entry, i + 1, false, inspect)));
        latest.appendChild(earlier);
      }
      grid.appendChild(latest);
    }
    card.appendChild(grid);
    return card;
  }

  function studyCard(study, path, inspect) {
    const card = h('div', 'csv-form decision-card');
    card.append(h('p', 'small muted', 'Validation study · notes/' + path + ' · Local evidence unchecked'),
      h('h3', null, study.question));
    const { grid, result } = studyFindings(study);
    const label = study.view ? 'Check validation study and show rows' : 'Check validation study';
    if (study.input_advice?.length) {
      result.appendChild(h('strong', null, 'For a fresh build'));
      for (const line of study.input_advice) result.appendChild(h('p', 'decision-text', line));
    }
    card.append(grid, button('btn sm primary', label, inspect),
      h('span', 'small muted', ' Checks local evidence without starting a build.'));
    return card;
  }

  function studyFindings(study) {
    const grid = h('div', 'decision-grid'), result = h('div'), prior = h('div');
    result.append(h('strong', null, 'Reported outcome'), h('p', 'decision-text', study.outcome),
      h('strong', null, 'Limitation'), h('p', 'decision-text', study.limitation));
    prior.append(h('strong', null, 'Evidence and prior work'), h('p', 'decision-text', study.evidence),
      h('strong', null, 'Proposed next experiment'), h('p', 'decision-text', study.next_experiment));
    grid.append(result, prior);
    return { grid, result };
  }

  const producerLabels = {
    'cited-run': 'Cited run',
    'different-run': 'Different run',
    'commit-conflict': 'Run ID matches but commit differs',
    'no-citation': 'No citation for this target and subject'
  };

  // A plan selects all its runs for the validation targets, not only its cited rows.
  function citedHistoryPlans(study, plans, validation) {
    const hex = (value, size) => typeof value === 'string' && value.length === size && !/[^0-9a-f]/.test(value);
    const revision = value => hex(value, 40) || hex(value, 64);
    const target = /^(steps|benchmarks)\/[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/;
    const subject = /^[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/;
    if (!hex(study.checksum, 64) || !Array.isArray(study.validation) || !Array.isArray(validation) ||
        !validation.length || validation.length !== study.validation.length ||
        !validation.every((ref, i) => typeof ref === 'string' && target.test(ref) && ref === study.validation[i])) return null;
    const targets = new Set(validation), citations = study.cited_runs;
    if (targets.size !== validation.length || !citations || typeof citations !== 'object' || Array.isArray(citations)) return null;
    const cited = new Map(Object.entries(citations)), citedTargets = new Set(), citedRuns = new Set();
    for (const [key, row] of cited) {
      const [ref, name, extra] = key.split('#');
      if (!targets.has(ref) || extra !== undefined || (ref.startsWith('benchmarks/') ? !name || !subject.test(name) : name !== undefined) ||
          !hex(row?.run, 32) || !revision(row?.commit) || citedRuns.has(row.run)) return null;
      citedTargets.add(ref);
      citedRuns.add(row.run);
    }
    if (citedTargets.size !== targets.size) return null;
    const covered = new Set(), planIds = new Set(), selected = [];
    for (const plan of plans) {
      if (!hex(plan?.plan_id, 32) || planIds.has(plan.plan_id) || !revision(plan.commit) ||
          !Array.isArray(plan.runs) || !plan.runs.length) return null;
      planIds.add(plan.plan_id);
      let count = 0;
      for (const row of plan.runs) {
        if (!targets.has(row?.reference) || !hex(row.run, 32) || (row.reference.startsWith('benchmarks/')
          ? typeof row.subject !== 'string' || !subject.test(row.subject) : row.subject !== '')) return null;
        if (!citedRuns.has(row.run) && row.producer !== 'cited-run') continue;
        const key = row.subject ? row.reference + '#' + row.subject : row.reference;
        const original = cited.get(key);
        if (original?.run !== row.run || original.commit !== plan.commit || row.producer !== 'cited-run' ||
            typeof row.current !== 'boolean' || covered.has(key)) return null;
        covered.add(key);
        count += 1;
      }
      if (count) {
        if (count !== plan.runs.length) return null;
        selected.push(plan.plan_id);
      }
    }
    // The same bound as the existing from_plans history selector.
    return covered.size === cited.size && selected.length <= 50 ? selected : null;
  }

  function fullHistorySelection(ids) {
    return Array.isArray(ids) && ids.length > 0 && ids.length <= 50 && new Set(ids).size === ids.length &&
      ids.every(id => typeof id === 'string' && id.length === 32 && !/[^a-f0-9]/.test(id));
  }

  function restoreHistorySelection(intent, plans, validation, study, current) {
    if (!intent || !current() || !A.may('inspect') || intent.actor !== window.TuldokAuth?.identity() ||
        intent.check !== study.checksum || !fullHistorySelection(intent.plans) || !Array.isArray(plans) ||
        !Array.isArray(validation) || !Array.isArray(study.validation) ||
        validation.length !== study.validation.length || study.validation.some(ref => !validation.includes(ref))) return [];
    const inventory = new Map();
    for (const row of plans) inventory.set(row.plan_id, (inventory.get(row.plan_id) || 0) + 1);
    return intent.plans.every(id => inventory.get(id) === 1) ? intent.plans : [];
  }

  function studyHistory(study, saved, act, current) {
    const panel = h('details', 'study-history'), toggle = h('summary', null, 'Browse local builds');
    const listing = h('div'), result = h('div');
    toggle.dataset.key = 'study-history';
    result.setAttribute('role', 'status');
    result.tabIndex = -1;
    const check = study.checksum;
    function list() {
      const intent = saved.historySelection;
      delete saved.historySelection;
      const history = { selected: new Set() };
      history.read = P.call('saved_case', { check, history: true }).then(answer => {
        if (saved.history === history) {
          for (const id of restoreHistorySelection(intent, answer.history, answer.validation, study, current)) {
            history.selected.add(id);
          }
          history.restorePending = history.selected.size > 0;
        }
        return answer;
      });
      saved.history = history;
      display();
    }
    function display() {
      const history = saved.history, selected = history.selected;
      turn(result);
      result.replaceChildren();
      noteResult(listing, history, 'Reading build dates and revisions…', ({ history: plans, validation }) => {
        listing.replaceChildren();
        if (!plans.length) {
          listing.appendChild(h('p', 'note', 'No successful committed builds here for this study. Check the current study to review a validation build.'));
          return;
        }
        const against = history.against;
        const verify = button('btn sm primary', against ? 'Compare selections' : 'Verify selected builds', () => verifyPage());
        verify.dataset.key = 'history-verify';
        const inputs = new Map();
        const cited = !against && A.may('inspect') ? citedHistoryPlans(study, plans, validation) : null;
        const verifyCited = cited && button('btn sm', 'Verify cited builds', () => {
          if (!verifyCited.isConnected || !panel.open || saved.history !== history || saved.value?.study?.checksum !== check ||
              history.against || selected.size || !A.may('inspect')) return;
          for (const id of cited) {
            selected.add(id);
            inputs.get(id).checked = true;
          }
          update();
          verifyPage();
        });
        if (verifyCited) verifyCited.dataset.key = 'history-verify-cited';
        function update() {
          verify.disabled = !selected.size || !!(against && !against.size);
          if (verifyCited) verifyCited.disabled = !!selected.size;
        }
        update();
        function choices(side, selection) {
          const choices = h('fieldset');
          const title = side ? side + ' selection' : 'Select one build per target and subject';
          choices.appendChild(h('legend', 'small', title + ' · ' + validation.join(', ')));
          for (const plan of plans) {
            const label = h('label'), input = h('input'), text = h('span');
            input.type = 'checkbox';
            input.dataset.key = 'history-' + side + plan.plan_id;
            input.checked = selection.has(plan.plan_id);
            if (verifyCited) inputs.set(plan.plan_id, input);
            input.addEventListener('change', () => {
              if (input.checked) selection.add(plan.plan_id);
              else selection.delete(plan.plan_id);
              update();
              delete history.readCheck;
              history.restored?.remove();
              history.restorePending = false;
              history.restored = null;
              turn(result);
              result.replaceChildren();
            });
            const heading = h('strong', null, time(plan.finished_at));
            const ids = h('span', 'mono', 'Git ' + plan.commit.slice(0, 10) + ' · plan ' + plan.plan_id.slice(0, 8));
            ids.title = 'Git ' + plan.commit + ' · plan ' + plan.plan_id;
            text.append(heading, ids);
            for (const run of plan.runs) {
              const state = run.current == null ? 'product missing' : run.current ? 'current' : 'earlier';
              const line = h('span', 'small', [run.reference, run.subject, state].filter(Boolean).join(' · '));
              if (run.producer) {
                const label = h('strong', null, producerLabels[run.producer]);
                line.append(' · ', label, ' · ', h('span', 'mono', run.run.slice(0, 8)));
              }
              text.appendChild(line);
            }
            label.append(input, text);
            choices.appendChild(label);
          }
          return choices;
        }
        const mode = button('btn sm ghost', against ? 'Return to one selection' : 'Compare two selections', () => {
          history.against = against ? null : new Set();
          delete history.readCheck;
          history.focusMode = true;
          display();
        });
        mode.dataset.key = 'history-mode';
        const group = h('div', 'history-selections');
        group.appendChild(choices(against ? 'First' : '', selected));
        if (against) group.appendChild(choices('Second', against));
        const hint = against ? 'Choose one build per target and subject on each side. Check one selection to inspect saved rows.'
          : 'Build records only. Verification checks the selected files against this study without running a build.';
        listing.appendChild(h('p', 'small muted', hint));
        if (history.restorePending) {
          history.restored = h('p', 'small muted', 'Previous build selection, not yet verified here.');
          listing.appendChild(history.restored);
        }
        listing.append(group, verify, ...(verifyCited ? [verifyCited] : []), mode);
        if (history.focusMode) {
          delete history.focusMode;
          (group.querySelector('fieldset:last-child input') || mode).focus();
        }
        function verifyPage(offset) {
          history.restored?.remove();
          history.restorePending = false;
          history.restored = null;
          const args = { check, from_plans: [...selected] };
          if (against) args.against_plans = [...against];
          else if (study.view) Object.assign(args, { view: true, offset });
          history.readCheck = { args, actor: window.TuldokAuth?.identity(), read: P.call('saved_case', args) };
          showCheck(true);
        }
        function showCheck(focus) {
          const record = history.readCheck;
          noteResult(result, record, 'Checking selected evidence…', answer => {
            const currentActor = () => A.may('inspect') && record.actor === window.TuldokAuth?.identity();
            if (!currentActor()) { result.replaceChildren(); return; }
            const note = answer.study;
            const box = note.pair ? pairedEvidence(note) : comparisonEvidence(note, verifyPage);
            if (matchedHistoricalStudy(note, record.args)) {
              const open = button('btn sm', 'Open checked study in Train', () => {
                if (!open.isConnected || !panel.open || saved.history !== history || history.readCheck !== record ||
                    saved.value?.study?.checksum !== check || !currentActor()) return;
                act.keepUI('historicalStudy', { args: record.args, actor: record.actor, read: Promise.resolve(note) });
                act.go('train', 'history-study');
              });
              open.dataset.key = 'open-checked-historical-study';
              box.appendChild(open);
            }
            result.replaceChildren(box);
            if (focus) (result.querySelector('.saved-rows [role="status"]') || result).focus();
          }, verify);
        }
        if (history.readCheck) showCheck(false);
      });
    }
    panel.appendChild(toggle);
    for (const [target, cited] of Object.entries(study.cited_runs || {})) {
      panel.appendChild(h('p', 'small muted', 'Study cites ' + target + ' · run ' + cited.run + ' · Git ' + cited.commit.slice(0, 10)));
    }
    panel.append(listing, result, button('btn sm ghost', 'Refresh build list', list));
    panel.open = !!saved.browsing;
    if (saved.history) display();
    panel.addEventListener('toggle', () => {
      if (!panel.isConnected) return;
      saved.browsing = panel.open;
      if (panel.open && !saved.history) list();
    });
    return panel;
  }

  // One snapshot per selection. Readers share the text, never the comparison.
  function noteSource(file) {
    const problem = file.size > 256 * 1024 ? new Error('Choose a note or receipt up to 256 KiB.') : null;
    let reading;
    async function decode() {
      if (problem) throw problem;
      const bytes = await file.arrayBuffer();
      try {
        return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
      } catch {
        throw new Error('Choose a note or receipt saved as UTF-8 text.');
      }
    }
    return { problem, read: () => reading ??= decode() };
  }

  function readReceipt(receipt, include_final, offset = 0) {
    // Each explicit scope gets one inspection. The service owns parsing and saved view selection.
    const args = { receipt, include_final };
    if (offset) args.table = { saved: true, offset };
    else args.report = true;
    return P.call('resume', args);
  }

  function receiptResult(result, checkedAt, changePage, checkFollowup, checkStudy) {
    const box = h('div', 'linked-report receipt-result');
    const { coverage, receipt_check, files, plan, assessments } = result;
    const panels = h('div', 'receipt-panels');
    panels.append(h('strong', null, 'Validation ' + coverage.validation),
      h('strong', null, 'Final ' + coverage.final), h('span', 'small muted', 'Last file check · ' + time(checkedAt)));
    box.append(panels, h('p', 'small muted', 'Selected targets · ' + plan.targets.join(', ')));
    if (coverage.final === 'undeclared') {
      box.appendChild(h('p', 'note', 'This receipt only covers validation. It cannot establish a final result.'));
    } else if (coverage.final === 'omitted') {
      box.appendChild(h('p', 'note', 'Partial check. The frozen final comparison is still unchecked.'));
    }
    if (result.state === 'needs-build') {
      box.appendChild(h('p', null, plural(plan.counts.build, 'step') + ' to build. No files compared. No work started.'));
    } else if (result.state === 'different') {
      box.appendChild(h('p', 'failure', 'Files differ. Inspect the expected and local hashes before using the result.'));
    } else if (receipt_check.all_files_matched) {
      box.appendChild(h('p', null, 'All declared files matched. Check the scientific interpretation separately.'));
    }
    if (receipt_check.matched_observation_rows != null) {
      box.appendChild(h('p', null, plural(receipt_check.matched_observation_rows, 'observation row')
        + ' matched in the selected results, including any unavailable entries.'));
    }
    if (result.study) {
      box.appendChild(comparisonEvidence({ ...result.study, comparison: result }, changePage));
      return box;
    }
    if (result.decision) {
      box.appendChild(decisionCard(result.decision, checkFollowup, checkStudy));
      if (result.decision.page) box.appendChild(outputRows(result.decision.page));
    }
    showSharedInputs(box, result);
    for (const report of assessments) {
      const summary = S.parts.summaryLabel(report);
      if (!summary && !report.objectives.length) continue;
      box.appendChild(h('h3', null, report.benchmark));
      if (summary) box.appendChild(h('p', report.reproduction === 'different' ? 'failure' : 'small', summary));
      if (report.reason) box.appendChild(h('p', 'small muted', report.reason));
      showObjectives(box, report);
    }
    showCounts(box, result);
    if (files.length) box.appendChild(fileEvidence(files, 'Inspect ' + plural(files.length, 'file') + ' and producing runs',
      h('p', 'small', 'A file match alone cannot establish independent reproduction.')));
    return box;
  }

  function receiptCheck(label, read, hasFinal, { lock = [], onDecision, act, screen }) {
    const actions = h('div', 'receipt-actions'), output = h('section', 'receipt-output');
    actions.setAttribute('role', 'group');
    actions.setAttribute('aria-label', label);
    output.setAttribute('aria-label', label + ' check');
    const panel = { actions, output, checkedAt: null };
    const validation = button('btn sm', 'Check validation', () => inspect(false));
    const full = button('btn sm', 'Check validation and final', () => inspect(true));
    actions.appendChild(validation);
    if (hasFinal) actions.appendChild(full);
    async function inspect(include_final, offset) {
      if (validation.disabled) return;
      const controls = [validation, full, ...lock];
      controls.forEach(control => control.disabled = true);
      panel.checkedAt = null;
      output.textContent = 'Checking local files…';
      try {
        const receipt = await read();
        const result = await readReceipt(receipt.text, include_final, offset);
        full.hidden = result.coverage.final === 'undeclared';
        if ((result.study || result.decision) && onDecision) return onDecision(receipt.text, result);
        const followup = number => openFollowup(act, { ...result.decision, receipt: receipt.text }, number);
        const checkedAt = new Date();
        const body = receiptResult(result, checkedAt, offset => inspect(false, offset), followup,
          ref => openCitedStudy(act, ref));
        if (!result.decision) validationOutputs(body, result, act, result.study ? 'study' : 'receipt', screen);
        output.replaceChildren(h('strong', 'receipt-source', receipt.name), body);
        panel.checkedAt = checkedAt;
        if (offset !== undefined) output.querySelector('.saved-rows [role="status"]')?.focus();
      } catch (error) {
        output.replaceChildren();
        failure(output, error);
      } finally {
        controls.forEach(control => control.disabled = false);
      }
    }
    return panel;
  }

  function reportBody(text, expanded, literal = false) {
    if (literal || text.length > 32768) return h('pre', 'handoff-source', text);
    const body = window.TuldokMarkdown.render(text);
    if (expanded) {
      // Show the author's file hints to keyboard and touch readers. Never follow a link.
      for (const link of body.querySelectorAll('.link[title]')) {
        const path = link.title;
        if (/^(?![\/\\])[^:?#\\]+\.(?:md|markdown|json)$/i.test(path) && path !== link.textContent) {
          link.after(' ', h('code', 'receipt-source', path));
        }
      }
    }
    return body;
  }

  function selectedReport(file, read) {
    const preview = h('details', 'selected-report'), body = h('div');
    preview.append(h('summary', null, 'Read selected file'),
      h('p', 'note', 'Local copy · Author’s interpretation unchecked. Select the file again to read changes.'), body);
    preview.addEventListener('toggle', async () => {
      if (!preview.open || body.hasChildNodes()) return;
      body.textContent = 'Reading file…';
      try {
        const text = await read();
        body.replaceChildren(reportBody(text, true, /\.json$/i.test(file.name)));
      } catch (error) {
        body.replaceChildren();
        failure(body, error);
      }
    });
    return preview;
  }

  function selectedReceipt(file, options) {
    const { problem, read } = noteSource(file);
    const local = receiptCheck('Local receipt', async () => ({
      name: 'Selected file · ' + file.name, text: await read()
    }), true, options);
    if (problem) {
      failure(local.output, problem);
      return { output: local.output };
    }
    local.preview = selectedReport(file, read);
    local.name = file.name;
    return local;
  }

  function receiptControls(item, act) {
    const box = h('div', 'receipt-controls');
    const origin = { act, screen: 'overview' };
    const embedded = item.validation && receiptCheck('HANDOFF.md',
      () => ({ name: 'HANDOFF.md', text: item.text }), item.final.length, origin);
    if (embedded) {
      embedded.actions.prepend(h('strong', 'small', 'HANDOFF.md'));
      box.appendChild(embedded.actions);
    }
    const prompt = embedded ? 'Check another receipt' : 'Check local files';
    const input = h('input'), choose = button('btn sm ghost', prompt, () => input.click());
    input.type = 'file';
    input.accept = '.json,.md,.markdown';
    input.hidden = true;
    input.setAttribute('aria-label', 'Separate receipt file');
    const selected = h('strong', 'small receipt-source');
    const picker = h('div', 'receipt-actions'), detail = h('div');
    let fileActions;
    const notice = h('p', 'small muted',
      'Only a check sends the selected receipt to this workspace. Checks compare local files without building.');
    picker.append(choose, input, selected);
    box.append(picker, notice, detail);
    input.addEventListener('change', () => {
      const file = input.files[0];
      input.value = '';  // Allow selecting a newer version at the same path.
      fileActions?.remove();
      detail.replaceChildren();
      choose.textContent = file ? 'Change receipt' : prompt;
      selected.textContent = file ? file.name : '';
      if (!file) return;
      const local = selectedReceipt(file, { ...origin, lock: [choose, input] });
      if (local.actions) fileActions = picker.appendChild(local.actions);
      if (local.preview) detail.appendChild(local.preview);
      detail.appendChild(local.output);
    });
    if (embedded) box.appendChild(embedded.output);
    return box;
  }

  function deliveredFinding(item, saved, act) {
    if (saved.handoffCard) return saved.handoffCard;
    const card = h('article', 'decision-card delivered-finding');
    saved.handoffCard = card;
    const heading = h('div', 'handoff-heading');
    card.appendChild(heading);
    if (item.commit) {
      heading.appendChild(h('span', 'small muted', 'HANDOFF.md · Git ' + item.commit.slice(0, 10) + ' · Author report unchecked'));
    }
    if (item.problem) card.appendChild(h('p', 'note', item.problem));
    if (!item.text) return card;
    const intro = item.text.trim().slice(0, 600).split(/\r?\n\s*\r?\n/, 2).join('\n\n');
    if (item.validation) {
      const panels = item.final.length ? 'Validation and frozen final' : 'Validation only';
      card.appendChild(h('p', 'note', panels + ' declared in the receipt. Choose which files to check.'));
    } else if (!item.problem) {
      card.appendChild(h('p', 'note', 'No embedded receipt. Use the author’s separate JSON or Markdown receipt to compare validation and frozen final files.'));
    }
    const content = h('div');
    const checks = receiptControls(item, act);
    card.appendChild(checks);
    let expanded = false;
    const toggle = button('btn sm ghost', '', () => {
      expanded = !expanded;
      display();
    });
    toggle.dataset.key = 'show-handoff';
    function display() {
      const body = expanded ? item.text : intro;
      // Move the prose only. The selected file, pending request and result stay mounted.
      if (expanded) checks.after(content);
      else checks.before(content);
      content.replaceChildren(reportBody(body, expanded));
      toggle.textContent = expanded ? 'Show summary' : 'Read full handoff';
      toggle.setAttribute('aria-expanded', String(expanded));
    }
    display();
    if (intro !== item.text.trim()) heading.appendChild(toggle);
    return card;
  }

  // One previous selection for both sources. Never retain a pending or refused check.
  function completedCheck(opened) {
    const check = opened?.receiptPanel || opened?.studyCheck;
    return check?.checkedAt ? check : null;
  }

  function rememberReceipt(state, act, next) {
    const opened = state.ui.openedCase;
    if (completedCheck(opened)) act.keepUI('previousReport', opened);
    else if (next === state.ui.previousReport) act.keepUI('previousReport', null);
    if (state.ui.outputTable?.evidence) act.keepUI('outputTable', null);
    act.keepUI('runtimePlan', null);
  }

  function openReceiptDecision(act, text, preview, comparison) {
    const note = result => result.decision
      ? { ...result.decision, receipt: text }
      : { ...result.study, comparison: result };
    startCase(act, async offset => note(await readReceipt(text, false, offset)), 0, preview,
      comparison && note(comparison));
  }

  // Compare literal Markdown references with known Git paths. Never open a path from the text.
  function citedReports(body, source, studies) {
    const paths = new Set(Array.from(body.querySelectorAll('.link[title]:not(.image)'), link => link.title));
    const directory = source.path.split('/').slice(0, -1);
    return studies.filter(study => {
      const parts = study.path.split('/');
      let shared = 0;
      while (shared < directory.length && directory[shared] === parts[shared]) shared++;
      const relative = '../'.repeat(directory.length - shared) + parts.slice(shared).join('/');
      return paths.has(relative) || paths.has('./' + relative);
    });
  }

  // Both views share a requested Git revision. A report check never reads or endorses these notes.
  function experimentNotes(state, act, picker) {
    const saved = state.ui.experimentNotes || { selection: null, expanded: new Set() };
    act.keepUI('experimentNotes', saved);
    const box = h('section', 'case-note'), controls = picker?.controls || h('div', 'filters'), panel = h('div');
    let related, opener;
    box.setAttribute('aria-label', 'Experiment notes');
    panel.setAttribute('aria-live', 'polite');
    const current = report => box.isConnected && state.ui.experimentNotes === saved &&
      (!report || saved.value?.notes?.includes(report));
    function openReport(report, source) {
      if (!current(report)) return;
      opener = report && document.activeElement;
      const previous = saved.selection;
      saved.selection = { report, source };
      if (!saved.read) load();
      else display(previous);
      if (report) {
        const heading = panel.querySelector('h3');
        heading.tabIndex = -1;
        heading.focus();
      }
    }
    function close() {
      saved.selection = null;
      display();
    }
    const toggle = button('btn sm', picker ? 'Open report' : 'Experiment notes', () => {
      if (saved.selection && !saved.selection.report) close();
      else openReport();
    });
    toggle.dataset.key = 'experiment-notes';
    const refresh = button('btn sm ghost', 'Refresh notes', load);
    controls.prepend(toggle, h('span', 'small', 'Browse studies and experiment notes in this project.'), refresh);
    box.append(controls, panel);

    function load() {
      saved.selection = {};
      readNotes();
      display();
    }
    function readNotes() {
      saved.value = null;
      saved.expanded.clear();
      saved.read = P.call('experiment_notes', {}).then(value => {
        if (value.notes.length === 1 && !value.notes[0].study) saved.expanded.add(value.notes[0].path);
        saved.value = value;
      }, error => { saved.value = { error }; });
    }
    async function studies() {
      if (!saved.read) readNotes();
      const reading = saved.read;
      await reading;
      if (!current() || reading !== saved.read) throw new Error('Reports changed. Choose a study again.');
      if (saved.value.error) throw saved.value.error;
      return saved.value.notes.filter(note => note.study);
    }
    // Suggest only reports already discovered in this revision. A shared target is not a file match.
    function relatedReports(study) {
      related = { study, links: h('div', 'filters') };
      related.links.hidden = true;
      showLinks();
      return related.links;
    }
    function reportLink(note, source) {
      return button('btn sm report-choice', 'Open report · ' + note.study.question, () => openReport(note, source));
    }
    function showLinks() {
      if (!related || related.revision === saved.value) return;
      related.revision = saved.value;
      const { study, links } = related;
      links.replaceChildren();
      for (const note of saved.value?.notes || []) {
        if (!note.study || note.study.checksum === study.checksum ||
            !note.targets.some(target => study.comparison.validation.includes(target))) continue;
        if (!links.childElementCount) links.appendChild(h('span', 'small', 'Other studies of these steps · unchecked'));
        if (note.overview) links.appendChild(h('strong', 'small', 'Overview decision'));
        links.appendChild(reportLink(note));
      }
      links.hidden = !links.childElementCount;
    }
    function display(restore) {
      showLinks();
      if (picker) picker.active.hidden = !!saved.selection?.report;
      toggle.setAttribute('aria-expanded', String(!!saved.selection && !saved.selection.report));
      panel.hidden = !saved.selection;
      refresh.hidden = !saved.selection || !!saved.selection.report;
      if (!saved.selection) return;
      refresh.disabled = !saved.value;
      if (!saved.value) {
        panel.replaceChildren(h('p', 'small muted', 'Reading committed experiment notes…'));
        const reading = saved.read;
        reading.then(() => {
          if (reading === saved.read && box.isConnected && state.ui.experimentNotes === saved) display();
        });
        return;
      }
      const { error, commit, notes, omitted } = saved.value;
      if (error) {
        panel.replaceChildren(h('p', 'note', error.message));
        return;
      }
      const card = h('div', 'linked-report delivered-finding');
      const label = saved.selection.report ? 'Author report' : 'Author reports';
      card.append(h('strong', null, label + ' · unchecked'), h('p', 'note', 'Git ' + commit));
      const { report, source } = saved.selection;
      if (report) {
        const study = studyCard(report.study, report.path.split('/').pop(), () => {
          if (!current(report) || saved.selection?.report !== report) return;
          saved.selection = null;
          rememberReceipt(state, act);
          openReceiptDecision(act, report.text);
          act.go('train');
        });
        card.append(study, button('btn sm ghost', source ? 'Back to reports' : 'Close report', () => {
          if (source) return openReport();
          close();
          (opener?.isConnected ? opener : toggle).focus();
        }));
        panel.replaceChildren(card);
        return;
      }
      if (!notes.length) card.appendChild(h('p', 'note',
        'No committed experiment reports found. Check the project handoff for other reports.'));
      let focus;
      const studies = notes.filter(note => note.study);
      if (studies.length) card.appendChild(h('p', 'note', 'Choose a validation study'));
      for (const note of studies) {
        const row = h('div', 'report-row');
        const choice = button('btn report-choice', note.study.question, () => openReport(note, note));
        if (note === restore?.source) focus = choice;
        const detail = h('div', 'small muted', note.targets.join(' · '));
        if (note.overview) detail.prepend(h('strong', null, 'Overview decision · '));
        row.append(choice, detail);
        card.appendChild(row);
      }
      if (studies.length && studies.length < notes.length) card.appendChild(h('p', 'note', 'Experiment notes'));
      for (const note of notes) {
        if (note.study) continue;
        const item = h('details'), body = h('div');
        const heading = note.text?.trimStart().match(/^#{1,6}\s+([^\r\n]{1,120})(?:\r?\n|$)/);
        const summary = h('summary', null, heading?.[1] || note.path);
        const targets = h('span', 'small muted', ' · ' + note.targets.join(' · '));
        summary.appendChild(targets);
        item.append(summary, body);
        function reveal() {
          if (!item.open || body.childElementCount) return;
          if (heading) body.appendChild(h('p', 'note', note.path));
          if (!note.text) body.appendChild(h('p', 'note', note.problem || 'Empty note.'));
          else {
            const report = reportBody(note.text, true);
            if (heading && report.firstElementChild?.textContent === heading[1]) report.firstElementChild.remove();
            for (const cited of citedReports(report, note, studies)) {
              const link = reportLink(cited, note);
              if (note === restore?.source && cited === restore.report) focus = link;
              body.appendChild(link);
            }
            body.appendChild(report);
          }
        }
        item.open = note === restore?.source || saved.expanded.has(note.path);
        reveal();
        item.addEventListener('toggle', () => {
          if (!item.isConnected) return;
          if (item.open) saved.expanded.add(note.path);
          else saved.expanded.delete(note.path);
          reveal();
        });
        card.appendChild(item);
      }
      if (omitted) card.appendChild(h('p', 'note', omitted + ' additional notes omitted. Review them in Git.'));
      panel.replaceChildren(card);
      focus?.focus();
    }
    display();
    return { box, relatedReports, close, studies };
  }

  // One recording per visit. Redraws share the read, never a local match or authority to build.
  function savedDecision(state, act) {
    const box = h('section', 'case-note saved-decision');
    box.setAttribute('aria-label', 'Saved validation decision');
    box.setAttribute('aria-live', 'polite');
    const owner = A.may('owner');
    const previous = state.ui.savedDecision;
    const historyActor = window.TuldokAuth?.identity();
    const saved = previous?.owner === owner && !previous.away ? previous : { owner };
    const current = () => state.screen === 'overview' && !state.sel?.overview && state.ui.savedDecision === saved &&
      historyActor === window.TuldokAuth?.identity();
    if (!saved.read) {
      saved.read = P.call('saved_case', owner ? { include_handoff: true } : {}).then(value => {
        // A return still reads the current Git note. Restore the owner's local selection
        // and time-stamped file checks only for the identical handoff in this session.
        const prior = previous?.value?.handoff;
        if (owner && previous?.owner && prior?.commit && prior.text && value.handoff?.commit === prior.commit
            && value.handoff.text === prior.text) saved.handoffCard = previous.handoffCard;
        const intent = saved.historySelection;
        if (intent && (!current() || intent.actor !== historyActor || value.study?.checksum !== intent.check)) {
          delete saved.historySelection;
        }
        return saved.value = value;
      }, error => saved.value = { error });
      act.keepUI('savedDecision', saved);
    }
    function show({ decision, study, path, handoff, error }) {
      if (error) {
        failure(box, new Error('Could not read the saved validation decision. ' + error.message));
        return;
      }
      const record = study || decision;
      if (!record) {
        if (handoff && owner) {
          box.setAttribute('aria-label', 'Git handoff');
          box.appendChild(deliveredFinding(handoff, saved, act));
        } else box.hidden = true;
        return;
      }
      function inspect(followup) {
        startCase(act, offset => P.call('saved_case', {
          check: record.checksum, followup, view: study?.view ? true : undefined, offset
        })
          .then(answer => answer.study || answer.decision));
        act.go('train');
      }
      if (study) {
        const card = studyCard(study, path, () => inspect());
        card.appendChild(studyHistory(study, saved, act, current));
        box.appendChild(card);
        return;
      }
      const actor = window.TuldokAuth?.identity();
      const checkPrior = A.may('inspect') ? number => {
        if (state.screen !== 'overview' || state.sel?.overview === 'report' || state.ui.savedDecision !== saved ||
            saved.value?.decision !== decision || saved.away || actor !== window.TuldokAuth?.identity() || !A.may('inspect')) return false;
        inspect(number);
        return true;
      } : undefined;
      const card = decisionCard(decision, inspect, ref => openCitedStudy(act, ref), checkPrior);
      const check = button('btn sm primary', 'Check local evidence', () => inspect());
      check.dataset.key = 'check-saved-case';
      card.prepend(h('p', 'small muted', 'Saved decision · notes/' + path + ' · Local evidence unchecked'));
      card.append(check, h('span', 'small muted', ' Opens Train without running a build.'));
      box.appendChild(card);
    }
    if (saved.value) show(saved.value);
    else saved.read.then(value => { if (box.isConnected && state.ui.savedDecision === saved) show(value); });
    if (!owner) return box;
    const fragment = document.createDocumentFragment();
    fragment.append(box, experimentNotes(state, act).box);
    return fragment;
  }

  function startCase(act, load, offset, preview, initial) {
    const opened = { load, offset, preview };
    const read = initial ? Promise.resolve(initial) : load(offset);
    opened.read = read.then(note => {
      // Record completion even if the reader is away. A redraw must not change the check time.
      if (note?.comparison && !note.comparison.citation && note.question) {
        opened.studyCheck = { name: note.question, checkedAt: new Date(), comparison: note.comparison };
      }
      return note;
    });
    // The main view and drawer subscribe to this same promise, possibly after navigation.
    opened.read.catch(() => {});
    if (initial) act.setUI('openedCase', opened);
    else act.keepUI('openedCase', opened);
    return opened;
  }

  function recheckCase(opened, act, plan = null) {
    startCase(act, opened.load, opened.offset, opened.preview);
    act.select(plan);
  }

  function rebuildKey(note) {
    if (note.trialTable) return 'rebuild:trial:' + note.comparison.trials.map(t => t.run).join(':');
    const report = note.comparison?.citation;
    return 'rebuild:' + note.checksum + (report ? ':' + report.followup : '');
  }

  function rebuildDrawer(aside, sel, state, act) {
    const opened = state.ui.openedCase, actor = window.TuldokAuth?.identity();
    drawer(aside, sel, () => opened?.read || Promise.resolve(null), (ins, note) => {
      const plan = note?.comparison
        ? (note.comparison.state === 'needs-build' ? note.comparison.plan : null)
        : note?.rebuild;
      if (!plan?.recover || !plan.review || sel !== rebuildKey(note) || opened.request) {
        ins.appendChild(h('p', 'note', 'Check the case again before reviewing a rebuild. Open the saved decision on Overview or choose a note in Train.'));
        return;
      }
      const scopeLabel = note.trialTable ? 'trial comparison'
        : note.comparison?.citation ? 'follow-up ' + note.comparison.citation.followup
        : note.comparison ? 'study' : 'case ' + note.selection.case;
      ins.appendChild(h('p', 'small', 'Validation only · ' + scopeLabel + ' · plan at the last case check'));
      A.fillPlan(ins, plan, {
        key: 'request:case:' + plan.review,
        scope: { targets: plan.targets, every: plan.every, recover: plan.recover },
        back: () => act.select(null),
        refreshPlan: () => { startCase(act, opened.load, opened.offset, opened.preview); act.reopen(); },
        go: (screen, id) => {
          if (state.ui.openedCase !== opened) return;
          if (id.startsWith('env:')) {
            if (screen !== 'train' || !canOpenPlanRuntime(state, aside, sel, actor)) return;
            act.keepUI('runtimePlan', { env: id, plan: sel, actor, opened });
          }
          if (id.startsWith('request:')) opened.request = id;
          act.go(screen, id);
        }
      });
    });
  }

  function linkEditor(note, drafts) {
    const box = h('details', 'case-followup');
    box.append(h('summary', null, 'Link a comparison to a report'),
      h('p', 'note', 'Choose a validation receipt committed under the code root. Review the targets and appended link before saving.'));
    const choices = note.followups.flatMap((entry, index) => entry.comparison ? [] : [index + 1]);
    const key = note.receipt, draft = drafts.linkDraft;
    const pick = h('select');
    pick.setAttribute('aria-label', 'Report to link');
    for (const n of choices) {
      const option = h('option', null, 'Follow-up ' + n + ' · ' + note.followups[n - 1].outcome.slice(0, 60));
      option.value = n;
      pick.appendChild(option);
    }
    pick.value = draft?.key === key ? draft.fields.followup : choices.at(-1);
    box.appendChild(pick);
    return noteEditor(box, drafts, {
      key, view: { receipt: key }, slot: 'linkDraft', op: 'case_link', inputs: [['path', 'Receipt path from the code root', { maxLength: 512 }]],
      label: 'Preview link', busy: 'Reading the committed receipt…', pick
    });
  }

  function fileEvidence(files, title = 'File evidence', ...context) {
    const section = h('details'), grid = h('div', 'evidence-grid');
    section.append(h('summary', null, title), ...context);
    const labels = { receipt: 'Receipt', 'working-files': 'Working files', git: 'Original Git' };
    for (const file of files) {
      const group = h('section', 'file-evidence'), original = file.original;
      const method = file.comparison === 'observations'
        ? 'Normalized observations · excludes top-level commit and produced'
        : 'File bytes';
      const target = [file.target, file.subject, file.name].filter(Boolean).join(' · ');
      group.append(h('strong', null, target),
        h('p', 'small', [method, file.state, producerLabels[file.producer]].filter(Boolean).join(' · ')));
      const producer = (label, item) => h('p', 'mono', label + ' run ' + item.run + (item.commit ? ' · commit ' + item.commit : ''));
      group.append(producer(labels[original.source], original), producer('Local Git', file));
      if (file.state === 'matched') {
        group.appendChild(h('p', 'mono', 'Same SHA-256 ' + file.sha256));
      } else {
        group.append(h('p', 'mono', 'Expected SHA-256 ' + file.expected), h('p', 'mono', 'Local SHA-256 ' + file.sha256));
      }
      grid.appendChild(group);
    }
    if (files.length) section.appendChild(grid);
    return section;
  }

  function tablePaging(bar, page, changePage, unit = '') {
    const range = (page.offset + 1) + '–' + (page.offset + page.rows.length);
    const description = page.rows.length ? range + ' of ' + page.total + unit : 'No matching rows';
    const position = h('span', 'small muted', description);
    position.setAttribute('role', 'status');
    position.tabIndex = -1;
    bar.appendChild(position);
    function add(offset, label, key) {
      if (offset === null) return;
      const control = button('btn sm', label + unit, () => changePage(offset));
      control.dataset.key = key;
      bar.appendChild(control);
    }
    add(page.previous, 'Previous', 'csv-prev');
    add(page.next, 'Next', 'csv-next');
  }

  function checkedHistoricalCaseIndex(note) {
    const { table, files, validation } = note.comparison, view = note.view;
    if (!table?.counts || table.display !== undefined || !Array.isArray(table.rows) || !Array.isArray(files) ||
        !Array.isArray(validation) || !Array.isArray(view?.controls?.agreement) || !view.compare ||
        table.columns?.length !== 5 || table.columns[0] !== 'case') return null;
    const columns = table.summary?.columns;
    if (!columns || !['key', 'truth', 'prediction', 'baseline'].every(name =>
      typeof columns[name] === 'string' && columns[name] && columns[name] === view.compare[name])) return null;
    const hasFile = (side, selection) => {
      if (!side || typeof selection.target !== 'string') return false;
      const ref = selection.target.startsWith('steps/') ? selection.target : 'steps/' + selection.target;
      return ref === side.reference && selection.output === side.output && validation.includes(ref) &&
        typeof side.run === 'string' && /^[a-f0-9]{32}(?![\s\S])/.test(side.run) &&
        typeof side.file_sha256 === 'string' && /^[a-f0-9]{64}(?![\s\S])/.test(side.file_sha256) &&
        files.filter(file => file.state === 'matched' && file.comparison === 'bytes' && file.target === ref &&
          file.subject === '' && file.name === side.output && file.run === side.run && file.sha256 === side.file_sha256).length === 1;
    };
    if (!hasFile(table.source, view) || !hasFile(table.baseline, view.compare)) return null;
    return new Set(view.controls.agreement);
  }

  function showTableControls(box, page, indexed, showCase) {
    if (page.controls) {
      const controls = h('section', 'csv-controls');
      controls.setAttribute('aria-label', 'Controls before filtering');
      controls.appendChild(h('h5', null, 'Controls before filtering · author criteria'));
      for (const item of page.controls) {
        controls.appendChild(h('p', item.exceptions ? 'exception' : null, item.description));
        const id = item.first_exception, pair = item.observed;
        if (!showCase || !indexed.columns.has(item.column) || !Number.isSafeInteger(item.checked) ||
            !Number.isSafeInteger(item.exceptions) || item.exceptions < 1 || item.exceptions > item.checked ||
            typeof id !== 'string' || !id.trim() || typeof pair?.selected !== 'string' || !pair.selected.trim() ||
            typeof pair?.baseline !== 'string' || !pair.baseline.trim() || pair.selected === pair.baseline) continue;
        const cell = indexed.cases.get(id);
        if (cell) {
          cell.tabIndex = -1;
          controls.appendChild(button('btn sm', 'Show first exception for ' + item.column + ' · case ' + id, () => {
            if (controls.isConnected && cell.isConnected && showCase()) cell.focus();
          }));
        } else if (!indexed.cases.has(id)) {
          controls.appendChild(h('p', 'small muted', 'The first checked exception is not on this page.'));
        }
      }
      box.appendChild(controls);
    }
  }

  function savedRows(page, view, changePage, history) {
    const box = h('section', 'saved-rows');
    box.setAttribute('aria-label', 'Saved CSV view');
    box.appendChild(h('h4', null, 'Exploratory view · ' + page.source.reference + ' · ' + page.source.output));
    if (page.counts) {
      classificationRates(box, page.summary);
      const counts = page.counts;
      box.appendChild(h('p', 'small', counts.improved + ' improved · ' + counts.regressed
        + ' regressed · ' + counts.unpaired + ' unpaired · showing ' + (view.outcome || 'all').replace('_', ' ')));
    }
    const indexed = history && {columns:history.columns,cases:new Map()};
    const table = outputRows(page.display || page, null, indexed && ((id, cell) =>
      indexed.cases.set(id, indexed.cases.has(id) ? null : cell)));
    showTableControls(box, page, indexed, history?.active);
    const bar = h('div', 'filters saved-paging');
    tablePaging(bar, page, changePage, ' rows');
    box.append(bar, table);
    if (page.display) {
      const raw = h('details');
      raw.append(h('summary', null, 'Raw CSV values'), outputRows(page));
      box.appendChild(raw);
    }
    return box;
  }

  function showLocalInputs(box, plan) {
    const sources = h('details', 'input-sources');
    sources.appendChild(h('summary', null, 'Expected local inputs'));
    for (const step of plan.steps) {
      const lines = A.localInputWords(step);
      if (!lines.length) continue;
      const group = h('div', 'file-evidence');
      group.appendChild(h('strong', null, step.reference + '.json'));
      for (const line of lines) group.appendChild(h('p', 'mono', line));
      sources.appendChild(group);
    }
    for (const [name, kind] of Object.entries(plan.prerequisites || {})) {
      if (kind === 'author') sources.appendChild(h('p', 'small', name + ' · the author supplied this name. Check the project code for requirements.'));
    }
    if (sources.childElementCount === 1) return;
    sources.appendChild(h('p', 'small', 'This preview does not read the local data. Tuldok compares the outputs with the receipt.'));
    box.appendChild(sources);
  }

  function showCounts(box, result, prefix = '') {
    if (!result.count_checks?.length) return;
    const group = h('section', 'file-evidence');
    const title = prefix + 'Case counts';
    group.setAttribute('aria-label', title);
    group.appendChild(h('strong', null, title));
    const labels = { matched: 'Count matches', different: 'Count differs', unchecked: 'Unchecked', omitted: 'Omitted' };
    for (const { recorded: row, measured, state } of result.count_checks) {
      const line = h('p', 'small');
      line.append(h('strong', state === 'different' ? 'failure' : null, labels[state]),
        ' · ' + row.benchmark + ' · ' + row.subject + ' · ' + row.metric + ' > ' + row.above,
        ' · recorded ' + row.count + '/' + row.cases);
      if (measured) line.append(' · measured ' + measured.count + '/' + measured.cases);
      group.appendChild(line);
    }
    box.appendChild(group);
  }

  function pairedEvidence(study) {
    const pair = study.pair, box = h('section', 'linked-report paired-evidence');
    box.setAttribute('aria-label', 'Validation build comparison');
    box.append(h('h3', null, pair.agree ? 'Selections agree' : 'Selections differ'),
      h('p', 'small', 'Validation only · File agreement alone cannot establish independent reproduction.'));
    const sides = [['first', 'First'], ['second', 'Second']];
    for (const item of pair.files) {
      const file = h('section', 'file-evidence');
      file.appendChild(h('strong', null, [item.target, item.subject, item.name,
        item.comparison + (item.agree ? ' agree' : ' differ')].filter(Boolean).join(' · ')));
      const group = h('div', 'history-selections');
      for (const [key, title] of sides) {
        const row = item[key], card = h('div', 'history-output');
        card.append(h('strong', null, title + ' · ' + producerLabels[row.producer]),
          h('p', 'small', row.state === 'matched' ? 'Matches receipt' : 'Differs from receipt'),
          h('p', 'mono', 'Run ' + row.run), h('p', 'mono', 'Git ' + row.commit));
        group.appendChild(card);
      }
      file.appendChild(group);
      if (item.first.run === item.second.run) file.appendChild(h('p', 'note', 'Both selections use the same run.'));
      const detail = h('details');
      detail.append(h('summary', 'small', 'Plan IDs and SHA-256 digests'), h('p', 'mono', 'Receipt · ' + item.expected));
      for (const [key, title] of sides) {
        detail.append(h('p', 'mono', title + ' · ' + item[key].sha256),
          h('p', 'mono', title + ' plans · ' + pair[key].plans.join(', ')));
      }
      file.appendChild(detail);
      box.appendChild(file);
    }
    if (pair.inputs.length) box.appendChild(inputHistory(pair.inputs, true));
    for (const [key, title] of sides) {
      showCounts(box, pair[key], title + ' · ');
      for (const report of pair[key].assessments) {
        const view = pair.studies[report.benchmark];
        box.append(h('h3', null, title + ' · ' + view.title), assessmentSection(view, false, report));
      }
    }
    if (!pair.first.assessments.length) box.appendChild(h('p', 'note', 'No scientific objective was assessed.'));
    box.append(h('strong', null, 'Author interpretation unchecked'), h('p', null, study.outcome), h('p', null, study.limitation));
    return box;
  }

  function showSharedInputs(box, { shared_inputs: inputs, files }, sharedRunAction) {
    if (!inputs) return;
    if (inputs.state !== 'shared') {
      box.appendChild(h('p', 'small muted', 'Inputs across selected runs · ' + inputs.description));
      return;
    }
    const section = h('details', 'shared-runs');
    section.append(h('summary', null, 'Inspect ' + plural(inputs.shared.length, 'shared input run')),
      h('p', 'small muted', 'These local results reuse recorded work. Check external data and code separately.'));
    const sources = new Map(files.map(file => [file.run, file]));
    function consumer(run, depth) {
      const { target, subject } = sources.get(run);
      const distance = depth === 1 ? 'Direct input' : depth + ' steps upstream';
      return h('p', 'small', [target, subject, depth && distance].filter(Boolean).join(' · '));
    }
    const grid = h('div', 'evidence-grid');
    for (const input of inputs.shared) {
      const group = h('section', 'file-evidence');
      group.append(h('strong', null, input.reference), h('p', 'mono', input.run));
      if (input.selected) group.appendChild(h('p', 'small', 'Selected result used as input'));
      for (const use of input.consumers) group.appendChild(consumer(use.run, use.depth));
      const inspect = sharedRunAction?.(input);
      if (inspect) group.appendChild(inspect);
      grid.appendChild(group);
    }
    section.appendChild(grid);
    if (inputs.without_inputs.length) {
      const empty = h('section', 'file-evidence');
      empty.appendChild(h('strong', null, 'No recorded input runs'));
      for (const run of inputs.without_inputs) empty.appendChild(consumer(run));
      section.appendChild(empty);
    }
    box.appendChild(section);
  }

  function inputHistory(rows, paired = false) {
    const section = h('section', 'input-history');
    section.setAttribute('aria-label', 'Input history');
    for (const row of rows) {
      const group = h('div', 'file-evidence');
      const [left, right] = paired ? ['first', 'second'] : ['local', 'cited'];
      group.append(h('strong', null, row.description),
        h('p', 'small muted', [row.target, row.subject, left + ' ' + (row.first_run || row.run).slice(0, 8),
          right + ' ' + (row.second_run || row.cited_run).slice(0, 8)].filter(Boolean).join(' · ')));
      for (const input of row.shared) {
        const a = input.first_depth || input.selected_depth, b = input.second_depth || input.cited_depth;
        const location = a !== b ? 'Input depth · ' + left + ' ' + a + ' · ' + right + ' ' + b
          : a === 1 ? 'Direct input to both' : a + ' steps upstream for both';
        const line = h('p', 'shared-input');
        line.append(h('span', 'small', location), h('span', 'mono', input.reference), h('span', 'mono', input.run));
        group.appendChild(line);
      }
      section.appendChild(group);
    }
    return section;
  }

  function comparisonEvidence(note, changePage, openBenchmark, history, {controlAction, currentCasesAction, sharedRunAction} = {}) {
    const { citation, state, plan, files, assessments, from_plans: plans } = note.comparison;
    const evidence = citation || note.comparison;
    const report = citation ? note.followups[citation.followup - 1] : note;
    const box = h('section', 'linked-report');
    box.setAttribute('aria-label', citation ? 'Follow-up comparison' : 'Validation study comparison');
    if (plans) {
      box.appendChild(h('h3', null, 'Selected evidence · read only'));
      for (const plan of plans) box.appendChild(h('p', 'mono', 'Plan ' + plan));
    } else box.append(h('h3', null, citation ? 'Follow-up ' + citation.followup + ' · ' + citation.path : report.question),
      h('p', 'small muted', 'Author report · interpretation unchecked'), h('p', 'decision-text', report.outcome),
      h('p', 'small', report.limitation));
    const messages = { matched: 'The local outputs match the receipt.',
      different: 'Local outputs differ from the receipt. Check inputs and runtime before relying on this report.',
      'needs-build': plural(plan.counts.build, 'step') + ' to build before the comparison is available.' };
    box.append(h('strong', null, messages[state]));
    showCounts(box, note.comparison);
    const producers = new Set(files.map(file => file.producer).filter(Boolean));
    if (producers.size) {
      const detail = producers.size > 1 ? 'Cited and different runs' : producerLabels[files[0].producer];
      box.appendChild(h('p', 'small', detail + ' · A file match alone cannot establish independent reproduction.'));
    }
    if (note.comparison.trial_matches) {
      const group = h('section', 'file-evidence trial-matches');
      group.setAttribute('aria-label', 'Trial matches');
      group.append(h('strong', null, 'The author recorded matching trial and Git outputs.'),
        h('p', 'small muted', 'Replay checks the Git outputs. Original trial files remain private.'));
      for (const [target, match] of Object.entries(note.comparison.trial_matches)) {
        const row = h('p', 'shared-input');
        row.append(h('span', 'small', target), h('span', 'mono', 'Trial ' + match.trial),
          h('span', 'mono', 'Git run ' + match.run));
        group.appendChild(row);
      }
      box.appendChild(group);
    }
    showSharedInputs(box, note.comparison, sharedRunAction);
    if (note.comparison.input_history?.length) box.appendChild(inputHistory(note.comparison.input_history));
    if (note.comparison.table) box.appendChild(savedRows(note.comparison.table, note.view, changePage, history));
    showLocalInputs(box, plan);
    const context = [h('p', 'small', report.evidence)];
    if (citation) context.push(h('p', 'mono', 'Receipt at ' + citation.revision + ' · SHA-256 ' + citation.sha256));
    const source = fileEvidence(files, 'Sources and runs', ...context);
    if (!files.length) {
      for (const [target, run] of Object.entries(evidence.runs)) {
        source.appendChild(h('p', 'mono', target + ' · original ' + run.run + ' · commit ' + run.commit));
      }
    }
    box.appendChild(source);
    if (assessments.length) {
      const studies = h('div', 'report-studies');
      for (const result of assessments) {
        const view = evidence.studies[result.benchmark], study = h('section');
        study.append(h('h3', null, view.title), assessmentSection(view, false, result, {controlAction, currentCasesAction}));
        if (openBenchmark && state !== 'needs-build') study.appendChild(button('btn sm', 'Inspect ' + view.name, () => openBenchmark(view.name)));
        studies.appendChild(study);
      }
      box.appendChild(studies);
    }
    if (!assessments.length) box.appendChild(h('p', 'note', 'No scientific objective was assessed. Check the cited analysis separately.'));
    return box;
  }

  // A matched file belongs to one receipt inspection. A recheck supplies new file objects.
  const figureViews = new WeakMap();

  function stepFigure(run, output, file) {
    const view = file && figureViews.get(file) || {};
    if (file) figureViews.set(file, view);
    const box = h('section', 'step-figure'), bar = h('div', 'filters'), result = h('div');
    const open = button('btn sm', '', () => {
      view.open = !view.open;
      display();
    });
    const refresh = button('btn sm', 'Check figure again', () => display(true));
    const identity = (file ? file.target + ' · ' : '') + run.slice(0, 8);
    open.dataset.key = 'figure:' + run + ':' + output;
    bar.append(open, h('span', 'small muted', identity), refresh);
    result.setAttribute('aria-live', 'polite');
    box.append(bar, result);

    function display(recheck = false) {
      open.textContent = (view.open ? 'Hide' : 'Show') + ' figure · ' + output;
      open.setAttribute('aria-expanded', String(!!view.open));
      refresh.hidden = !view.open;
      if (!view.open) {
        turn(result);
        result.replaceChildren();
        return;
      }
      if (!view.read || recheck) {
        const args = { run, output };
        if (file) args.sha256 = file.sha256;
        view.read = P.call('output_figure', args);
      }
      noteResult(result, view, 'Checking the figure and its product…', preview => {
        const { source, title, width, height, svg_base64 } = preview;
        if (source.run !== run || source.output !== output || (file && source.file_sha256 !== file.sha256)) {
          throw new Error('This figure differs from the selected output. Check the comparison again.');
        }
        const figure = h('figure'), caption = h('figcaption', 'filters');
        const frame = h('div', 'figure-frame'), image = h('img');
        const size = button('btn sm', '', () => { view.full = !view.full; scale(); });
        function scale() {
          frame.classList.toggle('full', !!view.full);
          size.textContent = view.full ? 'Fit to width' : 'Actual size';
        }
        scale();
        frame.tabIndex = 0;
        image.alt = title || output + ' from ' + source.reference;
        image.width = width;
        image.height = height;
        image.addEventListener('error', () => {
          frame.replaceChildren(h('p', 'failure', 'The browser could not display this figure. Check the local output.'));
        });
        // Only the reconstructed image reaches an image decoder. Never insert project XML into the page.
        image.src = 'data:image/svg+xml;base64,' + svg_base64;
        caption.append(h('strong', null, image.alt), h('span', 'small muted',
          width + ' × ' + height + ' · ' + (file ? 'Matches checked file' : 'Matches run') + ' · '
          + source.file_sha256.slice(0, 12)), size);
        frame.appendChild(image);
        figure.append(caption, frame);
        result.replaceChildren(figure);
      }, refresh);
    }
    display();
    return box;
  }

  // A redraw can reuse the same comparison. A fresh check always has its own choices.
  const validationSelections = new WeakMap();

  function checkedChoice(choices, source) {
    return source?.file_sha256 && choices.find(c => c.run === source.run && c.output === source.output
      && c.sha256 === source.file_sha256);
  }

  // Check the whole response before displaying rows or reusing any column names.
  async function readOutputTable(request, evidence, reviewedPair) {
    const page = await P.call('output_table', request);
    if (reviewedPair && pairKey(page) !== reviewedPair) {
      throw new Error('The reviewed predictions differ from the displayed pair. Open the comparison again.');
    }
    if (evidence) rememberColumns(evidence.choices, page, request);
    return page;
  }

  function rememberColumns(choices, page, request) {
    const selected = checkedChoice(choices, page.source), baseline = checkedChoice(choices, page.baseline);
    const matches = (choice, spec) => choice && choice.run === spec.run && choice.output === spec.output;
    if (request && (!matches(selected, request) ||
        (request.compare ? !matches(baseline, request.compare) : page.baseline))) {
      throw new Error('This CSV differs from the checked selection. Return to the report and check it again.');
    }
    if (selected) selected.columns = page.source.columns;
    if (baseline) baseline.columns = page.baseline.columns;
  }

  function validationOutputs(box, comparison, act, kind, screen, study = comparison.study) {
    if (comparison.state !== 'matched') return;
    let selection = validationSelections.get(comparison);
    if (!selection) {
      const choices = comparison.files
        .filter(file => file.csv && comparison.validation.includes(file.target))
        .map(file => ({ run: file.run, output: file.name, reference: file.target, sha256: file.sha256 }));
      if (comparison.table) rememberColumns(choices, comparison.table);
      selection = { choices, changed: '', baseline: '' };
      validationSelections.set(comparison, selection);
    }
    const figures = document.createDocumentFragment();
    for (const file of comparison.files) {
      if (file.figure && file.sha256 && file.state === 'matched' && comparison.validation.includes(file.target)) {
        figures.appendChild(stepFigure(file.run, file.name, file));
      }
    }
    const savedRows = box.querySelector('.saved-rows');
    if (savedRows) savedRows.after(figures);
    else box.appendChild(figures);
    const { choices } = selection;
    function open({ run, output }, control, filter) {
      const id = 'table:' + run + ':' + output;
      const ui = { id, evidence: { kind, screen, choices } };
      if (study?.view?.compare && page?.summary?.columns) {
        ui.evidence.study = {
          pair: pairKey(page), validation: comparison.validation, controls: study.view.controls,
          variables: Object.keys(study.prerequisites || {}).filter(name => study.prerequisites[name] === 'author')
        };
      }
      if (filter) ui.compare = predictionPairView(page).compare;
      else if (control) ui.draft = { run: control.run, output: control.output };
      act.keepUI('outputTable', { ...ui, ...filter });
      act.go('train', id);
    }
    const page = comparison.table;
    if (page?.counts && page.summary?.columns) {
      const selected = checkedChoice(choices, page.source), baseline = checkedChoice(choices, page.baseline);
      const bar = box.querySelector('.saved-paging');
      if (selected && baseline && bar) {
        const filters = h('div', 'filters csv-results');
        filters.appendChild(predictionFilters(page.counts, filter => open(selected, baseline, filter)));
        bar.before(h('p', 'small muted', 'Explore the checked predictions without changing the saved view.'), filters);
      }
    }
    if (choices.length > 1) box.appendChild(predictionPair(selection, open));
    for (const choice of choices) {
      box.appendChild(button('btn sm', 'Inspect CSV · ' + choice.reference + ' · ' + choice.output, () => open(choice)));
    }
  }

  function predictionPair(selection, open) {
    const title = 'Compare validation predictions';
    const { choices } = selection;
    const group = h('div', 'csv-form'), fields = h('div', 'csv-fields csv-pair');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', title);
    const options = [['', 'Choose…'], ...choices.map((c, i) => [String(i), outputLabel(c)])];
    const next = button('btn primary', 'Choose columns', () => open(choices[selection.changed], choices[selection.baseline]));
    function enable() {
      next.disabled = !selection.changed || !selection.baseline;
    }
    for (const [key, label] of [['changed', 'Changed output'], ['baseline', 'Baseline output']]) {
      const box = h('label', null, label);
      box.appendChild(select(label, options, selection[key], value => {
        selection[key] = value;
        enable();
      }, 'pair-' + key));
      fields.appendChild(box);
    }
    enable();
    fields.appendChild(next);
    group.append(h('h3', null, title), h('p', 'small csv-explain',
      'For classification CSVs, an improvement means only the changed model was right. A regression means only the baseline was right.'), fields);
    return group;
  }

  const recordedRunID = value => typeof value === 'string' && /^[a-f0-9]{32}(?![\s\S])/.test(value);
  const objectiveName = value => typeof value === 'string' && /^[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/.test(value);

  function checkedObjectiveTarget(compared, benchmark) {
    if (!objectiveName(benchmark) || compared.citation || compared.from_plans !== undefined || compared.state !== 'matched' ||
        compared.coverage?.validation !== 'matched' || compared.receipt_check?.all_files_matched !== true) return null;
    const target = 'benchmarks/' + benchmark;
    return Array.isArray(compared.validation) && compared.validation.includes(target) && Array.isArray(compared.files) ? target : null;
  }

  function citedObjectiveRun(compared, target, subject) {
    const pin = compared.runs?.[target + '#' + subject];
    if (!recordedRunID(pin?.run) ||
        typeof pin.commit !== 'string' || !/^[a-f0-9]{40}(?:[a-f0-9]{24})?(?![\s\S])/.test(pin.commit) ||
        !pin.files || typeof pin.files !== 'object' || Array.isArray(pin.files)) return null;
    const files = compared.files.filter(f => f?.target === target && f.subject === subject);
    if (files.length !== Object.keys(pin.files).length || new Set(files.map(f => f.name)).size !== files.length ||
        files.filter(f => f.comparison === 'observations').length !== 1) return null;
    return files.every(f => objectiveName(f.name) && Object.hasOwn(pin.files, f.name) &&
      typeof f.sha256 === 'string' && /^[a-f0-9]{64}(?![\s\S])/.test(f.sha256) &&
      f.sha256 === pin.files[f.name] && f.expected === f.sha256 && f.state === 'matched' &&
      f.producer === 'cited-run' && f.run === pin.run && f.commit === pin.commit && f.original?.source === 'receipt' &&
      f.original.run === pin.run && f.original.commit === pin.commit) ? pin.run : null;
  }

  function recordedObjectiveRuns(compared, benchmark, { status, rule, examples }) {
    if (status !== 'incomplete' || !objectiveName(rule?.baseline) || !objectiveName(rule.subject) ||
        rule.baseline === rule.subject || !Array.isArray(examples) || !examples.some(e => Number.isFinite(e?.value) && e.target === null)) return null;
    const target = checkedObjectiveTarget(compared, benchmark);
    if (!target) return null;
    // These are the receipt's runs for the objective's two subjects, not proof of a case pair.
    const selected = citedObjectiveRun(compared, target, rule.subject), control = citedObjectiveRun(compared, target, rule.baseline);
    return selected && control && selected !== control ? {selected, control} : null;
  }

  function currentObjectiveIntent(compared, benchmark, {status, rule, examples, cases, passed, misses}) {
    if (status !== 'missed' || !Array.isArray(examples) || !examples.length || !Number.isSafeInteger(misses) ||
        misses <= examples.length || !Number.isSafeInteger(cases) || !Number.isSafeInteger(passed) || passed < 0 ||
        cases - passed !== misses || !objectiveName(rule?.subject) || !objectiveName(rule.metric) ||
        (rule.baseline !== undefined && (!objectiveName(rule.baseline) || rule.baseline === rule.subject))) return null;
    const target = checkedObjectiveTarget(compared, benchmark);
    const metrics = compared.studies?.[benchmark]?.metrics;
    if (!target || !Array.isArray(metrics) || metrics.filter(m => m?.id === rule.metric).length !== 1) return null;
    const selected = citedObjectiveRun(compared, target, rule.subject);
    if (!selected) return null;
    if (rule.baseline) {
      const control = citedObjectiveRun(compared, target, rule.baseline);
      if (!control || control === selected) return null;
    }
    return {benchmark, subject:rule.subject, metric:rule.metric, ...(rule.baseline && {baseline:rule.baseline}),
      currentObjective:{metric:rule.metric, baseline:rule.baseline || ''}};
  }

  function directSharedInput(input, pairs, shared) {
    if (!recordedRunID(input.run) || typeof input.reference !== 'string' ||
        !/^(?:datasets|recipes|steps|benchmarks)\/[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/.test(input.reference) ||
        shared.filter(item => item.run === input.run).length !== 1 || !Array.isArray(input.consumers)) return false;
    const direct = new Set();
    const seen = new Set();
    for (const use of input.consumers) {
      if (!recordedRunID(use?.run) || use.run === input.run || seen.has(use.run)) return false;
      seen.add(use.run);
      if (use.depth === 1) direct.add(use.run);
    }
    return [...pairs.values()].some(({selected, control}) => direct.has(selected) && direct.has(control));
  }

  function checkedReport(note, opened, act, changePage, reports, workspace) {
    const { citation, state, validation } = note.comparison;
    const actor = window.TuldokAuth?.identity(), selection = workspace.sel?.train, read = opened.read;
    const active = () => !!actor && actor === window.TuldokAuth?.identity() && A.may('inspect') &&
      workspace.screen === 'train' && workspace.sel?.train === selection && workspace.ui.openedCase === opened && opened.read === read;
    function inspectRun(run, label, context) {
      const open = button('btn sm', label, () => {
        if (!open.isConnected || !active()) return;
        const key = 'run:' + run;
        if (workspace.ui.fromCase?.run === run) {
          act.keepUI('fromCase', null);
          // A drawer already on this run must drop its old case return control.
          if (selection === key) return act.reopen();
        }
        act.select(key);
      });
      open.setAttribute('aria-label', label + ' for ' + context);
      return open;
    }
    const pairs = new Map();
    if (active()) {
      for (const report of note.comparison.assessments) {
        for (const row of report.objectives) {
          const pair = recordedObjectiveRuns(note.comparison, report.benchmark, row);
          if (pair) pairs.set(row, pair);
        }
      }
    }
    const box = comparisonEvidence(note, changePage, name => act.openBenchmark(name), undefined, {
      controlAction: row => {
        const pair = pairs.get(row);
        return pair && inspectRun(pair.control, 'Inspect recorded control run', row.rule.title + ' · ' + row.rule.baseline);
      },
      currentCasesAction: (benchmark, row) => {
        const intent = active() && currentObjectiveIntent(note.comparison, benchmark, row);
        if (!intent) return null;
        const open = button('btn sm', 'Inspect current cases for this objective', () => {
          if (!open.isConnected || !active()) return;
          act.keepUI('inspection', {...intent});
          act.openBenchmark(benchmark, 'subject:' + intent.subject);
        });
        return open;
      },
      sharedRunAction: input => {
        if (!pairs.size || !directSharedInput(input, pairs, note.comparison.shared_inputs.shared)) return null;
        const open = inspectRun(input.run, 'Inspect recorded input run', input.reference);
        open.dataset.key = 'shared-input-run:' + input.run;
        return open;
      },
    });
    if (opened.studyCheck) {
      const { checkedAt } = opened.studyCheck;
      const stamp = h('time', 'small muted', 'Last study check · ' + time(checkedAt));
      stamp.dateTime = checkedAt.toISOString();
      box.prepend(stamp);
      if (reports) box.appendChild(reports.relatedReports(note));
    }
    validationOutputs(box, note.comparison, act, citation ? 'follow-up' : 'study', 'train', note);
    if (state === 'needs-build') {
      box.appendChild(h('p', 'small', 'Validation only · ' + validation.join(', ')));
      box.appendChild(opened.request
        ? button('btn sm', 'View rebuild request', () => act.select(opened.request))
        : button('btn sm primary', citation ? 'Review follow-up rebuild' : 'Review validation rebuild', () => act.select(rebuildKey(note))));
    }
    if (!citation) box.append(h('h4', 'proposal', 'Proposed next experiment'), h('p', 'decision-text', note.next_experiment));
    if (!citation && note.comparison.study_review && A.may('owner')) box.appendChild(benchmarkDecision(note, workspace));
    box.append(button('btn sm ghost', citation ? 'Check follow-up again' : 'Check study again', () => recheckCase(opened, act)),
      backToDecision(act, note.origin, citation));
    return box;
  }

  function backToDecision(act, origin, followup) {
    const label = followup ? 'Back to case history' : origin ? 'Back to decision' : 'Back to Overview';
    return button('btn sm ghost', label, () => {
      if (origin) {
        act.keepUI('openedCase', origin);
        act.go('train');
      } else act.go('overview');
    });
  }

  function trialComparison(note, opened, act) {
    const box = h('section', 'linked-report');
    box.setAttribute('aria-label', 'Trial comparison');
    const original = note.trialTable;
    function show(table) {
      act.keepUI('outputTable', table);
      act.select(table.id);
    }
    box.appendChild(h('h3', null, 'Validation · working files and Git'));
    if (note.error) {
      failure(box, note.error);
    } else {
      const { state, trials, plan, notes, files } = note.comparison;
      const message = {
        'needs-build': plural(plan.counts.build, 'step') + ' to build from Git before comparing files.',
        matched: 'All named files match the original runs.',
        different: 'Files differ. Review the changed outputs before sharing.'
      };
      box.appendChild(h('strong', null, message[state]));
      const grid = h('div', 'decision-grid trial-files');
      for (const [index, trial] of trials.entries()) {
        const rows = files.filter(file => file.original.run === trial.run);
        const group = h('section');
        group.append(h('span', 'kicker', index ? 'Control' : 'Selected'), h('h4', null, trial.target),
          h('p', 'mono', 'Original run ' + trial.run.slice(0, 8) + (rows.length ? ' · Git run ' + rows[0].run.slice(0, 8) : '')));
        if (trial.variables.length) group.appendChild(h('p', 'small', 'Local inputs to check · ' + trial.variables.join(', ')));
        if (!rows.length) group.appendChild(h('p', 'mono', 'Files · ' + Object.keys(trial.files).join(' · ')));
        for (const row of rows) {
          const line = h('div', 'trial-file');
          line.append(h('span', 'mono', row.name), S.stateEl(row.state === 'matched' ? 'good' : 'serious', row.state));
          group.appendChild(line);
        }
        grid.appendChild(group);
      }
      box.appendChild(grid);
      if (files.length) box.appendChild(fileEvidence(files));
      for (const item of notes) box.appendChild(h('p', 'small muted', item));
      if (state === 'needs-build' && trials.some(t => t.variables.length)) {
        box.appendChild(h('p', 'note', 'If the worker lacks these inputs, use --env with the local check-trials build.'));
      }
      if (state === 'needs-build') {
        box.appendChild(opened.request
          ? button('btn sm', 'View rebuild request', () => act.select(opened.request))
          : button('btn sm primary', 'Review trial rebuild', () => act.select(rebuildKey(note))));
      } else {
        const replacement = run => files.find(file => file.original.run === run).run;
        const [, run, ...name] = original.id.split(':');
        const next = { ...original, id: 'table:' + replacement(run) + ':' + name.join(':') };
        if (original.compare) next.compare = { ...original.compare, run: replacement(original.compare.run) };
        box.appendChild(button('btn sm primary', 'Inspect committed predictions', () => show(next)));
      }
    }
    box.append(button('btn sm', 'Check trials again', () => recheckCase(opened, act)),
      button('btn sm ghost', 'Back to trial predictions', () => show(original)));
    return box;
  }

  function openCitedStudy(act, ref, origin) {
    startCase(act, async offset => {
      try {
        const result = await P.call('saved_case', offset ? { ...ref, offset } : ref);
        if (!result.study) throw new Error('Choose a saved validation study.');
        return { ...result.study, origin };
      } catch (error) { return { studyError: error, origin }; }
    });
    act.go('train');
  }

  function openFollowup(act, note, followup, origin) {
    startCase(act, async () => ({
      origin, checksum: note.checksum, followups: note.followups,
      comparison: await P.call('resume', { receipt: note.receipt, followup })
    }));
    act.go('train');
  }

  function reportPicker(state, act) {
    let opened = state.ui.openedCase || {};
    const preview = h('div');
    if (opened.preview) preview.appendChild(opened.preview);
    const box = h('div', 'case-note'), controls = h('div', 'filters'), file = h('input'), result = h('div');
    file.type = 'file'; file.accept = '.json,.md,.markdown'; file.hidden = true;
    file.setAttribute('aria-label', 'Report file');
    const active = h('div');
    active.append(preview, result);
    const reports = A.may('owner') ? experimentNotes(state, act, { controls, active }) : null;
    const choose = button('btn sm', reports ? 'Choose file' : 'Open report', () => file.click());
    controls.append(choose, file, h('span', 'small', 'Read a study, receipt or case note from this computer.'));
    result.setAttribute('role', 'status');
    const previous = button('btn sm ghost receipt-source', '', () => {
      const prior = state.ui.previousReport;
      if (!prior || state.ui.openedCase !== opened) return;
      switchReport(prior);
      if (previous.hidden) choose.focus();
    });
    controls.appendChild(previous);
    function showPrevious() {
      const prior = completedCheck(state.ui.previousReport);
      previous.hidden = !prior;
      previous.textContent = prior ? 'Previous check · ' + prior.name : '';
    }
    function showReport() {
      showPrevious();
      if (!opened.receiptPanel) return display();
      turn(result);  // Invalidate an outstanding case read before displaying local content.
      const { actions, output } = opened.receiptPanel;
      result.replaceChildren(...[actions, output].filter(Boolean));
    }
    function switchReport(next) {
      reports?.close();
      rememberReceipt(state, act, next);
      opened = next;
      act.keepUI('openedCase', opened);
      preview.replaceChildren(...[opened.preview].filter(Boolean));
      if (state.sel.train) act.select(null);
      showReport();
    }
    function changePage(offset) {
      opened = startCase(act, opened.load, offset, opened.preview);
      display(true);
    }
    const display = (paging = false) => noteResult(result, opened, 'Checking the note and local evidence…', note => {
      if (note.studyError) {
        result.replaceChildren();
        failure(result, note.studyError);
        result.appendChild(backToDecision(act, note.origin));
        return;
      }
      if (note.trialTable) {
        result.replaceChildren(trialComparison(note, opened, act));
        return;
      }
      const { selection: s, page } = note;
      if (note.comparison) {
        result.replaceChildren(checkedReport(note, opened, act, changePage, reports, state));
        if (paging) result.querySelector('.saved-rows [role="status"]')?.focus();
        return;
      }
      const card = decisionCard(note, followup => openFollowup(act, note, followup, opened),
        ref => openCitedStudy(act, ref, opened));
      if (page) {
        const a = page.source, b = page.baseline;
        const id = 'table:' + a.run + ':' + a.output;
        const { compare } = predictionPairView(page);
        card.append(h('p', 'note', 'Local files matched when opened · baseline ' + b.run.slice(0, 8) + ' → selected ' + a.run.slice(0, 8)),
          outputRows(page), button('btn sm', 'Explore comparison', () => {
            act.keepUI('outputTable', { id, compare, case: s.case }); act.select(id);
          }), caseVariant(opened, note, act));
      } else {
        card.appendChild(h('p', 'note', note.state === 'different'
          ? 'Local files differ from the note. Review the input data and runtime before drawing conclusions.'
          : 'No matching evidence here yet. Review the data and runtime prerequisites before rebuilding.'));
        if (opened.request) {
          card.appendChild(button('btn sm', 'View rebuild request', () => act.select(opened.request)));
        } else if (note.rebuild) {
          const review = button('btn sm primary', 'Review validation rebuild', () => act.select(rebuildKey(note)));
          review.dataset.key = 'review-validation-rebuild';
          card.appendChild(review);
        }
        card.appendChild(button('btn sm ghost', 'Check case again', () => recheckCase(opened, act)));
      }
      if (note.followups.some(entry => !entry.comparison)) card.appendChild(linkEditor(note, state.drafts));
      card.appendChild(followupEditor(note, state.drafts, reports?.studies));
      result.replaceChildren(card);
    });
    file.addEventListener('change', () => {
      const selected = file.files[0];
      if (!selected) return;
      file.value = '';
      function onDecision(text, comparison) {
        if (state.ui.openedCase !== selection) return;
        openReceiptDecision(act, text, panel.preview, comparison);
      }
      const panel = selectedReceipt(selected, { act, screen: 'train', onDecision });
      panel.actions?.prepend(h('strong', 'small receipt-source', selected.name));
      const selection = { receiptPanel: panel, preview: panel.preview };
      switchReport(selection);
    });
    showReport();
    box.append(reports?.box || controls, active);
    return box;
  }

  function matchedHistoricalStudy(note, args) {
    const compared = note?.comparison, plans = args.from_plans;
    return !args.against_plans && note && note.checksum === args.check && !note.pair && !compared?.citation &&
      compared?.state === 'matched' && Array.isArray(compared.from_plans) && Array.isArray(plans) && plans.length > 0 &&
      compared.from_plans.length === plans.length && plans.every((id, i) => compared.from_plans[i] === id) &&
      (args.view ? compared.table?.offset === (args.offset ?? 0) : !compared.table);
  }

  // The historical result is only a read. Do not enter the current Train report or request paths.
  function historicalStudy(main, state, act) {
    const scope = state.ui.historicalStudy;
    const active = () => scope && state.sel.train === 'history-study' && state.screen === 'train' &&
      state.ui.historicalStudy === scope && A.may('inspect') && scope.actor === window.TuldokAuth?.identity();
    paint(main, () => Promise.resolve(), frag => {
      let intent;
      const back = button('btn sm ghost', 'Back to Overview', () => {
        if (back.isConnected && active() && intent && intent.read === scope.read) {
          const {check, plans} = intent;
          act.keepUI('savedDecision', {owner:A.may('owner'),historySelection:{check,plans,actor:scope.actor}});
        }
        act.go('overview');
      });
      frag.append(h('h2', null, 'Checked historical study'), back);
      if (!active()) {
        frag.appendChild(h('p', 'note', 'Verify the historical selection on Overview before opening it here.'));
        return;
      }
      const body = h('section');
      body.setAttribute('role', 'status');
      frag.appendChild(body);
      function display() {
        const shown = scope.read;
        noteResult(body, scope, 'Reading the selected historical page…', note => {
          if (!active()) { body.textContent = ''; return; }
          if (!note) {
            body.replaceChildren(h('p', 'note', 'Could not check that page against the selected historical plans. Verify again from Overview.'));
            return;
          }
          const { check, from_plans: plans } = scope.args;
          const renderArgs = scope.args.view === true ? {...scope.args, offset:note.comparison?.table?.offset} : scope.args;
          if (fullHistorySelection(plans) && matchedHistoricalStudy(note, renderArgs)) intent = {check,plans:[...plans],read:shown};
          const columns = scope.args.view === true ? checkedHistoricalCaseIndex(note) : null;
          const history = columns && { columns, active:() => active() && body.isConnected && scope.read === shown };
          body.replaceChildren(comparisonEvidence(note, offset => {
            if (!active() || !body.isConnected || scope.read !== shown || scope.args.view !== true ||
                !Number.isSafeInteger(offset) || offset < 0) return;
            const args = { ...scope.args, offset };
            scope.read = P.call('saved_case', args).then(answer => matchedHistoricalStudy(answer?.study, args) ? answer.study : null,
              () => null);
            display();
          }, undefined, history), h('p', 'small', 'Proposed next experiment · author interpretation unchecked'),
          h('p', 'decision-text', note.next_experiment));
        });
      }
      display();
    });
  }

  function train(main, aside, state, act, data) {
    const sel = state.sel.train || null;
    if (sel === 'history-study') {
      historicalStudy(main, state, act);
      return closeDrawer(aside);
    }
    if (sel?.startsWith('table:')) {
      outputTable(main, sel, state, act);
      return closeDrawer(aside);
    }
    const g = graphFor(data.map), recipes = g.nodes.filter(m => !m.draft);
    paint(main, async () => {
      const [runs, requests, envs, endpoint, served] = await Promise.all([P.read('runs'), P.read('build_requests'), P.read('environments'),
        window.LabGenerate ? P.read('endpoint').catch(error => ({ error })) : null, recipes.length && window.LabServing ? P.call('served').catch(error => ({ error })) : null]);
      // The status strip already reads each running job on every poll.
      return { runs: runs.runs, requests: requests.requests, envs: envs.environments,
        progress: data.progressOf, endpoint, served };
    }, (frag, { runs, requests, envs, progress, endpoint, served }) => {
      const deviceOf = new Map(envs.map(e => [e.reference, e.device]));
      frag.appendChild(reportPicker(state, act));
      // Planned (spec-w3 section 3.2): the drafts of this page, then the models never built.
      const drafts = g.nodes.filter(m => m.draft);
      const never = recipes.filter(m => m.planned);
      if (g.nodes.length) frag.appendChild(sect('Planned', String(drafts.length + never.length)));
      if (recipes.length && !drafts.length && !never.length) frag.appendChild(h('p', 'empty', 'Nothing is planned. Branch from a model on the map to plan a new one.'));
      if (drafts.length || never.length) {
        const ul = h('ul', 'rows planned');
        for (const m of drafts) {
          const li = h('li'), b = button('row todo'); b.dataset.key = 'open-' + m.id; b.dataset.draft = m.id;
          b.appendChild(S.stateEl('neutral', 'not kept yet')); const t = h('span'); t.appendChild(h('span', 'title', m.title)); t.appendChild(h('span', 'sub', 'from ' + (g.byId.has(m.parent) ? Tree.nameOf(g.byId.get(m.parent)) : m.parent) + ' · on the map until it is kept')); b.appendChild(t);
          b.appendChild(h('span', 'chip ' + m.kind + ' draft', 'draft'));
          b.addEventListener('click', () => act.go('map', m.id)); li.appendChild(b); ul.appendChild(li);
        }
        for (const m of never) ul.appendChild(todoRow(m, sel, act));
        frag.appendChild(ul);
      }
      // Models to build again: out of date or failed.
      const todo = recipes.filter(m => !m.planned && m.needsBuild);
      const first = never.filter(m => m.needsBuild).length;
      const summary = (todo.length + first) + ' of ' + plural(recipes.length, 'model') + (first ? ' · ' + first + ' in Planned' : '');
      const th = recipes.length ? sect('To build', summary) : sect('Project builds');
      th.classList.add('gap'); th.appendChild(h('span', 'spacer'));
      th.appendChild(A.group('train:every', [
        { id: 'plan', label: 'Plan all', cls: 'btn sm', who: 'request', onClick: () => act.select('plan:*') },
        { id: 'eligible', label: 'Plan eligible targets', cls: 'btn sm', who: 'request', onClick: () => act.select('plan:eligible') }
      ], { inline: true }));
      if (recipes.length || A.may('request')) frag.appendChild(th);
      if (recipes.length && !todo.length) frag.appendChild(h('p', 'empty', 'No previously built model needs rebuilding.'));
      if (todo.length) {
        const ul = h('ul', 'rows');
        for (const m of todo) ul.appendChild(todoRow(m, sel, act));
        frag.appendChild(ul);
      }
      // Build requests.
      const rh = sect('Build requests', String(requests.length)); rh.classList.add('gap'); frag.appendChild(rh);
      if (!requests.length) frag.appendChild(h('p', 'empty', 'Nobody has asked for a build of this project through Tuldok.'));
      else {
        const ul = h('ul', 'rows');
        for (const r of requests) {
          const li = h('li'), key = 'request:' + r.id, b = button('row request'); b.setAttribute('aria-pressed', String(key === sel)); b.dataset.key = 'open-' + key;
          b.appendChild(requestState(r)); const t = h('span'); t.appendChild(h('span', 'title', 'A build of ' + covering(r))); t.appendChild(h('span', 'sub', 'asked by ' + who(r.requested_by) + (r.scratch ? ' · from the code as it is' : '') + (r.problem ? ' · ' + r.problem : ''))); b.appendChild(t);
          b.appendChild(h('span', 'sub num', time(r.requested_at)));
          b.addEventListener('click', () => act.select(key === sel ? null : key)); li.appendChild(b); ul.appendChild(li);
        }
        frag.appendChild(ul);
      }
      // Served models (serving.js, spec-t6 section 7).
      if (served) window.LabServing.section(frag, served, sel, act);
      // Runs, newest first.
      const bar = h('div', 'filters gap'); bar.appendChild(searchBox(state, act, 'Find a run'));
      if (recipes.length) bar.appendChild(kindChips(state, act, g.nodes.map(m => m.kind)));
      bar.appendChild(h('span', 'pop', plural(runs.length, 'run') + ' on this machine'));
      frag.appendChild(bar);
      const q = (state.query || '').toLowerCase();
      const shown = runs.filter(r => { const m = g.byId.get(r.reference); return (!recipes.length || !state.kinds || (m && state.kinds.has(m.kind))) && (!q || [r.reference, r.subject, r.id, m && Tree.nameOf(m)].some(t => t && t.toLowerCase().includes(q))); });
      frag.appendChild(sect('Runs', shown.length + ' of ' + runs.length + ' · newest first'));
      if (!runs.length) frag.appendChild(h('p', 'empty', 'Nothing has been built or adopted in this project on this machine.'));
      else {
        const ul = h('ul', 'rows');
        for (const r of shown) {
          const m = g.byId.get(r.reference), li = h('li'), key = 'run:' + r.id, b = button('row run'); b.setAttribute('aria-pressed', String(key === sel)); b.dataset.key = 'open-' + key; b.dataset.run = r.id;
          b.appendChild(h('span', 'ck', m ? Tree.refName(m) : nameOfRef(r.reference)));
          const t = h('span'); t.appendChild(h('span', 'title', (m ? m.title : r.reference) + (r.subject ? ' · ' + r.subject : '')));
          const when = r.finished_at || r.started_at || r.queued_at, reading = progress?.get(r.id);
          if (r.state === 'running') t.appendChild(rowProgress(reading));
          else t.appendChild(h('span', 'sub', [time(when), seconds(r.seconds), r.bytes != null ? bytes(r.bytes) : null, r.scratch ? 'from the code as it is' : null].filter(Boolean).join(' · ')));
          b.appendChild(t);
          b.appendChild(m ? h('span', 'chip ' + m.kind, P.kindLabel(m.kind)) : h('span', 'small faint', nameOfRef(r.reference).length ? r.reference.split('/')[0].replace(/s$/, '') : ''));
          b.appendChild(h('span', 'sub', (r.environment && deviceOf.get(r.environment.reference)) || '—'));
          b.appendChild(runState(r.state));
          b.addEventListener('click', () => act.select(key === sel ? null : key)); li.appendChild(b); ul.appendChild(li);
        }
        frag.appendChild(ul);
        if (runs.length >= 100) frag.appendChild(h('p', 'note', 'The hundred newest runs are listed.'));
      }
      // Environments.
      const eh = sect('Environments', String(envs.length)); eh.classList.add('gap'); frag.appendChild(eh);
      if (!envs.length) frag.appendChild(h('p', 'empty', 'The project defines no environment.'));
      else {
        const ul = h('ul', 'rows');
        for (const e of envs) {
          const li = h('li'), key = 'env:' + e.reference, r = button('row env'); r.appendChild(modelState(e.state)); r.setAttribute('aria-pressed', String(key === sel)); r.dataset.key = 'open-' + key; r.dataset.env = e.reference;
          r.addEventListener('click', () => act.select(key === sel ? null : key));
          const t = h('span'); t.appendChild(h('span', 'title', e.title));
          const asks = ['asks Python ' + (e.python || '—'), e.device, plural(Object.keys(e.packages || {}).length, 'package')].filter(Boolean).join(', ');
          const found = e.found ? 'found Python ' + (e.found.python || '?') + ', ' + plural(Object.keys(e.found.packages || {}).length, 'package') : e.interpreter ? 'not checked' : 'no interpreter recorded here';
          t.appendChild(h('span', 'sub', asks + ' · ' + found + (e.checked_at ? ' · checked ' + P.day(e.checked_at) : '')));
          if (e.problems && e.problems.length) t.appendChild(h('span', 'sub warnline', e.problems.join(' ')));
          r.appendChild(t); r.appendChild(h('span', 'sub mono', e.interpreter || '')); li.appendChild(r); ul.appendChild(li);
        }
        frag.appendChild(ul);
      }
      // The Pumas endpoint of this machine, beside the environments (spec-d5 section 5, generate.js).
      if (endpoint) window.LabGenerate.section(frag, endpoint, sel, act);
    });
    if (!sel) return closeDrawer(aside);
    if (sel === 'endpoint' && window.LabGenerate) window.LabGenerate.drawer(aside, act);
    else if (sel.startsWith('run:')) runDrawer(aside, sel, act, data, state);
    else if (sel.startsWith('request:')) requestDrawer(aside, sel, act, data, state);
    else if (sel.startsWith('rebuild:')) rebuildDrawer(aside, sel, state, act);
    else if (sel.startsWith('plan:')) {
      const from = state.ui.fromCancelledPlan;
      const canReturn = () => from?.plan === sel && state.ui.fromCancelledPlan === from &&
        state.screen === 'train' && state.sel.train === sel &&
        A.may('inspect') && from.actor === window.TuldokAuth?.identity();
      const fromRequest = canReturn();
      const actor = window.TuldokAuth?.identity();
      A.planView(aside, sel, (screen, id) => {
        if (id?.startsWith('env:')) {
          if (screen !== 'train' || !canOpenPlanRuntime(state, aside, sel, actor)) return;
          act.keepUI('runtimePlan', {env: id, plan: sel, actor});
        }
        act.go(screen, id);
      }, fromRequest ? () => {
        if (aside._for !== sel || !canReturn()) return;
        act.keepUI('fromCancelledPlan', null);
        act.go('train', from.request);
      } : () => {
        const chosen = A.checkpointScope(sel);
        if (chosen) return act.select('run:' + chosen.continuation.run);
        const one = sel.replace(/^plan:(recover:)?/, '');
        if (one.startsWith('benchmarks/') && !one.includes(',')) act.openBenchmark(nameOfRef(one));
        else act.select(data.map.byId.has(one) ? one : null);
      }, fromRequest);
    }
    else if (sel.startsWith('env:')) {
      envDrawer(aside, sel, act, state);
    }
    else if (sel.startsWith('serve:') && window.LabServing) window.LabServing.drawer(aside, sel, act);
    else if (window.LabEditor && window.LabEditor.owns(sel, data)) window.LabEditor.drawer(aside, sel, act, data, 'train');
    else if (data.map.byId.has(sel)) S.inspectorModel(aside, sel, act, data);
    else if (aside._for !== sel) { aside.textContent = ''; aside._for = sel; aside.appendChild(h('p', 'empty', 'There is no ' + sel + ' here.')); }
    return true;
  }
  /** A row of a model to build, opening its drawer, with Plan build. */
  function todoRow(m, sel, act) {
    const li = h('li'), b = button('row todo'); b.setAttribute('aria-pressed', String(m.id === sel)); b.dataset.key = 'open-' + m.id;
    b.appendChild(modelState(m.state)); const t = h('span'); const title = h('span', 'title', Tree.nameOf(m)); title.appendChild(Tree.mark(m)); t.appendChild(title); t.appendChild(h('span', 'sub', m.groupTitle + (m.description ? ' · ' + m.description : ''))); b.appendChild(t);
    b.appendChild(h('span', 'chip ' + m.kind, P.kindLabel(m.kind)));
    b.addEventListener('click', () => act.select(m.id === sel ? null : m.id)); li.appendChild(b);
    if (!m.needsBuild) return li;
    const plan = A.group('todo:' + m.id, [
      { id: 'failure', label: 'Inspect failure', cls: 'btn sm', who: 'inspect', hidden: !m.failedRun, onClick: () => act.select('run:' + m.failedRun) },
      { id: 'plan', label: 'Plan build', cls: 'btn sm', who: 'request', onClick: () => act.select('plan:' + m.id) }
    ], { inline: true });
    if (!plan.hidden) { li.classList.add('with-act'); li.appendChild(plan); }
    if (window.LabEditor) window.LabEditor.decorate(li);
    return li;
  }
  const tail = (text, lines) => { const all = text.replace(/\n$/, '').split('\n'); return (all.length > lines ? '…\n' : '') + all.slice(-lines).join('\n'); };
  /** A definition's value in one line: a list of words as a command line, an object as key: value pairs. */
  const brief = v => v == null ? '—' : typeof v !== 'object' ? String(v) : Array.isArray(v) ? (v.every(x => typeof x === 'string') ? v.join(' ') : v.map(brief).join(', ')) : Object.entries(v).map(([k, x]) => k + ': ' + (x && typeof x === 'object' && !Array.isArray(x) ? '{' + brief(x) + '}' : brief(x))).join(', ');
  const json = v => { if (typeof v === 'string') { try { v = JSON.parse(v); } catch (e) { return v; } } return brief(v); };
  const LOG_LINES = 200;   // lines of each log kept on the page while a run is read live
  const hairOf = ev => { const hair = h('span', 'hair'); const i = h('i'); i.style.width = Math.round(100 * ev.completed / Math.max(1, ev.total)) + '%'; hair.appendChild(i); hair.setAttribute('role', 'progressbar'); hair.setAttribute('aria-valuemin', '0'); hair.setAttribute('aria-valuemax', String(ev.total)); hair.setAttribute('aria-valuenow', String(ev.completed)); return hair; };
  const eventText = ev => ev.stage + ': ' + ev.completed + ' of ' + ev.total + Object.entries(ev.metrics).map(([k, v]) => ' · ' + k + ' ' + fmt(v)).join('');
  // A running run's progress in its row of Train's list: a hairline and a line.
  const rowWidth = ev => Math.round(100 * ev.completed / Math.max(1, ev.total)) + '%';
  const rowText = ev => ev.stage + ' ' + ev.completed + ' of ' + ev.total + Object.entries(ev.metrics).slice(0, 2).map(([k, v]) => ' · ' + k + ' ' + fmt(v)).join('');
  function rowProgress(reading) {
    if (!reading?.event) return h('span', 'sub live', reading?.activity || 'Reading progress…');
    const ev = reading.event;
    const line = h('span', 'sub live'), hair = h('span', 'hair'), i = h('i');
    i.style.width = rowWidth(ev);
    hair.appendChild(i);
    line.append(hair, document.createTextNode(rowText(ev)));
    return line;
  }
  /**
   * Sets the latest progress of the running runs (a Map of run id to reading,
   * app.js on every reading) into their rows of Train's list, in place: the
   * hairline's width and the line's text, when they differ (spec-w4 R7).
   */
  S.progress = readings => {
    for (const b of document.querySelectorAll('#main button.row.run[data-run]')) {
      const reading = readings.get(b.dataset.run);
      if (!reading) continue;
      const ev = reading.event;
      const line = b.querySelector('.sub.live');
      if (!line) continue;
      if (!!ev !== !!line.querySelector('i')) { line.replaceWith(rowProgress(reading)); continue; }
      if (!ev) {
        if (line.textContent !== reading.activity) line.textContent = reading.activity;
        continue;
      }
      const i = line.querySelector('i'), width = rowWidth(ev), text = rowText(ev);
      if (i.style.width !== width) i.style.width = width;
      if (line.lastChild.data !== text) line.lastChild.data = text;
    }
  };
  let live = null;   // the open run read live: {key, run, offsets, update(progress), ended()}
  // The drawer needs incremental logs. Its response also supplies the
  // strip and Train row. Discard a late response for a replaced drawer.
  S.runProgress = async running => {
    const aside = document.getElementById('aside');
    if (live && aside._for !== live.key) live = null;
    const mine = live;
    const ids = new Set(running);
    if (mine) ids.add(mine.run);
    return new Map(await Promise.all([...ids].map(async run => {
      const drawer = mine?.run === run;
      const offsets = drawer ? { stdout_offset: mine.offsets.stdout, stderr_offset: mine.offsets.stderr } : {};
      const pr = await P.call('progress', { run, ...offsets }).catch(() => null);
      if (pr && drawer && live === mine && aside._for === mine.key) {
        mine.update(pr);
        if (pr.ended) { live = null; mine.ended(); }
      }
      return [run, S.parts.progressReading(pr)];
    })));
  };
  S.tick = async () => {
    if (window.LabTraining) await window.LabTraining.tick();
  };
  /** A run's name in the Training block: its model's short name (or its definition) and the start of its id. */
  const runLabel = (runs, data) => id => { const r = runs.find(x => x.id === id), m = r && graphFor(data.map).byId.get(r.reference); return (m ? Tree.refName(m) : r ? nameOfRef(r.reference) : 'run') + (r && r.subject ? ' · ' + r.subject : '') + ' · ' + id.slice(0, 8); };
  function memoryPanel(run, act, state) {
    const report = run.memory_report;
    if (report.status === 'invalid') return h('p', 'note', 'Tensor storage unavailable. Check the private memory report.');
    const panel = h('div', 'memory-reading'), view = h('div');
    view.setAttribute('aria-live', 'polite');
    const options = report.samples.map((sample, i) => [String(i), (i + 1) + ' · ' + sample.phase]);
    function show(index) {
      const sample = report.samples[index];
      view.replaceChildren();
      if (sample.skipped_tensors) view.appendChild(h('p', 'note', 'Partial observation · ' +
        S.parts.plural(sample.skipped_tensors, 'tensor') + ' skipped'));
      if (!Object.keys(sample.devices).length) view.appendChild(h('p', 'note', 'No measurable tensor storage'));
      for (const [device, record] of Object.entries(sample.devices)) {
        const {rows, allocator, total} = S.parts.memoryReading(device, record);
        const title = device + ' · ' + total + ' observed';
        view.appendChild(h('strong', null, title));
        const table = h('table', 'tv'), body = h('tbody');
        table.setAttribute('aria-label', sample.phase + ' · ' + title);
        table.appendChild(headRow([['Category'], ['Storage', 'n'], ['Share']]));
        for (const {name, amount, share} of rows) {
          const row = h('tr'), cell = h('td');
          if (share != null) {
            const meter = h('meter');
            meter.value = share;
            meter.setAttribute('aria-label', name + ' share of observed storage');
            cell.append(meter, h('span', null, (100 * share).toFixed(1) + '%'));
          }
          row.append(h('td', null, name), h('td', 'n', amount), cell);
          body.appendChild(row);
        }
        table.appendChild(body);
        view.appendChild(wrapTable(table));
        if (allocator) view.appendChild(h('p', 'small pre', allocator));
      }
    }
    const saved = state.ui.memoryPhase;
    const initial = saved?.run === run.id && report.samples[saved.index] ? saved.index : '0';
    const change = index => { act.keepUI('memoryPhase', {run:run.id, index}); show(index); };
    panel.append(select('Training phase', options, initial, change, 'memory-phase'), view,
      h('p', 'note', 'Shared storage counts once. The trainer selects which activations and temporary buffers to include.'));
    show(initial);
    return panel;
  }

  function checkpointPicker(run, recovery, act) {
    if (!recovery || recovery.status === 'none' || !run.reference.startsWith('recipes/') || run.subject ||
        run.scratch || !run.commit || !['failed', 'cancelled', 'timed-out', 'over-disk', 'unknown'].includes(run.state) ||
        (run.restoration && run.restoration.status !== 'confirmed')) return null;
    const box = h('div'), actor = window.TuldokAuth?.identity();
    const status = h('p', 'small'), choices = h('div');
    status.setAttribute('role', 'status');
    const current = () => box.isConnected && A.may('inspect') && actor === window.TuldokAuth?.identity();
    const check = button('btn sm', 'Check checkpoint files', async () => {
      if (check.disabled || !current()) return;
      check.disabled = true;
      choices.replaceChildren();
      status.textContent = 'Checking checkpoint files…';
      try {
        // Do not cache an audit. File changes need not change the run record.
        const answer = await P.call('run', {run:run.id, verify_checkpoints:true});
        if (!current()) return;
        const audit = answer.checkpoint_check;
        if (answer.id !== run.id || audit?.run !== run.id || audit.format !== 'tuldok_checkpoint_check_v1') {
          throw Error('The server did not return a check for this run.');
        }
        const rows = h('div');
        for (const item of audit.checkpoints) {
          const reason = {'wrong-run':'belongs to another run', 'over-budget':'outside the 8 GiB limit',
            invalid:'invalid', unsupported:'unsupported format', unavailable:'unavailable', verified:'verified'};
          rows.appendChild(h('p', 'small', 'Step ' + item.step + ' · ' + (reason[item.status] || 'unchecked')));
        }
        const verified = audit.checkpoints.filter(item => item.status === 'verified').reverse();
        let message = verified.length + ' of ' + audit.count + ' published checkpoints verified.';
        if (audit.omitted) message += ' Omitted ' + audit.omitted + ' older steps.';
        if (audit.unpublished_writes) message += ' Ignored ' + audit.unpublished_writes + ' unfinished writes.';
        status.textContent = message + ' Files are checked again after approval.';
        choices.appendChild(rows);
        if (verified.length) {
          choices.appendChild(checkpointChoices(run, {...audit, checkpoints:verified}, act));
        }
      } catch (error) {
        if (current()) status.textContent = 'Could not check checkpoint files. ' + error.message;
      } finally {
        if (current()) check.disabled = false;
      }
    });
    check.dataset.key = 'check-checkpoints';
    box.append(h('p', 'note', 'Check up to eight recent saves and 8 GiB of state without loading the trainer.'),
      check, status, choices);
    if (recovery.status === 'listed') {
      status.textContent = 'Only manifests checked. State files are verified after approval.';
      if (recovery.count > recovery.checkpoints.length) status.textContent +=
        ' Showing the most recent ' + recovery.checkpoints.length + ' of ' + recovery.count + ' checkpoints.';
      choices.appendChild(checkpointChoices(run, recovery, act));
    } else {
      status.textContent = 'Checkpoint list ' + recovery.status + '. Check files to look for usable saves.';
    }
    return box;
  }

  function checkpointChoices(run, recovery, act) {
    const box = h('div'), actor = window.TuldokAuth?.identity();
    const choices = recovery.checkpoints.filter(item => !run.continuation || item.step > run.continuation.step);
    const listed = choices.filter(item => A.continuationPlan(run.reference, {...item, run:run.id}));
    if (listed.length < choices.length) box.appendChild(h('p', 'note', 'Some entries cannot be selected exactly here. Inspect them with tu run --json.'));
    if (!listed.length) {
      if (!choices.length) box.appendChild(h('p', 'note', 'No listed checkpoint is later than the restored step.'));
      return box;
    }
    const hasGap = item => Number.isSafeInteger(item.logged_step_gap) && item.logged_step_gap >= 0;
    const options = [['', 'Choose a checkpoint'], ...listed.map(c => [c.identity,
      'Step ' + c.step + ' · ' + bytes(c.bytes) + ' · Gap ' + (hasGap(c) ? c.logged_step_gap : 'unknown')])];
    const detail = h('pre', 'evtext');
    detail.hidden = true;
    const pick = select('Checkpoint to review', options, '', value => {
      const item = listed.find(c => c.identity === value);
      detail.hidden = review.disabled = original.disabled = !item;
      if (!item) { detail.textContent = ''; return; }
      const gap = item.logged_step_gap;
      const distance = hasGap(item)
        ? gap + (gap === 1 ? ' step' : ' steps') + ' behind the last logged step (' + recovery.last_logged_step + '). Sparse logs may miss later work.'
        : 'Logged step gap unknown.';
      const span = item.logged_interval_seconds;
      const interval = Number.isFinite(span) && span >= 0
        ? 'Logged interval ' + Number(span.toPrecision(4)) + ' s from the checkpoint step to the last metric. Includes time between records such as saving.'
        : 'Logged interval unknown.';
      detail.textContent = distance + '\n' + interval + '\nCheckpoint ' + item.identity + ' · ' + item.bytes + ' bytes';
    }, 'continuation-step');
    function reviewButton(label, source) {
      const control = button('btn sm', label, () => {
        if (!control.isConnected || !A.may('inspect') || actor !== window.TuldokAuth?.identity()) return;
        const item = listed.find(c => c.identity === pick.value);
        const selection = item && A.continuationPlan(run.reference, {step:item.step, identity:item.identity, run:run.id, ...source});
        if (selection) act.select(selection);
      });
      control.disabled = true;
      return control;
    }
    const review = reviewButton('Review continuation', {});
    const original = reviewButton('Review with original code', {parent_commit:run.commit});
    const controls = h('div', 'actions');
    controls.append(pick, review);
    if (A.continuationPlan(run.reference, {...listed[0], run:run.id, parent_commit:run.commit})) {
      controls.append(original);
      box.appendChild(h('p', 'note', 'Review continuation checks the current checkout. If the trainer changed, use the original code from ' + run.commit.slice(0, 12) + '.'));
    }
    box.append(controls, detail);
    return box;
  }

  function runDrawer(aside, key, act, data, state) {
    const id = key.slice(4), T = window.LabTraining;
    drawer(aside, key, () => Promise.all([P.read('run', { run: id }), P.call('progress', { run: id }),
      T ? T.read(id, state.ui).catch(error => ({ error })) : null, T ? P.read('runs').then(a => a.runs, () => []) : []]), (ins, [r, pr, tr, runs]) => {
      const origin = state.ui.fromCase;
      const fromCase = () => origin?.run === id && state.ui.fromCase === origin && A.may('inspect') &&
        origin.actor === window.TuldokAuth?.identity();
      if (fromCase()) {
        const label = origin.producers?.subject ? 'Back to case' : 'Back to current case';
        ins.appendChild(button('btn sm primary', label + ' · ' + (origin.inspection.case || origin.inspection.subject), () => {
          if (!fromCase()) return;
          act.keepUI('fromCase', { ...origin, returning: true });
          act.keepUI('inspection', origin.inspection);
          act.keepUI('focusCase', true);
          act.openBenchmark(origin.inspection.benchmark, origin.key);
        }));
      }
      const m = graphFor(data.map).byId.get(r.reference);
      const hd = h('header'); hd.appendChild(h('span', 'kicker', 'run ' + r.id)); const t2 = h('h2', null, (m ? Tree.nameOf(m) : r.reference) + (r.subject ? ' · ' + r.subject : '')); t2.tabIndex = -1; hd.appendChild(t2);
      const meta = h('div', 'ins-meta'); if (m) meta.appendChild(h('span', 'chip ' + m.kind, P.kindLabel(m.kind))); meta.appendChild(runState(r.state)); if (r.scratch) meta.appendChild(h('span', 'small faint', 'from the code as it is')); hd.appendChild(meta); ins.appendChild(hd);
      if (m) { const acts = h('div', 'actions'); acts.appendChild(button('btn sm ghost', 'On the map', () => act.go('map', m.id))); acts.appendChild(button('btn sm ghost', 'Its model', () => act.select(m.id))); ins.appendChild(acts); }
      for (const output of r.figure_outputs || []) ins.appendChild(stepFigure(r.id, output));
      for (const output of r.csv_outputs || []) {
        const open = button('btn sm primary', 'Inspect CSV · ' + output, () => {
          if (state.ui.outputTable?.evidence) act.keepUI('outputTable', null);
          act.select('table:' + r.id + ':' + output);
        });
        open.dataset.key = 'table:' + r.id + ':' + output;
        ins.appendChild(open);
      }
      // Cancel run while it is queued or running; Stop what it left running when its build is gone.
      const active = P.active(r.state), orphan = active && r.builder_alive === false;
      const controls = h('div'), pending = h('p', 'note');
      pending.setAttribute('role', 'status');
      let availability;
      function showStop(p) {
        const next = active && !orphan && p.run?.id === r.id ? p.run.checkpoint_stop || null : null;
        if (next === availability) return;
        availability = next;
        pending.hidden = next !== 'requested';
        pending.textContent = pending.hidden ? '' : 'Checkpoint requested. Waiting for the trainer to save and stop. The save has yet to be verified.';
        controls.replaceChildren(A.group('run:' + r.id, [
          { id: 'checkpoint', label: 'Save checkpoint and stop', cls: 'btn', who: 'cancel', op: 'request_checkpoint_stop',
            args: () => ({ run: r.id }), busy: 'Requesting…', hidden: next !== 'ready',
            confirm: 'Ask the trainer to save at its next safe step and stop. Training may continue until it responds. Check the saved step before continuing.' },
          { id: 'cancel', label: 'Cancel run', cls: 'btn', who: 'cancel', op: 'cancel_run', args: () => ({ run: r.id }), busy: 'Cancelling…', hidden: !active || orphan,
            confirm: next ? 'Cancel immediately. This may interrupt a save and lose progress since the last checkpoint.' : 'Ask this run to stop. It ends cancelled and leaves no product.' },
          { id: 'stop', label: 'Stop what it left running', cls: 'btn', who: 'cancel', op: 'stop_run', args: () => ({ run: r.id }), busy: 'Stopping…', hidden: !orphan,
            confirm: 'Kill every process this run left behind and mark it unknown; its build is gone.' }
        ]));
      }
      showStop(pr);
      ins.append(pending, controls);
      const su = setup();
      su.put('Definition', r.reference, 'mono');
      if (r.subject) su.put('Subject', r.subject);
      su.put('Queued', time(r.queued_at)); su.put('Started', time(r.started_at)); su.put('Finished', time(r.finished_at));
      su.put('Took', r.seconds == null ? '—' : seconds(r.seconds)); if (r.exit_status != null) su.put('Exit status', String(r.exit_status));
      if (r.environment) su.put('Environment', r.environment.reference + (r.environment.found ? ' · Python ' + r.environment.found.python : '') + (r.environment.interpreter ? ' · ' + r.environment.interpreter : ''), 'mono');
      su.put('Commit', r.commit || '—', 'mono');
      su.put('Command', (r.argv || []).join(' ') || '—', 'mono cmdline');
      const inputs = Object.entries(r.inputs || {});
      su.put('Inputs', inputs.length ? inputs.map(([k, v]) => k + ' ← ' + (v.reference || '?') + (v.output ? ' (' + v.output + ')' : '') + (v.run_id ? ' · run ' + v.run_id.slice(0, 8) : '')).join('\n') : 'none', 'mono pre');
      if (r.settings != null) su.put('Settings', json(r.settings), 'mono');
      if (r.env_names && r.env_names.length) su.put('Variables', r.env_names.join(', ') + ' (values not shown)', 'mono');
      if (r.product) {
        const inactive = r.continuation?.parent_commit ? 'In run history' : '(no longer current)';
        const outputs = Object.entries(r.product.outputs || {}).map(([k, v]) => k + ': ' + v.path + ' · ' + bytes(v.bytes));
        su.put('Product', r.product.directory + '\n' + outputs.join('\n') +
          (r.product.current ? '' : '\n' + inactive) + (r.product.adopted ? '\n(adopted)' : ''), 'mono pre');
      }
      else su.put('Product', 'none');
      if (r.bytes != null) su.put('Size', bytes(r.bytes));
      if (r.continuation) {
        const source = h('div');
        source.append(h('pre', 'evtext restoration-report', S.parts.restorationReading(r.continuation, r.restoration)),
          button('btn sm', 'Inspect parent run', () => act.select('run:' + r.continuation.run)));
        ins.appendChild(block('Checkpoint continuation', source));
      }
      const picker = checkpointPicker(r, tr?.recovery, act);
      if (picker) ins.appendChild(block('Continue training', picker));
      if (r.gpu_report || r.work_report) {
        const measurements = setup();
        if (r.gpu_report) measurements.put('GPU readings', S.parts.gpuReading(r.gpu_report), 'pre');
        if (r.work_report) measurements.put('Training speed', S.parts.workReading(r.work_report), 'pre');
        ins.appendChild(measurements.dl);
        if (r.state === 'succeeded' && r.work_report?.status === 'measured' && T?.budget) {
          ins.appendChild(T.budget(r, () => A.may('inspect')));
        }
      }
      if (r.memory_report) ins.appendChild(block('Tensor storage', memoryPanel(r, act, state)));
      if (r.problem) su.put(r.state === 'cancelled' ? 'Stop details' : 'Problem', r.problem);
      // The latest progress: a hairline and its line, kept current while the run is read live.
      const prog = h('div', 'progress-line');
      const capacity = h('p', 'small muted');
      function showDisk(p) {
        capacity.textContent = p.run?.free_bytes == null ? 'Product disk space unknown' : bytes(p.run.free_bytes) + ' free on the product disk';
      }
      if (active) { showDisk(pr); ins.appendChild(capacity); }
      function showProgress(p) {
        const {event, activity} = S.parts.progressReading(p);
        if (event) prog.replaceChildren(hairOf(event), h('span', 'small', eventText(event)));
        else prog.replaceChildren(h('p', 'note', activity + '. Completion estimate unavailable for the whole process.'));
      }
      showProgress(pr);
      const progBlock = block('Latest progress', prog); if (!pr.event && !active) progBlock.hidden = true;
      // A run read live shows its progress and logs first; an ended one its record first.
      ins.appendChild(progBlock);
      // When there is only process output, surface the logs before training details.
      const showLogsFirst = active && !pr.event;
      // What its training script logged, drawn live while it runs (training.js, spec-t1.md section 6).
      const forecast = h('p', 'small trn-forecast');
      forecast.hidden = true;
      if (active) progBlock.appendChild(forecast);
      const training = tr?.error ? block('Training', h('p', 'note', 'Its training could not be read: ' + tr.error.message))
        : tr && T.block(tr, act, runLabel(runs, data), runs, active ? forecast : null);
      if (training && !showLogsFirst) ins.appendChild(training);
      if (!active) ins.appendChild(su.dl);
      const logs = {};
      for (const [name, title] of [['stdout', 'Standard output'], ['stderr', 'Standard error']]) {
        const log = pr[name] || { text: '' }, b = h('div'), head = h('h3', null, title + (log.size != null ? ' · ' + bytes(log.size) : ''));
        b.appendChild(head);
        const pre = h('pre', 'evtext'); pre.dataset.log = name; let lines = log.text ? log.text.replace(/\n$/, '').split('\n').slice(-LOG_LINES) : [];
        const note = h('p', 'note', log.size == null ? 'No log on this machine.' : 'Empty.');
        const paintLog = () => { pre.textContent = (lines.length >= LOG_LINES ? '…\n' : '') + lines.join('\n'); pre.hidden = !lines.length; note.hidden = !!lines.length; pre.scrollTop = pre.scrollHeight; };
        b.appendChild(pre); b.appendChild(note); paintLog(); ins.appendChild(b);
        logs[name] = { head, title, add: text => { if (!text) return; lines = lines.concat(text.replace(/\n$/, '').split('\n')).slice(-LOG_LINES); paintLog(); } };
      }
      if (training && showLogsFirst) ins.appendChild(training);
      if (active) ins.appendChild(su.dl);
      if (!active && live && live.key === key) live = null;   // drawn again once it ended
      if (active) {
        live = { key, run: r.id, offsets: { stdout: (pr.stdout || {}).offset || 0, stderr: (pr.stderr || {}).offset || 0 },
          update: p => {
            showStop(p); showDisk(p); showProgress(p); progBlock.hidden = false;
            for (const name of ['stdout', 'stderr']) { const log = p[name]; if (!log) continue; logs[name].add(log.text); live.offsets[name] = log.offset; if (log.size != null) logs[name].head.textContent = logs[name].title + ' · ' + bytes(log.size); }
          },
          ended: () => act.refresh() };
        ins.appendChild(h('p', 'note live-note', 'Read live every two seconds while it runs.'));
      }
    });
  }
  function plannedRequestReuse(request, id, current, inspect) {
    const cover = request.covers;
    const record = value => value && typeof value === 'object' && !Array.isArray(value);
    if (request.id !== id || !recordedRunID(id) || request.scratch !== false || cover?.scratch !== false ||
        typeof cover.commit !== 'string' || !/^[a-f0-9]{40}(?:[a-f0-9]{24})?(?![\s\S])/.test(cover.commit) ||
        typeof request.every !== 'boolean' || cover.every !== request.every ||
        !Array.isArray(request.targets) || !Array.isArray(cover.targets) || cover.targets.length !== request.targets.length ||
        !cover.targets.every((target, i) => typeof target === 'string' && target === request.targets[i]) ||
        !record(cover.products) || !record(cover.definitions)) return null;

    const listed = h('ul', 'links'), limit = 32;
    let shown = 0, omitted = false;
    for (const [ref, run] of Object.entries(cover.products)) {
      const digest = Object.hasOwn(cover.definitions, ref) ? cover.definitions[ref] : null;
      if (shown === limit || !/^(?:datasets|recipes|steps|benchmarks)\/[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/.test(ref) ||
          !recordedRunID(run) || typeof digest !== 'string' || !/^[a-f0-9]{64}(?![\s\S])/.test(digest)) {
        omitted = true; continue;
      }
      const li = h('li'), open = button('btn sm', 'Inspect run', () => {
        if (open.isConnected && current()) inspect(run);
      });
      open.dataset.key = 'planned-reuse:' + ref;
      open.setAttribute('aria-label', 'Inspect run ' + run + ' listed for ' + ref);
      li.append(h('span', 'mono', ref + ' · ' + run), open);
      listed.appendChild(li); shown++;
    }
    if (!shown) return null;
    const details = h('details');
    details.append(h('summary', null, 'Planned reuse at request time'),
      h('p', 'note', 'These runs were listed for reuse. This record does not establish that they can be reused now.'), listed);
    if (omitted) details.appendChild(h('p', 'note', 'Some recorded entries are not shown.'));
    return details;
  }
  function requestDrawer(aside, key, act, data, state) {
    const id = key.slice(8), opened = state.ui.openedCase;
    const requestActor = window.TuldokAuth?.identity();
    const currentRequest = () => aside._for === key && state.screen === 'train' && state.sel.train === key &&
      A.may('inspect') && requestActor === window.TuldokAuth?.identity();
    drawer(aside, key, () => P.read('build_request', { request: id }), (ins, r) => {
      const hd = h('header'); hd.appendChild(h('span', 'kicker', 'build request ' + r.id)); hd.appendChild(h('h2', null, 'A build of ' + covering(r)));
      const meta = h('div', 'ins-meta'); meta.appendChild(requestState(r)); hd.appendChild(meta); ins.appendChild(hd);
      const waiting = r.state === 'awaiting-approval', cancellable = waiting || P.active(r.state);
      const choice = r.covers?.continuation;
      const continued = choice && r.targets.length === 1 && A.continuationPlan(r.targets[0], choice);
      if (choice) {
        ins.appendChild(A.checkpointSummary(choice));
        if (!continued) ins.appendChild(h('p', 'reason', 'Cannot represent this selection exactly. Review it with the CLI.'));
      }
      if (opened?.request === key && !cancellable) {
        ins.appendChild(button('btn primary', 'Return to case and check evidence', () => recheckCase(opened, act)));
      }
      if (r.state === 'succeeded' && !r.every && r.targets.length === 1 && r.targets[0].startsWith('benchmarks/')) {
        const current = h('div');
        current.append(button('btn primary', 'Inspect current benchmark', () => act.openBenchmark(nameOfRef(r.targets[0]))),
          h('p', 'note', 'This view may include later runs.'));
        ins.appendChild(current);
      }
      if (r.state === 'declined' && r.problem) ins.appendChild(h('p', 'reason', 'Declined: ' + r.problem));
      if (waiting) A.pendingReview(ins, r.id);
      // Approve and Decline while it awaits approval; Cancel while it awaits approval, is queued or runs.
      ins.appendChild(A.group('request:' + r.id, [
        { id: 'approve', label: 'Approve', cls: 'btn primary', who: 'owner', op: 'approve_build', args: () => ({ request: r.id }), busy: 'Approving…', hidden: !waiting || (!!choice && !continued) },
        Object.assign(A.declineItem(r.id), { cls: 'btn', hidden: !waiting }),
        { id: 'cancel', label: 'Cancel', cls: 'btn ghost', who: 'cancel', op: 'cancel_build', args: () => ({ request: r.id }), busy: 'Cancelling…', hidden: !cancellable,
          confirm: r.state === 'running' ? 'Cancel this build: its running step is asked to stop and nothing after it runs.' : 'Cancel this build request; nothing of it runs.' }
      ]));
      const su = setup();
      if (r.recovery) {
        if (r.problem) ins.appendChild(h('p', 'reason', r.problem));
        ins.appendChild(h('p', 'small', r.recovery.message));
        const actions = h('div', 'act-group');
        if (r.recovery.run) {
          const inspect = button('btn sm', 'Inspect run', () => act.select('run:' + r.recovery.run));
          inspect.dataset.key = 'inspect:' + r.id;
          actions.appendChild(inspect);
        }
        if (continued || (!choice && (r.every || r.targets.length))) {
          const recovery = !!r.covers?.recover;
          const plan = continued || (recovery ? 'plan:recover:' : 'plan:') + (r.every ? '*' : r.targets.join(','));
          const actor = window.TuldokAuth?.identity();
          const retry = button('btn sm', 'Review a fresh plan', () => {
            if (!retry.isConnected || aside._for !== key || !A.may('inspect') || actor !== window.TuldokAuth?.identity()) return;
            if (!recovery && r.state === 'cancelled' && id === r.id && /^[a-f0-9]{32}(?![\s\S])/.test(id)) {
              act.keepUI('fromCancelledPlan', {request: key, plan, actor});
            }
            act.select(plan);
          });
          retry.dataset.key = 'replan:' + r.id;
          actions.appendChild(retry);
        }
        ins.appendChild(actions);
      }
      su.put('Asked by', who(r.requested_by) + ' · ' + time(r.requested_at));
      su.put('Targets', r.every ? 'everything buildable' + ((r.targets || []).length ? ', and ' + r.targets.join(', ') : '') : (r.targets || []).join(', ') || '—', 'mono');
      if (r.decided_at) su.put('Decided by', who(r.decided_by) + ' · ' + time(r.decided_at));
      if (r.started_at) su.put('Started', time(r.started_at)); if (r.finished_at) su.put('Finished', time(r.finished_at));
      if (r.expires_at) su.put('Expires', time(r.expires_at));
      su.put('Code', r.scratch ? 'as it is on disk, uncommitted changes included; the product is marked scratch' : (r.covers && r.covers.commit ? 'commit ' + r.covers.commit : 'committed'), 'mono');
      if (r.covers && r.covers.definitions) su.put('Definitions', plural(Object.keys(r.covers.definitions).length, 'definition') + ' at request time');
      if (r.problem && !r.recovery && r.state !== 'declined') su.put('Problem', r.problem);
      if (Array.isArray(r.result) && r.result.length) {
        const passed = r.result.filter(step => step.state === 'succeeded').length;
        su.put('Execution', passed + ' of ' + plural(r.result.length, 'run') + ' succeeded');
      }
      ins.appendChild(su.dl);
      const steps = (r.covers && r.covers.steps) || [];
      const historical = r.state === 'declined' || r.state === 'cancelled';
      const ul = h('ul', 'links');
      for (const s of steps) {
        const m = data.map.byId.get(s.reference), li = h('li');
        const label = historical ? h('span', 'mono', s.reference)
          : button(null, m ? Tree.nameOf(m) : s.reference, m ? () => act.select(m.id) : null);
        if (!historical && !m) label.disabled = true;
        if (s.subjects && s.subjects.length) label.appendChild(h('span', 'why', 'subjects: ' + s.subjects.join(', ')));
        li.appendChild(label);
        if (historical && m && A.may('inspect')) {
          const current = button('btn sm ghost', 'Open current workspace view', () => {
            if (aside._for === key && A.may('inspect')) act.select(m.id);
          });
          current.setAttribute('aria-label', 'Open current workspace view of ' + s.reference);
          li.appendChild(current);
        }
        ul.appendChild(li);
      }
      const coverage = block((historical ? 'What it covered · ' : 'What it covers · ') + plural(steps.length, 'step'),
        steps.length ? ul : h('p', 'note', 'Nothing.'));
      if (historical && steps.length) coverage.appendChild(h('p', 'note',
        'Historical definition contents are not shown.'));
      ins.appendChild(coverage);
      if (r.covers && r.covers.definitions) {
        const definitions = h('details');
        const label = waiting ? 'Awaiting review' : r.state === 'declined' ? 'Declined' :
          r.decided_at ? 'Approved' : 'Requested';
        definitions.append(h('summary', null, label + ' · definitions at request time'),
          h('p', 'note', Object.keys(r.covers.definitions).join(', ')));
        ins.appendChild(definitions);
      }
      if (historical && currentRequest()) {
        const readTurn = aside._turn;
        const reuse = plannedRequestReuse(r, id, () => currentRequest() && aside._turn === readTurn, run => {
          if (state.ui.fromCase?.run === run) act.keepUI('fromCase', null);
          act.select('run:' + run);
        });
        if (reuse) ins.appendChild(reuse);
      }
      const rl = h('ul', 'rows');
      for (const run of r.runs || []) { const li = h('li'), b = button('row'); b.style.gridTemplateColumns = 'minmax(0, 1fr) auto'; const t = h('span'); t.appendChild(h('span', 'title', run.reference + (run.subject ? ' · ' + run.subject : ''))); t.appendChild(h('span', 'sub', [time(run.finished_at || run.started_at || run.queued_at), seconds(run.seconds)].filter(Boolean).join(' · '))); b.appendChild(t); b.appendChild(runState(run.state)); b.addEventListener('click', () => act.select('run:' + run.id)); li.appendChild(b); rl.appendChild(li); }
      ins.appendChild(block('Its runs', rl.childElementCount ? rl : h('p', 'note',
        waiting ? 'The owner must approve this request before work can start.' : 'No recorded runs.')));
      if (r.result && r.result.length) {
        const details = h('details');
        details.append(h('summary', null, 'Run IDs and local paths'), h('pre', 'mono', JSON.stringify(r.result, null, 2)));
        ins.appendChild(details);
      }
    });
  }

  // ---- Data -----------------------------------------------------------------------
  // The tab has two states (spec-d1 section 7): the cards, and one dataset opened, '#data/inside:<reference>'
  // (inside.js); a selection '<reference>' is that dataset's drawer beside the cards, as before.
  const INSIDE = 'inside:';
  const lookInside = (ref, act, volume) => { const b = button('btn sm', volume ? 'View 3D voxels' : 'Look inside', ev => { ev.stopPropagation(); act.go('data', INSIDE + ref); }); b.dataset.key = 'inside-' + ref; return b; };
  /** Data: the dataset cards, a dataset's drawer, or one dataset opened (inside.js). */
  function data_(main, aside, state, act, data) {
    const E = window.LabEditor, raw = state.sel.data || null;
    if (raw && raw.startsWith(INSIDE)) { closeDrawer(aside); window.LabInside.open(main, raw.slice(INSIDE.length), act, !!aside._again); return false; }
    if (window.LabInside) window.LabInside.leave();
    if (main._painted && String(main._painted).startsWith('data/' + INSIDE)) { main.scrollTop = 0; main.scrollLeft = 0; }   // back to the cards: from their top
    const sel = raw && E ? E.subject(raw) : raw;
    paint(main, () => Promise.all([P.read('definitions', { kind: 'dataset' }), P.read('products'), P.read('graph')]), (frag, [defs, products, graph]) => {
      const sets = defs.definitions.filter(d => !d.removed), byRef = new Map();
      for (const p of products.products) { if (!byRef.has(p.reference)) byRef.set(p.reference, []); byRef.get(p.reference).push(p); }
      const users = new Map(); for (const e of graph.edges) { if (!users.has(e.to)) users.set(e.to, new Set()); users.get(e.to).add(e.from); }
      const built = sets.filter(d => byRef.has(d.reference)).length, adopted = sets.filter(d => (byRef.get(d.reference) || []).some(p => p.adopted)).length;
      const total = sets.reduce((n, d) => n + (byRef.get(d.reference) || []).reduce((a, p) => a + (p.bytes || 0), 0), 0);
      const head = sect('Datasets', sets.length + ' · ' + built + ' with files on this machine' + (adopted ? ', ' + adopted + ' adopted' : '') + (total ? ' · ' + bytes(total) : ''));
      // Three forms that keep a new dataset as an unsaved edit (spec-d4 section 7, annotate.js; spec-d5 section 5, generate.js): files brought in, a dataset frozen with splits, and one generated through the Pumas endpoint.
      if (window.LabAnnotate) { head.appendChild(h('span', 'spacer')); head.appendChild(A.group('data:new', [
        { id: 'import', label: 'Import files', cls: 'btn sm', who: 'edit', onClick: () => act.select(sel === 'new:import' ? null : 'new:import') },
        { id: 'freeze', label: 'Freeze a dataset', cls: 'btn sm', who: 'edit', onClick: () => act.select(sel === 'new:freeze' ? null : 'new:freeze') },
        { id: 'generate', label: 'Generate', cls: 'btn sm', who: 'edit', hidden: !window.LabGenerate, onClick: () => act.select(sel === 'new:generate' ? null : 'new:generate') },
        { id: 'embed', label: 'Embed', cls: 'btn sm', who: 'edit', hidden: !window.LabCuration, onClick: () => act.select(sel === 'new:embed' ? null : 'new:embed') }], { inline: true })); }
      frag.appendChild(head);
      if (!sets.length) { frag.appendChild(h('p', 'empty', 'The project defines no dataset.')); return; }
      const volumes = sets.filter(d => d.volume_count);
      if (volumes.length) head.appendChild(toggle('3D voxels only · ' + volumes.length, state.ui.volumesOnly,
        () => act.setUI('volumesOnly', !state.ui.volumesOnly), 'volumes-only'));
      const grid = h('div', 'ds-grid');
      for (const d of volumes.length && state.ui.volumesOnly ? volumes : sets) {
        const ps = byRef.get(d.reference) || [], outputs = ps.flatMap(p => Object.entries(p.outputs || {}).map(([k, v]) => ({ name: k, ...v, directory: p.directory }))), size = ps.reduce((a, p) => a + (p.bytes || 0), 0);
        const card = button('ds-card'); card.setAttribute('aria-pressed', String(d.reference === sel)); card.dataset.key = 'open-' + d.reference; card.dataset.ref = d.reference;
        const pv = h('div', 'pv text'); pv.setAttribute('aria-hidden', 'true');
        // A product with no declared outputs is its directory as a whole.
        const whole = !outputs.length && ps.length > 0;
        pv.textContent = outputs.length ? outputs.slice(0, 4).map(o => o.path + '  ' + bytes(o.bytes)).join('\n') + (outputs.length > 4 ? '\n…' : '') : whole ? 'the whole directory  ' + bytes(size) : 'no files on this machine';
        if (d.volume_count && ps.length) {
          pv.classList.add('voxel-preview');
          pv.textContent = plural(d.volume_count, 'voxel trajectory', 'voxel trajectories') + ' · 3D';
        }
        card.appendChild(pv);
        const t = h('div', 't'); t.appendChild(h('div', 'title', d.title));
        const meta = h('div', 'meta'); meta.appendChild(h('span', null, outputs.length ? plural(outputs.length, 'output') + ' · ' + bytes(size) : whole ? 'a directory · ' + bytes(size) : 'no files here'));
        if (d.generation) { const gc = h('span', 'gen', d.generation); gc.dataset.generation = d.generation; gc.title = 'Data generation ' + d.generation; meta.appendChild(gc); }   // spec-generations.md
        const st = ps.some(p => p.adopted) ? S.stateEl('good', 'adopted') : modelState(d.state); st.classList.add('glyphs'); meta.appendChild(st); t.appendChild(meta);
        const used = [...(users.get(d.reference) || [])].sort();
        t.appendChild(h('div', 'uses', used.length ? 'used by ' + used.length + ': ' + used.map(nameOfRef).join(', ') : 'used by nothing'));
        t.appendChild(h('div', 'path', ps.length ? ps[0].directory : d.reference)); card.appendChild(t);
        card.title = d.title;
        card.addEventListener('click', () => act.select(d.reference === sel ? null : d.reference));
        // "Look inside" beside the card (a button cannot hold a button), when the dataset has a product here.
        const item = h('div', 'ds-item'); item.appendChild(card);
        if (ps.some(p => p.run_id)) { const foot = h('div', 'ds-foot'); foot.appendChild(lookInside(d.reference, act, d.volume_count)); item.appendChild(foot); }
        grid.appendChild(item);
      }
      frag.appendChild(grid);
    });
    if (!sel) return closeDrawer(aside);
    if (raw === 'new:generate' && window.LabGenerate && window.LabAnnotate) { window.LabGenerate.form(aside, act); return true; }
    if (raw === 'new:embed' && window.LabCuration && window.LabAnnotate) { window.LabCuration.form(aside, act); return true; }   // spec-t5, curation.js
    if (raw.startsWith('new:') && window.LabAnnotate) { window.LabAnnotate.datasetForm(aside, raw.slice(4), act); return true; }
    if (E && E.owns(raw, data)) { E.drawer(aside, raw, act, data, 'data'); return true; }
    drawer(aside, sel, () => Promise.all([P.read('definition', { reference: sel }), P.read('products', { reference: sel })]), (ins, [d, p]) => {
      const hd = h('header'); hd.appendChild(h('span', 'kicker', d.reference)); const t2 = h('h2', null, d.title); t2.tabIndex = -1; hd.appendChild(t2);
      const meta = h('div', 'ins-meta'); meta.appendChild(p.products.some(x => x.adopted) ? S.stateEl('good', 'adopted') : modelState(d.state)); meta.appendChild(Tree.mark({ id: d.reference, unsaved: d.unsaved }));
      if (d.generation) { const gc = h('span', 'gen', d.generation); gc.dataset.generation = d.generation; gc.title = 'Data generation ' + d.generation; meta.appendChild(gc); }
      hd.appendChild(meta); ins.appendChild(hd);
      // Edit (spec-w3 section 3.2): the editor, in the text view.
      if (p.products.some(x => x.run_id)) { const look = h('div', 'actions'); look.appendChild(lookInside(d.reference, act, d.document?.view?.volume)); ins.appendChild(look); }
      const doc = d.document || {};
      ins.appendChild(A.group('dataedit:' + d.reference, [{ id: 'edit', label: 'Edit', cls: 'btn sm', who: 'edit', onClick: () => act.select('edit:' + d.reference) },
        { id: 'plan', label: 'Plan build', cls: 'btn sm', who: 'request', hidden: !(doc.run && typeof doc.run === 'object'), onClick: () => act.go('train', 'plan:' + d.reference) }]));
      if (E) E.decorate(hd);
      ins.appendChild(block('Description', doc.description ? h('p', null, doc.description) : h('p', 'note', 'The definition has no description.')));
      const su = setup(); const skip = new Set(['format', 'kind', 'title', 'description']);
      for (const [k, v] of Object.entries(doc)) {
        if (skip.has(k)) continue;
        if (v && typeof v === 'object' && !Array.isArray(v)) for (const [k2, v2] of Object.entries(v)) su.put(k + ' · ' + k2, brief(v2), 'mono');
        else su.put(k, brief(v), 'mono');
      }
      ins.appendChild(block('Definition', su.dl.children.length ? su.dl : h('p', 'note', 'No other fields.')));
      const files = h('div');
      if (!p.products.length) files.appendChild(h('p', 'note', 'No files of this dataset on this machine.'));
      for (const pr of p.products) {
        const dl = setup(); dl.put('Folder', pr.directory, 'mono');
        for (const [k, o] of Object.entries(pr.outputs || {})) dl.put(k, pr.directory.replace(/\/$/, '') + '/' + o.path + ' · ' + bytes(o.bytes), 'mono');
        dl.put('Made', (pr.adopted ? 'adopted' : 'built') + ' · ' + time(pr.finished_at) + (pr.commit ? ' · ' + pr.commit.slice(0, 12) : '') + (pr.scratch ? ' · from the code as it is' : ''));
        if (pr.subject) dl.put('Subject', pr.subject);
        files.appendChild(dl.dl);
      }
      ins.appendChild(block('Files', files));
      const ul = h('ul', 'links');
      for (const u of d.used_by) { const m = data.map.byId.get(u.reference), li = h('li'); const b = button(null, m ? Tree.nameOf(m) : u.reference, m ? () => act.go('map', m.id) : null); b.appendChild(h('span', 'why', u.role)); if (!m) b.disabled = true; li.appendChild(b); ul.appendChild(li); }
      ins.appendChild(block('Used by', d.used_by.length ? ul : h('p', 'note', 'Nothing uses it.')));
    });
    return true;
  }

  // ---- Analysis: per-case values ---------------------------------------------------
  const PAGE = 200;
  function analysis(main, aside, state, act, data) {
    const ui = state.ui, sel = state.sel.analysis || null;
    paint(main, async () => {
      const list = await benchmarkList();
      const b = list.find(x => x.benchmark === (ui.anaBench || state.benchmark)) || list.find(x => x.subjects_with_values > 0) || pickBenchmark(list, null);
      if (!b) return { list };
      const view = await benchmarkView(b.benchmark, data.map);
      const subject = view.byName.get(ui.anaSubject) || view.subjects.find(s => s.perCase) || view.subjects[0] || null;
      const metric = view.metrics.find(m => m.id === ui.anaMetric) || view.metrics[0] || null;
      const page = Math.max(0, ui.anaPage || 0);
      const [values, kept] = await Promise.all([subject && metric ? P.read('values', { benchmark: view.name, subject: subject.name, metric: metric.id, offset: page * PAGE, limit: PAGE }) : null,
        // The fields the subject's run kept (spec-d6, fields.js): read with the rest, so the tab is put in place in one step.
        subject && window.LabFields ? window.LabFields.read(subject.recipe, ui).catch(error => ({ none: true, error })) : null]);
      return { list, b, view, subject, metric, page, values, kept };
    }, (frag, { list, view, subject, metric, page, values, kept }, width) => {
      if (!view) { frag.appendChild(h('p', 'empty', 'This project defines no benchmark.')); return; }
      const bar = h('div', 'viewer-bar');
      const fieldsLeft = () => { state.ui.anaCase = null; state.ui.anaAxis = null; state.ui.anaIndex = null; };   // a case belongs to its subject
      bar.appendChild(select('Benchmark', list.map(x => [x.benchmark, x.title + (x.subjects_with_values ? ' · ' + x.subjects_with_values + ' with per-case values' : '')]), view.name, v => { state.ui.anaSubject = null; state.ui.anaPage = 0; fieldsLeft(); act.setUI('anaBench', v); }, 'ana-bench'));
      if (view.subjects.length) bar.appendChild(select('Subject', view.subjects.map(s => [s.name, s.full + (s.perCase ? ' · per-case values' : '')]), subject.name, v => { state.ui.anaPage = 0; fieldsLeft(); act.setUI('anaSubject', v); }, 'ana-subject'));
      if (view.metrics.length) bar.appendChild(select('Metric', view.metrics.map(m => [m.id, m.title + units(m)]), metric.id, v => { state.ui.anaPage = 0; act.setUI('anaMetric', v); }, 'ana-metric'));
      frag.appendChild(bar);
      // Kept fields (fields.js), below Per case: absent when the subject's model has no product.
      const fields = () => { const f = window.LabFields && window.LabFields.section(kept, act); if (f) frag.appendChild(f); };
      if (!subject || !metric) { frag.appendChild(h('p', 'empty', 'This benchmark has no ' + (subject ? 'metric' : 'subject') + '.')); if (subject) fields(); return; }
      if (!values.total) {
        frag.appendChild(sect('Per case', metric.title + units(metric) + ' · ' + subject.full));
        const p = h('p', 'empty ana-none'); p.appendChild(document.createTextNode('This machine holds no per-case values of ' + subject.full + ' for ' + metric.title + ' on ' + view.title + '; its summaries are on the '));
        const a = h('a', null, 'Benchmarks tab'); a.href = '#benchmarks'; a.addEventListener('click', ev => { ev.preventDefault(); act.setBenchmark(view.name); act.go('benchmarks'); }); p.appendChild(a); p.appendChild(document.createTextNode('.')); frag.appendChild(p); fields(); return;
      }
      const rows = values.rows.map(r => ({ ...r, id: r.case + (r.group ? ' · ' + r.group : ''), label: r.case + (r.group ? ' · ' + r.group.replace(/;/g, ', ') : '') }));
      const pages = Math.ceil(values.total / PAGE), first = page * PAGE + 1, last = page * PAGE + rows.length;
      const sec = h('section'); sec.appendChild(sect('Per case', metric.title + units(metric) + ' · ' + subject.full + ' · ' + (pages > 1 ? first + '–' + last + ' of ' : '') + plural(values.total, 'value')));
      const xs = rows.map(r => r.value).filter(v => v != null), sorted = xs.slice().sort((a, b) => a - b);
      const dl = h('dl', 'metrics ana-sum');
      const worst = !xs.length ? null : metric.better === 'higher' ? sorted[0] : sorted[sorted.length - 1];
      dl.appendChild(cell(pages > 1 ? 'Values on this page' : 'Values', String(xs.length)));
      dl.appendChild(cell('Median', fmt(sorted.length ? sorted[Math.floor(sorted.length / 2)] : null)));
      dl.appendChild(cell(metric.better === 'none' ? 'Largest' : 'Worst', fmt(metric.better === 'none' ? (sorted.length ? sorted[sorted.length - 1] : null) : worst)));
      dl.appendChild(cell('Without a value', String(rows.length - xs.length)));
      sec.appendChild(dl);
      const host = h('div'); sec.appendChild(host);
      C.strip(host, rows, { width, height: 110, label: metric.title + ' per case of ' + subject.full, valueTitle: metric.title + units(metric), selected: sel, onSelect: id => act.select(id === sel ? null : id) });
      sec.appendChild(h('p', 'small faint bench-desc', 'One mark per case' + (rows.some(r => r.group) ? ' and group' : '') + ', in the order of the cases; ' + better(metric) + '.' + (rows.length > xs.length ? ' A short hollow mark has no value.' : '')));
      if (pages > 1) {
        const pg = h('div', 'pager');
        const pb = button('btn sm', 'Previous', () => act.setUI('anaPage', page - 1)); pb.disabled = page === 0; pb.dataset.key = 'prev';
        const nb = button('btn sm', 'Next', () => act.setUI('anaPage', page + 1)); nb.disabled = page + 1 >= pages; nb.dataset.key = 'next';
        pg.appendChild(pb); pg.appendChild(nb); pg.appendChild(h('span', null, 'page ' + (page + 1) + ' of ' + pages)); sec.appendChild(pg);
      }
      const t = h('table', 'tv cases-t'); t.appendChild(headRow([['Case'], ['Group'], [metric.title + units(metric), 'n'], ['Why no value']])); const tb = h('tbody');
      for (const r of rows) { const tr = h('tr', 'rowbtn' + (r.id === sel ? ' is-sel' : '')); tr.addEventListener('click', () => act.select(r.id === sel ? null : r.id)); tr.appendChild(h('td', 'ck', r.case)); tr.appendChild(h('td', 'small faint', r.group || '')); tr.appendChild(h('td', 'n', r.value == null ? '—' : fmt(r.value))); tr.appendChild(h('td', 'small faint', r.reason || '')); tb.appendChild(tr); }
      t.appendChild(tb); sec.appendChild(wrapTable(t)); frag.appendChild(sec);
      fields();
    });
    return closeDrawer(aside);
  }

  function canOpenPlanRuntime(state, aside, origin, actor) {
    return state.screen === 'train' && state.sel.train === origin && aside._for === origin &&
      A.may('inspect') && actor === window.TuldokAuth?.identity();
  }

  /** An environment: what it asks, what was found on this machine, and Check again, Connect and Disconnect. */
  function envDrawer(aside, key, act, state) {
    const ref = key.slice(4), origin = state.ui.runtimePlan;
    const canReturn = () => origin?.env === key && state.ui.runtimePlan === origin &&
      canOpenPlanRuntime(state, aside, key, origin.actor) && (!origin.opened || state.ui.openedCase === origin.opened);
    drawer(aside, key, () => P.read('environment', { reference: ref }), (ins, e) => {
      const hd = h('header'); hd.appendChild(h('span', 'kicker', 'environment · ' + e.reference)); const t = h('h2', null, e.title); t.tabIndex = -1; hd.appendChild(t);
      const meta = h('div', 'ins-meta'); meta.appendChild(modelState(e.state)); if (e.origin) meta.appendChild(h('span', 'small faint', e.origin)); hd.appendChild(meta); ins.appendChild(hd);
      const su = setup();
      su.put('Asks', ['Python ' + (e.python || '—'), e.device, plural(Object.keys(e.packages || {}).length, 'package')].filter(Boolean).join(', '));
      if (Object.keys(e.packages || {}).length) su.put('Packages', Object.entries(e.packages).map(([k, v]) => k + ' ' + v).join(', '), 'mono');
      su.put('Interpreter', e.interpreter || 'none recorded on this machine', e.interpreter ? 'mono' : null);
      if (e.found) su.put('Found', 'Python ' + (e.found.python || '?') + ', ' + plural(Object.keys(e.found.packages || {}).length, 'package'));
      su.put('Checked', e.checked_at ? time(e.checked_at) + (e.ok === false ? ', failed' : e.ok ? ', passed' : '') : 'never');
      if (e.recorded_at) su.put('Recorded', time(e.recorded_at));
      ins.appendChild(su.dl);
      if (e.problems && e.problems.length) { const ul = h('ul', 'plain'); for (const p of e.problems) ul.appendChild(h('li', 'small warnline', typeof p === 'string' ? p : p.message || JSON.stringify(p))); ins.appendChild(block('What the check found', ul)); }
      if (e.reference === ref && canReturn()) {
        const back = button('btn primary', 'Review updated plan', () => {
          if (!back.isConnected || !canReturn()) return;
          act.keepUI('runtimePlan', null);
          if (origin.opened) recheckCase(origin.opened, act, origin.plan);
          else act.select(origin.plan);
        });
        back.dataset.key = 'review-runtime-plan';
        ins.append(h('p', 'small', 'Return to ' + (origin.opened ? 'the validation case' : origin.plan.slice(5)) + ' to check the work again before approval.'), back);
      }
      const connected = !!e.interpreter;
      ins.appendChild(A.group('envcheck:' + ref, [Object.assign(A.checkItem(ref), { cls: 'btn', hidden: !connected })]));
      if (A.may('owner')) {
        const d = h('div'); d.appendChild(h('h3', null, connected ? 'Connect another interpreter' : 'Connect an interpreter'));
        d.appendChild(h('p', 'note', 'An existing Python on this machine, by its absolute path; Tuldok records it for this project and checks it. Nothing is installed.'));
        if (!connected || e.ok === false) {
          d.append(h('p', 'note', 'Activate a trusted environment with the required packages. Run this in its terminal and paste the printed path below.'),
            h('code', 'mono', 'python -c "import sys; print(sys.executable)"'));
        }
        const f = h('div', 'form');
        f.appendChild(A.group('envconnect:' + ref, [{ id: 'connect', label: 'Connect', cls: 'btn', who: 'owner', op: 'connect_environment', busy: 'Connecting…',
          input: { name: 'interpreter', label: 'Interpreter (absolute path)', placeholder: '/path/to/python', max: 4096, always: true },
          args: s => ({ reference: ref, interpreter: (s.text.interpreter || '').trim() }) }]));
        d.appendChild(f); ins.appendChild(d);
        if (connected) ins.appendChild(A.group('envdisconnect:' + ref, [{ id: 'disconnect', label: 'Disconnect', cls: 'btn ghost', who: 'owner', op: 'disconnect_environment', args: () => ({ reference: ref }), busy: 'Disconnecting…',
          confirm: 'Forget the interpreter recorded for ' + e.title + ' on this machine; nothing is deleted.' }]));
      }
    });
  }

  S.paint = paint; S.drawer = drawer;
  Object.assign(S, { benchmarks, train, data: data_, analysis, savedDecision });
})();
