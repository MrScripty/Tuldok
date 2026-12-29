# A35 · Discover a committed study for an ordinary benchmark

The [training-head handoff](https://github.com/MrScripty/Tuldok/pull/470)
recovered the question, protocol and results on a fresh clone. Yet
`tu experiment-notes project` reported an empty list at the same
commit. The list only considered definitions created under exp_*
names. Users authoring their own Python scripts can choose other names.

## Reproduction and checks on December 29, 2026

In the private handoff-jepa-head-2026-12-29 collection, clone
study.bundle at d19f77c. Inside the clone run the following commands.

```sh
tu experiment-notes project --json
tu saved-case project --protocol protocol.md --summary
```

At 3734cd3b the first command gave no reports and zero omissions.
Two new tests reproduced the issue on a custom step and benchmark.
With the fix on 172f13af, CLI JSON and v1.read_experiment_notes both
returned one unchecked Overview report. Its text matched the committed
study exactly. The listed target was benchmarks/test. No new report
path was searched for individual custom names. Only the fixed project
study is eligible. This listing still requires owner access when served.

The connected research summary supplied the same checksum. The
separate verification matched all eight producer IDs and 6,144
observations. It reported no declared objective and left interpretation
unchecked. The original run inventory remained byte-identical.

Fifty focused tests passed, including refusal of agent access, no
product read for owner discovery, unrelated prose, damaged receipts,
foreign projects, uncommitted edits, symlinks, over-limit notes and
priority for the existing 32 named reports. Use a disposable PostgreSQL
database and put the repository and tests on PYTHONPATH.

```sh
python -m unittest test_tuldok_project_experiment_notes test_decision_proposal_surface \
  test_tuldok_study_protocol test_project_study_check test_study_findings \
  test_tuldok_project_service.Reads.test_experiment_notes_require_owner_and_never_open_products
```
