'use strict';
// Read-only projection. Untrusted project words are always text, never markup.
window.TuldokDecisionReview = (() => {
  function el(tag, text, cls) { const node = document.createElement(tag); if (text != null) node.textContent = String(text); if (cls) node.className = cls; return node; }
  const words = value => value == null ? 'Not available' : String(value);
  const staleReview = 'Review is stale. Run or product records changed or disagreed. Read again for current evidence.';
  function citations(box, value, revisionLabel) {
    const dl = el('dl', null, 'decision-citations');
    for (const key of ['run', 'commit', 'content_sha256']) if (value?.[key]) { dl.append(el('dt', key === 'run' ? 'Run' : key === 'commit' ? revisionLabel : 'Product digest'), el('dd', value[key])); }
    if (!dl.children.length) box.append(el('p', 'No producer citation is available.', 'note')); else box.append(dl);
  }
  const isRun = value => typeof value === 'string' && value.length === 32 && !/[^a-f0-9]/.test(value);
  const isCommit = value => value === null || (typeof value === 'string' && value.length === 40 && !/[^a-f0-9]/.test(value));
  // Static client mirror of run_states.PERSISTED, exercised by test_decision_review_view.cjs.
  const runStates = new Set(['queued', 'running', 'succeeded', 'failed', 'timed-out', 'over-disk', 'cancelled', 'unknown', 'adopted']);
  function runLinks(value, retained, producer, attempt, open, kept, latest) {
    const previous = retained.state === 'recorded' && isRun(producer?.run) && isCommit(producer.commit) &&
      typeof producer.scratch === 'boolean' && typeof producer.adopted === 'boolean';
    const present = isRun(attempt.run) && isCommit(attempt.commit) && runStates.has(attempt.state);
    function add(card, title, key, id) {
      const button = el('button', title, 'btn sm ghost');
      button.type = 'button';
      button.dataset.key = 'decision-review-' + key;
      button.setAttribute('aria-label', title + ': ' + id);
      button.addEventListener('click', () => { if (button.isConnected) open(id); });
      card.append(button);
    }
    if (!present) return;
    if (value.relation === 'retained-is-latest' && previous && attempt.same_as_producer === true &&
        attempt.run === producer.run && attempt.commit === producer.commit &&
        attempt.state === (producer.adopted ? 'adopted' : 'succeeded')) {
      add(kept, 'Open retained run', 'retained-run', producer.run);
    } else if (value.relation === 'different-attempt' && previous && attempt.same_as_producer === false &&
               attempt.run !== producer.run) {
      add(kept, 'Open retained run', 'retained-run', producer.run);
      add(latest, 'Open latest attempt', 'latest-run', attempt.run);
    } else if (value.relation === 'no-product' && retained.state === 'absent' && producer === null &&
               attempt.same_as_producer === false) {
      add(latest, 'Open latest attempt', 'latest-run', attempt.run);
    }
  }
  function render(value, openRun, prior = false) {
    const box = el('div', null, 'decision-result');
    if (!value || value.format !== 'tuldok_decision_review_v1' || value.scientific_verification !== false) { box.append(el('p', 'Decision review is unavailable: unsupported response.', 'failure')); return box; }
    box.append(el('p', prior ?
      'Previously read metadata, not checked again for this draft. Output bytes were not verified.' :
      'Recorded metadata only. Output bytes were not verified. Re-read before acting.', 'decision-scope'));
    const grid = el('div', null, 'decision-grid');
    const kept = el('section'); kept.append(el('h3', prior ? 'Retained at last read' : 'What is retained'));
    const retained = value.retained || {}, producer = retained.producer;
    const workingTree = producer?.scratch === true;
    const adopted = retained.state === 'recorded' && isRun(producer?.run) && isCommit(producer.commit) &&
      producer.adopted === true && producer.scratch === false;
    const revisionLabel = workingTree ? 'Recorded Git HEAD' : 'Source revision';
    kept.append(el('p', words(retained.state)));
    if (workingTree) kept.append(el('p', 'Working-tree run. The Git HEAD does not identify the exact code used.', 'note'));
    if (adopted) kept.append(el('p', 'Adopted product. Supplied externally, not built by Tuldok in this workspace.', 'note'));
    citations(kept, producer, revisionLabel);
    if (retained.output) kept.append(el('p', 'Output: ' + words(retained.output.name) + ' · bytes not read by this review'));
    const latest = el('section'); latest.append(el('h3', prior ? 'Latest attempt at last read' : 'Latest attempt'));
    const attempt = value.latest_attempt || {}; latest.append(el('p', words(attempt.state)));
    const sameProducer = value.relation === 'retained-is-latest' && attempt.same_as_producer === true &&
      typeof producer?.run === 'string' && producer.run === attempt.run && producer.commit === attempt.commit;
    citations(latest, attempt, sameProducer && typeof producer.scratch === 'boolean' ? revisionLabel : 'Recorded revision');
    if (attempt.exit_status != null) latest.append(el('p', 'Exit status: ' + words(attempt.exit_status)));
    if (!prior && openRun) runLinks(value, retained, producer, attempt, openRun, kept, latest);
    grid.append(kept, latest); box.append(grid);
    if (prior) return box;
    const relation = { 'retained-is-latest': 'The retained result comes from the latest attempt.', 'different-attempt': 'The latest attempt and the retained producer are different. Do not treat one as evidence for the other.', 'no-product': 'There is no retained product for this target.', unknown: 'The relationship between product and attempt could not be established.' };
    const relationship = adopted && sameProducer && attempt.state === 'adopted'
      ? 'The latest record is the adoption of the retained product, not a build.'
      : relation[value.relation] || 'Product/attempt relationship is unavailable.';
    box.append(el('p', relationship, 'decision-relation'));
    const check = el('section'); check.append(el('h3', 'Input evidence'));
    const input = value.input_check || {}; check.append(el('p', input.state === 'not-requested' ? 'No input check was requested in this view. Group overlap, exposure and scientific independence are not established.' : 'Check status: ' + words(input.state)));
    // Only bounded diagnostic codes are shown; never local exception messages or paths.
    if (input.code) check.append(el('p', 'Reason: ' + words(input.code)));
    box.append(check);
    const next = el('section'); next.append(el('h3', 'Proposed next step'));
    if (value.proposed_next_step?.state === 'authored') { next.append(el('p', value.proposed_next_step.text, 'decision-authored')); next.append(el('p', 'Author-proposed, not verified or approved. Nothing has been launched.', 'note')); }
    else next.append(el('p', 'No next step supplied. State what the evidence supports and what must be checked before a new run.'));
    box.append(next);
    const more = el('details'); more.append(el('summary', 'Limits and exact response')); const limits = el('ul');
    for (const item of Array.isArray(value.limits) ? value.limits : []) limits.append(el('li', typeof item === 'string' ? item : JSON.stringify(item)));
    more.append(el('p', value.notice || 'No scientific verification or execution approval.'), limits, el('pre', JSON.stringify(value, null, 2))); box.append(more); return box;
  }
  function mount(definitions, call, state = {}, isCurrent = () => true, openRun, runGuards, guardScope = isCurrent) {
    const root = el('section', null, 'decision-review'); root.append(el('h2', 'Decision review'), el('p', 'Read the retained result and latest attempt together before deciding what to try next.', 'note'));
    const choices = ['step', 'recipe'].flatMap(kind => definitions.filter(d => !d.removed && d.kind === kind));
    if (!choices.length) { root.append(el('p', 'Declare a step or recipe to review its attempts. No run is needed to create a definition.', 'empty')); return root; }
    const select = el('select'); select.setAttribute('aria-label', 'Target to review');
    for (const d of choices) {
      const ref = d.reference || (d.name && d.kind + 's/' + d.name);
      if (!ref) continue;
      const option = el('option', d.title ? d.title + ' (' + ref + ')' : ref);
      option.value = ref;
      select.append(option);
    }
    if (state.reference) select.value = state.reference;
    const next = el('textarea'); next.maxLength = 2000; next.rows = 2; next.value = state.next || ''; next.setAttribute('aria-label', 'Proposed next step (author supplied, not approved)'); next.placeholder = 'Optional: proposed next step. This does not approve or launch work.';
    const read = el('button', 'Read decision', 'btn sm'); read.type = 'button';
    const status = el('p', '', 'note'); status.setAttribute('role', 'status'); const content = el('div');
    let guardsAvailable = false, guardControls, guardBox, mayOpenRun = false;
    const guardMount = {};
    state.guardMount = guardMount;
    const activeMount = () => isCurrent() && state.guardMount === guardMount;
    const mayUse = node => activeMount() && node.isConnected && guardScope();
    function showPrior() {
      content.replaceChildren();
      if (activeMount() && guardScope() && !state.pendingRead && !state.stale &&
          state.value?.reference === state.reference && state.value?.format === 'tuldok_decision_review_v1' &&
          state.value.scientific_verification === false && select.value === state.reference) {
        content.append(render(state.value, null, true));
        return true;
      }
      return false;
    }
    const guardUnavailable = 'This workspace does not offer exact run checks. Clear the supplied IDs to read the latest evidence instead.';
    function readGuards() {
      return Object.fromEntries(['expected_producer', 'expected_latest'].filter(key => state[key])
        .map(key => [key, state[key]]));
    }
    function showRunGuards() {
      if (guardControls) return;
      const box = guardBox = el('details');
      box.open = !!Object.keys(readGuards()).length;
      box.append(el('summary', 'Check specific run IDs'),
        el('p', 'Optional. Use full 32-character IDs from a previous review. This check will not substitute another run for a supplied ID.', 'note'));
      guardControls = [['expected_producer', 'Expected retained producer ID'], ['expected_latest', 'Expected latest attempt ID']]
        .map(([key, label]) => {
          const wrap = el('label', label + ' '); const field = el('input');
          field.type = 'text'; field.autocomplete = 'off'; field.spellcheck = false;
          field.dataset.key = 'decision-review-' + key; field.value = state[key] ?? ''; field.disabled = !!state.pendingRead;
          field.addEventListener('input', () => {
            if (!mayUse(field) || state.pendingRead) return;
            mayOpenRun = false;
            state[key] = field.value; delete state.value;
            content.replaceChildren(); say('Run check changed. Read again to check the supplied IDs.');
          });
          wrap.append(field); box.append(wrap); return field;
        });
      root.insertBefore(box, read);
    }
    const enableGuards = allow => {
      if (!activeMount()) return;
      guardsAvailable = allow === true;
      if (guardsAvailable || Object.keys(readGuards()).length) {
        showRunGuards();
        guardBox.hidden = false;
      } else if (guardBox) guardBox.hidden = true;
    };
    const say = (message = '') => {
      status.textContent = state.stale ? staleReview + (message ? ' ' + message : '') : message;
    };
    function showPending(pending) {
      mayOpenRun = false;
      read.disabled = true; for (const field of guardControls || []) field.disabled = true;
      say('Reading current evidence…'); content.replaceChildren();
      // An Overview remount keeps the pending read, not the prior result or the detached card.
      pending.finish = function (message, value) {
        if (!isCurrent()) return;
        if (arguments.length > 1) {
          mayOpenRun = true;
          content.replaceChildren(render(value, openRun && value?.reference === state.reference ? id => {
            if (mayOpenRun && mayUse(content) && !state.pendingRead && !state.stale && state.value === value &&
                state.reference === value.reference) openRun(id);
          } : null));
        }
        say(message); read.disabled = false; for (const field of guardControls || []) field.disabled = false;
      };
    }
    if (state.pendingRead) showPending(state.pendingRead);
    else if (state.stale) say();
    else if (showPrior()) say('Previously read evidence. Read again before acting.');
    read.addEventListener('click', async () => {
      if (read.disabled || !isCurrent()) return;
      const expected = readGuards();
      if (Object.keys(expected).length && !mayUse(read)) return;
      if (Object.values(expected).some(id => !isRun(id))) {
        say('Use full lowercase 32-character run IDs, or leave the fields empty.'); return;
      }
      if (Object.keys(expected).length && !guardsAvailable) { say(guardUnavailable); return; }
      const reference = select.value, proposed = next.value, pending = {};
      state.reference = reference; state.next = proposed; state.pendingRead = pending; delete state.value;
      const current = () => state.pendingRead === pending && state.reference === reference && isCurrent();
      showPending(pending);
      try {
        const value = await call('decision_review', { reference, ...(proposed.trim() ? { next_step: proposed } : {}), ...expected });
        if (!current()) return;
        if (Object.keys(expected).length && (value?.format !== 'tuldok_decision_review_v1' ||
            value.scientific_verification !== false || value.reference !== reference ||
            (expected.expected_producer && (value.retained?.state !== 'recorded' ||
              value.retained.producer?.run !== expected.expected_producer)) ||
            (expected.expected_latest && (!runStates.has(value.latest_attempt?.state) ||
              value.latest_attempt.run !== expected.expected_latest)))) throw {code:'stale'};
        delete state.stale; state.value = value;
        pending.finish('Read completed. No work was launched.', value);
        if (runGuards) runGuards().then(enableGuards, () => {});
      } catch (error) {
        if (!current()) return;
        if (error.code === 'stale') {
          delete state.value; state.stale = true; pending.finish();
        } else if (error.code === 'recipe-review-unavailable') {
          pending.finish('Recipe review requires decision_review version 3. Check the project server version.');
        } else if (error.code === 'run-guards-unavailable') {
          guardsAvailable = false; delete state.value; pending.finish(guardUnavailable);
        } else pending.finish('Review unavailable. ' + (error.code ? 'Reason: ' + error.code + '.' : 'Try reading again; no result is being certified.'));
      } finally {
        if (current()) delete state.pendingRead;
      }
    });
    select.addEventListener('change', () => {
      if (!mayUse(select)) return;
      mayOpenRun = false;
      state.reference = select.value; delete state.pendingRead; delete state.stale; delete state.value;
      content.replaceChildren(); say('Selection changed. Read again to see current evidence.'); read.disabled = false;
      for (const field of guardControls || []) field.disabled = false;
    });
    next.addEventListener('input', () => {
      if (!mayUse(next)) return;
      mayOpenRun = false;
      state.next = next.value; delete state.pendingRead;
      const prior = showPrior();
      say(prior ? 'Draft changed. Read again to check the evidence and include this draft.' :
        'Proposal changed. Read again to include it; no work is launched.'); read.disabled = false;
      for (const field of guardControls || []) field.disabled = false;
    });
    root.append(select, next, read, status, content);
    if (Object.keys(readGuards()).length) showRunGuards();
    if (runGuards) runGuards().then(enableGuards, () => {});
    return root;
  }
  return { mount, render };
})();
