# Cold research handoff fixture (no participant result)

This is an unseen, authored synthetic service-latency scenario. It contains no
real service, trained model, traffic, executable benchmark or measured result.
It tests whether portable evidence can support continuing a research question,
not whether a numerical or ML claim is correct.

## Portable two-commit history

The first commit records the ordinary project definitions, methods and summary
CSVs. The second adds a report **generated through the existing public CLI**,
Git-tracked rationale and two equal-fact handoff renderings. The JSON handoff
is an experiment input, not a Tuldok schema or an implemented feature. Both
handoffs contain the same ten string values; only their presentation differs.
No agent trial has been launched or scored by this fixture.

From this checkout, with compatible Python dependencies already installed:

```sh
python -m tuldok_project compare-saved-evidence \
  docs/plans/cold-handoff/packet/project \
  --check-review docs/plans/cold-handoff/packet/evidence/comparison.json --json
```

The same invocation works after a fresh local clone/move with the installed
runtime and pinned Git history. No store, database, network, evaluation or
project execution is needed. A successful recheck proves report consistency
against Git, not actual latency, pairing, causality or an independent agent's
ability to continue. Changed saved values are refused. Dirty working CSVs do
not override committed evidence. No matched-cache result exists.

The regression test also builds a **local Git bundle containing the two fixture
commits** with their base as a prerequisite, fetches that base locally into an
empty recipient and then fetches the bundle. This is an offline portability
check, not a distribution format for end users.

## If publishing with a commit-recreating connector

Do not publish only the final tree: its report pins the first commit. Publish
the evidence commit first and retain its history. If its public SHA differs,
fetch that approved exact commit into the local repository through the ordinary
supported Git path; regenerate `packet/evidence/comparison.json` with
`compare-saved-evidence --revision PUBLIC_SHA --baseline-benchmark archived-cold
--baseline-subject baseline --candidate-benchmark archived-warm
--candidate-subject parser --metric latency_ms --save-review NEW_FILE --json`,
then replace the reviewed report and revision references in both handoffs and
`project/notes/decisions.md`. Re-run fresh-clone/bundle/tamper tests before
publishing the second commit with that exact public evidence parent. The saved
report's `project_path` must remain `docs/plans/cold-handoff/packet/project`.
Never silently substitute a missing revision or fetch during a report check.

## Possible later diagnostic, not performed here

Give two fresh agents the same files, runtime, budget and neutral task, with
one equally short handoff rendering each. Freeze the assignment and scoring
before either starts. Ask each to verify one observation from Git, identify
already-completed work not worth repeating unchanged, state the unresolved
explanation and propose a small discriminating control plus an inconclusive
case. Grade correctness before comparing requests/bytes. One pair cannot
establish a product advantage; an equally good Markdown handoff argues against
adding a schema. Keep rubrics and answers out of the participant file inventory.
