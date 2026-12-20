'use strict';
// Render only the server's bounded Git projection. All project-authored text is inert.
window.TuldokDecisionProposal = (() => {
  const NAME = /^[a-z0-9][a-z0-9._-]{0,79}$/;
  const isRevision = value => (value.length === 40 || value.length === 64) && !/[^a-f0-9]/.test(value);
  const STATES = { checked: 'Checked', refused: 'Refused', unavailable: 'Unavailable', partial: 'Partially checked', 'not-checked': 'Not checked' };
  const FILES = { unchanged: 'Unchanged', changed: 'Changed', missing: 'Missing', unavailable: 'Unavailable', refused: 'Refused' };
  const KINDS = { rule: 'Decision rule', evidence: 'Supporting evidence', input: 'Selected input' };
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
    const change = el('section'); change.append(el('h3', 'Selected changes'),
      labeled('Status', stateText(comparison?.state)), labeled('Compared revision', comparison?.revision, 'decision-reference'));
    if (comparison?.reason) change.append(labeled('Reason', REASONS[comparison.reason] || comparison.reason));
    const files = Array.isArray(comparison?.files) ? comparison.files : [];
    if (files.length) {
      const list = el('ul', null, 'proposal-files');
      for (const file of files) {
        const row = el('li'); row.append(labeled(KINDS[file.kind] || 'Selected file', file.path, 'decision-reference'),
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
  function mount(call, state = {}, isCurrent = () => true) {
    const root = el('section', null, 'decision-review decision-proposal');
    root.append(el('h2', 'Decision proposal'), el('p', 'Reopen a proposal already committed with your project. Paste its Git revision so a later edit cannot silently replace it.', 'note'));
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
    if (state.value) { content.append(render(state.value)); status.textContent = 'Previously read committed proposal.'; }
    let epoch = 0;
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
        state.value = value; content.replaceChildren(render(value));
        status.textContent = 'Proposal reopened. No work was approved or launched.';
      } catch (error) {
        if (mine === epoch && isCurrent()) status.textContent = 'Proposal unavailable. ' + (REASONS[error.code] || 'Check the name, committed revisions, and project.');
      } finally { if (mine === epoch && isCurrent()) read.disabled = false; }
    });
    root.append(form, status, content); return root;
  }
  return { mount, render };
})();
