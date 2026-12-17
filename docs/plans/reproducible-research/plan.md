# Reproducible research through a project folder

**Status** Verified for the requested representative workflow on Linux. The researcher narrowed the reproduction requirement to one study and stopped additional downloads on December 12. See the [acceptance report](reports/acceptance.md) and [known limitations](issues.md).

## Scope and decision

A researcher can start from a Git clone, understand, inspect, reproduce, change, evaluate and share research from the graphical workspace. Tuldok owns validated definitions, execution, local storage and analysis. The Rheon Surrogate Lab owns fluid science. Keep historical findings visible with explicit exceptions only for irrecoverable inputs. Support different frameworks, architectures and domains. Git holds code, declarations, human decisions and concise findings. Machine-specific inputs, generated annotations, training products, field arrays, measurements and run history stay local.

Use the existing project service, planner and authenticated workspace. Preserve owner approval of code execution. Keep one serial integration owner and verify changes in disposable clones with separate PostgreSQL, project home and settings. Never use the operator's catalog for tests. The [folder contract](../../contracts/project-folder.md) governs persisted input. Extend it additively, with explicit rejection by readers lacking new vocabulary. Preserve support for existing projects. [Decision records](../../decisions/) hold durable cross-boundary decisions.

## Acceptance and order

The [ledger](execution-ledger.md) records the checks for each gate. Tests used real Git, PostgreSQL, isolated project storage, the worker, Chromium, a virtual display, CPU computation and an available CUDA device.

|Claim|Kind|Observable gate|
|---|---|---|
|Fresh|System and user workflow|Install from documented inputs and open the cloned lab with empty storage. No original database, generated bank, weights or local paths required.|
|Explore|User workflow plus manual review|Find objectives, group history, dependencies, model cards, findings, data, plots, exceptions and benchmark relationships directly from the page.|
|Reproduce|System and user workflow|Regenerate required inputs, train and evaluate a representative study from an empty installation. Match its published comparisons within declared tolerances and distinguish a scientific miss from a build failure.|
|Develop|User workflow|Create, edit, branch and save, annotate and curate, plan and run, inspect resource use and errors, compare models statistically, record findings and iterate.|
|Select|Integration and system|Build individual components and selected experiments. Plan the entire project, review blocked chains, exercise the full path on a small independent project and verify exact work after losing a product.|
|Collaborate|System and user workflow|Commit a new study in a test repository, clone to a second empty installation, run and compare to the published result.|
|Portable|Contract and system|Review tracked tree sizes, generated files and required inputs in both clones after running, saving and sharing.|
|General|User workflow|Develop and reproduce a non-fluid ML project on the same platform without changes to platform logic.|
|Reliable|Integration, system and user workflow|Run affected automated suites and independent installation guide, recover from interruption, unavailable inputs, conflicting saves and failed or incomplete results.|

## Milestones

Write sets are repository relative. Lab paths below refer to the separate rheon-surrogate-lab checkout. Each milestone includes its focused tests under tests/ or lab surrogate/tests/, this plan directory and affected contract sections. Confirm specific paths before each slice. Replan if a gate disproves an ownership or compatibility assumption, or execution, data retention, safety or required hardware changes.

1. **M1 Verified** Restore clone execution. Tuldok tuldok_project/builds.py, tests/test_tuldok_project_builds.py, docs/contracts/project-folder.md. Lab surrogate/bench/results.py, surrogate/tests/test_packet.py, surrogate/experiments/full_taylor.py, surrogate/tests/test_full_taylor.py and the two full Taylor source lists under projects/surrogate-lab/{recipes,steps}. Prove source identity for a real archive, scratch behavior, recovery of the failed step and both studies through the planner. Supports Fresh, Select, Reproduce.
2. **M2 Verified for two studies** Independent scientific assessment. Extend tuldok_project/{schemas/benchmark.schema.json,check.py,builds.py,store.py,snapshot.py,result_rows.py,operations.py,service.py,__main__.py}, add tuldok_project/assessment.py, integrate in static/project-workspace/{tabs.js,base.css}, both READMEs and lab projects/surrogate-lab/benchmarks. Check independent expected values, tolerance boundaries, coverage, local provenance, stale results, successful negative findings and save/reopen in CLI and browser. Supports Reproduce and Reliable.
3. **M3 Verified** Make dependency status trustworthy across the project. Inspect tuldok_project/{graph.py,plan.py,builds.py,snapshot.py,environments.py,build_requests.py,assessment.py} with missing output, external input, environment, partial failure, interrupted process and independent branch scenarios. Verify Select and recovery.
4. **M4 Verified** Complete the graphical lifecycle. Use app.py, tuldok_project/{desktop.py,folder.py,__main__.py,host.py,service.py,operations.py,workspace.py,store.py,snapshot.py} and static/project-workspace/ for project entry, authored work, discovery, execution and feedback. Exercise Explore and Develop including keyboard actions in a real browser. The local desktop chooses filesystem paths and starts the existing single-project host. No browser or remote agent gains authority to select arbitrary filesystem paths, create Git repositories or export history.
5. **M5 Verified for representative reproduction** Lab projects/surrogate-lab/, scripts/, surrogate/, README.md and docs/. Exercise the full chain for a representative study, keep exclusions visible, separate generated data from case summaries and verify portable sharing. Further portfolio reproduction is outside the revised gate.
6. **M6 Verified** Independent collaboration and generality. Tuldok examples/, tests/, README.md and docs/contracts/. Replay a changed study with fresh local state and a substantially different project. Run the complete acceptance matrix including recovery and document setup and limitations.

## Composed design review (applicable)

* Project authors choose scientific questions, commands, sources, metrics, criteria and findings in Git. A local owner connects runtimes and approves work. The existing planner orders declared inputs. Build preparation binds the revision when it constructs the command. Sharing a snapshot identity avoids making every research command depend on a Git checkout. Scratch state remains visibly separate.
* Build identity, measured data and interpretation have different lifetimes. A selected product must be current for a reproduction claim. Published expectations must survive a local refresh. Changing criteria should require assessment alone. Changing solver code requires its consumers. Presentation details belong to the workspace alone.
* A common assessment operation should contain matching, coverage and decision logic. The CLI and page consume its observations. Removing it would make both clients interpret results and local freshness. Reuse schema validation, summaries and project locks. Avoid a second execution service, history store or independent version of a run graph.
* The lab and a second domain exercise the same command and product contracts. A new solver changes the lab alone. A new assessment rule changes the schema, shared assessment and rendering evidence. Missing external resources must leave existing findings inspectable. Revisit composition before adding new durable state or execution authority.

[Audit](reports/baseline.md) · [Issues and owners](issues.md) · [Execution ledger](execution-ledger.md)
