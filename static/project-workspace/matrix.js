// Review paired studies and stage new definitions. Keep numeric settings in the original text.
window.LabMatrix = (() => {
  const { h } = window.LabCharts;
  const number = x => String(Number(x.toPrecision(6)));
  const signed = x => (x > 0 ? '+' : '') + number(x);

  function inspectPair(item, report, arm, example, index, current) {
    // Earlier servers returned the case mean without exact measurement keys.
    if (!Array.isArray(example.groups)) return;
    const groupCount = example.group_count, groups = example.groups;
    if (groupCount > 1)
      item.append(h('p', 'small', 'Each seed averages ' + groupCount + ' groups. Inspect one measurement below.'));
    if (groups.length < groupCount)
      item.append(h('p', 'small', 'Available here · ' + groups.length + ' of ' + groupCount + ' groups.'));
    if (!groups.length) return;

    const choices = h('div', 'matrix-pair'), details = h('div');
    const seed = h('select'), group = h('select');
    for (const [i, value] of report.seeds.entries())
      seed.add(new Option('Seed ' + value + ' · ' + signed(example.paired_differences[i]), String(value)));
    if (Number.isInteger(example.worst_index)) seed.selectedIndex = example.worst_index;
    seed.setAttribute('aria-label', 'Seed for ' + arm + ' · ' + example.case);
    choices.append(seed);
    for (const key of groups) group.add(new Option(key || 'Ungrouped', key));
    if (groupCount > 1) {
      group.setAttribute('aria-label', 'Measurement group for ' + arm + ' · ' + example.case);
      choices.append(group);
    }
    choices.append(details);
    item.append(choices);
    function select() {
      pinnedPair(details, report, arm, example.case, Number(seed.value), group.value, index, current);
    }
    seed.addEventListener('change', select);
    group.addEventListener('change', select);
    select();
  }

  function pinnedPair(details, report, arm, caseId, value, group, index, current) {
    const pair = report.comparisons[arm].pairs[report.seeds.indexOf(value)];
    const valid = side => side?.fit?.seed === value && side.run && report.runs[side.subject] === side.run;
    details.replaceChildren();
    if (!valid(pair?.candidate) || !valid(pair?.baseline)) {
      details.append(h('p', 'failure', 'Check the matrix again to confirm the paired runs.'));
      return;
    }
    const selection = {benchmark: report.target.slice('benchmarks/'.length), metric: report.metric,
      subject: pair.candidate.subject, run: pair.candidate.run, case: caseId, case_group: group,
      baseline: pair.baseline.subject, baseline_run: pair.baseline.run};
    window.LabCases.checkedCase(details, 'Inspect pair', selection, 'matrix:' + arm + ':' + index, current);
    details.querySelector('button').setAttribute('aria-label',
      'Inspect pair for ' + arm + ' · ' + caseId + ' · seed ' + value + (group ? ' · ' + group : ''));
  }

  function groupLosses(cases, report, arm, check, current) {
    if (!check.mixed) return;
    const section = h('section', 'matrix-groups');
    section.append(h('h4', null, 'Groups moved in opposite directions'),
      h('p', null, check.mixed + ' of ' + check.repeated + ' case and seed pairs with multiple readings. ' +
        'Tied or better case means · ' + check.hidden),
      h('p', 'small', 'Largest group loss per pair, up to five pairs. Each case keeps its original weight.'));
    for (const [i, row] of check.examples.entries()) {
      const details = h('div');
      const group = row.group === null ? 'Group key too long to display' : row.group || 'Ungrouped';
      section.append(h('p', null, row.case + ' · seed ' + row.seed + ' · ' + group),
        h('strong', null, 'Change ' + signed(row.difference) + ' · mean across ' + row.readings +
          ' readings ' + signed(row.mean)), details);
      if (row.group !== null) pinnedPair(details, report, arm, row.case, row.seed, row.group, 'group-' + i, current);
    }
    cases.append(section);
  }

  function seedSensitivity(overview, check) {
    const means = check.omissions.map(row => row.remaining_mean);
    const effects = { reversal:'sign reverses', tie:'becomes a tie', break_tie:'breaks the tie' };
    const reversals = check.omissions.filter(row => row.effect === 'reversal');
    overview.append(h('p', null, 'Candidate scores by seed · ' + check.lower + ' lower · ' +
      check.tied + ' tied · ' + check.higher + ' higher'));
    if (reversals.length) overview.append(h('p', 'reason',
      'The mean difference changes sign when omitting seed ' + reversals.map(row => row.seed).join(' or ') + '.'));
    const details = h('details', 'matrix-seeds');
    details.append(h('summary', null, 'Omit one seed pair · ' + signed(Math.min(...means)) + ' to ' +
      signed(Math.max(...means))), h('p', 'small', 'Each row drops one pair from the mean. ' +
        'The range describes these fits only. The estimate and interval above keep every pair.'));
    for (const row of check.omissions) {
      const effect = effects[row.effect];
      details.append(h('p', null, 'Seed ' + row.seed + ' · difference ' + signed(row.difference) +
        ' · without this pair ' + signed(row.remaining_mean) + (effect ? ' · ' + effect : '')));
    }
    overview.append(details);
  }

  function caseList(cases, examples, report, arm, current) {
    const list = h('ol');
    for (const [index, example] of examples.entries()) {
      const item = h('li');
      item.append(h('strong', null, example.case + ' · mean ' + signed(example.difference)),
        h('div', 'small', 'By seed in order · ' + example.paired_differences.map(signed).join(', ')));
      const key = Number.isInteger(example.worst_index) ? 'mixed-' + index : index;
      inspectPair(item, report, arm, example, key, current);
      list.append(item);
    }
    if (list.childElementCount) cases.append(list);
  }

  function followup(overview, plan, metric) {
    const details = h('details', 'matrix-followup');
    details.append(h('summary', null, 'Plan a fresh comparison'));
    overview.append(details);
    if (plan.reason) {
      details.append(h('p', 'small', plan.reason));
      return;
    }
    const label = h('label', null, 'Target half width in ' + metric + ' units');
    const input = h('input'), output = h('div');
    input.type = 'number';
    input.min = '0';
    input.step = 'any';
    output.setAttribute('role', 'status');
    label.append(input);
    details.append(h('p', 'small', plan.assumptions), label, output);
    function update() {
      const target = input.valueAsNumber;
      output.replaceChildren();
      if (!(target > 0)) {
        output.append(h('p', 'small', 'Enter a positive margin on either side of the mean difference.'));
        return;
      }
      for (const [key, title] of [['half_width', 'Same spread'], ['cautious_half_width', 'Cautious']]) {
        const row = plan.grid.find(item => item[key] <= target);
        const last = plan.grid.at(-1);
        const result = row ? row.pairs + ' fresh pairs · ' + (2 * row.pairs) + ' fits · ' +
          row.training_flops + ' estimated training FLOPs · half width ' + number(row[key]) :
          'above target at the limit of ' + last.pairs + ' pairs · half width ' + number(last[key]);
        output.append(h('p', null, title + ' · ' + result));
      }
    }
    input.addEventListener('input', update);
    update();
  }

  function contrast(report, arm, comparison, current) {
    const control = report.control, changes = report.regressions[arm];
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
    if (comparison.seed_sensitivity) seedSensitivity(overview, comparison.seed_sensitivity);
    if (report.followup?.[arm]) followup(overview, report.followup[arm], report.metric);
    if (changes) {
      cases.append(h('h4', null, 'Worse on ' + changes.worse + ' of ' + changes.cases + ' cases on average'));
      const agreement = changes.seed_agreement;
      if (agreement) cases.append(h('p', null, 'Worse on every seed · ' + agreement.worse_every_seed),
        h('p', null, 'Better on some seeds and worse on others · ' + agreement.mixed));
      caseList(cases, changes.examples, report, arm, current);
      if (agreement?.hidden) {
        cases.append(h('h4', null, 'Regressions despite a tied or better mean · ' + agreement.hidden),
          h('p', 'small', 'Ranked by the largest regression on one seed. That seed is selected for inspection.'));
        caseList(cases, agreement.examples, report, arm, current);
      }
    }
    if (changes?.group_losses) groupLosses(cases, report, arm, changes.group_losses, current);
    return article;
  }

  function render(report, current) {
    const result = h('section');
    result.append(h('h3', null, (report.stage === 'final' ? 'Final evaluation' : 'Validation') +
      ' · ' + report.name), h('p', null, 'Seeds in order · ' + report.seeds.join(', ')),
      h('p', 'small', report.per_fit_flops + ' estimated FLOPs per fit · ' + report.training_flops + ' across the study'));
    for (const [arm, comparison] of Object.entries(report.comparisons))
      result.append(contrast(report, arm, comparison, current));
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

  async function readDesign(file) {
    if (!file || !file.size || file.size > 1048576)
      throw Error('Choose a nonempty matrix design up to 1 MiB.');
    return new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer());
  }

  function reviewDraft(output, draft, request, active, act) {
    const A = window.LabActions, final = draft.stage === 'final';
    const title = h('h4', null, draft.target);
    title.tabIndex = -1;
    const arms = final ? [draft.control, draft.finalist] : Object.keys(draft.plans);
    const count = arms.length * draft.seeds.length;
    output.append(title, h('p', 'matrix-difference', final
      ? count + ' final evaluations · reuse the selected fits'
      : count + ' fits · ' + draft.training_flops + ' estimated training FLOPs'),
      h('p', null, 'Metric ' + draft.metric + ' · Control ' + draft.control +
        (final ? ' · Candidate ' + draft.finalist : '') + ' · Seeds ' + draft.seeds.join(', ')),
      h('p', 'small', 'From ' + draft.recipe + ' and ' + draft.evaluator));
    if (!final) {
      const list = h('ul');
      for (const name of arms) {
        const { steps, training } = draft.plans[name];
        const row = h('li'), paths = draft.setting_paths[name];
        row.append(h('strong', null, name), ' · ' + steps + ' measured updates + ' + training.warmup_steps +
          ' warmup · ' + training.flops_per_step + ' FLOPs per update',
          h('div', 'small', paths.length ? 'Override ' + paths.join(', ') : 'Use template settings'));
        list.append(row);
      }
      output.append(list, h('p', null, draft.per_fit_flops + ' estimated FLOPs per fit, including warmup.'));
    }
    const files = h('details');
    files.append(h('summary', null, draft.definitions.length === 1 ? '1 new definition' :
      draft.definitions.length + ' new definitions'));
    for (const ref of draft.definitions) files.append(h('div', 'mono', ref));
    output.append(files);
    for (const warning of draft.warnings) output.append(h('p', 'small', warning));
    output.append(h('p', null, 'Keep adds unsaved edits. Review them on Overview, save and commit, then check the ' +
      'study plan before starting work. No jobs will run now.'));
    output.append(A.group('keep-matrix:' + draft.review, [{
      id: 'keep', who: 'edit', label: 'Keep as unsaved edits', cls: 'btn primary', busy: 'Rechecking…',
      run: () => {
        if (!active()) throw Error('Review the study again.');
        return window.TuldokProject.call('keep_matrix', { ...request, review: draft.review });
      },
      done: result => { if (active()) act.go('overview', 'edit:' + result.target); }
    }]));
    title.focus();
  }

  function prepare(parent, act, current, report, design) {
    const panel = h('details', 'matrix-review matrix-create');
    const summary = h('summary', null, report ? 'Choose a finalist' : 'Prepare a paired study');
    summary.dataset.key = report ? 'matrix:finalist' : 'matrix:prepare';
    const form = h('form'), label = h('label', null, report ? 'Candidate' : 'Matrix design');
    const input = h(report ? 'select' : 'input');
    if (report) {
      input.add(new Option('Select an arm', ''));
      for (const arm of Object.keys(report.comparisons)) input.add(new Option(arm, arm));
    } else {
      input.type = 'file';
      input.accept = '.json,application/json';
    }
    input.required = true;
    label.append(input);
    const button = h('button', 'btn primary', report ? 'Review final evaluation' : 'Review study');
    button.type = 'submit';
    form.append(label, button);
    const status = h('p', 'small'), output = h('section');
    status.setAttribute('role', 'status');
    panel.append(summary, h('p', 'small', report
      ? 'Save the validation results first. Use the checked runs and this design to test one candidate against the control.'
      : 'Compare variants at equal estimated compute. Send a matrix design JSON file up to 1 MiB to this project server. ' +
        'Review changes before keeping them. No jobs will run.'), form, status, output);
    parent.append(panel);
    let revision = 0;
    function clear() {
      revision++;
      button.disabled = false;
      status.textContent = '';
      output.replaceChildren();
    }
    const selection = () => report ? input.value : input.files[0];
    form.addEventListener('change', clear);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      clear();
      const actor = window.TuldokAuth.identity(), version = revision, picked = selection();
      const active = () => version === revision && panel.isConnected && current() &&
        actor === window.TuldokAuth.identity() && picked === selection();
      button.disabled = true;
      status.textContent = 'Checking definitions…';
      try {
        const args = report ? { design_text: design, finalist: picked } : { design_text: await readDesign(picked) };
        if (!active()) return;
        const draft = await window.TuldokProject.call('preview_matrix', args);
        if (!active()) return;
        if (draft.format !== 'tuldok_matrix_draft_v1' || draft.finalist !== (args.finalist || null))
          throw Error('Review the design again.');
        if (report && (Object.keys(report.runs).length !== Object.keys(draft.validation_runs).length ||
            Object.entries(report.runs).some(([name, run]) => draft.validation_runs[name] !== run)))
          throw Error('Validation runs changed. Check results again before choosing a finalist.');
        status.textContent = 'Ready for review.';
        reviewDraft(output, draft, args, active, act);
      } catch (error) {
        if (active()) status.textContent = 'Could not prepare this study. ' + error.message;
      } finally {
        if (active()) button.disabled = false;
      }
    });
  }

  function append(parent, view, current, act, list) {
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
      button.disabled = true;
      status.textContent = 'Checking paired runs…';
      try {
        const text = await readDesign(selected);
        if (!active()) return;
        const args = { benchmark: view.name, design_text: text };
        if (finalist) args.finalist = finalist;
        const report = await window.TuldokProject.call('matrix_report', args);
        if (!active()) return;
        if (report.format !== 'tuldok_matrix_panel_v1' || report.target !== 'benchmarks/' + view.name ||
            report.finalist !== (finalist || null))
          throw Error('The report belongs to another panel. Check the design and try again.');
        output.append(render(report, active));
        if (report.complete && report.has_final && window.LabActions.may('edit') &&
            !list.some(item => item.benchmark === report.name + '-final'))
          prepare(output, act, active, report, text);
        status.textContent = report.complete ? 'Paired results checked.' : 'Some comparisons lack intervals.';
      } catch (error) {
        if (active()) status.textContent = 'Could not verify this design. ' + error.message;
      } finally {
        if (active()) button.disabled = false;
      }
    });
  }
  return { append, prepare };
})();
