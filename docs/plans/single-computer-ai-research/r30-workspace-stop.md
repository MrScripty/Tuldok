# R30 · Ask a live trainer to save and stop

## Protocol

At 8ec7da1d the [checkpoint stop](../../contracts/project-folder.md#stopping-at-a-safe-training-boundary)
was available from the CLI. Require the same request in Train and through
authenticated agents. Keep ordinary cancellation available. Require the
full run ID, a matching registration, cancel permission and an audit trail.
Check read-only discovery, stale registrations, repetition and reload
while waiting. Verify the resulting checkpoint and continue from it in
the UI. Exercise both desktop and phone widths.

## Results on 30 December 2026

The first service test returned an unknown operation before the permission
check. The new operation refused an agent with inspect and execute scopes,
a short ID, a finished run and mismatched registration. Two requests with
cancel permission created one pending request and two audit entries.
Reading progress created no request.

Chromium opened a real CPU trainer before registration at 1440 pixels.
The action appeared on the next live read after registration. At 390
pixels, opening confirmation left the trainer ready. After confirmation
and reload, Train still showed the pending request. Releasing the trainer
produced a verified step 4, no gap from its last log and a cancelled run
without a product. Reviewing and approving that exact save led to a child
with the expected parent and checkpoint identity, confirmed restoration
and a first new log at step 5. The first browser check read recovery from
the run detail. The corrected test uses the training response.

The fixture serializes a step counter. This tests the request and recovery
workflow. It cannot establish optimizer equivalence, a GPU stop latency
or the cost of an interrupted write. See also the
[decoder interruption](r28-interrupted-save.md) and
[deadline tests](r28-deadline-stop.md).

The first CI run exposed a stale count in the study handoff test.
The full menu grew from 126 to 127 actions. The scoped study menu
kept its 14 actions. The test now checks that only the full menu
exposes the checkpoint stop request. With the locked agent dependencies,
76 tests passed and one was skipped. Both menus passed the handoff
test.

## Repeat

Use a private PostgreSQL database and project home, hide CUDA and set
PYTHONPATH to the checkout and its tests directory. Use the agent test
environment for the second command and separate databases for the two
browser scripts. The checks passed with 105 service and HTTP suite tests,
104 agent suite tests, 19 JavaScript tests and both browser scripts.
The actions script exercised 16 intentional refusals.

```sh
python -m unittest test_tuldok_project_service test_tuldok_checkpoint_stop test_tuldok_project_http test_workspace_contracts
python -m unittest test_mcp_stdio test_mcp_observer test_agent_api test_agent_negotiation test_agent_project_cli test_agent_http
node --test tests/test_workspace_reads.cjs tests/test_workspace_approval_summary.cjs
node tests/browser_project_workspace_training.cjs --shots "$OUT/training"
node tests/browser_project_workspace_actions.cjs --shots "$OUT/actions"
```
