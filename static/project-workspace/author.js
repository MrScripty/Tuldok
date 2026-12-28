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

  // A parsed response document has already rounded large integers. Parse the original
  // text and retain tokens that a round-trip through Number would change, including 1.0.
  function parseDefinition(text) {
    return JSON.parse(text, (key, value, context) => {
      if (typeof value !== 'number') return value;
      if (typeof context?.source !== 'string' || !JSON.rawJSON || !JSON.isRawJSON) {
        throw Error('Use a current browser with exact JSON number support to preserve definition settings.');
      }
      return context.source === JSON.stringify(value) ? value : JSON.rawJSON(context.source);
    });
  }
  const numberText = value => JSON.isRawJSON?.(value) ? value.rawJSON : String(value ?? '');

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
      // Controls can normalize line endings. Only user input should replace an existing value.
      values[name] ??= initial;
      input.value = values[name] ?? '';
      input.addEventListener(options ? 'change' : 'input', () => { values[name] = input.value; });
      wrapper.appendChild(input);
      if (hint) wrapper.appendChild(h('span', 'hint', hint));
      box.appendChild(wrapper);
      return input;
    };
  }

  function numeric(text, label) {
    const value = Number(text);
    if (!text.trim() || !Number.isFinite(value)) throw Error('Enter a number for ' + label + '.');
    // Keep the previous shorthand for decimal fractions such as .5.
    const token = text.trim().replace(/^\+/, '').replace(/^(-?)\./, (_, sign) => sign + '0.');
    if (JSON.stringify(value) === token) return value;
    // Preserve typed JSON numbers exactly, including large integer counts and limits.
    try { return JSON.rawJSON(token); }
    catch { throw Error('Enter a JSON number for ' + label + ', for example 0.5 or 1e-6.'); }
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

  function packagePins(text, device = 'cpu') {
    if (!text.trim()) throw Error('Declare the packages or enter stdlib for Python alone on CPU.');
    const packages = text.trim() === 'stdlib' ? [] : lines(text).map(line => {
      const pair = line.split('==').map(s => s.trim());
      if (pair.length !== 2 || !pair.every(Boolean)) throw Error('Pin each package with name==version.');
      return pair;
    });
    if (new Set(packages.map(([name]) => name)).size !== packages.length) throw Error('Use each package once.');
    if (device === 'cuda' && !packages.some(([name]) => name === 'torch' || name === 'jax')) {
      throw Error('Include torch==VERSION or jax==VERSION in the required packages for CUDA.');
    }
    return Object.fromEntries(packages);
  }

  function commandResources(runtime, seconds, disk) {
    if (!['cpu', 'cuda'].includes(runtime?.device)) throw Error('Choose a runtime and wait for its device to load.');
    const resources = {};
    if (runtime.device === 'cuda') {
      if (!runtime.packages?.torch && !runtime.packages?.jax) throw Error('Pin torch or jax in this CUDA runtime before using it.');
      resources.gpu = true;
      if (!seconds.trim()) seconds = '60';
    }
    if (seconds.trim()) {
      if (!/^[0-9]+$/.test(seconds.trim()) || !Number.isSafeInteger(Number(seconds)) || Number(seconds) < 1) {
        throw Error('Enter a positive whole number of seconds for the time limit.');
      }
      resources.wall_hours = Number(seconds) / 3600;
    }
    if (disk.trim()) {
      const bytes = Number(disk) * 1e9;
      if (!(bytes >= 1 && Number.isFinite(bytes))) throw Error('Enter a positive disk limit in GB of at least one byte.');
      resources.disk_gb = numeric(disk, 'the disk limit in GB');
    }
    return Object.keys(resources).length ? resources : null;
  }

  function runtimeFields(box, field, runtime, values) {
    const status = h('p', 'note');
    status.setAttribute('role', 'status');
    box.appendChild(status);
    const seconds = field('seconds', 'Time limit (seconds)', '', 'Applies to each command after launch.');
    field('disk', 'Run disk limit (GB)', '', 'Leave blank for the default of 50 GB.');
    let environments;
    const selected = () => environments?.find(e => e.reference === runtime.value);
    function showDevice() {
      const env = selected();
      seconds.placeholder = env?.device === 'cuda' ? '60' : '86400';
      status.textContent = !runtime.value ? 'Create a runtime before saving this command.'
        : !environments ? 'Reading runtime…'
        : !env ? 'Runtime unavailable. Reopen the form to refresh.'
        : env.device === 'cuda' ? 'CUDA · Reserves the shared GPU. Select CUDA in your script. The default time limit is 60 seconds.'
        : 'CPU · CUDA is hidden. The default time limit is 24 hours.';
    }
    runtime.addEventListener('change', showDevice);
    showDevice();
    P.read('environments').then(result => {
      environments = result.environments;
      showDevice();
    }, error => { status.textContent = 'Cannot read the runtime. ' + error.message; });
    return () => commandResources(selected(), values.seconds, values.disk);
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
      field('packages', 'Required packages', '', 'One name==version per line, including torch or jax for CUDA. Enter stdlib for Python alone on CPU.', null, 3);
      return () => ({ python: v.python.trim(), device: v.device, packages: packagePins(v.packages, v.device) });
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
      field('argument', 'Subject argument', '{recipe}', 'Use {recipe} for the output directory.', null, 2);
      field('metric', 'Metric ID', 'error');
      field('better', 'Direction', 'lower', '', [['lower', 'Lower is better'], ['higher', 'Higher is better']]);
      field('count', 'Number of cases');
      field('absolute', 'Absolute replay tolerance', '0');
      field('relative', 'Relative replay tolerance', '0');
      field('target', 'Target for every case (optional)', '', 'Inclusive limit in the chosen direction');
    }
    if (kind === 'step') box.appendChild(h('p', 'small', 'For a focused test, use a check script that exits with an error on failure and writes a report inside {output} on success. Plan this step from Overview.'));
    const resources = runtimeFields(box, field, pick('environment', 'Runtime'), v);
    field('dataset', 'Input dataset', '', 'Use {inputs.data} for its directory.', [['', 'No dataset'], ...referenceOptions(all, 'dataset')]);
    field('command', 'Command and arguments', '', 'One argument per line, starting with python or a program. Use {output} for the result directory.', null, 5);
    field('sources', 'Source paths', '', 'One file or directory per line, relative to the code root', null, 2);
    const role = kind === 'benchmark' ? 'results' : kind === 'recipe' ? 'weights' : 'file';
    field('output', 'Output path', '', 'Path inside {output} for ' + role);
    return () => {
      const command = lines(v.command);
      const run = { command, environment: v.environment, sources: lines(v.sources), outputs: { [role]: { path: v.output.trim(), role } } };
      const limits = resources();
      if (limits) run.resources = limits;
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
            const extra = raw.value.trim() ? parseDefinition(raw.value) : compose();
            if (!extra || Array.isArray(extra) || typeof extra !== 'object' || JSON.isRawJSON?.(extra)) {
              throw Error('Enter a JSON object.');
            }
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

  // A branch is an independent snapshot. Never carry evidence, findings or
  // prior publication claims across to a new question.
  function branchValues(parent) {
    const rules = parent.assessment || {};
    return {
      source: parent, title: parent.title + ' variant',
      count: numberText(parent.cases?.count), environment: parent.run.environment || '',
      command: commandText(parent.run.command), sources: (parent.run.sources || []).join('\n'),
      subjects: parent.subjects.map(s => ({...s, whenBlank: s.argument === undefined ? 'name' : 'empty'})),
      metrics: parent.metrics.map(m => {
        const tolerance = rules.tolerances?.[m.id];
        return {...m, absolute: numberText(tolerance?.absolute), relative: numberText(tolerance?.relative),
          observations: tolerance?.observations};
      }),
      objectives: (rules.objectives || []).map(o => ({
        ...o, direction: 'at_most' in o ? 'at_most' : 'at_least', limit: numberText(o.at_most ?? o.at_least)
      }))
    };
  }

  // A line-based editor cannot distinguish an embedded newline from an argument boundary.
  const multiline = command => command.some(arg => /[\r\n]/.test(arg));
  const commandText = command => multiline(command) ? pretty(command) : command.join('\n');

  function branchDocument(v, reference) {
    const {format, kind, summary, generation, generations} = v.source;
    const run = {...v.source.run};
    // Preserve literal spaces and empty arguments in an existing command.
    if (v.command !== commandText(run.command)) {
      run.command = multiline(run.command) ? JSON.parse(v.command) : v.command.split('\n');
      if (!Array.isArray(run.command) || run.command.some(arg => typeof arg !== 'string')) {
        throw Error('Enter a command as a JSON array of strings.');
      }
    }
    if (v.sources !== (run.sources || []).join('\n')) run.sources = lines(v.sources);
    if (v.environment) run.environment = v.environment;
    else delete run.environment;
    const cases = {...v.source.cases};
    if (v.count.trim()) cases.count = numeric(v.count, 'case count');
    else delete cases.count;
    const subjects = v.subjects.map(({name, title, recipe, argument, whenBlank}) => {
      const subject = {name: name.trim(), ...(title && {title}), ...(recipe && {recipe})};
      if (argument || whenBlank === 'empty') subject.argument = argument ?? '';
      return subject;
    });
    const tolerances = Object.create(null);
    const metrics = v.metrics.map(({id, title, units, better, absolute, relative, observations}) => {
      id = id.trim();
      if (absolute !== '' || relative !== '') {
        tolerances[id] = {absolute: numeric(absolute, id + ' absolute tolerance'),
          relative: numeric(relative, id + ' relative tolerance'), ...(observations && {observations})};
      }
      return {id, title, better, ...(units != null && {units})};
    });
    const objectives = v.objectives.map(({title, subject, metric, baseline, direction, limit}) => ({
      title, subject: subject.trim(), metric: metric.trim(), ...(baseline && {baseline: baseline.trim()}),
      [direction]: numeric(limit, title || 'target')
    }));
    const doc = {format, kind, title: v.title.trim(), description: 'Derived from ' + reference + '.\n' + v.question.trim(),
      summary, generation, generations, run, subjects, metrics};
    if (v.source.cases || Object.keys(cases).length) doc.cases = cases;
    if (objectives.length || Object.keys(tolerances).length) {
      doc.assessment = {...(objectives.length && {objectives}), ...(Object.keys(tolerances).length && {tolerances})};
    }
    return doc;
  }

  function repeatFields(box, name, rows, build) {
    const group = h('section', 'variant-list'), list = h('div');
    const add = h('button', 'btn sm', 'Add ' + name);
    group.append(list, add);
    box.appendChild(group);
    function render(focus) {
      list.replaceChildren();
      rows.forEach((row, i) => {
        const item = h('details', 'author-subject'), label = h('summary');
        const fields = h('div', 'form author-fields');
        build(fieldBuilder(fields, name + ':' + i, row));
        const title = () => { label.textContent = name[0].toUpperCase() + name.slice(1) + ' ' + (i + 1)
          + ' · ' + (row.name || row.id || row.title || 'New'); };
        title();
        fields.addEventListener('input', title);
        const remove = h('button', 'btn sm ghost', 'Remove ' + name + ' ' + (i + 1));
        remove.onclick = () => { rows.splice(i, 1); render(); add.focus(); };
        fields.appendChild(remove);
        item.append(label, fields);
        list.appendChild(item);
        if (row === focus) { item.open = true; fields.querySelector('input').focus(); }
      });
    }
    add.onclick = () => { const row = {}; rows.push(row); render(row); };
    render();
  }

  function derive(aside, reference, act, data, swapInto) {
    const key = 'derive:' + data.summary.project_id + ':' + reference;
    if (aside._for === key && aside._again !== 'control') return true;
    const turn = window.LabScreens.parts.turn(aside);
    const current = () => aside._for === key && aside._turn === turn;
    aside._for = key;
    aside.replaceChildren(h('p', 'note', 'Reading…'));
    Promise.all([P.read('definition', {reference}), P.read('definitions')]).then(([def, {definitions}]) => {
      if (!current()) return;
      const v = A.slot(key).text.variant ||= branchValues(parseDefinition(def.text));
      const ins = h('div', 'inspector editor'), heading = h('h2', null, 'Branch study');
      heading.tabIndex = -1;
      const box = h('div', 'form author-fields'), field = fieldBuilder(box, 'variant', v);
      ins.append(heading, h('p', 'note', 'From ' + reference + '. Keep creates a separate study. Charts and results stay with the original.'), box);
      field('name', 'New study ID', '', 'Use lowercase letters, numbers, dots, hyphens or underscores.');
      field('title', 'Study title');
      field('question', 'Question and prediction', '', 'Describe the change and your decision rule.', null, 4);
      field('count', 'Number of cases');
      const choices = (kind, empty) => [['', empty], ...referenceOptions(definitions, kind)];
      field('environment', 'Runtime', '', '', choices('environment', 'No runtime'));
      field('command', 'Command and arguments', '', multiline(v.source.run.command)
        ? 'An argument contains a line break. Edit the JSON array of strings to keep argument boundaries.'
        : 'One argument per line. Check any literal study ID and subject names expected by your evaluator.', null, 7);
      field('sources', 'Source paths', '', 'One relative file or directory per line. Include new code.', null, 4);
      const inherited = h('details', 'author-subject');
      const {command, sources, environment, ...fixed} = v.source.run;
      inherited.append(h('summary', null, 'Inherited inputs, settings and outputs'), h('pre', null, pretty(fixed)));
      box.append(inherited, h('h3', null, 'Subjects and controls'));
      repeatFields(box, 'subject', v.subjects, f => {
        f('name', 'Subject ID'); f('title', 'Display name');
        f('recipe', 'Recipe', '', '', choices('recipe', 'Control without a recipe'));
        const argument = f('argument', 'Subject argument', '', 'Use {recipe} for the recipe output directory. Line breaks are part of the argument.', null, 2);
        const fallback = f('whenBlank', 'When the argument is blank', 'name', '',
          [['name', 'Use the subject ID'], ['empty', 'Pass an empty string']]);
        const showFallback = () => { fallback.parentElement.hidden = argument.value !== ''; };
        argument.addEventListener('input', showFallback);
        showFallback();
      });
      box.append(h('h3', null, 'Metrics and reproduction'), h('p', 'note', 'Leave both tolerances empty for a descriptive metric.'));
      repeatFields(box, 'metric', v.metrics, f => {
        f('id', 'Metric ID'); f('title', 'Display name'); f('units', 'Units', null);
        f('better', 'Direction', 'lower', '', [['lower', 'Lower is better'], ['higher', 'Higher is better'], ['none', 'Neither']]);
        f('absolute', 'Absolute tolerance'); f('relative', 'Relative tolerance');
      });
      box.append(h('h3', null, 'Scientific targets'), h('p', 'note', 'Use the IDs above. Targets apply to each case, independently of replay agreement.'));
      repeatFields(box, 'objective', v.objectives, f => {
        f('title', 'Target title'); f('subject', 'Subject ID'); f('metric', 'Metric ID');
        f('baseline', 'Baseline subject ID (optional)');
        f('direction', 'Rule', 'at_most', '', [['at_most', 'At most'], ['at_least', 'At least']]);
        f('limit', 'Limit', '', 'With a baseline, enter a multiplier of its value.');
      });
      box.append(A.group(key, [{id: 'create', label: 'Keep new study', cls: 'btn primary', who: 'edit',
        op: 'set_definition', busy: 'Checking…', args: () => ({
          reference: 'benchmarks/' + v.name.trim(), text: pretty(branchDocument(v, reference)), create_only: true
        }), done: r => act.select('edit:' + r.reference)}]),
        h('p', 'note', 'Next, review all pending edits. Save writes them together. Commit the new study before running it.'));
      swapInto(aside, ins);
    }).catch(error => { if (current()) aside.replaceChildren(A.refusal(error)); });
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
    field('argument', 'Subject argument', pattern?.argument ?? '{recipe}', 'Check how the command accepts the trained product.', null, 2);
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
  // Keep the original text. In particular, never round-trip declaration numbers through the browser.
  function capturedScript(aside, act, data, swapInto) {
    const project = data.summary.project_id, key = 'capture:' + project;
    if (aside._for === key && aside._again !== 'control') return true;
    aside._for = key;
    const slot = A.slot(key);
    function show() {
      const box = h('div', 'inspector capture-script');
      const title = h('h2', null, slot.text.preview ? 'Review captured script' : 'Import captured script');
      title.tabIndex = -1;
      box.appendChild(title);
      if (slot.text.preview) {
        const preview = slot.text.preview, draft = JSON.parse(preview);
        const run = draft.definition.run, env = draft.environment_request;
        const details = h('dl', 'capture-details');
        function row(label, value) { details.append(h('dt', null, label), h('dd', null, value)); }
        row('Target', draft.target);
        row('Runtime', (env.device === 'cuda' ? 'CUDA' : 'CPU') + ' · Python ' + env.python + ' · ' + draft.environment);
        row('Wall limit', run.resources.wall_hours ? Math.round(run.resources.wall_hours * 3600) + ' s' : 'Project default (24 hours)');
        row('Command arguments', JSON.stringify(run.command));
        row('Sources', run.sources.join('\n'));
        row('Packages', Object.entries(env.packages).map(([k, v]) => k + '==' + v).join('\n') || 'Standard library only');
        row('Outputs', Object.entries(run.outputs).map(([name, spec]) => name + ' → ' + spec.path + ' (' + spec.role + ')').join('\n'));
        if (run.inputs) row('Inputs', Object.entries(run.inputs).map(([name, spec]) => name + ' ← ' + spec.from + ' / ' + spec.output).join('\n'));
        const raw = h('details'), summary = h('summary', null, 'Capture notes and original JSON');
        raw.append(summary, h('pre', null, draft.notes.join('\n\n')), h('pre', null, preview));
        box.append(details, raw, h('p', null, 'Check the source files and pins. Keep sends this declaration for validation. It stages unsaved edits without connecting Python or running code.'));
        box.appendChild(A.group(key, [
          {id: 'keep', label: 'Keep script', cls: 'btn primary', who: 'edit', op: 'draft_script',
            args: () => ({preview}), done: result => act.select('edit:' + result.target)},
          {id: 'change', label: 'Change capture', onClick: () => {
            slot.refusal = null; slot.text = {raw: preview}; show();
          }}
        ]));
        box.appendChild(h('p', 'note', 'Resolve other pending edits first. After keeping, save and commit the definitions and code, connect the runtime in Train and review a plan.'));
      } else {
        const form = h('div', 'form author-fields'), label = h('label', null, 'Choose a capture file');
        const file = h('input'); file.type = 'file'; file.accept = '.json,application/json'; file.dataset.key = 'capture:file';
        label.appendChild(file); form.appendChild(label);
        const input = fieldBuilder(form, 'capture', slot.text)('raw', 'Or paste the JSON', '', '', null, 8);
        input.className = 'code'; input.spellcheck = false; input.autocomplete = 'off';
        const error = h('p', 'failure'); error.setAttribute('role', 'alert');
        const review = h('button', 'btn primary', 'Review capture');
        review.type = 'button'; review.dataset.key = 'capture:review';
        const limit = 1024 * 1024;
        function load(text) {
          if (new TextEncoder().encode(text).length > limit) throw Error('Choose a capture up to 1 MiB.');
          let draft;
          try { draft = JSON.parse(text); } catch { throw Error('Use the JSON produced by tu capture.'); }
          const run = draft?.definition?.run, env = draft?.environment_request;
          const strings = list => Array.isArray(list) && list.every(item => typeof item === 'string');
          if (draft?.save_identity?.format !== 'tuldok_script_save_identity_v1' || !run?.resources ||
              !strings(run.command) || !strings(run.sources) || !strings(draft.notes) || !env?.packages ||
              !run.outputs || Object.values(run.outputs).some(spec => typeof spec?.path !== 'string') ||
              Object.values(run.inputs || {}).some(spec => typeof spec?.from !== 'string'))
            throw Error('Choose a complete saveable script preview from tu capture.');
          if (draft.save_identity.project !== project) throw Error('This capture belongs to another project. Capture again in this project.');
          if (run.local_inputs) throw Error('Reselect private files locally with tu script --from-preview and --pin-local-file.');
          const previous = slot.text;
          slot.text = {preview: text};
          try { show(); } catch {
            slot.text = previous;
            throw Error('Could not read the capture fields. Use the original JSON from tu capture.');
          }
        }
        review.addEventListener('click', () => {
          try { load(input.value); } catch (e) { error.textContent = e.message; }
        });
        file.addEventListener('change', async () => {
          const selected = file.files[0];
          if (!selected) return;
          if (selected.size > limit) { error.textContent = 'Choose a capture up to 1 MiB.'; return; }
          try {
            const bytes = await selected.arrayBuffer();
            if (file.isConnected && file.files[0] === selected) load(new TextDecoder('utf-8', {fatal: true}).decode(bytes));
          } catch (e) { error.textContent = e.message; }
        });
        box.append(h('p', null, 'Use tu capture in this project to collect a Python command, its sources and installed versions. Review happens in this tab before anything is sent.'),
          h('pre', null, 'tu capture --interpreter "$CPU" --seconds 60 --output cases=cases.csv project baseline -- python fit.py \'{output}\' > ../capture.json'),
          form, error, review);
      }
      swapInto(aside, box);
      title.focus({preventScroll: true});
    }
    show();
    return true;
  }

  function guide(definitions, act, state) {
    const active = definitions.filter(d => !d.removed);
    const has = kind => active.some(d => d.kind === kind);
    const panel = h('section', 'author-start'), intro = h('div');
    const scripts = has('step') && !has('recipe');
    const next = !active.length ? 'Start your first study' :
      active.some(d => d.unsaved) ? 'Save your changes before sharing' :
      scripts ? 'Review your script steps' :
      !has('dataset') ? 'Add data or connect a data preparation command' :
      !has('recipe') ? 'Connect a script and its runtime' :
      !has('benchmark') ? 'Define how to evaluate the model' : 'Run and review your study';
    intro.append(h('h3', null, next), h('p', 'small muted',
      !has('recipe') && !scripts ? 'Add files in your editor. Use Dataset to import records, Environment for dependencies, Step for tests and Recipe for training.'
        : 'Save and commit code and definitions. Plan one target to review its inputs, runtime and work before approving it.'));
    const add = h('button', 'btn primary', 'New definition');
    add.type = 'button'; add.dataset.key = 'new-definition';
    add.addEventListener('click', () => act.select('new'));
    const capture = h('button', 'btn', 'Import captured script');
    capture.type = 'button'; capture.dataset.key = 'import-capture';
    capture.addEventListener('click', () => act.select('capture'));
    panel.append(intro, add, capture);
    const targets = active.filter(d => ['step', 'dataset', 'recipe', 'benchmark'].includes(d.kind));
    if (targets.length && A.may('request')) {
      const row = h('div', 'study-plan form');
      const options = targets.map(d => [d.reference, d.title + ' · ' + d.reference + ' · ' + P.stateWord(d.state)[0]]);
      options.unshift(['', 'Choose a benchmark, dataset, recipe or step']);
      const target = fieldBuilder(row, 'study', state.ui)('target', 'Test or build one target', '', '', options);
      const plan = h('button', 'btn sm', 'Review plan');
      plan.type = 'button'; plan.dataset.key = 'study:plan';
      plan.disabled = !target.value;
      target.addEventListener('change', () => { plan.disabled = !target.value; });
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

  return { create, capturedScript, derive, packagePins, commandResources, parseDefinition, numberText, numeric, branchValues, branchDocument, addSubject, finding, guide };
})();
