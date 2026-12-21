'use strict';
// Render only the server's bounded Git projection. All project-authored text is inert.
window.TuldokDecisionProposal = (() => {
  const NAME = /^[a-z0-9][a-z0-9._-]{0,79}$/;
  const isRevision = value => (value.length === 40 || value.length === 64) && !/[^a-f0-9]/.test(value);
  const STATES = { checked: 'Checked', refused: 'Refused', unavailable: 'Unavailable', partial: 'Partially checked', 'not-checked': 'Not checked' };
  const FILES = { unchanged: 'Unchanged', changed: 'Changed', missing: 'Missing', unavailable: 'Unavailable', refused: 'Refused' };
  const KINDS = { rule: 'Decision rule', evidence: 'Supporting evidence', input: 'Selected input', target: 'Proposed target definition', 'comparison-report': 'Retained comparison report' };
  const REASONS = { 'unknown-commit': 'This checkout lacks the requested Git history.',
    'project-mismatch': 'The revision belongs to a different project.', 'missing-proposal': 'The selected committed note could not be found.',
    'comparison-report-not-checked': 'The retained comparison report could not be rechecked.',
    'selected-files-changed': 'Selected files changed.',
    'original-not-checked': 'The original selection could not be rechecked.',
    'comparison-not-checked': 'The separate file check was incomplete.',
    'invalid-note-path': 'Use the short name of a committed proposal, without its extension.' };
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = String(text);
    if (cls) node.className = cls;
    return node;
  }
  function labeled(label, text, cls) {
    const node = el('p', null, cls);
    node.append(el('strong', label + ': '), document.createTextNode(text || 'Not available'));
    return node;
  }
  function stateText(state) { return STATES[state] || 'Unavailable'; }
  function isHistoricalCountContext(coverage) {
    return coverage?.scope === 'reported-ungrouped-row-counts' &&
      coverage.declaration_basis === 'comparison-revision' && typeof coverage.metric === 'string';
  }
  function renderHistoricalCounts(coverage) {
    if (!isHistoricalCountContext(coverage)) return null;
    const number = value => Number.isSafeInteger(value) && value >= 0 ? String(value) : 'unknown';
    const section = el('section');
    section.append(el('h5', 'Historical observation counts'), labeled('Metric', coverage.metric));
    const rows = el('ul', null, 'proposal-files');
    const states = {
      'count-matches': 'Reported count matches the declaration.',
      'count-differs': 'Reported count differs from the declaration.',
      unknown: 'Reported count could not be compared with a declaration.'
    };
    const basis = {
      'assessment.tolerances.observations': 'metric-specific observation declaration',
      'cases.count': 'benchmark case count',
    };
    for (const [role, label] of [['baseline', 'Baseline'], ['candidate', 'Candidate']]) {
      const row = coverage[role], item = el('li');
      const source = Object.hasOwn(basis, row?.declaration) ? ' (' + basis[row.declaration] + ')' : '';
      const difference = row?.reported_minus_expected_observations, unavailable = row?.reported_unavailable_observations;
      let accounting = Object.hasOwn(states, row?.state) ? states[row.state] : states.unknown;
      if (row?.state === 'count-differs' && Number.isSafeInteger(difference) && difference !== 0) {
        accounting = difference < 0 ? Math.abs(difference) + ' of the expected observations unaccounted for in this summary.' :
          difference + ' more observations reported than declared in this summary.';
      } else if (row?.state === 'count-matches' && Number.isSafeInteger(unavailable) && unavailable > 0 &&
          ['some-reported-unavailable', 'none-reported-measured'].includes(row.measurement_availability)) {
        accounting = 'The reported total matches the declaration, but ' + unavailable +
          (unavailable === 1 ? ' observation was' : ' observations were') + ' reported unavailable, not measured.';
      }
      item.append(labeled(label, number(row?.measured_observations) + ' measured; ' +
        number(unavailable) + ' reported unavailable.'),
      labeled('Declared expected observations', number(row?.declared_expected_observations) + source),
      el('p', accounting, 'note'));
      if (row?.measured_observations === 0 && row.measurement_availability === 'none-reported-measured')
        item.append(el('p', 'No measured observations were reported.', 'note'));
      rows.append(item);
    }
    section.append(rows, el('p', 'Counts at the historical comparison revision only. Matching a count does not validate the result. Sampling unit, case identities, fit scope, and independence were not checked.', 'note'));
    return section;
  }
  function renderEndpointAlignment(alignment) {
    if (alignment?.scope !== 'literal-metric-id-and-units') return null;
    const values = { matches:'Matches', differs:'Differs', unknown:'Unknown' };
    const label = state => Object.hasOwn(values, state) ? values[state] : values.unknown;
    const messages = {
      matches:'The literal metric ID and units match the rule.',
      differs:'The linked report differs from the proposed rule’s metric ID or units.',
      unknown:'The literal metric ID and units could not all be compared.'
    };
    const section = el('section');
    section.append(el('h5', 'Declared endpoint check'),
      el('p', Object.hasOwn(messages, alignment.state) ? messages[alignment.state] : messages.unknown),
      labeled('Metric ID', label(alignment.metric)), labeled('Baseline units', label(alignment.baseline_units)),
      labeled('Candidate units', label(alignment.candidate_units)),
      el('p', 'Checks literal labels only, not scientific relevance, fit, or whether work should run.', 'note'));
    return section;
  }
  function missingHistoricalRevision(report) {
    return report?.state === 'unavailable' && report.reason === 'unknown-commit' &&
      report.next_action === 'use-authorized-checkout-containing-revision' &&
      typeof report.attempted_revision === 'string' && isRevision(report.attempted_revision)
      ? report.attempted_revision : null;
  }
  function renderLinkedReport(value) {
    const pin = value.proposal.comparison_report;
    if (!pin) return el('p', 'No historical comparison report is linked. The selected-file check is not a measurement.', 'note');
    const report = value.original?.comparison_report;
    const linked = el('section'); linked.append(el('h4', 'Linked historical comparison'),
      labeled('Committed report', pin.path, 'decision-reference'));
    if (report?.state === 'checked') {
      const coverage = report.coverage;
      const aggregateOnly = isHistoricalCountContext(coverage) &&
        coverage.case_identity_coverage === 'not-checked' && coverage.fit_scope === 'not-checked';
      const boundary = aggregateOnly ?
        'Rechecked the archived aggregate rows against Git. This does not establish that both settings scored the same cases or that the evaluation was held out.' :
        'Rechecked against its own historical Git evidence.';
      linked.append(el('p', boundary + ' This does not verify a current result or a scientific conclusion.'),
        labeled('Historical evidence revision', report.revision, 'decision-reference'));
      const counts = renderHistoricalCounts(coverage);
      if (counts) {
        const ruleCheck = value.original.rule_check, rule = value.proposal.rule, target = value.proposal.target?.reference;
        if (value.original.state === 'checked' && ruleCheck?.format === 'tuldok_next_test_check_v1' &&
            ruleCheck.state === 'declared' && rule?.scope === 'project' && typeof rule.path === 'string' && rule.path.trim() &&
            typeof target === 'string' && target.startsWith('steps/') && target.length > 'steps/'.length) {
          counts.append(el('p', 'This check does not evaluate the authored rule’s ranges or its conditions for an inconclusive result. ' +
            'Review the pinned rule before interpreting this historical check.', 'note'));
        }
        linked.append(counts);
      }
      const endpoint = renderEndpointAlignment(report.rule_endpoint_alignment);
      if (endpoint) linked.append(endpoint);
    } else {
      const reasons = { 'unknown-commit': 'This checkout lacks the report’s historical Git revision.',
        stale: 'The report differs from its committed evidence.',
        'comparison-project-mismatch': 'The report selects evidence from a different project.',
        'comparison-provenance-mismatch': 'The report’s manifest citation does not match its committed evidence.',
        'invalid-comparison-report': 'The linked file is not a usable saved comparison.' };
      const explanation = report?.state === 'refused' && report.reason === 'not-found'
        ? 'Some selected comparison evidence could not be found at the report’s recorded Git revision. ' +
          'Check its benchmark, subject, and metric selections against the committed evidence.'
        : reasons[report?.reason] || 'The historical report could not be rechecked. This is separate from checking the selected file identities.';
      linked.append(labeled('Report check', report ? stateText(report.state) : 'Not checked'),
        el('p', explanation, 'note'));
      const revision = missingHistoricalRevision(report);
      if (revision) linked.append(labeled('Missing historical revision', revision, 'decision-reference'),
        el('p', 'Use an authorized checkout containing this Git revision, then recheck the linked report.', 'note'));
      if (value.prepared_target?.reason === 'comparison-report-not-checked')
        linked.append(el('p', 'A plan cannot be previewed from this proposal until its linked report can be rechecked.', 'note'));
    }
    return linked;
  }
  function shareableProjectPath(value) {
    // The checked response already carries this Git-relative selector, never a local path.
    if (value === '.') return true;
    return typeof value === 'string' && value.length <= 1024 && [...value].length <= 512 &&
      !/^[a-z]:/i.test(value) && !/[\\\p{C}\p{Z}]/u.test(value.replaceAll(' ', '')) &&
      value.split('/').every(part => part !== '' && part !== '.' && part !== '..');
  }
  function handoffReference({ proposal, proposal_source: source, original, comparison }) {
    const path = source?.path, revision = source?.revision, blob = source?.blob, digest = source?.sha256;
    if (original?.state !== 'checked' || typeof path !== 'string' || !path.startsWith('notes/') ||
        !path.endsWith('.json') || typeof revision !== 'string' || !isRevision(revision) ||
        typeof blob !== 'string' || blob.length !== revision.length || !isRevision(blob) ||
        typeof digest !== 'string' || digest.length !== 64 || !isRevision(digest)) return null;
    const note = path.slice(6);
    const name = note.slice(0, -5);
    if (!NAME.test(name) || name !== name.trim()) return null;
    const compared = comparison?.revision;
    const distinctCheck = comparison?.state === 'checked' && typeof compared === 'string' &&
      compared.length === revision.length && compared !== revision && isRevision(compared);
    const text = ['Proposal name: ' + name, 'Proposal note (relative to notes/): ' + note,
      'Proposal revision: ' + revision];
    const projectPath = proposal?.project?.path;
    if (projectPath !== undefined) {
      if (!shareableProjectPath(projectPath)) return null;
      text.unshift('Project path in Git: ' + projectPath);
    }
    if (distinctCheck) text.push('Compared revision: ' + compared);
    const details = el('details', null, 'proposal-handoff');
    details.append(el('summary', 'Share pinned proposal'),
      el('p', 'Share this reference with someone who already has access to the same Git project. It is for review only, not approval or authorization to run.', 'note'));
    const label = el('label', 'Pinned proposal reference');
    const field = el('textarea');
    field.rows = text.length;
    field.readOnly = true;
    field.value = text.join('\n');
    label.append(field); details.append(label);
    return details;
  }
  function render(value) {
    const box = el('div', null, 'decision-result');
    if (value?.format !== 'tuldok_decision_proposal_check_v1' || value.scientific_verification !== false || !value.proposal) {
      box.append(el('p', 'Proposal unavailable: this response cannot be displayed.', 'failure'));
      return box;
    }
    const { proposal, proposal_source: source, original, comparison } = value;
    box.append(el('p', 'This is a committed proposal, not scientific verification or approval.', 'decision-scope'));
    const plan = el('section'); plan.append(el('h3', 'Original plan'),
      labeled('Question', proposal.question), labeled('Proposal revision', source?.revision, 'decision-reference'),
      labeled('Proposal note', source?.path, 'decision-reference'), labeled('Basis revision', proposal.basis_revision, 'decision-reference'),
      labeled('Original selected-file check', stateText(original?.state)));
    if (original?.reason) plan.append(labeled('Reason', REASONS[original.reason] || original.reason));
    if (proposal.target?.reference) plan.append(labeled('Proposed target', proposal.target.reference, 'decision-reference'));
    const linked = renderLinkedReport(value);
    if (linked) plan.append(linked);
    const change = el('section'); change.append(el('h3', 'Selected changes'),
      labeled('Status', stateText(comparison?.state)), labeled('Compared revision', comparison?.revision, 'decision-reference'));
    if (comparison?.reason) change.append(labeled('Reason', REASONS[comparison.reason] || comparison.reason));
    const files = Array.isArray(comparison?.files) ? comparison.files : [];
    if (files.length) {
      const list = el('ul', null, 'proposal-files');
      for (const file of files) {
        const path = typeof file.path === 'string' && (file.scope === 'project' || file.scope === 'code')
          ? file.scope + ': ' + file.path : file.path;
        const row = el('li'); row.append(labeled(file.kind === 'comparison-report' ? 'Linked comparison file' : KINDS[file.kind] || 'Selected file',
          path, 'decision-reference'),
          labeled('File check', FILES[file.state] || 'Unavailable'));
        if (file.reason) {
          const explanation = file.scope === 'code' && file.state === 'refused' && file.reason === 'external-source-not-listed'
            ? 'This external code file is not individually listed at the compared revision. Check the committed source selection.'
            : REASONS[file.reason] || file.reason;
          row.append(labeled('Reason', explanation));
        }
        list.append(row);
      }
      change.append(list);
    } else change.append(el('p', 'No compared file results are shown. This does not mean that nothing changed.', 'note'));
    const grid = el('div', null, 'decision-grid'); grid.append(plan, change); box.append(grid);
    const authored = el('section'); authored.append(el('h3', 'Author’s reasoning and proposed test'),
      labeled('Rationale', proposal.rationale, 'decision-authored'), labeled('Proposed test', proposal.next_test, 'decision-authored'),
      el('p', 'Author supplied. Not approved or launched by this view.', 'note'));
    box.append(authored);
    const handoff = handoffReference(value);
    if (handoff) box.append(handoff);
    const details = el('details'); details.append(el('summary', 'Exact Git citations and limits'),
      el('p', value.notice || 'Only selected committed files were considered.'),
      el('pre', JSON.stringify(value, (key, item) => {
        if (key !== 'comparison_report' || item !== original?.comparison_report || !item ||
            missingHistoricalRevision(item)) return item;
        // Diagnostics must not turn malformed recovery hints into visible paths.
        const { attempted_revision, next_action, ...report } = item;
        return report;
      }, 2)));
    box.append(details); return box;
  }
  function renderPlan(value) {
    const panel = el('section', null, 'decision-result');
    if (value?.format !== 'tuldok_decision_proposal_plan_v1' || !value.counts || !value.costs || !Array.isArray(value.steps)) {
      panel.append(el('p', 'The plan response could not be displayed.', 'failure'));
      return panel;
    }
    panel.append(el('h3', 'Preview of ' + value.target),
      labeled('Current Git revision at preview', value.planning_revision, 'decision-reference'),
      el('p', value.state === 'blocked' ? 'Work is blocked or setup is needed.' : 'No blocking items were reported for this preview.'),
      el('p', 'Nothing was requested, approved or launched.', 'decision-scope'));
    const c = value.counts, cost = value.costs;
    panel.append(el('p', `${c.build} to build · ${c.built} reused · ${c.blocked} blocked · ${c['set-up']} need setup · ${cost.gpu_steps} GPU steps`),
      el('p', `Declared limits: ${cost.disk_gb} GB disk (${cost.disk_unknown} unknown) · ${cost.wall_hours} hours (${cost.wall_unknown} unknown).`));
    if (!cost.estimated_disk_steps && !cost.estimated_wall_steps) panel.append(el('p', 'No matching stored estimates.', 'note'));
    else panel.append(el('p', `Stored estimates: ${cost.estimated_disk_gb} GB over ${cost.estimated_disk_steps} steps · ${cost.estimated_wall_hours} hours over ${cost.estimated_wall_steps} steps.`));
    const list = el('ul', null, 'proposal-files');
    for (const step of value.steps) {
      const row = el('li'); row.append(labeled(step.reference, step.action, 'decision-reference'));
      if (step.reused_run) row.append(labeled('Reused run', step.reused_run, 'decision-reference'));
      if (step.exploratory) row.append(el('p', 'Reused record is exploratory or adopted.', 'note'));
      list.append(row);
    }
    panel.append(list);
    if (value.steps_omitted) panel.append(el('p', `${value.steps_omitted} additional plan entries not shown.`));
    panel.append(el('p', value.notice, 'note')); return panel;
  }
  function checkedPreviewTarget(value, preview, name) {
    const ref = value.proposal?.target?.reference, pinned = value.prepared_target;
    const source = value.proposal_source, shown = preview?.proposal_source, counts = preview?.counts;
    if (typeof ref !== 'string' || !/^steps\/[a-z0-9][a-z0-9._-]{0,119}(?![\s\S])/.test(ref) ||
        value.original?.state !== 'checked' || value.comparison?.state !== 'checked' ||
        pinned?.state !== 'ready-for-preview' || pinned.reference !== ref || pinned.reason !== null ||
        pinned.revision !== value.comparison.revision || preview?.target !== ref ||
        source?.path !== 'notes/' + name + '.json' || shown?.path !== source.path ||
        shown.revision !== source.revision || shown.blob !== source.blob ||
        typeof source.sha256 !== 'string' || source.sha256.length !== 64 || !isRevision(source.sha256) ||
        shown.sha256 !== source.sha256 || typeof preview.planning_revision !== 'string' ||
        !isRevision(preview.planning_revision) ||
        preview.format !== 'tuldok_decision_proposal_plan_v1' || preview.state !== 'ready' ||
        counts?.blocked !== 0 || counts['set-up'] !== 0 ||
        preview.steps_omitted !== 0 || !Array.isArray(preview.steps)) return null;
    return ref;
  }
  function savedStepReference(value, preview, name) {
    const ref = checkedPreviewTarget(value, preview, name);
    if (!ref || preview.counts.build !== 1) return null;
    const builds = preview.steps.filter(step => step?.action === 'build');
    return builds.length === 1 && builds[0].reference === ref ? ref : null;
  }
  function reusedPreviewRun(value, preview, name, revision) {
    const ref = checkedPreviewTarget(value, preview, name);
    const source = value.proposal_source;
    if (!ref || value.format !== 'tuldok_decision_proposal_check_v1' || value.scientific_verification !== false ||
        typeof revision !== 'string' || !isRevision(revision) || source.revision !== revision ||
        typeof source.blob !== 'string' || source.blob.length !== revision.length || !isRevision(source.blob) ||
        preview.counts.build !== 0 || preview.counts.built !== 1) return null;
    const built = preview.steps.filter(step => step?.action === 'built');
    if (built.length !== 1 || built[0].reference !== ref || typeof built[0].exploratory !== 'boolean' ||
        preview.steps.some(step => step !== built[0] && step?.action !== 'ready')) return null;
    const id = built[0].reused_run;
    return typeof id === 'string' && id.length === 32 && !/[^a-f0-9]/.test(id) ? id : null;
  }
  function comparisonIdentity(value) {
    const source = value?.proposal_source, project = value?.proposal?.project;
    if (value?.format !== 'tuldok_decision_proposal_check_v1' || value.scientific_verification !== false ||
        typeof project?.id !== 'string' || typeof project.path !== 'string' || typeof source?.path !== 'string' ||
        typeof source.revision !== 'string' || !isRevision(source.revision) ||
        typeof source.blob !== 'string' || !isRevision(source.blob)) return null;
    return { project, source };
  }
  const pinKey = (kind, pin) => JSON.stringify([kind, pin.scope, pin.path]);
  function selectedPins(value) {
    if (value.original?.state !== 'checked') return null;
    const {rule, evidence, inputs, target, comparison_report} = value.proposal;
    if (!rule || !Array.isArray(evidence) || !Array.isArray(inputs)) return null;
    const pins = [['rule', rule], ...evidence.map(pin => ['evidence', pin]), ...inputs.map(pin => ['input', pin])];
    if (target) pins.push(['target', target.definition]);
    if (comparison_report) pins.push(['comparison-report', comparison_report]);
    const indexed = new Map();
    for (const [kind, pin] of pins) {
      if (!pin || !['project', 'code'].includes(pin.scope) || typeof pin.path !== 'string' ||
          typeof pin.repository_path !== 'string' || typeof pin.blob !== 'string' || !isRevision(pin.blob) ||
          typeof pin.sha256 !== 'string' || pin.sha256.length !== 64 || !isRevision(pin.sha256)) return null;
      indexed.set(pinKey(kind, pin), {kind, ...pin});
    }
    return indexed.size === pins.length ? indexed : null;
  }
  function checkedFiles(value, pins) {
    const check = value.comparison;
    if (!pins || check?.state !== 'checked' || typeof check.revision !== 'string' ||
        !isRevision(check.revision) || !Array.isArray(check.files) || check.files.length !== pins.size) return null;
    const files = new Map();
    for (const row of check.files) {
      if (!row || typeof row.kind !== 'string' || typeof row.path !== 'string' ||
          !['unchanged', 'changed', 'missing'].includes(row.state)) return null;
      const key = pinKey(row.kind, row), pin = pins.get(key);
      if (!pin || files.has(key) || pin.blob !== row.original_blob ||
          (row.state === 'missing' ? row.current_blob !== null : typeof row.current_blob !== 'string' ||
           !isRevision(row.current_blob) || row.current_blob.length !== pin.blob.length) ||
          (row.state === 'unchanged' && row.current_blob !== pin.blob)) return null;
      files.set(key, row);
    }
    return files;
  }
  function renderSameProposalChecks(panel, anchor, candidate, left, right) {
    const a = anchor.comparison?.revision, b = candidate.comparison?.revision;
    const digest = left.source.sha256;
    if (a === b || typeof digest !== 'string' || digest.length !== 64 ||
        !isRevision(digest) || digest !== right.source.sha256) return false;
    const keptPins = selectedPins(anchor), openPins = selectedPins(candidate);
    const kept = checkedFiles(anchor, keptPins), open = checkedFiles(candidate, openPins);
    if (!kept || !open || keptPins.size !== openPins.size) return false;
    const changes = el('ul', null, 'proposal-files');
    for (const [key, pin] of keptPins) {
      const other = openPins.get(key);
      if (!other || pin.repository_path !== other.repository_path || pin.sha256 !== other.sha256 ||
          pin.blob !== other.blob) return false;
      const prior = kept.get(key), next = open.get(key);
      if (prior.state === next.state && prior.current_blob === next.current_blob) continue;
      const row = el('li'); row.append(labeled(KINDS[pin.kind], pin.scope + ': ' + pin.path, 'decision-reference'),
        labeled('Kept file check', FILES[prior.state]), labeled('Open file check', FILES[next.state]));
      if (prior.current_blob && next.current_blob && prior.current_blob !== next.current_blob)
        row.append(el('p', 'Different Git blobs were reported.', 'note'));
      changes.append(row);
    }
    panel.append(el('p', 'Same authored proposal; separate selected-file checks.'),
      labeled('Kept check revision', a, 'decision-reference'), labeled('Open check revision', b, 'decision-reference'),
      changes.childElementCount ? changes : el('p', 'No difference was reported in these selected file statuses or Git blobs.', 'note'),
      el('p', 'Only selected committed file checks are compared here. Not a scientific comparison or approval.', 'decision-scope'));
    return true;
  }
  const COMPARE_GUIDE = 'Reopen this note with a different Git revision in Compare to another commit, or open a different committed proposal.';

  function renderComparison(anchor, candidate) {
    const panel = el('div', null, 'decision-result');
    const left = comparisonIdentity(anchor), right = comparisonIdentity(candidate);
    if (!left || !right) {
      panel.append(el('p', COMPARE_GUIDE, 'note'));
      return panel;
    }
    if (left.project.id !== right.project.id || left.project.path !== right.project.path) {
      panel.append(el('p', 'These proposals could not be matched to the same project. Comparison unavailable.', 'note'));
      return panel;
    }
    if (left.source.path === right.source.path && left.source.revision === right.source.revision &&
        left.source.blob === right.source.blob) {
      if (!renderSameProposalChecks(panel, anchor, candidate, left, right))
        panel.append(el('p', 'This is the kept proposal. Comparing file checks requires different Git revisions and complete results. ' + COMPARE_GUIDE, 'note'));
      return panel;
    }
    function side(label, value, identity) {
      const section = el('section');
      section.append(el('h4', label), labeled('Committed note', identity.source.path, 'decision-reference'),
        labeled('Note revision', identity.source.revision, 'decision-reference'),
        labeled('Basis revision', value.proposal.basis_revision, 'decision-reference'),
        labeled('Authored next test', value.proposal.next_test, 'decision-authored'),
        labeled('Proposed target', value.proposal.target?.reference || 'None named', 'decision-reference'),
        labeled('Original selected-file check', stateText(value.original?.state)),
        labeled('Separate file check', stateText(value.comparison?.state)),
        labeled('Separate check revision', value.comparison?.revision, 'decision-reference'));
      const why = el('details');
      why.append(el('summary', 'Authored rationale'), el('p', value.proposal.rationale || 'Not available', 'decision-authored'));
      section.append(why);
      const linked = renderLinkedReport(value);
      if (linked) section.append(linked);
      if (value.prepared_target) {
        const ready = value.prepared_target.state === 'ready-for-preview';
        section.append(labeled('At that revision', ready ? 'Ready to review a preview' :
          value.prepared_target.state === 'blocked' ? 'Preview blocked' : 'Preview status unavailable'));
        if (value.prepared_target.reason) section.append(labeled('Reason', REASONS[value.prepared_target.reason] || 'See the proposal check.'));
      }
      return section;
    }
    const grid = el('div', null, 'decision-grid');
    grid.append(side('Kept proposal', anchor, left), side('Open proposal', candidate, right));
    panel.append(grid, el('p', 'Compares authored plans and original Git selections only. No scientific ranking, currentness claim, or approval.', 'decision-scope'));
    if (anchor.comparison?.revision && candidate.comparison?.revision &&
        anchor.comparison.revision !== candidate.comparison.revision) {
      panel.append(el('p', 'Separate checks use different revisions. Do not treat them as one snapshot.', 'note'));
    }
    const oldPins = selectedPins(anchor), newPins = selectedPins(candidate);
    if (!oldPins || !newPins) {
      panel.append(el('p', 'Pin differences unavailable. Both original selections must be checked with complete pins.', 'note'));
      return panel;
    }
    const differences = el('ul', null, 'proposal-files'); let unchanged = 0;
    for (const key of new Set([...oldPins.keys(), ...newPins.keys()])) {
      const old = oldPins.get(key), added = newPins.get(key), pin = old || added;
      if (old && added && old.repository_path === added.repository_path && old.blob === added.blob &&
          old.sha256 === added.sha256) { unchanged++; continue; }
      const li = el('li');
      li.append(labeled(KINDS[pin.kind], pin.scope + ': ' + pin.path, 'decision-reference'),
        labeled('Original pin', !old ? 'Only in the open proposal' : !added ? 'Only in the kept proposal' : 'Different exact file pin'));
      if (old) li.append(labeled('Kept Git file / blob', old.repository_path + ' / ' + old.blob, 'decision-reference'));
      if (added) li.append(labeled('Open Git file / blob', added.repository_path + ' / ' + added.blob, 'decision-reference'));
      differences.append(li);
    }
    panel.append(labeled('Identical original pins', String(unchanged)));
    if (anchor.proposal.comparison_report || candidate.proposal.comparison_report) {
      panel.append(el('p', 'File identity does not establish whether a linked report was rechecked. See each proposal’s report check above.', 'note'));
    }
    if (differences.childElementCount) panel.append(differences);
    else panel.append(el('p', 'No differences in these checked, selected Git pins. This does not compare findings.', 'note'));
    return panel;
  }
  function mount(call, state = {}, isCurrent = () => true, savedStep, openReusedRun) {
    const root = el('section', null, 'decision-review decision-proposal');
    root.append(el('h2', 'Decision proposal'), el('p', 'Find proposals committed with this project, or enter a name and full Git revision to reopen an older proposal.', 'note'));
    const form = el('form', null, 'proposal-selection');
    function field(label, key, length, example) {
      const node = el('label', label); const input = el('input'); input.type = 'text'; input.maxLength = length;
      input.autocomplete = 'off'; input.spellcheck = false; input.value = state[key] || ''; input.placeholder = example;
      node.append(input); form.append(node); return input;
    }
    const name = field('Proposal name (without .json)', 'name', 80, 'validation-followup');
    const revision = field('Proposal commit (full Git revision)', 'revision', 64, '40 or 64 lowercase hex characters');
    const compare = field('Compare to another commit (optional)', 'compare_to', 64, '40 or 64 lowercase hex characters');
    const read = el('button', 'Reopen proposal', 'btn sm'); read.type = 'submit'; form.append(read);
    const status = el('p', '', 'note'); status.setAttribute('role', 'status'); const content = el('div');
    const comparison = el('section', null, 'decision-review proposal-comparison');
    const comparisonStatus = el('p', '', 'note'); comparisonStatus.setAttribute('role', 'status');
    let comparisonControl;
    function focusAfterComparison(...preferred) {
      const enabled = preferred.find(control => control && !control.disabled);
      (enabled || name).focus();
    }
    function paintComparison() {
      comparisonControl = null;
      comparison.replaceChildren(); comparison.hidden = !state.anchor && !comparisonIdentity(state.value);
      if (!isCurrent() || comparison.hidden) return;
      comparison.append(el('h3', 'Compare proposals'));
      if (state.anchor) {
        const clear = el('button', 'Clear kept proposal', 'btn sm'); clear.type = 'button';
        clear.addEventListener('click', () => {
          if (!isCurrent() || state.paintComparison !== paintComparison) return;
          delete state.anchor; paintComparison();
          comparisonStatus.textContent = 'Kept proposal cleared.';
          focusAfterComparison(comparisonControl, read);
        });
        comparisonControl = clear;
        comparison.append(labeled('Kept note', state.anchor.proposal_source.path, 'decision-reference'),
          clear, renderComparison(state.anchor, state.value));
      } else {
        const keep = el('button', 'Keep as comparison', 'btn sm'); keep.type = 'button';
        const open = state.value;
        keep.addEventListener('click', () => {
          if (!isCurrent() || state.paintComparison !== paintComparison || state.value !== open || state.anchor) return;
          state.anchor = open; paintComparison();
          comparisonStatus.textContent = 'Proposal kept. ' + COMPARE_GUIDE;
          focusAfterComparison(find, read);
        });
        comparisonControl = keep;
        comparison.append(el('p', 'Keep this proposal visible for comparison. ' + COMPARE_GUIDE + ' The comparison is not saved.', 'note'), keep);
      }
    }
    state.paintComparison = paintComparison;
    const activeSelection = () => isCurrent() && state.paintSelection === paintSelection;
    function paintSelection() {
      if (!isCurrent()) return;
      read.disabled = !!state.openRead;
      status.textContent = state.openMessage || (state.value ? 'Previously read committed proposal.' : '');
      content.replaceChildren(); delete state.paintPlan;
      paintComparison();
      const value = state.value;
      if (!value) return;
      content.append(render(value));
      if (!value.proposal?.target?.reference) return;
      const target = el('section', null, 'decision-review');
      const button = el('button', 'Preview proposed target', 'btn sm'); button.type = 'button';
      const message = el('p', '', 'note'); message.setAttribute('role', 'status'); const preview = el('div');
      target.append(labeled('Open proposal target', value.proposal.target.reference, 'decision-reference'),
        el('p', 'Information only. This preview does not request, approve or launch work. Tuldok rechecks this target against the current project commit.'));
      const linked = value.original?.comparison_report;
      if (value.proposal.comparison_report && value.prepared_target?.state === 'blocked' &&
          value.prepared_target.reason === 'comparison-report-not-checked' &&
          (linked?.state === 'unavailable' || linked?.state === 'refused')) {
        target.append(el('p', linked.state === 'unavailable'
          ? 'The linked historical comparison is unavailable. See its report check above before relying on a preview.'
          : 'The linked historical comparison did not pass its check. See its report check above before relying on a preview.', 'note'));
      }
      target.append(button, message, preview);
      // Retained receipt text may be redrawn from page state. Only a preview
      // requested and completed on this card can open its cited run.
      let reuseReceipt = null;
      function paintPlan() {
        if (!activeSelection() || state.value !== value) return;
        button.disabled = !!state.planRead;
        message.textContent = state.planMessage || '';
        const shown = state.planValue;
        if (!shown) { preview.replaceChildren(); return; }
        const result = renderPlan(shown);
        const ref = savedStep?.allowed() ? savedStepReference(value, shown, state.name) : null;
        if (ref) {
          const open = el('button', 'Open current step editor', 'btn sm');
          open.type = 'button';
          open.dataset.key = 'decision-proposal-current-step';
          open.setAttribute('aria-label', 'Open current step editor: ' + ref);
          open.addEventListener('click', () => {
            if (!open.isConnected || !activeSelection() || state.paintPlan !== paintPlan ||
                state.value !== value || state.planValue !== shown || !savedStep.allowed()) return;
            savedStep.open(ref);
          });
          result.append(el('p', 'This opens the current step editor for a separate review. ' +
            'It does not carry over this Git check or start a plan.', 'note'), open);
        }
        const run = openReusedRun && reuseReceipt === shown &&
          reusedPreviewRun(value, shown, state.name, state.revision);
        if (run) {
          const inspect = el('button', 'Open reused run', 'btn sm ghost');
          inspect.type = 'button';
          inspect.dataset.key = 'decision-proposal-reused-run';
          inspect.setAttribute('aria-label', 'Open reused run: ' + run);
          inspect.addEventListener('click', () => {
            if (!inspect.isConnected || !activeSelection() || state.paintPlan !== paintPlan ||
                state.value !== value || state.planValue !== shown || state.planRead || reuseReceipt !== shown) return;
            reuseReceipt = null;
            openReusedRun(run);
          });
          result.append(el('p', 'This opens the run cited by the preview, not a check of current results.', 'note'), inspect);
        }
        preview.replaceChildren(result);
      }
      state.paintPlan = paintPlan; paintPlan();
      button.addEventListener('click', async () => {
        if (!activeSelection() || state.paintPlan !== paintPlan || state.value !== value || state.planRead) return;
        const request = {}; state.planRead = request; delete state.planValue; reuseReceipt = null;
        state.planMessage = 'Rechecking the pinned files and current plan…'; paintPlan();
        const current = () => isCurrent() && state.planRead === request && state.value === value;
        try {
          // Only the saved selector is sent. No client-selected target, revision to plan, or approval token.
          const shown = await call('decision_proposal_plan', {name: state.name, revision: state.revision});
          if (!current()) return;
          if (shown?.target !== value.proposal.target.reference || shown?.proposal_source?.blob !== value.proposal_source?.blob ||
              shown?.proposal_source?.revision !== value.proposal_source?.revision) {
            state.planMessage = 'Preview unavailable: the returned plan does not match this saved proposal.';
            return;
          }
          if (activeSelection() && state.paintPlan === paintPlan) reuseReceipt = shown;
          state.planValue = shown; state.planMessage = 'Preview read. No work was launched.';
        } catch (error) {
          if (!current()) return;
          const reasons = {
            'selected-files-changed': 'Selected files changed. Review the differences and author a fresh proposal.',
            dirty: 'Selected files have uncommitted edits. Commit or restore them before previewing.',
            blocked: 'Additional dependencies or blocked items need a separate review.',
            stale: 'The current project changed during the preview. Reopen the proposal and try again.',
            'original-not-checked': 'The original evidence could not be checked.',
            'comparison-not-checked': 'The current committed evidence could not be checked.'
          };
          state.planMessage = 'Preview unavailable. ' + (reasons[error.code] || REASONS[error.code] || 'Check the committed proposal and current project.');
          if (error.code === 'selected-files-changed')
            state.planMessage += ' Use Find committed proposals to confirm the checkout’s Git revision. If it differs from the displayed comparison, ' +
              'enter it in Compare to another commit and reopen the same note with its original proposal revision.';
        } finally {
          if (current()) { delete state.planRead; state.paintPlan?.(); }
        }
      });
      content.append(target);
    }
    state.paintSelection = paintSelection; paintSelection();
    function invalidate(message) {
      delete state.openRead; delete state.value; delete state.planRead; delete state.planValue; delete state.planMessage;
      state.openMessage = message; paintSelection();
    }
    for (const [input, key] of [[name, 'name'], [revision, 'revision'], [compare, 'compare_to']]) {
      input.addEventListener('input', () => {
        if (!activeSelection()) return;
        state[key] = input.value; invalidate('Selection changed. Reopen to check it.');
      });
    }
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (!activeSelection() || state.openRead) return;
      const selected = { name: name.value.trim(), revision: revision.value.trim() }, target = compare.value.trim();
      if (!NAME.test(selected.name) || !isRevision(selected.revision) || (target && !isRevision(target))) {
        invalidate('Enter a short proposal name and full lowercase Git revisions. Leave comparison blank to check the proposal commit itself.');
        return;
      }
      invalidate('Reading the pinned proposal…');
      if (target) selected.compare_to = target;
      Object.assign(state, selected, { compare_to: target });
      const request = {}; state.openRead = request; paintSelection();
      const current = () => isCurrent() && state.openRead === request;
      try {
        const value = await call('decision_review_proposal', selected);
        if (!current()) return;
        if (value?.format !== 'tuldok_decision_proposal_check_v1' || value.scientific_verification !== false || !value.proposal ||
            value.proposal_source?.revision !== selected.revision || value.proposal_source?.path !== 'notes/' + selected.name + '.json' ||
            value.comparison?.revision !== (selected.compare_to ?? selected.revision)) {
          state.openMessage = 'Proposal unavailable: the response does not match the selected Git note and comparison revision.';
          return;
        }
        state.value = value; state.openMessage = 'Proposal reopened. No work was approved or launched.';
      } catch (error) {
        if (current()) state.openMessage = 'Proposal unavailable. ' + (REASONS[error.code] || 'Check the name, committed revisions, and project.');
      } finally {
        if (current()) { delete state.openRead; state.paintSelection(); }
      }
    });
    const discover = el('section', null, 'decision-review');
    const find = el('button', 'Find committed proposals', 'btn sm'); find.type = 'button';
    const found = el('p', '', 'note'); found.setAttribute('role', 'status'); const listing = el('div');
    function paintIndex(index) {
      const rows = el('ul', null, 'proposal-files');
      for (const item of index.proposals) {
        if (!item || typeof item.name !== 'string' || item.name !== item.name.trim() ||
            !NAME.test(item.name) || typeof item.question !== 'string') continue;
        const row = el('li');
        const use = el('button', 'Select ' + item.name, 'btn sm'); use.type = 'button';
        row.append(labeled('Authored question', item.question, 'decision-authored'));
        const next = item.next_test;
        if (typeof next === 'string' && next.length <= 480 && [...next].length <= 240 && next.trim())
          row.append(labeled('Authored next test', next, 'decision-authored'));
        row.append(use);
        if (item.preview_truncated) row.append(el('p', 'Preview shortened. Reopen for the full proposal.', 'note'));
        use.addEventListener('click', () => {
          if (!isCurrent() || state.paintDiscovery !== paintDiscovery || state.index !== index) return;
          Object.assign(state, {name: item.name, revision: index.revision, compare_to: ''});
          name.value = state.name; revision.value = state.revision; compare.value = '';
          invalidate('Proposal selected. Reopen to check its evidence.');
          read.focus();
        });
        rows.append(row);
      }
      found.textContent = rows.childElementCount ?
        'Authored previews only, not approval requests. Reopen a proposal to check its evidence.' :
        'No proposal was found in the committed notes checked.';
      listing.replaceChildren(labeled('Git revision read', index.revision, 'decision-reference'));
      if (index.truncated) listing.append(el('p', 'Results are limited. Some committed notes were not checked.', 'note'));
      if (rows.childElementCount) listing.append(rows);
    }
    function paintDiscovery() {
      if (!isCurrent()) return;
      find.disabled = !!state.lookup;
      if (state.index) paintIndex(state.index);
      else { listing.replaceChildren(); found.textContent = state.discoveryMessage || ''; }
    }
    state.paintDiscovery = paintDiscovery;
    paintDiscovery();
    find.addEventListener('click', async () => {
      if (!isCurrent() || state.paintDiscovery !== paintDiscovery || state.lookup) return;
      const lookup = {}; state.lookup = lookup; delete state.index;
      state.discoveryMessage = 'Reading proposals at the current Git commit…';
      paintDiscovery();
      try {
        const index = await call('decision_proposal_index', {});
        if (!isCurrent() || state.lookup !== lookup) return;
        if (index?.format !== 'tuldok_decision_proposal_index_v1' || index.state !== 'authored-unchecked' ||
            index.scientific_verification !== false || typeof index.revision !== 'string' ||
            !isRevision(index.revision) || !Array.isArray(index.proposals)) {
          state.discoveryMessage = 'Proposal discovery unavailable: the response cannot be displayed.';
          return;
        }
        state.index = index; delete state.discoveryMessage;
      } catch (error) {
        if (isCurrent() && state.lookup === lookup) state.discoveryMessage = 'Proposal discovery unavailable. ' +
          (REASONS[error.code] || 'Check the current committed project.');
      } finally {
        if (isCurrent() && state.lookup === lookup) {
          delete state.lookup;
          // Overview can replace the whole card during polling; paint only its latest mount.
          state.paintDiscovery();
        }
      }
    });
    discover.append(find, found, listing);
    root.append(form, status, content, discover, comparisonStatus, comparison); return root;
  }
  return { mount, render };
})();
