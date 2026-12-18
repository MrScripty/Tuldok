'use strict';
// Compose a new definition in page memory. The project service validates references,
// outputs and cycles and reserves the name under the same lock as ordinary edits.
window.LabAuthor = (() => {
  const P = window.TuldokProject, A = window.LabActions, h = window.LabCharts.h;
  const kinds = ['environment', 'dataset', 'annotation', 'model', 'recipe', 'step', 'benchmark', 'chart', 'sweep'];
  const pretty = value => JSON.stringify(value, null, 2) + '\n';
  const lines = value => value.split('\n').map(s => s.trim()).filter(Boolean);
  const referenceOptions = (all, kind) => all.filter(d => !d.removed && d.kind === kind)
    .map(d => [d.reference, d.title + ' · ' + d.reference]);

  function fieldBuilder(box, key, values) {
    return (name, label, initial = '', hint = '', options = null, rows = 0) => {
      const wrapper = h('label', null, label);
      const input = h(options ? 'select' : rows ? 'textarea' : 'input');
      input.dataset.key = key + ':' + name;
      if (options) {
        for (const [value, text] of options) {
          const option = h('option', null, text); option.value = value; input.appendChild(option);
        }
        if (!options.some(([v]) => v === values[name])) values[name] = options.find(([v]) => v === initial)?.[0] ?? options[0]?.[0] ?? '';
      } else if (rows) input.rows = rows;
      else input.type = 'text';
      input.value = values[name] ?? initial;
      values[name] = input.value;
      input.addEventListener(options ? 'change' : 'input', () => { values[name] = input.value; });
      wrapper.appendChild(input);
      if (hint) wrapper.appendChild(h('span', 'hint', hint));
      box.appendChild(wrapper);
      return input;
    };
  }

  function numeric(text, label) {
    if (!text.trim() || !Number.isFinite(Number(text))) throw Error('Enter a number for ' + label + '.');
    return Number(text);
  }

  function chartFields(box, field, benchmark, values) {
    const form = field('form', 'Chart', 'ranking', '', [['ranking', 'Ranking'], ['comparison', 'Comparison'],
      ['progression', 'Progression'], ['tradeoff', 'Tradeoff']]);
    const previous = {metric: values.metric, metric_x: values.metric_x};
    const y = field('metric', 'Metric', '', '', []);
    const x = field('metric_x', 'Horizontal metric', '', '', []);
    field('statistic', 'Report statistic', 'median', 'Use a title that also fits other statistics in Benchmarks.',
      ['mean', 'median', 'min', 'max', 'p10', 'p90'].map(s => [s, s]));
    const status = h('p', 'small muted');
    status.setAttribute('role', 'status');
    box.appendChild(status);
    const axes = () => { x.parentElement.hidden = form.value !== 'tradeoff'; };
    axes();
    form.addEventListener('change', axes);

    let request = 0;
    async function metrics() {
      const mine = ++request, reference = benchmark.value;
      for (const select of [x, y]) {
        select.disabled = true;
        select.replaceChildren();
      }
      status.textContent = reference ? 'Reading metrics…' : 'Create a benchmark before adding a chart.';
      if (!reference) return;
      try {
        const {document} = await P.read('definition', {reference});
        if (mine !== request || !box.contains(y)) return;
        for (const {id, title} of document.metrics) {
          for (const select of [x, y]) select.add(new Option(title && title !== id ? title + ' · ' + id : id, id));
        }
        if (!y.options.length) { status.textContent = 'Define a metric on this benchmark first.'; return; }
        if (mine === 1 && document.metrics.some(m => m.id === previous.metric)) y.value = previous.metric;
        x.value = (mine === 1 && document.metrics.find(m => m.id === previous.metric_x)?.id)
          || document.metrics.find(m => m.id !== y.value)?.id || y.value;
        x.disabled = y.disabled = false;
        status.textContent = '';
      } catch (error) {
        if (mine === request && box.contains(y)) status.textContent = 'Cannot read metrics. ' + error.message;
      }
    }
    benchmark.addEventListener('change', metrics);
    metrics();
    return () => {
      if (!y.value || y.disabled) throw Error(status.textContent || 'Choose a metric.');
      if (form.value === 'tradeoff' && x.value === y.value) throw Error('Choose two different metrics for a tradeoff.');
      return {benchmark: benchmark.value, form: form.value, metric: y.value, statistic: values.statistic,
        ...(form.value === 'tradeoff' ? {metric_x: x.value} : {})};
    };
  }

  // Each form yields a project document fragment. The same fragment can be opened
  // as editable JSON for additional inputs, outputs, arguments or research criteria.
  function fields(box, key, v, kind, all) {
    const field = fieldBuilder(box, key, v);
    const pick = (k, label) => {
      const options = referenceOptions(all, k);
      return field(k, label, '', options.length ? '' : 'Create the required ' + k + ' first.', options);
    };
    if (kind === 'environment') {
      field('python', 'Python version', '3.12', 'Major and minor version');
      field('device', 'Device', 'cpu', '', [['cpu', 'CPU'], ['cuda', 'CUDA']]);
      field('packages', 'Required packages', '', 'One name==version per line, including torch for CUDA', null, 3);
      return () => {
        const packages = lines(v.packages).map(line => {
          const pair = line.split('==').map(s => s.trim());
          if (pair.length !== 2 || !pair.every(Boolean)) throw Error('Pin each package with name==version.');
          return pair;
        });
        if (new Set(packages.map(([name]) => name)).size !== packages.length) throw Error('Use each package once.');
        return { python: v.python.trim(), device: v.device, packages: Object.fromEntries(packages) };
      };
    }
    if (kind === 'model') {
      field('entry', 'Implementation (optional)', '', 'Module or function name');
      return () => v.entry.trim() ? { entry: v.entry.trim() } : {};
    }
    if (kind === 'annotation') {
      pick('dataset', 'Dataset');
      field('task', 'Task', 'review', '', [['review', 'Review'], ['text', 'Free text'], ['class', 'Single class'], ['tags', 'Multiple tags']]);
      field('terms', 'Vocabulary for classes or tags', '', 'One label per line', null, 3);
      return () => ({ dataset: v.dataset, task: v.task, ...(['class', 'tags'].includes(v.task) ? { vocabulary: lines(v.terms) } : {}) });
    }
    if (kind === 'chart') return chartFields(box, field, pick('benchmark', 'Benchmark'), v);
    if (kind === 'sweep') {
      pick('recipe', 'Base recipe');
      field('path', 'Setting to vary');
      field('values', 'Grid of numeric values', '', 'One per line', null, 3);
      field('metric', 'Metric logged during training');
      field('better', 'Direction', 'lower', '', [['lower', 'Lower is better'], ['higher', 'Higher is better']]);
      return () => {
        const values = lines(v.values).map(s => numeric(s, 'a grid value'));
        return { recipe: v.recipe, parameters: [{ path: v.path.trim(), values }], strategy: { kind: 'grid' },
          objectives: [{ metric: v.metric.trim(), better: v.better }], budget: { trials: values.length } };
      };
    }
    if (kind === 'dataset') {
      const mode = field('mode', 'Prepare data', 'import', '', [
        ['import', 'Import files'], ['freeze', 'Keep accepted records from a review']]);
      const source = field('source', 'Directory of records', '', 'Relative to the code root. Commit the source so collaborators can reproduce the import.');
      const rights = field('rights', 'Permitted use of these records', '', '', null, 2);
      const lines = field('lines', 'Text records', 'file', '', [['file', 'One per file'], ['line', 'One per non-empty line']]);
      const dataset = pick('dataset', 'Original dataset'), task = pick('annotation', 'Annotation task on that dataset');
      const split = field('split', 'Split name', 'train', 'Save and commit annotations before building. Only accepted, current records enter this split.');
      function showMode() {
        for (const input of [source, rights, lines]) input.parentElement.hidden = v.mode !== 'import';
        for (const input of [dataset, task, split]) input.parentElement.hidden = v.mode !== 'freeze';
      }
      mode.addEventListener('change', showMode);
      showMode();
      return () => {
        if (v.mode === 'import') return {run: {step: 'import', settings: {source: v.source.trim(), rights: v.rights.trim(), lines: v.lines === 'line'}}};
        if (!v.dataset || !v.annotation) throw Error('Create a dataset and its annotation task first.');
        return {run: {step: 'freeze', inputs: {records: v.dataset}, annotations: [v.annotation],
          settings: {seed: 0, shares: {[v.split.trim()]: 1}}}};
      };
    }
    if (kind === 'recipe') {
      field('model', 'Model', '', '', [['', 'No separate model'], ...referenceOptions(all, 'model')]);
      field('settings', 'Numeric settings (optional)', '', 'One name=value per line. Pass {settings} in the command.', null, 3);
    }
    if (kind === 'benchmark') {
      pick('recipe', 'Recipe to evaluate');
      field('argument', 'Subject argument', '{recipe}', 'Use {recipe} for the output directory.');
      field('metric', 'Metric ID', 'error');
      field('better', 'Direction', 'lower', '', [['lower', 'Lower is better'], ['higher', 'Higher is better']]);
      field('count', 'Number of cases');
      field('absolute', 'Absolute replay tolerance', '0');
      field('relative', 'Relative replay tolerance', '0');
      field('target', 'Target for every case (optional)', '', 'Inclusive limit in the chosen direction');
    }
    if (kind === 'step') box.appendChild(h('p', 'small', 'For a focused test, use a check script that exits with an error on failure and writes a report inside {output} on success. Plan this step from Overview.'));
    pick('environment', 'Runtime');
    field('dataset', 'Input dataset', '', 'Use {inputs.data} for its directory.', [['', 'No dataset'], ...referenceOptions(all, 'dataset')]);
    field('command', 'Command and arguments', '', 'One argument per line, starting with python or a program. Use {output} for the result directory.', null, 5);
    field('sources', 'Source paths', '', 'One file or directory per line, relative to the code root', null, 2);
    const role = kind === 'benchmark' ? 'results' : kind === 'recipe' ? 'weights' : 'file';
    field('output', 'Output path', '', 'Path inside {output} for ' + role);
    return () => {
      const command = lines(v.command);
      const run = { command, environment: v.environment, sources: lines(v.sources), outputs: { [role]: { path: v.output.trim(), role } } };
      if (v.dataset) run.inputs = { data: v.dataset };
      if (kind === 'recipe') {
        const settings = lines(v.settings).map(item => {
          const [name, value, ...rest] = item.split('=').map(s => s.trim());
          if (!name || !value || rest.length) throw Error('Write one setting per line as name=value.');
          return [name, numeric(value, name)];
        });
        if (new Set(settings.map(([name]) => name)).size !== settings.length) throw Error('Use each setting once.');
        if (settings.length) run.settings = Object.fromEntries(settings);
        return v.model ? { model: v.model, run } : { run };
      }
      if (kind !== 'benchmark') return { run };
      const id = v.metric.trim(), subject = all.find(d => d.reference === v.recipe);
      if (!subject) throw Error('Create a recipe before evaluating it.');
      const assessment = { tolerances: { [id]: { absolute: numeric(v.absolute, 'absolute tolerance'), relative: numeric(v.relative, 'relative tolerance') } } };
      if (v.target.trim()) assessment.objectives = [{ title: 'Meet the ' + id + ' target on every case', metric: id,
        subject: v.recipe.slice(8), [v.better === 'lower' ? 'at_most' : 'at_least']: numeric(v.target, 'target') }];
      return { run, cases: { count: numeric(v.count, 'case count'), ...(v.dataset ? { dataset: v.dataset } : {}) },
        subjects: [{ name: v.recipe.slice(8), title: subject.title, recipe: v.recipe, argument: v.argument }],
        metrics: [{ id, title: id, better: v.better }], assessment };
    };
  }

  function create(aside, act, data, swapInto) {
    const key = 'new:' + data.summary.project_id;
    if (aside._for === key && aside._again !== 'control') return true;
    const turn = window.LabScreens.parts.turn(aside);
    const current = () => aside._for === key && aside._turn === turn;
    if (aside._for !== key) aside.replaceChildren(h('p', 'note', 'Reading…'));
    aside._for = key;
    P.read('definitions').then(({ definitions }) => {
      if (!current()) return;
      const state = A.slot(key), v = state.text;
      const ins = h('div', 'inspector editor'), title = h('h2', null, 'New definition'); title.tabIndex = -1;
      const common = h('div', 'form'), controls = h('div', 'form author-fields');
      const field = fieldBuilder(common, 'new', v), kind = field('kind', 'Type', 'environment', '',
        kinds.map(k => [k, k[0].toUpperCase() + k.slice(1)]));
      field('name', 'Name', '', 'Stable ID using lowercase letters, numbers, hyphens, dots or underscores');
      field('title', 'Title');
      field('description', 'Research question or notes (optional)', '', '', null, 3);
      ins.append(title, common, controls);
      const render = () => {
        controls.replaceChildren();
        const type = v.kind, values = v[type + 'Fields'] ||= {};
        const compose = fields(controls, 'new:' + type, values, type, definitions);
        const raw = h('textarea', 'code'); raw.rows = 13; raw.dataset.key = 'new:properties';
        const advanced = h('details', 'author-subject'), summary = h('summary', null, 'Advanced properties');
        raw.setAttribute('aria-label', 'Additional definition properties as JSON');
        raw.value = values.raw ?? ''; advanced.open = values.raw !== undefined;
        const generate = h('button', 'btn sm', 'Copy form fields to JSON'); generate.type = 'button';
        const warning = h('p', 'failure'); warning.setAttribute('role', 'alert');
        generate.addEventListener('click', () => {
          try { raw.value = values.raw = pretty(compose()); warning.textContent = ''; raw.focus(); }
          catch (e) { warning.textContent = e.message; }
        });
        raw.addEventListener('input', () => { values.raw = raw.value; });
        advanced.append(summary, h('p', 'small', 'JSON here replaces the type-specific fields above. Clear it to use the form.'),
          generate, warning, raw);
        controls.appendChild(advanced);
        controls.appendChild(A.group(key, [{ id: 'create', label: 'Keep new definition', cls: 'btn primary', who: 'edit',
          op: 'set_definition', busy: 'Checking…', args: () => {
            const extra = raw.value.trim() ? JSON.parse(raw.value) : compose();
            if (!extra || Array.isArray(extra) || typeof extra !== 'object') throw Error('Enter a JSON object.');
            const doc = { ...extra, format: 'tuldok_definition_v1', kind: type, title: v.title.trim() };
            if (v.description.trim()) doc.description = v.description.trim();
            return { reference: type + 's/' + v.name.trim(), text: pretty(doc), create_only: true };
          }, done: r => act.select('edit:' + r.reference) }]));
        controls.appendChild(h('p', 'note', 'Keep validates this definition. Save writes it to the project folder.'));
      };
      kind.addEventListener('change', render);
      render();
      swapInto(aside, ins);
    }, error => { if (current()) aside.replaceChildren(A.refusal(error)); });
    return true;
  }

  function addSubject(ref, doc, all, update) {
    const box = h('details', 'author-subject'), content = h('div', 'form author-fields');
    box.append(h('summary', null, 'Add a recipe to this benchmark'), content);
    const key = 'subject:' + ref, v = A.slot(key).text;
    const field = fieldBuilder(content, key, v);
    const recipe = field('recipe', 'Recipe', '', '', referenceOptions(all, 'recipe'));
    const nameField = field('name', 'Subject name', recipe.value.slice(8));
    const pattern = doc.subjects.find(s => s?.recipe && typeof s.argument === 'string');
    field('argument', 'Subject argument', pattern?.argument || '{recipe}', 'Check how the command accepts the trained product.');
    recipe.addEventListener('change', () => {
      v.name = recipe.value.slice(8);
      nameField.value = v.name;
    });
    content.appendChild(A.group(key, [{ id: 'add', label: 'Add subject', local: true, who: 'edit', run: () => {
      const source = all.find(d => d.reference === v.recipe), name = v.name.trim();
      if (!source || !name) throw Error('Choose a recipe and a subject name.');
      if (doc.subjects.some(s => s?.name === name)) throw Error('That subject name is already in use.');
      return { name, title: source.title, recipe: v.recipe, argument: v.argument };
    }, done: subject => update(d => d.subjects.push(subject)) }]));
    return box;
  }
  function finding(ref, doc, update) {
    const box = h('details', 'author-subject'), content = h('div', 'form author-fields');
    box.append(h('summary', null, 'Document findings'), content);
    const key = 'finding:' + ref, values = A.slot(key).text;
    fieldBuilder(content, key, values)('text', 'Research question and findings', doc.description || '',
      'Visible on the benchmark page. Include the study scope and the cases that changed your interpretation.', null, 6);
    content.appendChild(A.group(key, [{ id: 'apply', label: 'Update description', local: true, who: 'edit',
      run: () => values.text.trim(), done: text => update(d => { if (text) d.description = text; else delete d.description; }) }]));
    return box;
  }
  function guide(definitions, act, state) {
    const active = definitions.filter(d => !d.removed);
    const has = kind => active.some(d => d.kind === kind);
    const panel = h('section', 'author-start'), intro = h('div');
    const next = !active.length ? 'Start your first study' :
      active.some(d => d.unsaved) ? 'Save your changes before sharing' :
      !has('dataset') ? 'Add data or connect a data preparation command' :
      !has('recipe') ? 'Connect a script and its runtime' :
      !has('benchmark') ? 'Define how to evaluate the model' : 'Run and review your study';
    intro.append(h('h3', null, next), h('p', 'small muted',
      !has('recipe') ? 'Add files in your editor. Use Dataset to import records, Environment for dependencies, Step for tests and Recipe for training.'
        : 'Save and commit code and definitions. Plan one target to review its inputs, runtime and work before approving it.'));
    const add = h('button', 'btn primary', 'New definition');
    add.type = 'button'; add.dataset.key = 'new-definition';
    add.addEventListener('click', () => act.select('new'));
    panel.append(intro, add);
    const targets = active.filter(d => ['step', 'dataset', 'recipe', 'benchmark'].includes(d.kind));
    if (targets.length && A.may('request')) {
      const row = h('div', 'study-plan form');
      const options = targets.map(d => [d.reference, d.title + ' · ' + d.reference + ' · ' + P.stateWord(d.state)[0]]);
      fieldBuilder(row, 'study', state.ui)('target', 'Test or build one target', '', '', options);
      const plan = h('button', 'btn sm', 'Review plan');
      plan.type = 'button'; plan.dataset.key = 'study:plan';
      plan.addEventListener('click', () => act.go('train', 'plan:' + state.ui.target));
      row.appendChild(plan);
      panel.appendChild(row);
    }
    const links = h('nav', 'study-links');
    links.setAttribute('aria-label', 'Research workflow');
    for (const [kind, tab, label] of [['dataset','data','Inspect records'], ['annotation','annotate','Review records'],
        ['environment','train','Connect runtime'], ['recipe','map','Branch a recipe'], ['benchmark','benchmarks','Compare and publish']]) {
      if (has(kind)) {
        const link = h('a', null, label);
        link.href = '#' + tab;
        links.appendChild(link);
      }
    }
    if (links.childElementCount) panel.appendChild(links);
    return panel;
  }

  return { create, addSubject, finding, guide };
})();
