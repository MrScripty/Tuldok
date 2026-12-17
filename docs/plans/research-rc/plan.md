# Research release candidate

**Complete** · All six gates accepted for the local Linux CPU candidate.
[Acceptance report](reports/acceptance.md) · [Ledger](execution-ledger.md) · [Issues](issues.md) ·
[Beta report](../reproducible-research/reports/acceptance.md) · [Decisions](../../decisions/)

A researcher starting from an empty directory or trusted Git tree should be able
to understand, author, test, run, diagnose, change, publish and independently
repeat a study from the graphical workspace. Keep the existing project contract,
owner approval and local execution model. No downloads, hosted services, upstream
changes or edits to existing catalogs or research products. Use disposable storage
and installed or cached dependencies. The candidate is a local source revision.

I own serial integration of private local review branches above the two beta
tips in the ledger. Retain the worktrees and branches for maintainer review
until upstream disposition. Keep each successor on its verified prerequisite.
The lab branch starts at the lab beta and uses the platform through its public
project contract. No release publication. Revisit sequencing or ownership if a
gate exposes a new dependency, compatibility issue or need for more authority.

## Acceptance gates and allowed changes

The [ledger](execution-ledger.md) records the evidence for I, R, W, A, P and V.
Run automated tests and inspect results on Linux with Git,
Python 3.12 and private PostgreSQL 16. GUI gates use local Chromium and the
desktop picker. R additionally uses the installed CPU lab environment and Cargo.
Each milestone also owns this plan directory, corresponding contract and README
sections and focused tests for its changed modules. Record detailed evidence in
reports as the gates run.

|Gate and state|Change and boundary|Observable evidence|
|---|---|---|
|I Accepted|tuldok_project/{builds,adoption,integrity,steps,snapshot,assessment}.py and tests/test_tuldok_project_{builds,adoption,assessment,steps,integrity,snapshot}.py|Real builds and mutations. Equal-length corruption or unknown Git comparison cannot match or publish. Only dependent jobs run. Titles schedule none.|
|W Accepted|static/project-workspace/, tuldok_project/{workspace,service,operations,desktop,desktop_git,plan,builds,environments,build_requests}.py, tests/*project*|Browser and picker workflow. Create, import, annotate, curate, connect custom source and runtime, test, train, branch, recover, chart, compare and reopen. Show prerequisites, progress, estimates and reasons.|
|A Accepted|app.py, static/project-workspace.html, static/project-workspace/, tuldok_project/{case_inspection,assessment,comparing,benchmark_evidence,charts,service,operations}.py and tests/*project*|Browser trace from plotted result to criteria, cases, predictions, reference, outliers, first failure, source and settings. Missing evidence explains recovery.|
|R Accepted|Lab only, surrogate/{experiments,tests}/, projects/surrogate-lab/{benchmarks,models,recipes,results,steps,notes,charts}/, docs/, README.md|Managed CPU replay of shear-resolution-v2 and new bounded acceleration experiment with preregistered question, baseline, criteria and reported findings.|
|P Accepted|tuldok_project/{desktop_git,desktop,check,store,workspace}.py, static/project-workspace/, tests/*project*, examples/|Create unrelated ML study from empty Git, publish via real controls, transfer reviewed source and annotations, reconstruct in second empty installation. Match tolerances, unchanged replay schedules zero.|
|V Accepted|tests/*project*, docs/, README.md|Isolated committed candidate. Check installation instructions, affected regression suite, both workflows, tracked files, revision availability and merge order. Record platform, hardware and user limits.|

## Composed design review (applicable)

Project authors own inputs, code, parameter meanings, objectives and findings in
Git. At run completion the builder owns local product identity beside its existing
run record. Freshness binds this identity to selected inputs, code and runtime at
plan, use and assessment time. File verification can fail independently of Git
comparison. Neither failure can become evidence of a match. A digest change
affects the integrity reader and producers, a new algorithm changes project code,
and a new chart changes the workspace. Only the integrity module needs filesystem
and cache details. Removing it would duplicate content checks across managed
builds, adoption and import. The planner propagates existing causes and the
assessment service remains the single owner of comparisons. Clients consume
their results and preserve missing states. Keep mutable UI selection separate
from saved definitions. Retain one worker, database, graph and publication path.
Reassess before introducing another permanent mechanism or changing this division.
