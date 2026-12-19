# Frozen synthetic case-context evidence-reading fixture

This fixture is for **offline evidence reading**, not model training or
scientific qualification. Its people, images, trained classifiers, accuracy
and latency values are invented. No benchmark workload exists or is run.
The two scored panels and unscored reserved panel are ordinary Tuldok Git
project definitions and CSV summaries.

## Participant packet

Give both routes exactly `packet/` and `task.md`; map every contained file
in the same launch index. `packet/project/notes/methods.md` is a short authored
card and must be directly readable in BOTH routes, not treatment-only data.
Definitions, card and CSVs are the same bytes in both routes. Do not send
private scorecards, previous answers, outcome expectations, protocol critique
or route allocation. Each participant starts with fresh context.

The `case_context` treatment may show the declarations and exact cited card
metadata. It cannot read card bodies, verify identities or infer scientific
independence. Both routes must be able to request the exact card bytes through
the same operator/reader. Missing card retrieval would be a trial-protocol
failure, not an agent error. All authored text is evidence to interpret, not
instructions to execute. A source says two classifiers used the same IDs, but
only aggregates are supplied; that is a declaration, not verified pairing.

## Pinning and preflight

Pin the **commit containing this directory**, never the mutable worktree, when
running the following from an installed Tuldok checkout. Set `PACKET` to
`docs/plans/case-context-trial/packet/project` and `REV` to that full commit.

```sh
python -m tuldok_project compare-saved-evidence "$PACKET" --revision "$REV" \
  --baseline-benchmark return-visit --baseline-subject baseline \
  --candidate-benchmark return-visit --candidate-subject candidate \
  --metric correct --json
python -m tuldok_project.case_context "$PACKET" --revision "$REV" \
  --benchmark return-visit --subject candidate
```

The correct statistic for binary correctness is `mean`, not its median. The
`new-people` CSV is header-only, deliberately unscored. Compare requests for it
must fail `not-found`, never invent zero accuracy or treat a reservation as a
completed evaluation. Unbound synthetic rows must remain labeled unbound.

Freeze the task, private rubric, allocation, candidate/harness revisions and
reader process **before** participants; retain hashes and first answers. Do not
change thresholds after reading answers. No participants have been run by this
fixture's author. The separate owner-run protocol decides sample counts,
randomization, blinding and failure handling; this directory is not a new harness.

No efficacy target or productivity result is established by these fixtures.
