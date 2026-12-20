'use strict';
// Render only the server's bounded Git projection. All project-authored text is inert.
window.TuldokDecisionProposal = (() => {
  const NAME = /^[a-z0-9][a-z0-9._-]{0,79}$/;
  const isRevision = value => (value.length === 40 || value.length === 64) && !/[^a-f0-9]/.test(value);
  const STATES = { checked: 'Checked', refused: 'Refused', unavailable: 'Unavailable', partial: 'Partially checked', 'not-checked': 'Not checked' };
  const FILES = { unchanged: 'Unchanged', changed: 'Changed', missing: 'Missing', unavailable: 'Unavailable', refused: 'Refused' };
  const KINDS = { rule: 'Decision rule', evidence: 'Supporting evidence', input: 'Selected input', target: 'Proposed target definition' };
  const REASONS = { 'unknown-commit': 'This checkout lacks the requested Git history.',
    'project-mismatch': 'The revision belongs to a different project.', 'missing-proposal': 'The selected committed note could not be found.',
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
      labeled('Original evidence', stateText(original?.state)));
    if (original?.reason) plan.append(labeled('Reason', REASONS[original.reason] || original.reason));
    if (proposal.target?.reference) plan.append(labeled('Proposed target', proposal.target.reference, 'decision-reference'));
    if (proposal.comparison_report) {
      const report = original?.comparison_report;
      const linked = el('section'); linked.append(el('h4', 'Linked historical comparison'),
        labeled('Committed report', proposal.comparison_report.path, 'decision-reference'));
      if (report?.state === 'checked') {
        linked.append(el('p', 'Rechecked against its own historical Git evidence. This does not verify a current result or a scientific conclusion.'),
          labeled('Historical evidence revision', report.revision, 'decision-reference'));
      } else {
        const reasons = { 'unknown-commit': 'This checkout lacks the report’s historical Git revision.',
          stale: 'The report differs from its committed evidence.',
          'comparison-project-mismatch': 'The report selects evidence from a different project.',
          'comparison-provenance-mismatch': 'The report’s manifest citation does not match its committed evidence.',
          'invalid-comparison-report': 'The linked file is not a usable saved comparison.' };
        linked.append(labeled('Report check', report ? stateText(report.state) : 'Not checked'),
          el('p', reasons[report?.reason] || 'The historical report could not be rechecked. This is separate from checking the selected file identities.', 'note'));
        if (value.prepared_target?.reason === 'comparison-report-not-checked')
          linked.append(el('p', 'A plan cannot be previewed from this proposal until its linked report can be rechecked.', 'note'));
      }
      plan.append(linked);
    }
    const change = el('section'); change.append(el('h3', 'Selected changes'),
      labeled('Status', stateText(comparison?.state)), labeled('Compared revision', comparison?.revision, 'decision-reference'));
    if (comparison?.reason) change.append(labeled('Reason', REASONS[comparison.reason] || comparison.reason));
    const files = Array.isArray(comparison?.files) ? comparison.files : [];
    if (files.length) {
      const list = el('ul', null, 'proposal-files');
      for (const file of files) {
        const row = el('li'); row.append(labeled(file.kind === 'comparison-report' ? 'Linked comparison file' : KINDS[file.kind] || 'Selected file',
          file.path, 'decision-reference'),
          labeled('File check', FILES[file.state] || 'Unavailable'));
        if (file.reason) row.append(labeled('Reason', REASONS[file.reason] || file.reason));
        list.append(row);
      }
      change.append(list);
    } else change.append(el('p', 'No compared file results are shown. This does not mean that nothing changed.', 'note'));
    const grid = el('div', null, 'decision-grid'); grid.append(plan, change); box.append(grid);
    const authored = el('section'); authored.append(el('h3', 'Author’s reasoning and proposed test'),
      labeled('Rationale', proposal.rationale, 'decision-authored'), labeled('Proposed test', proposal.next_test, 'decision-authored'),
      el('p', 'Author supplied. Not approved or launched by this view.', 'note'));
    box.append(authored);
    const details = el('details'); details.append(el('summary', 'Exact Git citations and limits'),
      el('p', value.notice || 'Only selected committed files were considered.'), el('pre', JSON.stringify(value, null, 2)));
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
  function mount(call, state = {}, isCurrent = () => true) {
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
    let epoch = 0;
    function paint(value) {
      content.replaceChildren(render(value));
      if (!value.proposal?.target?.reference) return;
      const target = el('section', null, 'decision-review');
      const button = el('button', 'Preview proposed target', 'btn sm'); button.type = 'button';
      const message = el('p', '', 'note'); message.setAttribute('role', 'status'); const preview = el('div');
      target.append(el('p', 'Preview only the saved target. Tuldok will first recheck the proposal against the current project commit.'), button, message, preview);
      button.addEventListener('click', async () => {
        if (!isCurrent() || state.value !== value) return;
        const mine = epoch; button.disabled = true; preview.replaceChildren();
        message.textContent = 'Rechecking the pinned files and current plan…';
        try {
          // Only the saved selector is sent. No client-selected target, revision to plan, or approval token.
          const shown = await call('decision_proposal_plan', {name: state.name, revision: state.revision});
          if (mine !== epoch || !isCurrent() || state.value !== value) return;
          if (shown?.target !== value.proposal.target.reference || shown?.proposal_source?.blob !== value.proposal_source?.blob ||
              shown?.proposal_source?.revision !== value.proposal_source?.revision) {
            message.textContent = 'Preview unavailable: the returned plan does not match this saved proposal.';
            return;
          }
          preview.replaceChildren(renderPlan(shown)); message.textContent = 'Preview read. No work was launched.';
        } catch (error) {
          if (mine !== epoch || !isCurrent() || state.value !== value) return;
          const reasons = { 'selected-files-changed': 'Selected files changed. Review the differences and author a fresh proposal.',
            dirty: 'Selected files have uncommitted edits. Commit or restore them before previewing.',
            blocked: 'Additional dependencies or blocked items need a separate review.',
            stale: 'The current project changed during the preview. Reopen the proposal and try again.',
            'original-not-checked': 'The original evidence could not be checked.',
            'comparison-not-checked': 'The current committed evidence could not be checked.' };
          message.textContent = 'Preview unavailable. ' + (reasons[error.code] || REASONS[error.code] || 'Check the committed proposal and current project.');
        } finally { if (mine === epoch && isCurrent() && state.value === value) button.disabled = false; }
      });
      content.append(target);
    }
    if (state.value) { paint(state.value); status.textContent = 'Previously read committed proposal.'; }
    function invalidate() { epoch++; delete state.value; content.replaceChildren(); read.disabled = false; }
    for (const [input, key] of [[name, 'name'], [revision, 'revision'], [compare, 'compare_to']]) {
      input.addEventListener('input', () => { state[key] = input.value; invalidate(); status.textContent = 'Selection changed. Reopen to check it.'; });
    }
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (!isCurrent()) return;
      invalidate();
      const selected = { name: name.value.trim(), revision: revision.value.trim() }, target = compare.value.trim();
      if (!NAME.test(selected.name) || !isRevision(selected.revision) || (target && !isRevision(target))) {
        status.textContent = 'Enter a short proposal name and full lowercase Git revisions. Leave comparison blank to check the proposal commit itself.';
        return;
      }
      if (target) selected.compare_to = target;
      Object.assign(state, selected, { compare_to: target });
      const mine = epoch; read.disabled = true; status.textContent = 'Reading the pinned proposal…';
      try {
        const value = await call('decision_review_proposal', selected);
        if (mine !== epoch || !isCurrent()) return;
        if (value?.format !== 'tuldok_decision_proposal_check_v1' || value.scientific_verification !== false || !value.proposal) {
          status.textContent = 'Proposal unavailable: this response cannot be displayed.';
          return;
        }
        state.value = value; paint(value);
        status.textContent = 'Proposal reopened. No work was approved or launched.';
      } catch (error) {
        if (mine === epoch && isCurrent()) status.textContent = 'Proposal unavailable. ' + (REASONS[error.code] || 'Check the name, committed revisions, and project.');
      } finally { if (mine === epoch && isCurrent()) read.disabled = false; }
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
        row.append(labeled('Authored question', item.question, 'decision-authored'), use);
        if (item.preview_truncated) row.append(el('p', 'Preview shortened. Reopen for the full proposal.', 'note'));
        use.addEventListener('click', () => {
          if (!isCurrent() || state.paintDiscovery !== paintDiscovery || state.index !== index) return;
          Object.assign(state, {name: item.name, revision: index.revision, compare_to: ''});
          name.value = state.name; revision.value = state.revision; compare.value = '';
          invalidate();
          status.textContent = 'Proposal selected. Reopen to check its evidence.';
          read.focus();
        });
        rows.append(row);
      }
      found.textContent = rows.childElementCount ?
        'Authored previews only. Reopen a proposal to check its evidence.' :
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
    root.append(form, status, content, discover); return root;
  }
  return { mount, render };
})();
