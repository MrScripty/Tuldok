'use strict';
// Keep the chart's summary group separate from a measurement's full set of group keys.
window.LabCases = (() => {
  const { h, fmtSci: fmt } = window.LabCharts, P = window.TuldokProject;
  const text = value => typeof value === 'number' ? fmt(value) : value;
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
  function trace(body, data, metric) {
    if (!data.trace.length) return;
    const wrap = h('div', 'trace-scroll'), table = h('table');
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
  function provenance(body, data, act) {
    const box = h('details', 'trace-source');
    box.appendChild(h('summary', null, 'Code, settings and inputs · ' + data.lineage.length + ' runs'));
    for (const run of data.lineage) {
      const button = action(run.reference, 'run:' + run.run, () => act.go('train', 'run:' + run.run));
      const summary = [run.commit, run.environment, ...run.sources, run.settings_file,
        run.settings && JSON.stringify(run.settings), ...Object.entries(run.inputs).map(([key, id]) => key + ' ← ' + id)];
      box.append(button, h('p', 'mono', summary.filter(Boolean).join('\n')));
    }
    if (data.truncated) box.appendChild(h('p', 'note', 'Showing the first 64 runs. Follow the input IDs for earlier steps.'));
    body.appendChild(box);
  }
  function section(view, subject, ui, act) {
    const panel = h('section', 'case-inspection'), head = h('div', 'filters');
    const choice = ui.inspection?.benchmark === view.name && ui.inspection.subject === subject.name ? ui.inspection : {};
    const metric = view.metrics.find(m => m.id === choice.metric) || view.metrics[0];
    const args = {benchmark: view.name, subject: subject.name, metric: metric.id,
      group: choice.group || '', offset: choice.offset || 0};
    const statistic = choice.statistic || 'median';
    const change = (offset, row, name = metric.id, group = args.group) =>
      act.setUI('inspection', {...args, statistic, offset, case:row?.case, case_group:row?.group, metric:name, group});
    if (choice.case != null) Object.assign(args, {case:choice.case, case_group:choice.case_group});
    const select = h('select');
    select.dataset.key = 'cases:metric'; select.setAttribute('aria-label', 'Case metric');
    for (const m of view.metrics) {
      const opt = h('option', null, m.title); opt.value = m.id; select.appendChild(opt);
    }
    select.value = metric.id;
    select.addEventListener('change', () => change(0, null, select.value));
    head.append(h('h3', null, 'Inspect cases · ' + subject.title), select);
    head.appendChild(h('strong', null, args.group || 'All groups'));
    if (args.group) head.appendChild(action('Show all groups', 'all', () => change(0, null, metric.id, '')));
    const pending = h('p', 'note', 'Reading…');
    panel.append(head, pending);
    P.call('inspect_cases', args).then(data => {
      pending.remove();
      if (data.reason) panel.appendChild(h('p', 'note', data.reason));
      if (!data.rows.length) {
        const plan = action('Review committed rebuild', 'plan', () => act.go('train', 'plan:recover:benchmarks/' + view.name));
        panel.appendChild(plan);
        if (args.offset) panel.appendChild(action('First page', 'first', () => change(0)));
        return;
      }
      const summary = data.summary;
      const stats = [...new Set([statistic, 'min', 'p10', 'median', 'p90', 'max'])];
      panel.appendChild(h('p', 'small', statistic + ' ' + fmt(summary[statistic]) +
        (metric.units ? ' ' + metric.units : '') + ' · ' + summary.count + ' measured · ' +
        summary.unavailable + ' unavailable · ' + stats.slice(1).map(k => k + ' ' + fmt(summary[k])).join(' · ')));
      const grid = h('div', 'trace-grid'), list = h('div', 'trace-list'), body = h('div', 'trace-detail');
      const label = metric.better === 'higher' ? 'Lowest first' : 'Highest first';
      const end = data.offset + data.rows.length;
      list.appendChild(h('p', 'small', label + ' · ' + (1 + data.offset) + '–' + end + ' of ' + data.total));
      if (data.offset) list.appendChild(action('Previous', 'previous', () => change(Math.max(0, data.offset - 50))));
      if (end < data.total) list.appendChild(action('Next', 'next', () => change(end)));
      const matches = row => row.case === data.selected && row.group === data.selected_group;
      for (const [i, row] of data.rows.entries()) {
        const label = [row.case, row.group].filter(Boolean).join(' · ');
        const b = action(label, 'row:' + i, () => change(data.offset, row));
        b.setAttribute('aria-pressed', String(matches(row)));
        b.appendChild(h('span', 'mono', row.value == null ? 'Unavailable' : fmt(row.value)));
        b.title = [row.group, row.reason || row.value].filter(v => v != null).join(' · ');
        list.appendChild(b);
      }
      const selected = data.rows.find(matches);
      if (selected) {
        const detail = [selected.case, selected.group, selected.reason || fmt(selected.value)];
        body.appendChild(h('h4', null, detail.filter(Boolean).join(' · ')));
        criteria(body, data);
        trace(body, data, metric);
      }
      provenance(body, data, act);
      grid.append(list, body);
      panel.appendChild(grid);
    }).catch(error => { pending.remove(); panel.appendChild(h('p', 'failure', error.message)); });
    return panel;
  }
  return {section};
})();
