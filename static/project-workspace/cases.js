'use strict';
// Keep the chart's summary group separate from a measurement's full set of group keys.
window.LabCases = (() => {
  const { h, fmtSci: fmt } = window.LabCharts, P = window.TuldokProject;
  const text = value => typeof value === 'number' ? fmt(value) : value;
  // Keep the full group for selection, even when its only key repeats the case ID.
  const groupLabel = row => row.group === 'id=' + row.case ? '' : row.group;
  const caseLabel = row => [row.case, groupLabel(row)].filter(Boolean).join(' · ');
  const changeLabel = row => row.difference == null ? 'Unpaired' :
    (row.difference > 0 ? '+' : '') + row.difference + ' · ' + row.outcome;

  const fullRun = run => typeof run === 'string' && /^[a-f0-9]{32}(?![\s\S])/.test(run);
  const fullCommit = commit => typeof commit === 'string' && /^[a-f0-9]{40}(?:[a-f0-9]{24})?(?![\s\S])/.test(commit);
  function pairedProducerScope(files, reference, subject, local) {
    const unknown = 'identity could not be confirmed';
    if (!Array.isArray(files) || !files.length) return unknown;
    const scoped = files.filter(file => file?.target === reference && file.subject === subject);
    if (!scoped.length && files.some(file => typeof file?.target !== 'string' || typeof file.subject !== 'string')) return unknown;
    if (scoped.every(file => file.comparison === 'bytes')) return 'not checked in this study';
    const checked = scoped.filter(file => file.comparison === 'observations');
    if (checked.length !== 1 || checked[0].state !== 'matched' || !fullRun(checked[0].run) ||
        !fullCommit(checked[0].commit) || local?.reference !== reference || !fullRun(local.run) ||
        !fullCommit(local.commit)) return unknown;
    if (local.run !== checked[0].run) return 'differs from the checked study';
    return local.commit === checked[0].commit ? 'matches the checked study' : unknown;
  }

  function measurementSource(data, args, comparison) {
    const run = data.lineage[0].run;
    const source = h('p', 'small measurement-source');
    source.append('Local run ', h('span', 'mono', run));
    if (comparison?.state !== 'matched') return source;
    if (args.baseline) {
      const reference = 'benchmarks/' + args.benchmark;
      const labels = [
        ['Selected producer', pairedProducerScope(comparison.files, reference, args.subject, data.lineage[0])],
        ['Control producer', data.comparison?.reason ? 'unavailable' :
          pairedProducerScope(comparison.files, reference, args.baseline, data.comparison?.lineage?.[0])],
      ];
      for (const [label, result] of labels) {
        const text = ' · ' + label + ': ' + result;
        if (result === 'differs from the checked study') source.appendChild(h('strong', 'reason', text));
        else source.append(text);
      }
      return source;
    }
    const checked = comparison.files?.find(file =>
      file.target === 'benchmarks/' + args.benchmark && file.subject === args.subject &&
      file.comparison === 'observations');
    if (checked) {
      if (checked.run === run) source.append(' · Same local run as the study checked in Train');
      else source.appendChild(h('strong', 'reason',
        ' · Different local run. Return to Train and check the study again before using these values.'));
    }
    return source;
  }

  function openedCaseSource(data, run, side) {
    const lineage = side === 'subject' ? data.lineage
      : side === 'baseline' && !data.comparison?.reason ? data.comparison?.lineage : null;
    return fullRun(run) && Array.isArray(lineage) && lineage.some(item =>
      item?.run === run || item?.checkpoint_history?.selections.some(selection => selection.run === run));
  }

  function caseProducers(data, benchmark, row, baseline) {
    const producer = side => {
      const source = side?.lineage?.[0], run = source?.run;
      return source?.reference === 'benchmarks/' + benchmark && fullRun(run) ? run : null;
    };
    if (typeof data.selected !== 'string' || typeof data.selected_group !== 'string' || !Number.isFinite(row?.value)) return {};
    const subject = producer(data);
    if (!subject) return {};
    const compared = data.comparison;
    if (!baseline || row.baseline === null || (typeof compared?.reason === 'string' && compared.reason)) {
      return {subject, baseline: null};  // The earlier case had no measured baseline.
    }
    const control = Number.isFinite(row.baseline) && producer(compared);
    return control && control !== subject ? {subject, baseline: control} : {subject};
  }

  function action(label, key, run) {
    const button = h('button', 'btn sm', label);
    button.type = 'button'; button.dataset.key = 'cases:' + key;
    button.addEventListener('click', run);
    return button;
  }
  function criteria(body, data) {
    for (const rule of data.rules) {
      const upper = rule.at_most != null, limit = upper ? rule.at_most : rule.at_least;
      const formula = (upper ? ' ≤ ' : ' ≥ ') + limit + (rule.baseline ? ' × ' + rule.baseline : '');
      body.appendChild(h('p', 'small', rule.title + ' · ' + rule.metric + formula));
      if (rule.baseline || !data.trace.length || data.trace[0].step == null) continue;
      const miss = data.trace.find(r => r.value != null && (upper ? r.value > limit : r.value < limit));
      if (miss) body.appendChild(h('p', 'reason', 'First recorded miss at step ' + miss.step +
        ' · ' + fmt(miss.value) + '. This applies the case limit at sampled checkpoints.'));
    }
  }
  function traceChanges(body, data, subject, baseline, metric) {
    const report = data.comparison?.trace_changes;
    if (!report) return;
    const box = h('section', 'trace-changes');
    const labels = {subject_only:'selected only', baseline_only:'baseline only',
      target_mismatch:'different reference', missing_value:'missing value', overflow:'difference out of range'};
    const excluded = Object.keys(labels).filter(key => report.excluded[key]).map(key => report.excluded[key]+' '+labels[key]);
    box.append(h('strong', null, metric+' · Matched '+report.matched+' of '+report.total+' recorded steps'),
      h('p', 'small', 'Same recorded reference and comparable values. Change = '+subject+' − '+baseline+'.'));
    if (excluded.length) box.appendChild(h('p', 'note', 'Excluded '+excluded.join(' · ')));
    if (report.matched && report.first_worse === null)
      box.appendChild(h('p', 'small', 'No regression on matched steps.'));
    const buttons = h('div', 'trace-picks'), preview = h('div', 'trace-preview');
    preview.setAttribute('role', 'status');
    const entries = [['first_worse','First regression'],['largest_worse','Largest regression'],
                     ['largest_better','Largest improvement'],['largest_change','Largest absolute change']];
    for (const [key,label] of entries) {
      const point = report[key];
      if (!point) continue;
      const left = data.trace.find(r => r.step === point.step);
      const right = data.comparison.trace.find(r => r.step === point.step);
      if (!left || !right || left.target !== right.target ||
          left.value !== point.value || right.value !== point.baseline) continue;
      const button = h('button', 'btn sm', label+' · Step '+point.step);
      button.type = 'button';
      button.dataset.change = key;
      const show = () => {
        for (const item of buttons.children) item.setAttribute('aria-pressed', String(item === button));
        const signed = (point.difference > 0 ? '+' : '') + point.difference;
        preview.replaceChildren(h('strong', null, 'Step '+point.step+' · Change '+signed),
          h('p', null, 'Reference · '+left.target),
          h('p', null, subject+' · '+left.value+' · Prediction '+left.prediction),
          h('p', null, baseline+' · '+right.value+' · Prediction '+right.prediction));
      };
      button.addEventListener('click', show);
      buttons.appendChild(button);
      button.setAttribute('aria-pressed', 'false');
      if (buttons.childElementCount === 1) show();
    }
    if (buttons.childElementCount) box.append(buttons, preview);
    body.appendChild(box);
  }
  function trace(body, data, metric, title) {
    if (!data.trace.length) return;
    const wrap = h('div', 'trace-scroll'), table = h('table');
    if (title) table.appendChild(h('caption', null, title));
    const header = h('tr');
    for (const name of ['Step', 'Reference', 'Prediction', metric.id]) header.appendChild(h('th', null, name));
    table.appendChild(header);
    for (const item of data.trace) {
      const row = h('tr');
      for (const value of [item.step, item.target, item.prediction, item.value]) {
        const cell = h('td', null, value == null ? '—' : text(value));
        if (typeof value === 'number') cell.title = String(value);
        row.appendChild(cell);
      }
      table.appendChild(row);
    }
    wrap.appendChild(table);
    body.appendChild(wrap);
  }
  function pinnedProducerLinks(selection, result, row) {
    const base = 'benchmarks/' + selection.benchmark;
    const matches = (id, data) => typeof id === 'string' && /^[a-f0-9]{32}(?![\s\S])/.test(id) &&
      Array.isArray(data?.lineage) && data.lineage[0]?.run === id && data.lineage[0].reference === base;
    if (!window.LabActions?.may('inspect') || !Array.isArray(result.rows) || result.rows.length !== 1 ||
        typeof selection.case !== 'string' || typeof selection.case_group !== 'string' ||
        result.selected !== selection.case || result.selected_group !== selection.case_group ||
        row.case !== selection.case || row.group !== selection.case_group ||
        !Number.isFinite(row.value) || !matches(selection.run, result)) return {};
    if (selection.baseline !== undefined || selection.baseline_run !== undefined || result.comparison !== undefined) {
      if (typeof selection.baseline !== 'string' || !selection.baseline || selection.baseline === selection.subject ||
          selection.baseline_run === selection.run || !Number.isFinite(row.baseline) ||
          result.comparison?.reason || !matches(selection.baseline_run, result.comparison)) return {};
      return {subject: selection.run, baseline: selection.baseline_run};
    }
    return {subject: selection.run};
  }
  function provenance(body, data, route, side = 'subject', producerRun = null) {
    const title = side === 'baseline' ? 'Baseline source' : 'Code, settings and inputs';
    const box = h('details', 'trace-source');
    box.dataset.side = side;
    box.appendChild(h('summary', null, title + ' · ' + window.LabScreens.parts.plural(data.lineage.length, 'run')));
    for (const run of data.lineage) {
      const source = route ? action(run.reference, side + ':run:' + run.run, () => route(run.run, side))
        : h('strong', 'mono', run.reference + ' · ' + run.run);
      const summary = [run.commit, run.environment, ...run.sources, run.settings_file,
        run.settings && JSON.stringify(run.settings), ...Object.entries(run.inputs).map(([key, id]) => key + ' ← ' + id)];
      box.append(source, h('p', 'mono', summary.filter(Boolean).join('\n')));
      const history = run.checkpoint_history;
      if (!history) continue;
      box.appendChild(h('strong', null, 'Recorded checkpoint selections · latest first'));
      for (const saved of history.selections) {
        const label = 'Step ' + saved.step + ' · ' + saved.run.slice(0, 10);
        const attempt = route ? action(label, side + ':run:' + saved.run, () => route(saved.run, side))
          : h('strong', null, label);
        box.append(attempt, h('p', 'mono', ['Attempt ' + saved.run, 'Commit ' + saved.commit,
          'Checkpoint ' + saved.identity, 'Restoration ' + saved.restoration].join('\n')));
        const cost = saved.recovery;
        if (!cost) continue;
        const lines = [];
        const seconds = value => Number(value.toPrecision(4)) + ' s';
        if (cost.staging_seconds != null) lines.push('Staging ' + seconds(cost.staging_seconds));
        if (cost.logged_step_gap != null) {
          lines.push('Logged step gap ' + cost.logged_step_gap + ' through parent step ' + cost.last_logged_step);
        }
        if (cost.logged_interval_seconds != null) lines.push('Parent logged interval ' + seconds(cost.logged_interval_seconds));
        const point = cost.first_after_parent;
        if (point) lines.push('First log past parent at step ' + point.step + ' after ' + seconds(point.seconds) + ' from staging');
        box.appendChild(h('p', null, lines.join(' · ')));
      }
      if (history.state !== 'complete') {
        box.appendChild(h('p', 'note', 'Earlier checkpoint history ' + history.state + '.'));
      }
    }
    if (data.truncated) box.appendChild(h('p', 'note', 'Showing the first 64 runs. Follow the input IDs for earlier steps.'));
    if (producerRun) {
      const label = side === 'baseline' ? 'baseline' : 'selected';
      const link = h('a', 'small', 'Open ' + label + ' producer run (new tab)');
      // The existing Train route checks access again. Keep this exact evidence open here.
      link.setAttribute('href', '#train/' + encodeURIComponent('run:' + producerRun));
      link.setAttribute('target', '_blank');
      link.setAttribute('rel', 'noopener');
      link.addEventListener('click', event => { if (!window.LabActions?.may('inspect')) event.preventDefault(); });
      box.appendChild(link);
    }
    body.appendChild(box);
  }
  // Redraws reuse the exact assessment selection. A new report has new objects,
  // even when the case ID and the producer happen to be unchanged.
  const inspected = new WeakMap();
  function checkedCase(cases, label, selection, key, current = null) {
    const line = h('p', 'mono');
    cases.appendChild(line);
    if (!selection) { line.textContent = label; return; }
    let body = inspected.get(selection);
    if (!body) {
      body = h('div', 'checked-case');
      body.hidden = true;
      body.setAttribute('aria-live', 'polite');
    }
    const button = action(label, key, async () => {
      if (current && !current()) return;
      inspected.set(selection, body);
      body.hidden = !body.hidden;
      button.setAttribute('aria-expanded', String(!body.hidden));
      // One captured result per example in this report. Closing keeps the checked evidence in place.
      if (body.hidden || (body.hasChildNodes() && !body.querySelector('.failure'))) return;
      body.textContent = 'Checking the producing runs…';
      try {
        const result = await P.call('inspect_cases', selection);
        if (current && (!current() || !body.isConnected)) return;
        const row = result.rows[0], links = row && pinnedProducerLinks(selection, result, row);
        if (current && (!links?.subject || !links.baseline))
          throw Error('The paired runs could not be confirmed. Check the matrix again.');
        body.replaceChildren(h('strong', null, selection.benchmark + ' · ' + caseLabel(row)));
        if (current) {
          const difference = row.value - row.baseline;
          if (Number.isFinite(difference))
            body.append(h('p', 'small', 'Selected measurement · ' + selection.metric + ' change ' +
              (difference > 0 ? '+' : '') + text(difference)));
        }
        traceChanges(body, result, selection.subject, selection.baseline, selection.metric);
        for (const [side, data, value] of [['subject', result, row.value], ['baseline', result.comparison, row.baseline]]) {
          if (!data) continue;
          const title = (side === 'baseline' ? 'Baseline · ' : '') + selection[side];
          body.appendChild(h('p', 'mono', title + ' · ' + selection.metric + ' ' + value + ' · run ' + data.lineage[0].run));
          if (data.trace.length) trace(body, data, {id:selection.metric}, null);
          else body.appendChild(h('p', 'note', data.trace_reason || data.reason));
          provenance(body, data, null, side, links[side]);
        }
      } catch (error) {
        if (current && !current()) return;
        body.replaceChildren(h('p', 'failure', error.message));
      }
    });
    button.setAttribute('aria-expanded', String(!body.hidden));
    line.appendChild(button);
    cases.appendChild(body);
  }
  function comparison(panel, data, subject, baseline, metric, choose, route) {
    const c = data.comparison;
    if (!c) return;
    if (c.reason) { panel.appendChild(h('p', 'reason', c.reason)); return; }
    const {higher, lower, equal, missing} = c.counts;
    const order = metric.better, low = order === 'lower', neutral = order === 'none';
    const changes = neutral ? lower + ' lower · ' + higher + ' higher'
      : (low ? lower : higher) + ' improved · ' + (low ? higher : lower) + ' regressed';
    const box = h('section', 'paired');
    const counts = h('strong', null, changes + ' · ' + equal + ' equal · ' + missing + ' unpaired');
    counts.setAttribute('role', 'status');
    box.append(counts, h('p', 'small', 'All matching cases and full groups · ' + metric.title +
      (metric.units ? ' (' + metric.units + ')' : '') + (neutral ? '' : ' · ' + order + ' is better') +
      '. Change = ' + subject.name + ' − ' + baseline.name + '. Bars scale to the largest absolute change on this page.'));
    const settings = h('details', 'trace-source');
    settings.appendChild(h('summary', null, 'Compare inputs and settings'));
    for (const [item, source] of [[subject, data], [baseline, c]]) {
      settings.appendChild(h('h4', null, item.name + ' · ' + (item.recipe || 'Control') + (item.argument ? ' · ' + item.argument : '')));
      for (const run of source.lineage) {
        settings.appendChild(h('p', 'mono', [run.reference, run.run.slice(0, 10), run.commit.slice(0, 10),
          run.settings_file, run.settings && JSON.stringify(run.settings)].filter(Boolean).join(' · ')));
      }
      if (source.truncated) settings.appendChild(h('p', 'note', 'Showing the first 64 runs.'));
    }
    box.appendChild(settings);
    const scroller = h('div', 'trace-scroll'), table = h('table');
    const header = h('tr');
    for (const name of ['Case and group', baseline.name, subject.name, 'Change', 'Outcome']) header.appendChild(h('th', null, name));
    table.appendChild(header);
    const difference = r => r.value == null || r.baseline == null ? null : r.value - r.baseline;
    const scale = Math.max(...data.rows.map(r => Math.abs(difference(r))).filter(Number.isFinite));
    for (const [i, row] of data.rows.entries()) {
      const tr = h('tr'), label = h('td'), delta = difference(row);
      const inspect = action(row.case, 'pair:' + i, () => choose(row));
      label.appendChild(inspect);
      if (groupLabel(row)) label.appendChild(h('div', 'small', groupLabel(row)));
      inspect.title = row.group;
      tr.appendChild(label);
      for (const [v, reason] of [[row.baseline, row.baseline_reason], [row.value, row.reason], [delta]]) {
        const cell = h('td', 'mono', Number.isFinite(v) ? text(v) : '—');
        cell.title = reason || (v == null ? 'Unpaired' : String(v));
        tr.appendChild(cell);
      }
      const sign = delta < 0 ? 'Lower' : 'Higher';
      const outcome = delta == null ? 'Unpaired' : delta === 0 ? 'Equal' : neutral ? sign :
        (delta < 0) === low ? 'Improved' : 'Regressed';
      const cell = h('td', outcome.toLowerCase(), outcome);
      if (scale && Number.isFinite(delta)) {
        const bar = h('span', 'delta-bar');
        bar.style.width = Math.abs(delta) / scale * 100 + '%';
        cell.appendChild(bar);
      }
      tr.appendChild(cell);
      table.appendChild(tr);
    }
    scroller.appendChild(table);
    box.appendChild(scroller);
    provenance(box, c, route, 'baseline');
    panel.appendChild(box);
    return {counts, changes};
  }
  function focus(target = document.querySelector('.case-inspection h3')) {
    if (!target) return;
    if (target.tagName !== 'BUTTON') target.tabIndex = -1;
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'center'});
  }
  // Charts can redraw while a researcher reads the source. Keep disclosures for
  // this inspection only, and restore keyboard focus only to the requested run.
  function restoreSources(panel, choice, data) {
    const runs = result => result?.lineage?.map(item => item.run);
    const key = JSON.stringify([data.selected, data.selected_group, runs(data), runs(data.comparison)]);
    const open = choice.disclosures?.key === key ? choice.disclosures.open : new Set();
    const sameCase = choice.case === data.selected && choice.case_group === data.selected_group;
    let target;
    for (const box of panel.querySelectorAll('.trace-source')) {
      const side = box.dataset.side || 'settings';
      if (sameCase && choice.source?.side === side) {
        const wanted = 'cases:' + side + ':run:' + choice.source.run;
        target = Array.from(box.querySelectorAll('button')).find(b => b.dataset.key === wanted);
        if (target) open.add(side);
      }
      box.open = open.has(side);
      box.addEventListener('toggle', () => {
        if (!box.isConnected) return;
        if (box.open) open.add(side);
        else {
          open.delete(side);
          if (choice.source?.side === side) delete choice.source;
        }
        choice.disclosures = {key, open};
      });
    }
    return target;
  }
  function section(view, subject, ui, act, fromObjective = false) {
    const panel = h('section', 'case-inspection'), head = h('div', 'filters');
    const choice = ui.inspection?.benchmark === view.name && ui.inspection.subject === subject.name ? ui.inspection : {};
    const metric = view.metrics.find(m => m.id === choice.metric) || view.metrics[0];
    const args = {benchmark: view.name, subject: subject.name, metric: metric.id,
      group: choice.group || '', offset: choice.offset || 0};
    const baseline = view.subjects.find(s => s.name === choice.baseline && s !== subject);
    if (baseline) args.baseline = baseline.name;
    const canRank = baseline && ['lower', 'higher'].includes(metric.better);
    const ranked = Boolean(canRank && choice.rank === 'regression');
    if (ranked) args.rank = 'regression';
    const statistic = choice.statistic || 'median';
    const objective = fromObjective ? choice.currentObjective : null;
    const key = objective ? 'subject:' + subject.name : subject.key;
    const actor = objective ? window.TuldokAuth?.identity() : null;
    let currentChoice = choice;
    const current = () => !objective || (ui.inspection === currentChoice && actor === window.TuldokAuth?.identity() &&
      window.LabActions?.may('inspect'));
    const active = () => current() && (!objective || panel.isConnected);
    const scope = () => ({...args, statistic, ...(objective && {currentObjective:objective})});
    const change = (offset, row, name = metric.id, group = args.group) => {
      if (active()) act.setUI('inspection', {...scope(), offset, case:row?.case, case_group:row?.group, metric:name, group});
    };
    if (choice.case != null) Object.assign(args, {case:choice.case, case_group:choice.case_group});
    const origin = ui.fromCase;
    const returning = origin?.returning && origin.inspection === choice && origin.key === key &&
      origin.producers?.subject ? origin : null;
    const scopeChanged = returning && (choice.metric !== args.metric || choice.baseline !== args.baseline ||
      choice.rank !== args.rank);
    const stillReturning = () => ui.fromCase === returning && ui.inspection === choice && window.LabActions?.may('inspect') &&
      returning.actor === window.TuldokAuth?.identity();
    const select = h('select');
    select.dataset.key = 'cases:metric'; select.setAttribute('aria-label', 'Case metric');
    for (const m of view.metrics) {
      const opt = h('option', null, m.title); opt.value = m.id; select.appendChild(opt);
    }
    select.value = metric.id;
    const restart = fields => {
      if (!active()) return;
      const next = {...scope(), offset:0, ...fields};
      delete next.case;
      delete next.case_group;
      if (next.rank !== 'regression') delete next.rank;
      act.setUI('inspection', next);
    };
    select.addEventListener('change', () => {
      if (ranked) restart({metric:select.value, rank:'value'});
      else change(0, choice.case == null ? null : {case:choice.case, group:choice.case_group}, select.value);
    });
    const compare = h('select');
    compare.dataset.key = 'cases:baseline';
    compare.setAttribute('aria-label', 'Compare cases against');
    compare.add(new Option('Compare cases against…', ''));
    for (const other of view.subjects) {
      if (other !== subject) compare.add(new Option(other.title + ' · ' + other.name, other.name));
    }
    compare.value = baseline?.name || '';
    compare.addEventListener('change', () => restart({baseline:compare.value, rank:'value'}));
    head.append(h('h3', null, 'Inspect cases · ' + subject.title), select);
    if (view.subjects.length > 1) head.appendChild(compare);
    if (canRank) {
      const rank = h('select');
      rank.dataset.key = 'cases:rank';
      rank.setAttribute('aria-label', 'Case order');
      rank.add(new Option('Score order', 'value'));
      rank.add(new Option('Worst change first', 'regression'));
      rank.value = ranked ? 'regression' : 'value';
      rank.addEventListener('change', () => restart({rank:rank.value}));
      head.appendChild(rank);
    }
    head.appendChild(h('strong', null, args.group || 'All groups'));
    if (args.group) head.appendChild(action('Show all groups', 'all', () => change(0, null, metric.id, '')));
    const pending = h('p', 'note', 'Reading…');
    panel.append(head, pending);
    const arrive = target => {
      if (panel.isConnected && ui.focusCase) {
        act.keepUI('focusCase', false);
        focus(target || head.querySelector('h3'));
      }
    };
    function pause(data) {
      const reason = scopeChanged ? 'The previous metric or baseline is no longer available here.'
        : 'Could not match the previous case to the same producing runs.';
      const message = h('p', 'note', reason + ' Current values are hidden until you choose to inspect them.');
      message.setAttribute('role', 'status');
      const reveal = action('Inspect current measurements', 'current-measurements', () => {
        if (!panel.isConnected || !stillReturning()) return;
        act.keepUI('fromCase', null);
        if (scopeChanged) {
          act.keepUI('focusCase', true);
          act.setUI('inspection', {...scope(), offset:0, case:undefined, case_group:undefined});
        } else {
          currentChoice = scope();
          act.keepUI('inspection', currentChoice);
          message.remove();
          reveal.remove();
          display(data, false);
          focus(panel.querySelector('.trace-detail h4') || head.querySelector('h3'));
        }
      });
      panel.append(message, reveal);
      arrive(reveal);
    }
    if (returning && !stillReturning()) return panel;
    if (scopeChanged) {
      pending.remove();
      pause();
    } else P.read('inspect_cases', args).then(data => {
      if (!current() || (returning && !stillReturning())) return;
      pending.remove();
      const row = data.rows.find(r => r.case === data.selected && r.group === data.selected_group);
      const actual = caseProducers(data, args.benchmark, row, baseline);
      if (returning && (data.selected !== args.case || data.selected_group !== args.case_group ||
          actual.subject !== returning.producers.subject ||
          ('baseline' in returning.producers && actual.baseline !== returning.producers.baseline) ||
          (returning.sourceSide && !openedCaseSource(data, returning.run, returning.sourceSide)))) {
        pause(data);
        return;
      }
      display(data);
    }).catch(error => {
      if (!current() || (returning && !stillReturning())) return;
      pending.remove();
      panel.appendChild(h('p', 'failure', error.message));
      arrive();
    });
    function display(data, restore = true) {
      if (!data.rows.length) {
        const {count, unavailable} = data.summary || {};
        const reported = Number.isSafeInteger(count) && Number.isSafeInteger(unavailable) ? count + unavailable : null;
        // A current summary can establish that the requested page is past its
        // recorded range. Recheck the first page, not a wider build.
        if (Number.isSafeInteger(args.offset) && args.offset > 0 && data.offset === args.offset &&
            data.group === args.group && data.total === 0 && Number.isSafeInteger(count) && count > 0 &&
            Number.isSafeInteger(unavailable) && unavailable >= 0 && Number.isSafeInteger(reported) &&
            args.offset >= reported) {
          panel.append(h('p', 'note', 'No measurements on this page.'), action('First page', 'first', () => change(0)));
          arrive();
          return;
        }
        if (data.reason) panel.appendChild(h('p', 'note', data.reason));
        const plan = action('Review committed rebuild', 'plan', () => act.go('train', 'plan:recover:benchmarks/' + view.name));
        panel.appendChild(plan);
        arrive();
        if (args.offset) panel.appendChild(action('First page', 'first', () => change(0)));
        return;
      }
      if (data.reason) panel.appendChild(h('p', 'note', data.reason));
      panel.appendChild(measurementSource(data, args, ui.openedCase?.studyCheck?.comparison));
      const summary = data.summary;
      const stats = [...new Set([statistic, 'min', 'p10', 'median', 'p90', 'max'])];
      panel.appendChild(h('p', 'small', statistic + ' ' + fmt(summary[statistic]) +
        (metric.units ? ' ' + metric.units : '') + ' · ' + summary.count + ' measured · ' +
        summary.unavailable + ' unavailable · ' + stats.slice(1).map(k => k + ' ' + fmt(summary[k])).join(' · ')));
      const grid = h('div', 'trace-grid'), list = h('div', 'trace-list'), body = h('div', 'trace-detail');
      const label = ranked ? 'Worst change first' : metric.better === 'higher' ? 'Lowest first' : 'Highest first';
      const end = data.offset + data.rows.length;
      list.appendChild(h('p', 'small', label + ' · ' + (1 + data.offset) + '–' + end + ' of ' + data.total));
      if (data.offset) list.appendChild(action('Previous', 'previous', () => change(Math.max(0, data.offset - 50))));
      if (end < data.total) list.appendChild(action('Next', 'next', () => change(end)));
      const matches = row => row.case === data.selected && row.group === data.selected_group;
      for (const [i, row] of data.rows.entries()) {
        const b = action('', 'row:' + i, () => change(data.offset, row));
        b.appendChild(h('span', null, caseLabel(row)));
        b.setAttribute('aria-pressed', String(matches(row)));
        const value = row.value == null ? 'Unavailable' : String(row.value);
        b.appendChild(h('span', 'mono', ranked ? changeLabel(row) : value));
        b.title = [row.group, row.reason || row.value].filter(v => v != null).join(' · ');
        list.appendChild(b);
      }
      const selected = data.rows.find(matches);
      if (selected) {
        body.appendChild(h('h4', null, caseLabel(selected) + ' · ' + (selected.reason || selected.value)));
        if (ranked) {
          const control = selected.baseline ?? selected.baseline_reason ?? 'Unavailable';
          body.appendChild(h('p', 'case-change', 'Baseline ' + baseline.name + ' · ' + control +
            ' · Change from baseline · ' + changeLabel(selected)));
        }
        criteria(body, data);
        const other = data.comparison;
        const paired = baseline && other && !other.reason;
        if (paired) traceChanges(body, data, subject.name, baseline.name, metric.id);
        trace(body, data, metric, paired ? subject.title : null);
        if (paired) {
          if (other.trace?.length) trace(body, other, metric, 'Baseline · ' + baseline.title);
          else body.appendChild(h('p', 'note', 'Baseline · ' + baseline.title + ' · ' +
            (other.trace_reason || 'No prediction available for this case.')));
        }
      }
      const route = (run, side) => {
        if (!active()) return;
        act.keepUI('fromCase', {run, key, actor: window.TuldokAuth?.identity(),
          producers: caseProducers(data, args.benchmark, selected, baseline),
          sourceSide: openedCaseSource(data, run, side) ? side : null,
          inspection: {...scope(), source: {run, side}, case: data.selected, case_group: data.selected_group}});
        act.go('train', 'run:' + run);
      };
      provenance(body, data, route);
      grid.append(list, body);
      panel.appendChild(grid);
      const pairs = comparison(panel, data, subject, baseline, metric, row => {
        if (!active()) return;
        act.keepUI('focusCase', true);
        change(data.offset, row);
      }, route);
      if (pairs) {
        const jump = action('View paired cases · ' + pairs.changes, 'pairs', () => focus(pairs.counts));
        head.appendChild(jump);
      }
      arrive(restoreSources(panel, restore ? choice : {}, data) || body.querySelector('h4'));
    }
    return panel;
  }
  function matching(view, current) {
    const panel = h('details', 'matching-cases');
    const form = h('form'), status = h('p', 'small'), output = h('div');
    status.setAttribute('role', 'status');
    panel.append(h('summary', null, 'Find a matching evaluation'),
      h('p', 'small', 'After reverting an edit, check up to 16 recent plans for the same inputs and fitted models. ' +
        'This reads saved outputs and leaves active results unchanged.'), form, status, output);
    let revision = 0;
    function clear() {
      revision++;
      button.disabled = false;
      status.textContent = '';
      output.replaceChildren();
    }
    function field(name, items, key) {
      const label = h('label', null, name), select = h('select');
      for (const item of items) {
        const id = item[key];
        const option = h('option', null, item.title && item.title !== id ? item.title + ' · ' + id : id);
        option.value = id;
        select.append(option);
      }
      select.addEventListener('change', clear);
      label.append(select);
      form.append(label);
      return select;
    }
    const subject = field('Subject', view.subjects, 'name'), metric = field('Metric', view.metrics, 'id');
    const button = h('button', 'btn sm', 'Check saved scores');
    button.type = 'submit';
    form.append(button);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      clear();
      const args = {benchmark: view.name, subject: subject.value, metric: metric.value};
      const actor = window.TuldokAuth.identity(), request = revision;
      const active = () => request === revision && current() && panel.isConnected &&
        actor === window.TuldokAuth.identity() && window.LabActions.may('inspect') &&
        args.subject === subject.value && args.metric === metric.value;
      button.disabled = true;
      status.textContent = 'Checking saved scores…';
      try {
        const result = await P.call('matching_cases', args);
        if (!active()) return;
        if (Object.keys(args).some(key => result[key] !== args[key]) || !fullRun(result.run) || !fullCommit(result.commit))
          throw Error('Could not confirm the selected evaluation.');
        const order = result.better === 'higher' ? 'Higher is better · lowest first' :
          result.better === 'lower' ? 'Lower is better · highest first' : 'Highest first';
        const link = h('a', null, 'Run ' + result.run);
        link.href = '#train/' + encodeURIComponent('run:' + result.run);
        const list = h('ol');
        for (const row of result.rows)
          list.append(h('li', null, [row.case, row.group, row.value ?? row.reason].filter(v => v !== '').join(' · ')));
        output.append(h('h4', null, result.subject + ' · ' + result.metric),
          h('p', null, 'Mean ' + (result.mean ?? 'unavailable') + ' · ' + result.count + ' measured · ' +
            result.unavailable + ' unavailable'), h('p', 'small', order + ' · up to five rows'), list, link,
          h('p', 'small', 'Commit ' + result.commit + ' · Plan ' + result.plan_id));
        status.textContent = (result.current ? 'Active result' : 'Earlier result · active scores unchanged') +
          ' · plans checked ' + result.checked;
      } catch (error) {
        if (active()) status.textContent = error.message || 'Could not verify the evaluation.';
      } finally {
        if (request === revision) button.disabled = false;
      }
    });
    return panel;
  }
  return {section, focus, checkedCase, matching};
})();
