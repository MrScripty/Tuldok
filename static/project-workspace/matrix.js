// Recheck one existing multi-seed benchmark. Never parse numeric settings in JavaScript.
window.LabMatrix = (() => {
  const { h } = window.LabCharts;
  const number = x => String(Number(x.toPrecision(6)));
  const signed = x => (x > 0 ? '+' : '') + number(x);

  function contrast(arm, control, comparison, changes) {
    const { estimate, interval, axes, units, benchmark } = comparison;
    const article = h('article'), overview = h('div'), cases = h('div');
    article.append(overview, cases);
    overview.append(h('h4', null, arm + ' minus ' + control));
    const metric = benchmark.metric;
    const direction = ['lower', 'higher'].includes(metric.better) ? metric.better + ' is better' : 'direction unspecified';
    const label = metric.id + (metric.units ? ' (' + metric.units + ')' : '');
    if (estimate) {
      overview.append(h('p', 'matrix-difference', signed(estimate.difference) + ' ' + label),
        h('p', null, arm + ' ' + number(estimate.candidate) + ' · ' + control + ' ' +
          number(estimate.baseline) + ' · ' + direction));
    } else overview.append(h('p', null, 'No paired estimate for ' + label + '.'));
    const count = axes ? axes.fits + ' fit pairs × ' + axes.panel_units + ' ' + axes.panel_unit + 's' : units + ' fit pairs';
    if (interval) {
      const method = { paired_t: 'paired t', paired_unit_percentile: 'paired bootstrap',
        paired_crossed_percentile: 'crossed bootstrap' }[interval.method] || interval.method;
      overview.append(h('p', null, count + ' · ' + number(100 * interval.level) + '% ' + method + ' interval [' +
        number(interval.low) + ', ' + number(interval.high) + ']'));
      if (interval.low <= 0 && interval.high >= 0)
        overview.append(h('p', 'small', 'The interval includes zero. The data leave the direction uncertain.'));
    } else overview.append(h('p', null, count + ' · ' + comparison.status + ' · no interval'));
    for (const issue of [...comparison.issues, ...comparison.warnings]) overview.append(h('p', 'small', issue));
    if (changes) {
      const list = h('ol');
      cases.append(h('h4', null, 'Worse on ' + changes.worse + ' of ' + changes.cases + ' cases.'));
      for (const example of changes.examples) {
        const item = h('li');
        item.append(h('strong', null, example.case + ' · ' + signed(example.difference)),
          h('div', 'small', 'By seed in order · ' + example.paired_differences.map(signed).join(', ')));
        list.append(item);
      }
      if (list.childElementCount) cases.append(list);
    }
    return article;
  }

  function render(report) {
    const result = h('section');
    result.append(h('h3', null, (report.stage === 'final' ? 'Final evaluation' : 'Validation') +
      ' · ' + report.name), h('p', null, 'Seeds in order · ' + report.seeds.join(', ')),
      h('p', 'small', report.per_fit_flops + ' estimated FLOPs per fit · ' + report.training_flops + ' across the study'));
    for (const [arm, comparison] of Object.entries(report.comparisons))
      result.append(contrast(arm, report.control, comparison, report.regressions[arm]));
    const limits = h('div', 'matrix-limits');
    limits.append(h('h4', null, 'Interpreting these results'));
    for (const warning of report.warnings) limits.append(h('p', 'small', warning));
    result.append(limits);
    const sources = h('details');
    sources.append(h('summary', null, 'Verified design and evaluation runs'), h('p', 'small', report.matrix));
    for (const [subject, id] of Object.entries(report.runs)) sources.append(h('p', 'small', subject + ' · ' + id));
    result.append(sources);
    return result;
  }

  function append(parent, view, current) {
    const match = /^([a-z][a-z0-9_-]{0,31})-(validation|final)$/.exec(view.name);
    if (!match || view.subjects.length < 4) return;
    const prefix = match[1] + '-';
    const arms = new Set();
    for (const subject of view.subjects) {
      if (!subject.name.startsWith(prefix) || !/-s\d+$/.test(subject.name)) return;
      arms.add(subject.name.slice(prefix.length).replace(/-s\d+$/, ''));
    }
    const panel = h('details', 'matrix-review');
    const summary = h('summary', null, 'Compare paired seeds');
    summary.dataset.key = 'matrix:' + view.name;
    panel.append(summary, h('p', 'small', 'Send the original design JSON to this project server to recheck the ' +
      match[2] + ' results. Up to 1 MiB. This uses the declared metric and all paired subjects. No jobs will run.'));
    const form = h('form'), label = h('label', null, 'Matrix design'), file = h('input');
    file.type = 'file';
    file.accept = '.json,application/json';
    file.required = true;
    label.append(file);
    form.append(label);
    const choice = h('select');
    if (match[2] === 'final') {
      const finalist = h('label', null, 'Saved finalist');
      choice.required = true;
      choice.add(new Option('Select an arm', ''));
      for (const arm of arms) choice.add(new Option(arm, arm));
      finalist.append(choice);
      form.append(finalist);
    }
    const button = h('button', 'btn primary', 'Check results');
    button.type = 'submit';
    form.append(button);
    const status = h('p', 'small'), output = h('div');
    status.setAttribute('role', 'status');
    panel.append(form, status, output);
    parent.append(panel);

    let revision = 0;
    function clear() {
      revision++;
      button.disabled = false;
      status.textContent = '';
      output.replaceChildren();
    }
    form.addEventListener('change', clear);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      clear();
      const selected = file.files[0], finalist = choice.value;
      const actor = window.TuldokAuth.identity(), request = revision;
      function active() {
        if (request !== revision || !panel.isConnected) return false;
        if (current() && actor === window.TuldokAuth.identity() &&
            file.files[0] === selected && choice.value === finalist) return true;
        clear();
        return false;
      }
      if (!selected || selected.size > 1048576 || !selected.size) {
        status.textContent = 'Choose a nonempty matrix design up to 1 MiB.';
        return;
      }
      button.disabled = true;
      status.textContent = 'Checking paired runs…';
      try {
        const bytes = await selected.arrayBuffer();
        if (!active()) return;
        const args = { benchmark: view.name, design_text: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
        if (finalist) args.finalist = finalist;
        const report = await window.TuldokProject.call('matrix_report', args);
        if (!active()) return;
        if (report.format !== 'tuldok_matrix_panel_v1' || report.target !== 'benchmarks/' + view.name ||
            report.finalist !== (finalist || null))
          throw Error('The report belongs to another panel. Check the design and try again.');
        output.append(render(report));
        status.textContent = report.complete ? 'Paired results checked.' : 'Some comparisons lack intervals.';
      } catch (error) {
        if (active()) status.textContent = 'Could not verify this design. ' + error.message;
      } finally {
        if (active()) button.disabled = false;
      }
    });
  }
  return { append };
})();
