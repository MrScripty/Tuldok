# Single-computer research

[Progress and remaining checks](status.md) · [Goal and full scope](../../goals/single-computer-ai-research.md) · [Issues](issues.md)

Status Active. Acceptance pending. R4 covers the integrity of interrupted
continuations and recovery reports in the CLI, service and workspace.
R4a verifies exact recovery of the 50.56M CPU decoder. R5 covers
checkpoint selection, review and deferred approval in Train.
R6 covers service loss during a PyTorch save and R6a covers the GPU
reservation during cleanup with a CPU stand-in.
R7 verifies explicit continuation from the interrupted run's commit.
The [decoder trial](r7-recovery.json) preserved three later trainer
versions and matched the direct control through update 48.
R8 exercises actual CPU allocation failure and a full private volume
during saving, staging and outcome publication on Linux.
Dataset safeguards have evidence through D12, including
[offline image review](d9-review.html), a [1 GiB corpus check](d10-corpus.json)
and [overlap in the decoder's validation cases](d11-decoder.json).
The [sensitivity check](d12-sensitivity.json) keeps the same four
reference CPU fits and reports the full panel and both partitions.
C1 covers project contract
compatibility. Indexed inspection has CPU evidence through M3. M4 links
two decoder checkpoints to validation changes, attention and exact
update replays. [Open the offline comparison](m4-reference.html).
M5 verifies [full local scans](m5-scans.json) through one billion
BF16 values per model and finds a single change missed by sampling.
G1 through
G1b cover GPU admission, wait visibility and device masking with CPU stand-ins.
G2 through G2b cover ordinary CUDA declarations, trials and committed
worker execution with simulated hardware and real CPU-only torch refusal.
G3 covers monitored builds, estimates, sweeps and serving with simulated
memory pressure and driver failures. G14 verifies a short managed CUDA
calculation alongside a desktop client. L3, I4 and S2 cover sustained
training and replay on the shared 24 GiB GPU.
G4 covers trainer timing and budget projections with two prospective
CPU pilots. G5 covers phase storage attribution with CPU PyTorch and
scripted allocator counters. G6 covers fixed-cadence validation and
snapshot forecasts on CPU. G7 covers exact matching under a declared
fixed training cost. G8 adds budget comparisons and repeat forecasts in
Train. Both [single](g8-pilots.json) and [repeated](g8-repeat.json)
CPU forecasts missed the timing threshold. G9 separates measured work
from overhead and compares [four rounds of forecasts](g9-calibration.json)
under low CPU pressure. G10 verifies [rotating checkpoint costs](g10-decoder.json)
for a prospective 96-update CPU decoder fit. G11 verifies early stopping
with sparse validation logs and reused trials. G12 reproduces those
decisions in [two small CPU decoder searches](g12-halving.json).
Cancellation lagged the cutoff by 27 to 135 logged updates. G13
reduced the [median gap](g13-cancellation.json) from 68 to 14 updates
in paired CPU runs. The median monitored full fit took 3.24% longer.
W2 protects comparisons with a single shared
measurement. W3 covers paired fit, case, source and session estimates
and replay of eight small CPU fits. W4 covers matched multi-seed
studies with validation, final evaluation, case regressions and a
clean replay of twelve CPU fits. W4a checks cross-arm thread settings.
W5 verifies crossed comparisons across seeds and cases or independent
sources. The [coverage check](#w5-coverage-check) quantifies sensitivity
to the number of fits and the structure of the variation.
L1 covers a 50.56M decoder with short CPU runs, paired attention masks
and an exact direct control. L3 verifies [eight full CUDA fits](l3-results.json)
of the 50.76M decoder, including continuation and fresh replay.
L2 measures [eight 50.56M CPU fits](l2-decoder.json). Recomputing
activations reduced median managed peak RSS by 2.81% and training
throughput by 27.53% at context 128.
I1 covers conditional image generation on CPU, including direct and
managed training, two interruption checks and same-host reproduction.
I2 compares [three sampling methods](#i2-results) on those architectures.
I4 verifies [eight CUDA fits and replay](i4-results.json) with EMA weights.
S1 covers a controlled world model on CPU through recovery, interactive
forecast inspection, fresh local replay and 192-step extrapolation.
S2 verifies [eight full CUDA fits](s2-results.json), exact checkpoint
continuation and a held-out comparison on the same task.
F1 exercises the additional model families and a separate extension
on CPU. A1 verifies adoption of an existing Python fit with reviewed
package pins. A2 checks installation, prerequisites and an automated
two-installation handoff. B1 compares CPU iteration against direct
PyTorch and DVC. The decoder missed the throughput target in two
shared-host trials. B2 verifies CLI case inspection on those products.
B3 reached 93.2% of direct median throughput with fixed CPU affinity.
One round still missed 90%. B4 verifies the ranking of paired
regressions in six quick study panels. B5 brings that ranking to the
workspace and Python client. B6 measured decoder throughput on the GPU.
B7 through B9 compare nine full trials per study with direct PyTorch
and DVC. Median sustained rates relative to direct training were
[97.2% on transport](b7-transport.json), [100.6% on images](b8-images.json)
and [99.6% on the decoder](b9-decoder.json). Automatic checks for note
edits took less time than DVC in each study. First results and
evaluator changes took longer than direct Python. Independent users
and measured researcher time remain outstanding.
The repository goal owns
the remaining outcomes. Expand this plan at the next boundary with concrete
write sets and gates before starting those changes.

The integration owner works serially in this checkout. Use isolated Git
projects and disposable PostgreSQL on Linux for tests. CPU work is unblocked.
The user authorized GPU testing after the display failure. Keep bounded
attempts, desktop headroom, monitoring and stop conditions in place.
Do not change the display or driver.

## Branches and review

Start new changes from current `main`. Commit coherent tested changes
as work proceeds. Use one small branch and a separate PR to `main`
for each logical change. Wait for dependencies to land before opening
a dependent PR. Merge each ready PR after its CI passes and confirm
the resulting tree. Preserve the evidence in the repository.

The initial CPU work started at `da1b94b2` and incorporated usage timings
and Compose installation from `main` at `1b3d8952`. The original
integration branch and `main` had identical tips. PR #312 landed
directly on `main` at `90e863de`. For the existing chain through #323,
move one PR at a time to `main` after its predecessor lands. Verify
the original parent and the new base have identical trees and check
the diff before merging. If they diverge, review and test the combined
change first. No combined integration PR is planned.

## Milestones and acceptance

Each slice owns its entries here and in the issue list. R1 and D1 include
their sections in `docs/contracts/project-folder.md`. No history rewrites,
automatic rebuilds or changes to existing product bytes.

| ID | State | Goal, owner and write set | Gate and status |
| --- | --- | --- | --- |
| R1 | Verified | In `tuldok_project/builds.py` apply the established explicit-source completion check to training recipes. Align `tuldok_project/plan.py` and `docs/decisions/project-finished-commands.md`. | Automated system tests in `tests/test_tuldok_project_completion.py` retain original provenance and reusable products across unrelated dirty, staged and committed edits. Reject changed dependencies, damaged execution snapshots and new launches without fresh approval. |
| D1 | Verified | In `tuldok_project/steps.py` group exact content at freeze. In `tuldok_project/dependencies.py` and `tuldok_project/builds.py` invalidate old committed and scratch split evidence. Preserve deterministic ordering and single-split behavior. | Focused tests passed. Automated focused and integration tests in `tests/test_tuldok_project_steps.py` with local files, Git and PostgreSQL. Identical documents cannot cross a boundary, including the two-record case. Old affected products need review before reuse. |
| W1 | Verified | In `examples/tiny-project/code/bench.py`, `examples/tiny-project/project/benchmarks/held-out.json` and `examples/tiny-project/README.md` retain raw pass timings and publish a single aggregate per subject. | Passed. Automated test in `tests/test_tuldok_project_wave_timing.py` through the results reader and comparison intervals. Verify 400 errors, one timing, 50 raw passes, no timing interval and unchanged chart metric. Check both subjects on CPU. |
| M1 | Verified | In `tuldok_project/inside_arrays.py` and `tuldok_project/inside_weights.py` decode BF16, stream direct SafeTensors comparisons and expose coverage. Update `docs/contracts/project-folder.md`. | Passed. Tests in `tests/test_tuldok_project_weights.py`, HTTP error response cleanup in `tests/test_tuldok_project_inside.py` and an isolated CPU measurement in `scripts/check_weight_comparison.py`. Require 77 of 77 tensors and 20,029,440 of 20,029,440 matching parameters in BF16 and FP32, relative L2 error below 1e-12 against an independent calculation. Target less than 128 MiB process peak RSS for direct files on Linux, including 100M parameters. No change to pickle policy or archive limits. |

The first four changes reuse existing interfaces and storage. Existing
build verification, dependency capture, freeze, benchmark and model inspection code own the decisions. They
need no new service or concurrency mechanism.
Revisit if a different evidence representation, cross-process coordination
or a new split specification is necessary. Stop and replan if accepting
edits weakens immutable archive checks, if a valid previous result is lost,
or if allocation silently changes unaffected splits.

## Evidence

2026-12-26, working tree based on `da1b94b2`, Linux, Python 3.12, temporary
Git repositories, disposable PostgreSQL 16 and CUDA hidden. Run with
`PYTHONPATH=tests:.` and the temporary cluster's environment.

- R1 reproduced a rejected fit on an unrelated evaluator commit before the fix.
  `.venv/bin/python -m unittest test_tuldok_project_completion` passed 15 tests.
  `.venv/bin/python -m unittest test_tuldok_project_dependencies test_tuldok_project_build_requests test_tuldok_project_builds test_tuldok_project_plan`
  passed 165 tests. The concurrent worker uses a CPU stand-in trainer.
- D1 reproduced a two-copy split and a stale scratch freeze reported as built.
  The ten tests in `test_tuldok_project_steps.Freeze` passed. Coverage is exact
  bytes and UTF-8 text. Shared source lineage and near duplicates remain open.

- D1 regression runs passed. The steps, dependencies and curation modules
  passed 106 tests before the last edge cases. The completion, steps,
  comparing, working_retry and result_rows modules then passed 133 tests.
  These are overlapping suites, all named with the `test_tuldok_project_` prefix.
- W1 reproduced 400 reported timing observations for one session. With an
  isolated torch 2.14.0+cpu and NumPy 2.3.5 environment, both tests in
  `python -m unittest test_tuldok_project_wave_timing` passed. The 100-update
  model and zero predictor gave 0.0718 and 0.8707 median RMSE respectively.
  Each yielded one timing with no interval, and 400 errors with an interval.
  `python -m tuldok_project check examples/tiny-project/project` was clean.
  These are CPU regression measurements only.

### R11 · Keep completed evaluations and dataset commands across unrelated edits

Extend R1 to an already launched custom dataset or benchmark command
with declared sources. Build completion owns the decision in
`tuldok_project/builds.py`, the completion tests, project contract and
finished-command decision. Start from `7c3bcce8`. Reproduce loss in an
isolated worker, then check dirty, staged and committed edits. Require
the original execution revision, intact results and no redundant rebuild.
Reject changes to direct and upstream inputs and damaged archives.
Stop the next launch when its approval is stale. Keep built-ins, scratch,
estimates and partial recovery unchanged. Run project regression tests
and a real CPU evaluation against a direct control before acceptance.

#### R11 verification

On December 28, 2026 with Python 3.12, isolated PostgreSQL 16 and CUDA
hidden, six new worker tests failed before the fix. A tracked edit,
staging it or committing it each lost a successful dataset command and
benchmark subject. All 26 tests in
`python -m unittest test_tuldok_project_completion` with `PYTHONPATH=tests:.`
passed on `731ba895`. Changed scripts and helpers, an upstream trainer edit,
archive damage after a new commit and edited human results still prevent
publication. The first score survives an unrelated edit, the second
subject stops before launch and a fresh plan runs only that subject.

For an end-to-end check, use the quick profiles in
[`benchmark_research.py`](../../../scripts/benchmark_research.py).
Prepare each study once. Add a tracked `code/next_experiment.py` draft
and a file barrier at the start of the generated evaluator before making
the two Workflow copies. Run `first` and `evaluator` directly and with
Tuldok. Hold only the second managed evaluation, commit a revision to
the draft in its checkout and release the process. Keep the workflow's
expected revision at the approved commit through the run check. Then
advance it and request `unchanged`.

Only evaluation reran in each study, the accepted run cited its original
commit and the last request launched nothing. The data, weights, traces,
checkpoints, scores, worst two cases and comparable artifacts matched
the direct control using `verify_fit` and `verify_results`.

| Quick study | Values | SHA-256 of canonical score rows |
| --- | ---: | --- |
| Plume | 72 | `c36ee5630ff9281f8fb6e49da6c55be40557423554cb9f50198c92477df1ac97` |
| Character flow | 70 | `76c23206d7452c5a799a5ed02dab78ca7f7b65e9bbb9d79492b77d3431a202a5` |
| Byte decoder | 32 | `c6bcc527149f77cad2abe3231527f87507b46fee31737c8e985f4cc9c9acd1a2` |

These checks cover command completion on CPU. A command must still
declare inputs that cannot be detected automatically.

### M1 measurement

The original reader reported zero difference with 77 unread BF16 tensors
and refused 40,058,880 FP32 values. Synthetic pairs reproduce the tensor
and parameter counts, with exact repeated patterns for an independent
sum of squared differences. These are reader tests, not trained models.
Run each row in a fresh Linux process with
`.venv/bin/python scripts/check_weight_comparison.py --dtype BF16 --parameters 20029440`
using the indicated dtype and count. Time covers the comparison, excluding
fixture creation. Peak memory is the process high-water mark in
`/proc/self/status`, including setup. The initial `ru_maxrss` reading
included the launcher on exec, confirmed with a trivial Python process.
All rows compared 77 of 77 tensors with the exact expected difference.

| Type | Parameters per file | L2 difference | Seconds | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| BF16 | 20,029,440 | 2740.627665335078 | 2.55 | 28.8 |
| F16 | 20,029,440 | 2740.627665335078 | 2.29 | 33.8 |
| F32 | 20,029,440 | 2740.627665335078 | 2.50 | 27.1 |
| BF16 | 100,000,000 | 6123.724356957945 | 13.94 | 26.9 |
| F32 | 150,000,000 | 7500 | 27.04 | 27.3 |

A separate CPU PyTorch 2.14.0 check used two consecutive 4096 × 256
standard normal draws from a seed-7 generator, converting the first to
BF16 and retaining the second in FP32. Relative error against the float64
PyTorch vector norm of the difference was 4.24e-14.
`.venv/bin/python -m unittest test_tuldok_project_weights test_tuldok_project_inside test_tuldok_project_model_graph test_tuldok_project_fields`
passed 83 tests after closing both expected HTTP error responses in the
file route fixture. Shards, selection, sampling, exports and billion-scale
measurements remain pending.

## Checkpoint recovery

R2 is verified on local Linux. Its initial write set is `tuldok_log/checkpoints.py`,
`tests/test_tuldok_checkpoints.py`, the project folder contract, this
plan and the issue list. The integration owner will check the design
against training log readers, project integrity evidence, cancellation,
retry and product ownership before introducing a storage format.
A checkpoint must be discoverable only after all bytes are durable.
The trainer owns serialization. Tuldok must verify identity, compatibility
and integrity without unpickling. Preserve earlier published states.
Demonstrate interruption and disk-full behavior with a fresh reader in
a separate process. Keep existing checkpoint markers readable and avoid
inferring recoverability from a log entry. Approval, attempt ancestry,
retention and trajectory equivalence need separate integration gates.

### R2 design and gates

The worker runs in a fresh local output directory. The launcher sets
`TULDOK_RUN_ID`. Earlier runs keep ownership of their output trees.
Final product integrity covers every byte in those trees. Never prune
or rewrite a completed product. A training marker in the append-only log
can be missing after a crash. It cannot authorize a restore. The existing
annotate and embed retry paths copy partial outputs and allow starting
over. A trainer that requested continuation must fail closed.

Use an optional standard-library module in the existing trainer package.
The trainer serializes one opaque file per step. A versioned manifest
binds its digest and length to the step, trainer compatibility key, run
and parent checkpoint. On local Linux, sync both files and their private
directory, rename the whole directory to an immutable step slot and sync
the parent. Readers never follow links below the chosen output or scan
staging as published. Conflicting writers cannot replace an occupied slot.
After a final sync failure, surface uncertain durability and allow inspection.
Earlier formats remain usable as log markers only. A future incompatible
format needs separate recognition and cannot be silently downgraded.

Gate on real child process death during serialization, concurrent publication,
restart, simulated write and sync failures, malformed metadata and changed
payloads. Verify a selected identity and its bytes before the trainer reads.
Stop and revise if any test loses a previous checkpoint, reads staged state,
loads an incompatible attempt or requires Tuldok to deserialize trainer data.

R2b is verified on CPU in `examples/continuation/train.py`,
`examples/continuation/README.md`, `tests/test_tuldok_checkpoint_training.py`,
this plan, the issue list and the project folder contract. Use an isolated CPU PyTorch
trainer with shuffled samples, dropout, Adam, scheduler, gradient scaling
and accumulation. Interrupt mid-accumulation, resume in a fresh process
and require bitwise equality of subsequent sample indices, losses, updates,
final weights and optimizer state against the uninterrupted run. Count lost
microbatches and measure restoration time separately from process startup.

R2c is verified on local Linux in `tuldok_log/checkpoints.py`, both R2 test modules,
the continuation example, this plan, the issue list and the project
folder contract. Add opt-in retention for checkpoints published by a
single trainer writer during its own attempt. The writer may retire
only earlier entries it published, after a newer entry has been synced.
Keep checkpoints loaded from parents, unowned slots, changed or damaged
files, active readers, and all completed products outside this authority.
Refuse silent loss when retirement fails. Verify the remaining set after
reopening, injected publication failure and a competing reader.

R2d is verified on Linux with PostgreSQL. Add read-only discovery to the existing training operation
and run command in `tuldok_project/training.py`, `tuldok_project/operations.py`
and `tuldok_project/__main__.py`. Bound discovery in `tuldok_log/checkpoints.py`
and align the helper description in `tuldok_log/__init__.py`. Exercise
served and CLI reads in `tests/test_tuldok_project_training.py` and storage
limits in `tests/test_tuldok_checkpoints.py`. Require exact run ownership,
typed failure, no payload loading and no compatibility key disclosure.
Update this plan, issue list and project folder contract. Also align the
M1 coverage result declaration in operations and test the served response
in `tests/test_tuldok_project_weights.py`.

### Checkpoint evidence

2026-12-26 on `da1b94b2` with working changes, Linux and Python 3.12.
The existing logger accepted a path even when the target was missing.
The new discovery test shows that an old marker alone authorizes nothing.
Commands below used `PYTHONPATH=tests:.`, CUDA hidden and a disposable
PostgreSQL 16 instance for database tests.

- An isolated torch 2.14.0+cpu interpreter passed 25 tests with
  `python -m unittest test_tuldok_checkpoint_training test_tuldok_checkpoints test_tuldok_log`.
  Coverage includes death during serialization, competing writers, failed
  writes and syncs, altered state, incompatible selections, read pins and
  retention. Disk exhaustion used injected ENOSPC errors. The OOM test
  raised a PyTorch exception without exhausting memory.
- The example's seed-7 fit used 24 microbatches and eight Adam updates.
  All interruptions followed microbatch 10. Each new process restored
  step 8 with two accumulated gradients. Every sample, loss, rate, scale,
  update and weight digest from 9 through 24 matched the uninterrupted
  trace. All training state matched with zero tolerance at 16 and 24,
  including byte views of the tensors. The CLI walkthrough in
  [the example](../../../examples/continuation/README.md) gave an empty diff.
- The project environment passed 104 tests across training, weights,
  project service, checkpoints and reporting. The build commands, launcher
  and completion modules passed 69 tests. After tightening the staging
  check, `.venv/bin/python -m unittest test_tuldok_project_training test_tuldok_project_weights test_tuldok_checkpoints test_tuldok_project_reporting_v1`
  passed 59 tests. These suites overlap. Run inspection reads metadata
  even when a marker was never appended and reports uncertainty separately.

| Failure after step 10 | Repeated microbatches | Restore seconds |
| --- | ---: | ---: |
| Launcher cancellation through its cancel file | 2 | 0.004077 |
| Simulated PyTorch allocation failure | 2 | 0.005044 |
| Abrupt exit of the process calling the launcher | 2 | 0.004340 |

Restore time is one observation per case, from manifest inspection through
loading the trainer state and RNG. It excludes process and model startup.
The supervisor test covers caller death and the launcher's cleanup. R3
extends coverage to a new CLI process. Power loss, GPU recovery and recovery
cost on large models remain unverified.

## R3 project continuation

Verified for one committed command recipe with unchanged inputs. The CLI,
Python and service bind an explicit run, step and manifest identity to
the reviewed plan. A new attempt records ancestry even on failure. The
trainer receives an independent copy after approval and reports the
restored identity. Staging and verification run outside the project lock.
Rechecking the copy after training closes a gap exposed by a test that
rewrote its staged payload after loading it. A changed copy prevents
publication. Ordinary builds and evidence replay retain their previous
behavior. The trainer remains responsible for faithful restoration.

R3 owns `tuldok_project/{continuation,builds,plan,build_requests,operations,service,__main__,v1}.py`,
`tuldok_log/checkpoints.py`, `tests/test_tuldok_project_continuation.py`,
`docs/contracts/project-folder.md` and `examples/continuation/README.md`.

Linux, Python 3.12, isolated Git projects, disposable PostgreSQL, CUDA hidden
and one thread per CPU math library. With `PYTHONPATH=tests:.`, run
`python -m unittest` for each group. All 350 passed across the three runs.

| Modules with the `test_tuldok_` prefix | Result |
| --- | --- |
| `project_continuation`, `checkpoint_training` with PyTorch 2.14.0+cpu | 18 passed in 70.64 s |
| `project_build_requests`, `project_builds`, `project_builds_commands`, `project_plan`, `project_completion`, `project_request_status`, `project_service`, `project_training`, `project_schema_match`, `project_replay`, `checkpoints` | 290 passed in 379.62 s |
| `project_v1`, `project_sweeps` | 42 passed in 42.44 s |

The managed PyTorch case interrupted at microbatch 10, then restored step
8 after an unrelated Git commit. The remaining 16 rows matched the control
exactly. Tensor bytes and training state matched at steps 16 and 24. The
separate launcher tests measured 4.62 ms, 4.50 ms and 4.47 ms for trainer
restoration after cancellation, simulated allocation failure and caller
exit respectively. Each lost two microbatches. These are single observations
on a tiny model and exclude startup, staging and queue time.

Additional tests covered a caller disappearing during a build and resuming
from a new CLI process, a second interruption, changed runtime, rebuilt
data, a stale approval, selecting an older checkpoint, missing or incorrect
confirmation, injected ENOSPC, agent reconnects and product reuse. A real
reboot, physical disk exhaustion, GUI session loss and GPU faults were
not induced. The desktop GPU was unused. Keep staged storage and extra
verification reads in the future large-model budget.

## D2 connected sources

D2 extends the project freeze to connected source groups. The catalog
already connects group membership, parents and content over the entire
universe, including unselected bridges. Earlier project freezes checked
the bytes of selected records. Share the graph primitive while preserving
existing catalog family identities. Define explicit metadata selection for
speaker, document, video or trajectory groups and retain content checks.
Test transitive overlaps through unselected records, missing metadata,
impossible splits, reproducibility under row reordering, versioned evidence
and compatibility for projects without grouping. Initial write set is
this plan, the issue list and `tests/test_tuldok_project_steps.py`. Pin the
remaining implementation paths and downstream gates before editing them.

D2 is verified for declared sources. Share the standard-library graph and whole-component
allocator in `source_groups.py` with `dataset_releases.py`. Add it to the
captured reader lists in `recipe_contract.py`,
`adapters/rheon/cpu_training_project.py` and `tests/test_scientific_release.py`.
Keep catalog group and seed semantics stable. Add optional freeze
`group_by` fields in `tuldok_project/{check,steps,dependencies,plan}.py`
and `tuldok_project/freeze_groups.py`. Verify content, declared links
and fixed splits over all input records before selection. Require a
nonempty group for each positive share and write deterministic membership
and count evidence. Preserve legacy project output when fields are absent,
and make the unknown source independence visible. Update
`docs/contracts/project-folder.md`, the issue list, this plan and
`tests/test_{dataset_releases,tuldok_project_steps}.py`.

Gates include the targeted cases above, fixed assignments and conflicts,
a real Git and PostgreSQL build, selective rebuilding, an independent
reference graph and catalog allocation comparison, captured scientific
readers, canonical extension checks and CPU training adapter regressions.
Use an isolated local database and CPU only. No connection to user data.

D2a appeared while comparing emitted bytes. With two distinct inputs,
`x.txt` containing alpha and `files/x.txt` containing beta, seed 42 put both
records at `files/x.txt` containing beta on opposite sides of a 1:1 split.
Both `freeze` and `select` flatten these paths. Within the same write set,
share collision-free addresses between those writers, verify emitted split
content, and version the affected products so a recorded unsafe mapping
cannot silently persist. Add `tuldok_project/inside.py` to reuse its record
decoder for strict grouped inputs, and `tuldok_project/builds.py` for
scratch freshness wording. Verify both writers, legacy evidence and
original input preservation, plus the project curation and inspection suites.

### D2 evidence

On Linux with Python 3.12, CUDA hidden, isolated Git projects and disposable
PostgreSQL, use `PYTHONPATH=tests:.` and `python -m unittest` for these groups.

| Modules with the `test_` prefix | Observations |
| --- | --- |
| `tuldok_project_steps`, `tuldok_project_plan`, `tuldok_project_completion`, `tuldok_project_check`, `tuldok_project_curation`, `tuldok_project_inside`, `dataset_releases` | 229 passed in 73.87 s |
| `tuldok_project_dependencies`, `tuldok_project_offline_check` | 40 passed in 67.36 s |
| `dataset_releases`, `release_preview`, `text_corpus_export`, `image_classification_export`, `scientific_release`, `extension_canonical_glue`, `extension_canonical_release`, `rheon_cpu_training`, `sequence_release`, `spatial_release`, `mesh_release`, `audio_data`, `caption_import`, `caption_exports` | 168 passed and one skipped in 142.92 s. The existing Rheon byte assembly test lacked its explicitly pinned lab, binary and build receipt. |

Before implementation, the project fixture separated connected records and
assigned a held-out group's selected member to train. Both errors are now
covered by regression tests. The managed build grouped 16 imported lines
into 8 source documents, with 6 training and 2 test documents. Only the
freeze rebuilt. The test removes policy evidence and checks that reuse stops.
Grouped reports preserve actual group counts and a membership digest.
Selecting an already filtered product cannot recover removed relationships.
When fields are omitted the plan warns about unknown source independence.

The catalog regression compared the prior allocator at `da1b94b2` with
the shared code on 5,000 generated universes of 2–75 records using seed
43271. Every component root, weighted assignment, report and refusal
matched (2,300 assignments, 2,700 refusals). A separate committed test uses
a pairwise reachability oracle on 80 graphs. A synthetic CPU exercise of
20,000 texts with one clip per four rows, one trajectory per eight, seed
37 and shares 8:1:1 yielded 16,000/2,000/2,000 rows. All 2,500 trajectories
were whole. Freeze and readback took 0.67 s once, with 89,756 KiB peak
process RSS including fixture generation. This does not measure large media I/O.

## D3 near-duplicate leakage coverage

Verified for the embedding read and Map workspace. Reproduced with `test_tuldok_project_curation.Searched`. An absent
training split reported a complete 184-row check. Removing the training
label from r040 still reported it as a match for v001 until cache eviction.
Own `tuldok_project/{embeddings,operations}.py`,
`static/project-workspace/curation.js`, `tests/test_tuldok_project_curation.py`,
`tests/browser_project_workspace_curation.cjs`, the project contract and
these two planning files. Count valid rows, split membership, unavailable
records and unembedded cases. Report unavailable comparisons separately from
partial searches and verified zero matches. Bind cache reuse to membership.
Bound retained results and compare ranking, counts and coverage to brute
force. Keep findings visible even when incomplete. Show status in words
through a named live region. Verify on isolated Linux headless Chromium
with GPU disabled, fixture project and disposable PostgreSQL. Exercise
the existing keyboard and pointer controls. No claim of screen-reader
conformance or qualification on a live desktop.

### D3 evidence

Linux Mint 22.2, base `da1b94b2` plus this working tree, CUDA hidden,
Python 3.12 and disposable local PostgreSQL. With `PYTHONPATH=tests:.`,
`python -m unittest test_tuldok_project_curation test_tuldok_project_inside test_tuldok_project_service`
passed 109 tests in 40.950 s. The search tests compare pairs with brute
force, distinguish zero matches from missing data and work limits, swap
memberships without rebuilding vectors, and verify ties and truncation.
The old check also counted five ambiguous or unselectable split labels
including `unassigned` as valid held-out rows. These now count as gaps.
A separate CPU exercise used the test's `write_set` with 2,000 identical
vectors [1, 0], alternating test and train in row order at threshold 0.9.
It counted 1,000,000 pairs and 1,000 affected records, returned the first
200 expected pairs in order, and reported a complete search with truncated
output. One cold read took 0.304 s. Process peak RSS including the fixture
was 56,800 KiB. Each query can still hold one row of matches temporarily.

`timeout --kill-after=20s 180s node tests/browser_project_workspace_curation.cjs`
passed with Node 24.12, Chromium headless shell build 1260, the harness's
existing `--disable-gpu --no-sandbox`, an ephemeral profile and fixture
server, unset display variables, a temporary QA output directory and the
host's default shared memory. The test confirmed 49 of 49 queries against
195 training records, one planted match, keyboard switching to 219 against
25 with focus retained, a missing split warning and recovery. At threshold
0.5 the list kept 200 distinct keyboard targets with full coverage. All 12
layout checks passed in light and dark at 390 × 844 and 1440 × 900.
No script or network failures. Partial coverage was tested in Python.
The fixture uses synthetic embeddings. These results establish no recall
threshold for real models or independence beyond the supplied records.

## C1 stable project contracts

Verified. Comparing the 119 published project v1 digests to the operation
table at `da1b94b2` exposed five mismatches introduced by M1, R2, R3 and
D3. Preserve the original v1 schemas. Add independent v2 versions for
the three stronger result guarantees and two closed inputs accepting
continuation. Install them through the existing decision review mechanism.
The version selects schema and required result keys. The operation table
owns those declarations, agent_api negotiates identities and the authorized
service validates calls and performs domain checks. Preserve scopes, routes,
review and approval. Do not change persisted data, CLI review or the schema
dialect. Use the existing local Python facade with explicit feature selection.

Own `tuldok_project/{operations,host,v1}.py`, `agent_api.py`, `app.py`,
`tests/test_tuldok_project_{http,training,weights,continuation}.py`,
the project contract and these planning files. Test exact v1 digests and
v2 discovery, HTTP rejection under v1 and acceptance under v2, continuation
through review and worker, the Python surface, decision review, service,
training, weights and curation. Repeat the software-only browser test.

### C1 evidence

The new contract test first rejected a modified v1 digest. The HTTP test
builds a real checkpoint in an isolated Git fixture, rejects continuation
under both original input contracts, checks no request was queued, then
uses the negotiating agent to review and submit that exact checkpoint.
The response requires owner approval and no further run has started.
The service and agent schema validators both originally accepted a
64-digit checkpoint identity with a trailing newline. An explicit length
bound now rejects it before any project work. Domain checks still verify
the exact checkpoint against the interrupted run.

For the compatibility audit, put `agent_api.py` and
`tuldok_project/operations.py` from `git show da1b94b2:<path>` in a
temporary package with an empty `__init__.py`. In separate Python 3.12
processes import those two modules or the working tree equivalents.
Exchange `capabilities('b' * 32, profile='project_folder')` as JSON and
call `negotiate` against the other process's capabilities and that same
catalog ID. All 122 previous contract objects compared equal, including
the 119 project v1 contracts. Each client selected 120 v1 operations
and one v2 (decision review) against the other registry. The new registry
adds five independent v2 choices. These checks exercise the published
registry boundary. They do not test a full legacy installation.

Keep both versions available while installed clients use the original
headers. Removing an original requires an explicit compatibility decision.
The additional cost is five more published schemas and testing each pair.
The handler shares the read implementation because the v1 result objects
already admit additional fields. The v1 input grammar stays closed.

On the D3 host and disposable database, with CPU-only PyTorch and one
thread per math library, `python -m unittest` passed 180 tests in 129.626 s
across `test_tuldok_project_{http,v1,continuation,service,training,weights,curation}`
and `test_decision_review_http_surface`. After adding the length check,
the HTTP `Contracts` and `Requests` classes and the decision review HTTP
suite passed 12 tests in 6.305 s, including the new schema test.
`node tests/test_decision_review_view.cjs` passed. The D3 headless browser
run passed again against the negotiated versions with no request or script
failures. These runs overlap.

## M2 indexed SafeTensors

Reproduced with two local directories, each containing
`model.safetensors.index.json` and two numbered SafeTensors files. Each
shard contains one scalar F32 weight named for the block. Only the second
changes from 0 to 1. The file list shows separate shards, the index returns
`unsupported` and the first shard reports a complete file comparison with
zero difference. Whole-model coverage remains unknown to that reader.

M2 owns `tuldok_project/{inside_shards,inside_arrays,inside_weights,inside,inside_graph}.py`,
`tests/test_tuldok_project_weights.py`, `scripts/check_weight_comparison.py`,
the project contract and these planning files. Resolve bounded local indexes
and verify declarations against all named shard headers before comparison.
Exercise different partitions, omissions, malformed and escaping paths,
partial coverage, graph selection and individual tensor reads. Preserve the
archive limits and refusal to deserialize pickles. Require the two-shard
reproducer to report two values and a difference norm of 1.

M3 adds scoped and sampled inspection and JSON export. Also own
`agent_api.py` and `tuldok_project/v1.py` for publishing and selecting
weights_compare v3 alongside the two earlier versions,
`tuldok_project/{operations,service}.py`, `tests/test_tuldok_project_http.py`,
`static/project-workspace/{adapter,weights}.js`,
`tests/{browser_project_workspace_weights.cjs,project_weights_browser_fixture.py}`.
Require explicit selection, full metadata coverage independent of sample
size, reproducible positions, visible scope and clear failures, including
when only an earlier contract is available. Check old contract identities,
HTTP, headless keyboard and pointer use and the existing weights, inside,
fields, graph and service suites in the isolated D3 environment.

Use M1's Linux CPU reader gate of under 128 MiB process high-water RSS per
fresh process with the same 77 synthetic tensors. Keep exact matched L2
norms within 1e-12 relative error of analytical patterns, and within 1e-10
of an independent float64 PyTorch reduction on seeded mixed precision data.
Check three runs each of direct and sharded BF16 at 20,029,440 parameters,
sharded F32 at 100M and explicitly sampled sharded BF16 at 1B. Report all
times and peak memory ranges. Time the read only, warm filesystem after
fixture creation. No speedup claim. Verify sampling against the known
positions and an unsampled perturbation. Do not claim training throughput
or full billion-parameter comparison based on a sample.

### M2 and M3 measurements

Linux Mint 22.2, Intel Core Ultra 9 275HX, Python 3.12.3, normal interpreter
without tracing, CUDA hidden, math library thread counts set to one. The
original two-shard reproducer now gives difference norm 1 over both weights.
The reader checks the index and shard inventories, rejects duplicate keys,
overlaps, gaps, unclaimed bytes, escapes and invalid sizes. Replacing an
index or shard with an identical copy during a comparison used to succeed.
The regression now expects `stale`. The file checks use stat identities and
timestamps. They are change detection, with no guarantee against hostile
concurrent writes or a substitute for retained product integrity checks.

Run `nice -n 10 .venv/bin/python scripts/check_weight_comparison.py --runs 3`
with each row's arguments. The 77 tensors have aligned four-value patterns.
Each sample block in this fixture includes complete cycles. The script
checks the analytical L2 difference and parameter counts on every run.
The left and right indexes have N and N+1 shards respectively. Fresh
processes reuse the same warm temporary fixtures within each row.
Peak is Linux VmHWM for the reader, excluding the fixture writer.

| Arguments | Parameters read per side | Seconds in order | Peak MiB range |
| --- | ---: | --- | --- |
| `--dtype BF16` | 20,029,440 | 2.5766, 2.6098, 2.5792 | 29.30–29.60 |
| `--dtype BF16 --shards 3` | 20,029,440 | 2.6291, 2.5805, 2.5562 | 29.33–29.72 |
| `--dtype F32 --parameters 100000000 --shards 4` | 100,000,000 | 12.6357, 12.4625, 12.8007 | 27.95–28.03 |
| `--dtype BF16 --parameters 1000000000 --shards 8 --sample-per-tensor 4096` | 315,392 | 0.0515, 0.0523, 0.0528 | 20.59–20.65 |

All 12 results matched the analytical norm exactly. Full differences were
2740.627665335078 and 6123.724356957945 at the two sizes. The billion-value
pair yielded 343.90696416327484 over the sample only. It reports incomplete
coverage. A ten-value test that changes only element 5 has exact difference
95 but reports 0 over positions 0, 3, 6 and 9. A separate range test uses
9 caps between 1 and 144 over 143 values to reconstruct the reported norm.

The independent CPU check used PyTorch 2.14.0+cpu and safetensors 0.8.0
installed only in the isolated test interpreter. Draw 13 consecutive
513 × 517 standard normal tensors with a single seed-173 torch generator,
convert to BF16 and save with `safetensors.torch.save_file` round-robin
over three shards. Continue drawing 13 FP32 tensors over five shards.
Name tensors `layer.{n}.weight` from n=0, with both weight maps in draw
order. Concatenate flattened doubles on each side and take the vector
norm of their difference. PyTorch reported 2624.585974415303. Tuldok
compared all 3,447,873 parameters and returned 2624.585974415114. Relative
error was 7.21e-14. The input shapes, partitions and precisions above
define the measured cases. Large real trained models remain unverified.

The Python suites `test_tuldok_project_{weights,inside,model_graph,fields,service,http,v1}`
and `test_decision_review_http_surface` passed 185 tests in 86.847 s with
disposable PostgreSQL. An earlier run caught a provenance difference
between an initial file and a different run with identical values. The
test now checks both identities and requires the numerical results to match.
An isolated Node adapter check offered v1 then v2, verifying that both
blocked layer and sample requests before posting and sent an ordinary read.

In the D3 browser environment run `node tests/browser_project_workspace_weights.cjs`
with and without `--sharded`, each under a 240 s timeout. Both passed
24 views in light and dark at 1440 × 900 and 1000 × 800 without script
errors, failed requests, blank canvases or horizontal overflow. The indexed
test checked 7,220 of 7,416 parameters in one layer and 1,044 sampled
values including the full bias. Changing the cap by keyboard preserved
focus. The actual downloaded JSON retained both paths, run, scope,
sample ranges and incomplete coverage. This covers headless Chromium.

## G1 sharing the managed GPU slot

Verified on CPU stand-ins. The managed build used a blocking file lock.
A serving session and an estimate could start outside it. The build only
checked the cancel file after launch, and user overrides could undo the CPU mask.
Own `tuldok_project/{builds,serving}.py`,
`tests/test_tuldok_project_{builds,serving}.py`, the project contract
and these two planning files. Preserve the existing home lock identity
and build queue. Check cancellation during the wait. Refuse busy estimates
and serve starts with an actionable reason. Prevent environment overrides
from exposing CUDA to undeclared steps. Cover both directions of contention,
load failure, stop and reuse, including a real subprocess build cancelled
while waiting, and a CPU command independent of the slot. Use only the
existing tiny standard library stand-ins, hidden CUDA and isolated product
homes. Do not invoke drivers or probe physical devices. This does not
establish hardware feasibility, external process detection or VRAM safety.

The original tests reproduced all four paths. With the fix, the build
observed cancellation while another process retained the lock. No command
log or product appeared. Estimate and serve starts failed while busy and
could start after release. The serving process retained the lock through
its idle period and released it on failure and stop. The build, serving,
build command, sweep, trial and continuation suites passed 176 tests in
170.244 seconds with a disposable database and CPU-only interpreter.

## G1a displaying a GPU wait

Verified. Extend G1 to `tuldok_project/{builds,__main__}.py`,
`static/project-workspace/screens.js`, `tests/test_tuldok_project_builds.py`,
`tests/test_project_author.cjs`, `tests/browser_project_workspace_training.cjs`,
the project contract and these plans. Show the lock wait independently of
trainer progress. Verify the CLI and live workspace while a second process
holds the lock, then after cancellation or release. Hide CUDA, disable GPU
rendering and use the existing CPU stand-in only.

On the same working tree and isolated database, run
`python -m unittest test_tuldok_project_{builds,service,builds_commands,serving}`.
All 145 tests passed in 105.275 s. CLI JSON and follow showed a wait
without a trainer event. Cancellation removed the marker before the lock
holder exited. `node --test tests/test_project_author.cjs` passed 12 tests.
In the D3 browser environment,
`node tests/browser_project_workspace_training.cjs` showed the wait in
the live run drawer, cleared it on release and drew all 50 recorded steps.
Light and dark checks at widths 390 and 1440 passed without overflow,
failed requests or script errors.

## G1b keeping device visibility consistent

Verified with stand-ins. Own `tuldok_project/{environments,builds}.py`,
`tests/test_tuldok_project_{environments,builds}.py`, the project contract
and these plans. Reproduce dropped CUDA visibility with a shell stand-in.
Pass the calling process's selection exactly to CUDA environment checks,
including an empty mask. Hide devices for CPU checks. Refuse a GPU step
override that changes an explicit parent selection to expose a different
device. Test the inherited, unset, hidden and selected cases without
querying a GPU. Keep cached checks separate from launch-time guarantees.

The original shell probe lost all three CUDA masks and omitted the CPU
mask. An override also launched a stand-in despite an empty parent mask.
After the change, `.venv/bin/python -m unittest test_tuldok_project_environments
test_tuldok_project_builds.Ownership` passed 55 tests in 23.228 s. This
interpreter has no torch. The shell fixture checked the exact environment,
including an unset variable. A cached check still records a past observation.
For CUDA trials, require a fresh device check for the actual interpreter
and mask before training. Device telemetry and the desktop budget remain open.

## G2 ordinary CUDA scripts and committed evidence

Verified with stand-ins. Own `tuldok_project/{__main__,v1,scripts,trials,variants,environments,builds}.py`,
`tests/test_tuldok_project_cuda_trial.py`, the CPU runtime stand-in in
`tests/test_tuldok_project_trial_decline_cli.py`, `docs/agent-quickstart.md`,
`docs/contracts/{project-folder,script-v1}.md` and these plans. Add explicit
CUDA selection to ordinary declarations, reviewed saves, trials and variants.
Keep existing CPU receipts and the delegated draft operation compatible.
Require torch pins for CUDA. Save the environment and scheduling requirement
together. Check the CUDA interpreter again under the slot, after waiting,
before launching. Exercise approval, refusal, limits, changed runtime,
device masks, cancellation, variants and committed check-trials through
Python and CLI. Use a disposable database, a stand-in interpreter reporting
synthetic device metadata and a real standard library script with devices
hidden. Verify negative cases with CPU-only torch. No physical GPU use.

## G2a workspace device and limits

Own `static/project-workspace/author.js`, `tests/test_project_author.cjs`,
the author browser fixture in `tests/text_study.cjs`, its isolated runner
`tests/acceptance_cuda_project.py`, the shared CPU interpreter stand-in
`tests/project_cuda_stand_in.py` and the same documentation. Make
device selection and bounds explicit in the form. Create, inspect and save
a CUDA command in headless Chromium without executing on a GPU. Use the G2
stand-in to verify a worker trial, a committed rebuild and output bytes. Check CPU
authoring, advanced JSON and error states. Record any gaps in the path to a
study. Keep unverified hardware, budget and researcher outcomes open.

## G2b manual CUDA checks and partial probe failure

Extend G2 in `tuldok_project/environments.py`, `tests/test_tuldok_project_cuda_trial.py`,
`tests/acceptance_cuda_project.py`, the project contract and these plans.
The interpreter also runs on explicit workspace or CLI connection and
recheck. Require the same slot while checking CUDA, including these paths.
Verify that a busy check preserves the previous binding. Refuse partial
reports where availability succeeded but reading the device then failed.
Keep CPU metadata checks independent. Reuse only G2 stand-ins.

### G2 through G2b evidence

2026-12-26 on Linux, working tree based on `da1b94b2`. Isolated product
homes, temporary Git projects, PostgreSQL 16 and Python 3.12. The original
CLI refused `--cuda` and `--device`. Python rejected the device argument.
The first implementation launched after simulated device loss following
review. A new check inside the slot stopped that launch. Tests also
reproduced a mask change and a replaced device report during confirmation.
Direct trials now bind both observations to approval. Separate tests
reproduced acceptance of an errored device report and an unlocked manual
check. Both paths now refuse before training.

With `PYTHONPATH=tests:.`, the disposable database and CPU PyTorch 2.14.0+cpu,
`python -m unittest test_tuldok_project_cuda_trial test_tuldok_project_trial_decline_cli`
passed 16 tests in 13.189 s. A real CPU torch check failed before approval.
The positive fixture uses a synthetic report and hides devices before
running Python. A cancelled queued trial performed no launch check.
The CLI built a scratch pair, committed it and compared files after two
rebuilds. Adding a Python-declared CUDA benchmark reused both committed
inputs. The values reader returned the expected scores 1 and 2 and
the next plan scheduled zero jobs. These are authored fixture values.

During implementation one combined regression run ended with status 143
before completion. An incomplete CPU test double also lacked the new runtime
fields. After correcting it, the following separate `python -m unittest`
groups passed with the repository interpreter. Each module has prefix
`test_tuldok_project_`.

| Modules | Tests | Seconds |
| --- | ---: | ---: |
| trial, trial_decline_cli, script_preview, v1, benchmark_variants | 87 | 51.444 |
| check_trials, builds | 75 | 63.812 |
| sweeps, environments, builds_commands, service | 136 | 93.170 |

After the G2b changes an overlapping regression pass of environments,
trial, script_preview and v1 passed all 115 tests in 93.068 seconds.

`node --test tests/test_project_author.cjs` passed 13 tests.
`.venv/bin/python tests/acceptance_cuda_project.py` passed with a dedicated
temporary database and GPU rendering disabled. The browser rejected zero
seconds, switched the runtime both ways, checked the advanced JSON and
saved the 45 s, 2 GB step and the default 60 s CUDA recipe. It connected
the stand-in, requested a working-file run, then reopened the project
after a commit and used Review committed rebuild. Both output files
contained exactly `{"loss":0.125}`. All three checks held the shared
slot. The existing CPU author phase in `tests/text_study.cjs` also saved
its environment, datasets, step, recipe, benchmark and charts.

Scope limits remain. The checks cannot confirm tensor placement inside
arbitrary trainer code or distinguish same-model devices by name. Probe
time is outside the command limit. No physical GPU validation, VRAM
ceiling, desktop stability claim, driver intervention or hardware
performance measurement is part of this evidence. Next address GPU
budget estimation, measured memory, external work and stop conditions
with isolated fixtures before any hardware request.

## G3 local GPU budgets and monitoring

Verified on stand-ins. Scope the first hardware adapter to one NVIDIA GPU on Linux.
Use an opt-in machine policy in the Tuldok process, separate from command
environment overrides. Pin the policy to build approval. Show disabled
monitoring and unavailable measurements explicitly. Reserve desktop
headroom and optionally require a per-run memory budget. Sample free
memory, peak process memory and device utilization. Do not start a
trainer if another compute process is running, the device cannot be
verified, or the budget does not fit. During a run, use the existing
custodian to stop only the managed job. Stop escalating a sweep or a
batch of estimates after an unsafe reading or CUDA OOM. Keep the report
with its run, including refusals. A sampled threshold is not an allocator
cap. Preserve CPU and unconfigured execution and historical evidence.

Own `tuldok_project/{gpu_guard,gpu_probe,builds,launcher,plan,build_requests,
sweeps,environments,__main__}.py`, `tests/test_tuldok_project_gpu_guard.py`,
`tests/test_tuldok_project_sweeps.py`, `tests/project_gpu_probe_stand_in.py`,
`static/project-workspace/{tabs,screens}.js`, `tests/test_project_author.cjs`,
`tests/{acceptance_cuda_project.py,acceptance_project_workspace.cjs,text_study.cjs}`, `docs/agent-quickstart.md`,
`docs/contracts/project-folder.md` and these plans. Use the optional
NVIDIA Python NVML binding only inside an isolated helper with deadlines.
Tests supply an isolated fake binding or a fake helper. No call to the
workstation driver. Verify parsing, timeout, malformed and missing data,
pressure, ownership, fast exit, OOM, cancellation, stale review, active
process cleanup, history and CPU regressions. Check the actual CLI, database
and headless Chromium. Do not infer physical safety from fixture results.

Include `tuldok_project/serving.py` and `tests/test_tuldok_project_serving.py`
in G3. Local GPU serving already owns the slot and carries a supervised
session ID. Apply the host policy during admission, slow model loading and
prediction. Exercise all three with the same scripted device and verify
session failure, process cleanup and release of the slot.

### G3 evidence

2026-12-26, working tree based on `da1b94b2`, Linux Mint 22.2 x86-64,
Python 3.12.3, Node 24.12.0, disposable PostgreSQL and Git projects.
The initial three policy tests reproduced missing plan disclosure, ignored
invalid settings and execution after removal of a reviewed reserve.
Two more failing cases showed that a source edit during a query could
reach the launcher and an unready CUDA binding could retry an unhealthy
device on the next estimate. The final launch checks inputs after the
device queries. Environment failures now stop the estimate batch.

Run `PYTHONPATH=tests:. python -m unittest -v` with the listed modules
prefixed by `test_tuldok_project_`, CUDA hidden, private project home
and settings, and only the disposable database URL. Tests redirect the
monitor before enabling a budget. Leave both host GPU settings unset
for the suite. The runs below cover 353 distinct passing Python tests,
counting repeated cases once.

| Modules or selections | Passed | Seconds |
| --- | ---: | ---: |
| launcher, builds_commands, environments | 96 | 47.539 |
| plan, build_requests | 77 | 69.329 |
| serving | 26 | 22.866 |
| sweeps, builds | 90 | 107.799 |
| cuda_trial, gpu_guard, continuation, completion with torch 2.14.0+cpu | 59 | 83.257 |
| gpu_guard, cuda_trial, one GPU sweep and builds.Ownership after the two additional fixes | 44 | 41.306 |
| gpu_guard and sweeps including binding protocol and disabled monitoring | 51 | 42.344 |

The fixture captured 1,200 MiB peak compute memory, 7,900 MiB minimum
free and 83% peak utilization in CLI and JSON. Fast exit left both
peaks null. Invalid readings, a hanging helper, external work, pressure
and exceeding the compute threshold failed without publishing a product.
The managed trainer exited with no strays. A four-trial request ended
after one driver error. The local serving tests recovered the slot after
refusal, a stalled load and a successful prediction followed by pressure.

`node --test tests/test_project_author.cjs` passed all 14 tests.
`python tests/acceptance_cuda_project.py` passed in headless Chromium
with GPU acceleration disabled. Scratch and committed runs each displayed
3,000 MiB reserve and 6,000 MiB limit before submission, then 512 MiB
peak compute and 41% device use in the run drawer. Both products matched
the expected bytes. Ruff passed for the G3 Python files. The disposable
clusters were stopped.

All GPU figures are scripted fixtures. No physical GPU, driver API,
display recovery action or hardware benchmark was used. Sampling cannot
guarantee display stability. Real process accounting, device behavior,
overhead and pressure margins remain unverified. Before any physical
training or load test, obtain the owner's explicit agreement on a
bounded plan with monitoring, desktop headroom and stop conditions.
Next use CPU workloads to compare observed throughput, data waits,
compute time and storage with feasibility forecasts.

## G14 sharing the GPU with small desktop clients

At 7a2eec50 a single 61 MiB compute context blocked even the CUDA
environment check with over 23,000 MiB free and 4% device utilization.
Prioritize this refusal over a new status command. Add an opt-in host
allowance for existing same-user clients in gpu_guard. Require low device
utilization at admission and pin the processes across the second check
and run. Reject new clients, unknown identities, missing measurements
and aggregate growth above the allowance. Keep the desktop reserve,
run accounting, lock and strict default. Show the allowance in review,
CLI and workspace evidence without storing process details.

First exercise the guard, simulated probe, approval and supervised
builds on CPU. Check CUDA trials, serving and sweeps against fixtures.
Document the policy in the project contract and quickstart. With explicit
workstation permission, check the baseline using NVML, then try one small
CUDA calculation with a 30 second command timeout, 8192 MiB reserve,
1024 MiB run threshold and 128 MiB background allowance. Stop on device
errors, pressure, unexpected work, lost telemetry or display instability.
Record admission and observed peaks separately from training evidence.

### G14 verification

2026-12-27, Linux Mint 22.2, Python 3.12.3 and a disposable PostgreSQL
cluster. The first tests reproduced refusal of a small client and the
missing review setting. With CUDA hidden and CPU PyTorch, run
`python -m unittest` with `PYTHONPATH=tests:.` and the modules
`test_tuldok_project_{gpu_guard,cuda_trial,serving,sweeps}` expanded
in Bash. All 101 passed. Cases include exact capacity, a one-byte
overrun across two clients, identity loss and replacement, a changed
approval, loss of headroom and supervised cleanup. The simulated
6000 MiB trainer remained within budget alongside a 61 MiB client.
A client growing to 129 MiB stopped the trainer without a product.
All 17 tests in `node --test tests/test_project_author.cjs` passed.

With workstation permission and the limits above, the first hardware
trial used the workstation GPU lock and a private project, database and
product directory. The NVIDIA GeForce RTX 5090 Laptop GPU reported
24,463 MiB total, driver 595.84. Three preflight samples passed. Using
`v1.trial` with Python 3.12.9 and PyTorch 2.10.0 (CUDA 12.8), sum
`torch.arange(1024, device='cuda', dtype=torch.int64)`, assert CUDA
placement and write the scalar to a declared output. Keep the process
alive for 1.1 seconds to observe the context. The saved result matched
523776. The command took 2.31 seconds including the observation delay.

| Observed in the run report | Value |
| --- | ---: |
| Execution samples | 4 |
| Initially free | 23,263.81 MiB |
| Minimum free | 22,945.69 MiB |
| Peak job compute memory | 310 MiB |
| Peak background memory | 61.05 MiB |
| Peak device utilization | 4% |

No monitor stop. The next reading showed only the existing client
and 23,263 MiB free. The boot kernel log had no matching NVIDIA Xid,
modeset error, timeout or bus loss before or after the check. This
short result does not establish display stability, sustained training
performance or the cause of the previous desktop failure.

### G14 follow-up for trainer shutdown

At 7fed0645 a CPU subprocess carrying a real run ID exited zero between
two identical scripted driver readings. The second reading classified
the reaped trainer as outside work. This reproduces a possible cause of
the physical decoder refusal. The actual process behind that refusal
remains unknown.

In the same guard, tests and contract, charge one final reading to a
job process observed in the preceding sample only when Linux confirms
exit. Do not accept an unknown, live, inaccessible or replacement client
on that basis. Fail on repeated stale readings, excessive memory or low
free space. Keep identities private. Check the case with and without
desktop sharing and rerun supervised launch tests with CUDA hidden.

At db5d711b both previously failing exit cases passed, with sharing on
and off. A real child exited between readings, both before and after
reaping. An unmatched start time, a running process missing attribution,
a permission error and a second stale reading were refused. Final
readings over the job threshold or below the reserve retained their
respective stop reasons. With CUDA hidden and disposable PostgreSQL,
all 105 GPU guard, CUDA trial, serving and sweep tests passed on CPU.
All 17 workspace author tests passed. This verifies the simulated
race only. Recheck physical shutdown on a fresh bounded attempt.

### G14 wait for exit notification

The I3 continuation stopped on ownership even though its supervised
process exited successfully. In 12 of 12 CPU reproductions at f0cff20a,
Linux stopped exposing the trainer environment 1–4 ms before its
process descriptor signaled exit. The exact timing on the GPU is unknown.

In `tuldok_project/gpu_guard.py`, allow a single 200 ms deadline per
sample for Linux to confirm shutdown of previously attributed processes.
Require the same start time when still present. Check outsiders, desktop
usage, reserve and job limits before waiting. Keep charging final readings
once and reject live or reused identities. Cover these cases in
`tests/test_tuldok_project_gpu_guard.py`, rerun the real CPU reproduction
and supervised suites and update `docs/contracts/project-folder.md`.
Leave the failed study unpublished.

All 12 new trials observed the live interval after the environment
disappeared. All confirmed exit and charged the last reading. Time
from lost identity through confirmation was 1.86–5.12 ms. Each trial
used a real tagged Python child with a 64 MiB allocation, a scripted
driver row and a Linux process descriptor. Tests also cover a shared
deadline, immediate pressure and outsider stops and refusal of a live
untagged process. All 107 CPU tests across supervision of GPU builds,
CUDA trials, serving and sweeps passed. Ruff and whitespace checks passed.

### G14 distinguish transient desktop utilization from sustained activity

The second S2 capacity command stopped before launch. During a separate
12-second observation, free memory stayed at 23,252 MiB and one client
held 53 MiB. Three of 24 device readings reached 12%. Device readings
cannot attribute that activity to an app.

In `tuldok_project/gpu_guard.py`, keep immediate admission at up to 10%
and refuse above 20% or when utilization is unavailable. For a first
reading between those thresholds check twice more at half-second
intervals, before starting any work. Require a mean and final reading
at or below 10%. Enforce identity, memory and capacity on every sample.
Exercise boundaries, changing clients, telemetry loss and supervised
launch in `tests/test_tuldok_project_gpu_guard.py`. Check serving, CUDA
trials and sweeps on CPU and document the rule in the project contract.
Verify the recorded sequence with CPU fixtures before a new S2 series.

Before the change, both settling cases failed, including the observed
12%, 6%, 7% sequence. All 109 CPU tests across the guard, CUDA trials,
serving and sweeps now pass. A supervised build launched once after the
extra readings and kept the client allocation separate. Tests reject
a busy last sample, sustained usage, any reading above 20%, missing
telemetry, pressure, growth and a returning client. Ruff and whitespace
checks passed.

## G21 · Keep workstation limits out of simulated builds

Start `test/isolate-gpu-policy` at `7ee2cb23`. The B6 benchmark
environment changed three GPU guard test outcomes. Isolate all
three policy variables inside the temporary BuildCase environment.
Keep explicit test policies, CUDA visibility and the real hardware
path unchanged. Own `tests/test_tuldok_project_builds.py`,
`tests/test_tuldok_project_gpu_guard.py`, this plan and issues.
Reproduce with inherited limits and an isolated test home. Verify
that the original environment returns after cleanup, even with a
malformed host policy. Run the guard, build, sweep and serving tests
with desktop limits set and check the guard tests with no limits.

A malformed inherited job ceiling also changed both the simulated
sweep and serving tests. Include `tests/test_tuldok_project_sweeps.py`,
`tests/test_tuldok_project_serving.py` and a shared
`tests/project_test_home.py` context in G21. Verify both failures
with the malformed ceiling after the fix.

### G21 verification

With CUDA hidden and the three workstation limits below, the build
fixture inherited a 128 MiB client allowance. This changed the reviewed
policy, turned an expected external-process refusal into an idle check
and prevented disabling the monitor. A malformed job ceiling also
overrode the intended sweep and serving probes. The new fixture test
failed before the change when a malformed reserve leaked into review.

On Linux with CPython 3.12.3, private project storage and PostgreSQL 16,
run from the checkout in a disposable test environment.

```bash
export PYTHONPATH=tests:. CUDA_VISIBLE_DEVICES=""
export TULDOK_GPU_RESERVE_MIB=8192 TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
python -m unittest -v test_tuldok_project_{gpu_guard,builds,sweeps,serving}
TULDOK_GPU_LIMIT_MIB=bad python -m unittest -v \
  test_tuldok_project_serving.Supervisor.test_gpu_guard_refuses_launch_and_stops_loading_and_ready_models \
  test_tuldok_project_sweeps.Running.test_gpu_sweep_pins_review_and_stops_after_one_failed_device_check
unset TULDOK_GPU_RESERVE_MIB TULDOK_GPU_LIMIT_MIB TULDOK_GPU_BACKGROUND_MIB
python -m unittest -v test_tuldok_project_gpu_guard
```

All 176 tests passed in 133.706 s. Both malformed-ceiling checks
passed in 2.058 s and all 41 guard tests passed without a host policy
in 23.111 s. The test home restores the caller's environment at cleanup.
Ruff passed for the five Python files. No production policy changed.

## G20 · Check desktop sharing before launching work

Start `feat/gpu-status` from `main` at `67101245`. G14 allows small
desktop clients but the CLI has no standalone way to see whether
they fit. Own GPU guard, CLI, Python API, guard tests, agent quickstart,
project contract and ledger. Reuse the monitored launch policy and
project-home lock. Show aggregate client memory, available memory,
device utilization, thresholds and the decision without exposing
process details. Never authorize a later launch, change a setting,
open a project or start a CUDA process.

Test disabled and malformed policies, lock contention, one and three
readings, tiny and over-budget clients, strict mode, pressure and
lost telemetry on CPU first. Check CLI and Python agreement. After
training releases the slot, use the same host limits for one read-only
NVML admission check. Stop on any monitoring or device error. Keep
launch approvals and installed client settings unchanged.

The first combined suite failed at the initial process sample in an
existing trainer-exit fixture. In 300 isolated launches at the prior
guard revision, sampling the child's run marker immediately after
process creation missed 100. Reading after the child's first printed
line missed zero. Before repeating the suite, synchronize the two
exit fixtures on a bounded readiness signal. Keep the real ownership
checks unchanged. Repeat the exit class 50 times.

### G20 verification

Linux Mint 22.2, Python 3.12.3, PostgreSQL 16, isolated home, private
database and CUDA hidden. At 67101245 the new tests could find neither
entry point. At `934ba32e` the CLI and Python returned the same aggregate
measurements from an isolated stand-in. A 53 MiB client fit within
128 MiB at 13%, 9% and 6% device utilization. A one-byte excess stopped
admission. A held lock prevented probing. A driver error after the first
sample stopped the helper before the third reading. Disabled monitoring
and a malformed policy gave distinct exits without querying a device.

With tests and the repository on PYTHONPATH, run
`python -m unittest -v test_tuldok_project_{gpu_guard,cuda_trial,serving,sweeps}`
in Bash. All 128 passed in 97.60 s after fixing the fixture. Repeating
`test_tuldok_project_gpu_guard.TrainerExit` 50 times also passed all 300
checks in 12.65 s. Ruff and Git whitespace checks passed.

Separately, apply the branch changes at `ffdf410f`, `337a457c`,
`bff12593`, `934ba32e` and `55ffbf00` to a temporary index based on
`67101245` with three-way merge. In the isolated export with the four
KMNIST archives cached, CPU PyTorch 2.14 and one math thread, run
`python -m unittest -v test_tuldok_project_{matrix,uncertainty,work_budget,gpu_guard} test_tuldok_decoder_pilot test_tuldok_character_flow`.
All 130 passed in 489.71 s. No combined branch is needed.

On December 28, 2026 after the final evaluation released the shared
slot, use the [quickstart limits](../../agent-quickstart.md) and run
`python -m tuldok_project gpu-status --json` with CUDA hidden, no
database URL and nvidia-ml-py 13.620.70. The RTX 5090 Laptop GPU
reported 24,463 MiB total, 23,238.0625 MiB free, 7% utilization and
53.046875 MiB across compute clients. The 8,192 MiB reserve, 6,144 MiB
job threshold and 128 MiB background allowance passed in one reading.
Kernel checks before and after found no NVIDIA timeout, modeset or Xid
error. This verifies an instantaneous admission decision. A later
launch still needs its own device, ownership and capacity checks.

## G4 measured work and overnight forecasts

Verified on CPU. Preserve byte comparisons by recording bounded optional trainer
observations beside the run, outside its product. Measure a contiguous
post-warmup window including input waits, compute, other time and counts.
Use an explicit synchronization callback for asynchronous training. Store
one validated immutable summary at completion. Reject malformed or unsafe
reports without losing a valid model. Let researchers compare measured
batch, context and precision variants, project work for a fixed time
budget, predict time and storage at a target, then check prediction errors
against a later compatible run. Keep unmeasured work unavailable and
expose the assumptions. No device probing or automated escalation.

Own `tuldok_log/{__init__,work}.py`,
`tuldok_project/{builds,work_budget,v1,__main__}.py`,
`static/project-workspace/{screens,tabs}.js`,
`tests/{test_tuldok_project_work_budget.py,test_project_author.cjs,
acceptance_cuda_project.py,text_study.cjs}`, `examples/work-budget/`,
`docs/{agent-quickstart,contracts/project-folder}.md` and these plans.
Check exact arithmetic with a scripted clock, malformed and interrupted
timings, bounded reads, stale or incompatible comparisons, real CPU-only
PyTorch trials and replay, CLI and Python agreement and Chromium.
For a fixed-work CPU pilot, predict a longer run before measuring it.
Record observed errors, including misses. Target under 30% absolute
relative error on elapsed time and 10% on retained output bytes using
a constant retained model. Do not generalize from this pilot.

### G4 evidence

2026-12-26 on the working tree based on `da1b94b2`. Linux Mint 22.2,
Intel Core Ultra 9 275HX, Python 3.12.3, torch 2.14.0+cpu, one training
thread, CUDA hidden. Used disposable projects, Git repositories and
PostgreSQL. No physical GPU or driver queries. The initial tests found
no meter or private report path. After recording support landed they
still reproduced the missing CLI command. See
[the runnable experiment](../../../examples/work-budget/README.md)
and [the contract](../../contracts/project-folder.md#measured-training-budgets).

Each pilot ran five warmup updates and 160 timed updates of 8 sequences
at context 96. Each trained a small causal attention model on synthetic
sequences with seed 1729 and AdamW. Saved `tu budget project PILOT
--units 1228800 --json` before the 1,600-update trial. Reissued with
`--actual LONGER` and checked the original prediction fields unchanged.
The second experiment included explicit precision selection and the
time-fit and storage projections for the full time budget.

| CPU experiment | Predicted seconds | Observed seconds | Signed relative error | Fixed output error | Linear growth error |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Initial pilot](g4-pilot-prediction.json) and [observation](g4-pilot-check.json) | 5.9123 | 6.798 | −13.03% | 0 B | +1,668,825 B |
| [Final example](g4-variants-prediction.json) and [observation](g4-variants-check.json) | 5.7428 | 5.521 | +4.02% | 0 B | +1,668,825 B |

Both pilots met the time and fixed output criteria. The linear growth
scenario overpredicted by a factor of ten because each run retained
only one 185,425-byte checkpoint. Ordinary build planning recognized
the scratch results and scheduled no work. Explicit `tu build --recover`
from temporary commits `953bf3d2243e0f5c4c0fbdaa35fe9d0dc0c5b9a9`
and `6e9cc73809d792b8b0441065483f973d5ee24995` ran both durations again.
`tu check-trials project PILOT --control LONGER` confirmed both pairs
matched byte for byte in each experiment. The short and long model
SHA-256 values were respectively
`8de39a25e13a13c3bcc08c7cb269b33a97f52053fa8430c750154157944789d0`
and `3f0c3b2b36f3fef8a755642af430b3e8cb6be38d9f0cba52080604eac0d24e1a`.

The [final configuration table](g4-variants-table.json) uses 122,880
measured tokens per run. CPU rates were 270,081 tokens/s at batch 8,
context 96 and FP32, 249,321 at batch 16, 323,652 at context 48 and
200,554 with BF16 autocasting. The control window included 2.52 ms
of input wait and 451.74 ms of compute over 454.97 ms. These short
single observations have different update counts or input sequences.
They cannot establish model quality, sustained performance, an advantage
over competing tools or GPU behavior.

Ran `PYTHONPATH=tests:. python -m unittest -v` with modules prefixed
by `test_tuldok_project_` except `test_tuldok_log`. There were 224
distinct passing tests across the following runs.

| Modules | Passed | Seconds |
| --- | ---: | ---: |
| builds, builds_commands | 75 | 65.527 |
| trial, check_trials, cuda_trial, test_tuldok_log on CPU torch | 69 | 62.374 |
| work_budget, cli | 34 | 26.559 |
| work_budget, v1, gpu_guard, completion on CPU torch | 54 | 35.823 |
| work_budget including the README commands on CPU torch | 10 | 11.339 |

The tests cover clock arithmetic, invalid windows, incomplete updates,
concurrent publication refusal, nonregular files, missing synchronization,
unavailable reports, immutable history, distinct compatible run selection,
time and storage calculations, CLI and Python agreement, and the guide.
`node --test tests/test_project_author.cjs` passed 15 tests.
`python tests/acceptance_cuda_project.py` displayed measured phases and
overnight work from a simulated synchronous device for both scratch and
committed runs in headless Chromium. Ruff, JavaScript syntax checks and
`git diff --check` passed. The temporary database clusters were stopped.

Next tackle memory attribution, sustained and variable-phase workloads,
and matched-compute decisions. A trainer declaration cannot prove device
placement or synchronization. Eight-hour numbers are projections only.
Retain the physical testing gate.

## G5 tensor storage attribution

Verified on CPU. Measure live PyTorch storage by phase and device. Count overlapping
storage once across parameters, registered buffers, gradients, optimizer
state and trainer-selected inputs, activations and temporary buffers. Keep
unsupported tensors, unobserved categories and unavailable CUDA allocator
statistics visible. Never retain tensors for reporting, change autograd
hooks, reset peaks or query CUDA for CPU tensors. Preserve observations on
controlled failure. Read bounded private reports independent of model bytes.
Surface the measurements through run history, budgets, CLI and workspace.

Own `tuldok_log/{__init__,work,memory,_reports}.py`,
`tuldok_project/{work_budget,builds,__main__}.py`,
`static/project-workspace/{screens,tabs,training}.js` and `static/project-workspace/base.css`,
`tests/{test_tuldok_project_memory.py,test_project_author.cjs,
acceptance_cuda_project.py,text_study.cjs}`, `examples/work-budget/`,
`docs/{agent-quickstart,contracts/project-folder}.md` and these plans.
Verify aliasing and byte totals independently, frozen report integrity,
interrupted training, missing and malformed observations, model equivalence
and overhead. Exercise real CPU-only torch, disposable PostgreSQL and Git,
and headless Chromium. Use simulated device readings for CUDA paths.
Keep physical tests gated.

For overhead, compare 100 paired CPU decoder updates after ten warmups.
Use one thread, seed 1729, equal initial parameters, identical tensors
and alternating order. Measure all four snapshots every update against
the same update without collection. Include summary construction. Exclude
disk publication. Require identical losses, parameters, gradients and
AdamW tensor state. Report median paired extra milliseconds and the
ratio of median step times. Investigate median overhead over 2 ms per
instrumented update before recommending a sampling interval.

### G5 evidence

2026-12-26 on the working tree based on `da1b94b2`. Linux Mint 22.2,
Intel Core Ultra 9 275HX, Python 3.12.3, one thread, PyTorch 2.14.0+cpu,
CUDA hidden. Temporary Git checkout, local project home and PostgreSQL.
The original seven tests showed no trainer API, private report path or
retained memory evidence. The [implemented contract](../../contracts/project-folder.md#tensor-storage-by-phase)
includes bounded ingestion even on a controlled training failure.

Repeated the [CPU pilot](../../../examples/work-budget/README.md#inspect-storage-at-four-phases)
with the `--memory` option. Used `v1.trial` with a 60 s wall limit and
`v1.budget` for the [five-run table](g5-cpu.json). Each pilot processed
122,880 measured tokens after five warmup updates. Observations are
from the fifth warmup. Checked all four measured runs independently
against the shapes, precision, embedding storage, three views of the
projection, attention result, gradients, label copy and AdamW state.

| Batch | Context | Precision | Attention tensor bytes | Backward tensor bytes |
| ---: | ---: | --- | ---: | ---: |
| 8 | 96 | FP32 | 1,536,860 | 1,522,784 |
| 16 | 96 | FP32 | 2,526,108 | 2,315,424 |
| 8 | 48 | FP32 | 1,042,268 | 1,126,496 |
| 8 | 96 | BF16 autocast | 1,143,644 | 1,129,568 |

The reference had 182,528 bytes of weights and 365,084 bytes of
optimizer state. Before backward the gradients were cleared. Afterward
the gradient storage was 182,528 bytes. The sampled attention tensors
occupied 983,040 bytes in FP32 and 589,824 with BF16 autocast at the
same shape. The temporary label copy at the loss occupied 6,144 bytes.
The observed tensors are a subset. Hidden saved tensors and short-lived
workspaces could occupy additional memory.

The two batch 8 FP32 runs with and without sampling produced identical
weights. Explicit `tu build --recover` at disposable Git commit
`d339971632770f6a283b7611a013ef47ce855608` rebuilt the two runs.
`tu check-trials` matched the original weights for each. All four
files had SHA-256
`8de39a25e13a13c3bcc08c7cb269b33a97f52053fa8430c750154157944789d0`.
Running `python examples/work-budget/overhead.py` produced
[100 paired timings](g5-overhead.json). Median update times were
8.274 ms and 8.966 ms, a ratio of 1.084. The median of paired
differences was 1.035 ms for four snapshots, within the 2 ms target.
Parameters, gradients, losses and optimizer tensor state matched exactly.
Use sparse observations outside the throughput window. This measurement
excludes disk publication and covers only a small CPU model.

Ran `PYTHONPATH=tests:. python -m unittest -v` with modules prefixed by
`test_tuldok_project_` except `test_tuldok_log`. There were 247 distinct
passing tests. The host rerun used the ordinary Tuldok environment
without PyTorch.

| Modules | Passed | Seconds |
| --- | ---: | ---: |
| memory, work_budget, test_tuldok_log, gpu_guard with CPU torch | 49 | 49.718 |
| builds, builds_commands | 75 | 87.927 |
| training, service, v1 | 78 | 43.557 |
| continuation, completion, cuda_trial with CPU torch | 45 | 38.811 |
| Host rerun of memory protocol and unsafe file tests and work_budget.Observations | 6 | 0.805 |

An independent byte-by-byte oracle covered 100 randomized interval
sets. Tests also checked cyclic optimizer containers, unsupported tensors,
absent and invalid readings, links, FIFOs, double publication, preserved
exception identity and the retained snapshot after a simulated OOM.
`node --test tests/test_project_author.cjs` passed 16 tests.
`python tests/acceptance_cuda_project.py` passed scratch and committed
runs in headless Chromium with GPU disabled. The first fixture had
repeated an exited PID, causing a correct refusal. Changed only the
fixture sequence to model release. Inspected the 1440 by 900 render.
Switching phases updated amounts and shares, showed the skipped tensor
and cleared stale allocator figures without horizontal table overflow.
Ruff, Node syntax checks and `git diff --check` passed. Temporary
clusters were stopped.

No physical GPU or display action. Actual hardware allocator coverage,
device memory overhead and sustained performance remain unverified.
Next address variable-phase feasibility and matched-compute comparisons
on bounded CPU workloads while retaining the hardware approval gate.

## J1 · Run an ordinary JAX CUDA script without PyTorch

At `4908b956` a CUDA declaration with JAX alone fails in the script
validator, Python trial, environment check and workspace. The runtime
maintainer owns tuldok_project/{environments,scripts,v1,__main__,
builds,serving,service}.py, static/project-workspace/author.js,
tests for project environments, CUDA trials, serving and the CUDA
browser journey, the CUDA stand-in, docs/contracts/project-folder.md,
this ledger and issues.md. Keep optional packages in private
interpreters. Preserve the torch check when both libraries are pinned.

Reproduce rejection before editing. For JAX alone require an explicit
CUDA backend, local GPU and device identity under the reviewed mask.
Disable XLA preallocation for probes and execution. Reject conflicting
overrides. Keep CPU checks metadata-only and CPU steps masked. Exercise
unavailable, partial and changed devices, cached checks, launch,
trial, committed reuse, serving and workspace review. Verify real
CPU JAX with the GPU hidden. Recheck existing torch, browser and
shared GPU guard tests using stand-ins and private PostgreSQL.
No new application dependency. Record physical testing separately
with bounded, monitored admission after the isolated checks pass.

### J1 trial design

Update the CUDA section of docs/agent-quickstart.md with the JAX
trial path and check the CLI's backend label on the captured report.

Include examples/jax-trial/{fit.py,verify.py,README.md} and compact
`j1-runs.json` evidence. Use a two-dimensional controlled system.
Compare a linear readout of position and action to the same readout
with the position multiplied by the action. Predict signed quarter
turns with 128 full-batch gradient updates from zero, 256 training
points and 64 disjoint validation states. Hold data and update count
fixed. At step 16 require mean endpoint error below 0.001 with
interaction and above 0.5 without it. Compare all six weights,
all training losses and every validation error to a separate
double-precision calculation within 0.0001 absolute. Require exact
working and committed output on each device and a no-work replan.
This tests backend behavior and one inductive bias at one seed.

Run a CPU pair and its replay first. Then on the shared reference GPU
allow four sequential 60-second training commands with G14 admission,
the normal GPU lock, 8,192 MiB free reserve, 6,144 MiB job limit
and 128 MiB same-user background allowance. Check three idle samples
and the kernel log before and after each. Stop on refusal, missing
telemetry, instability, driver event, timeout, wrong device, failed
verification or display trouble. No driver or desktop changes.

### J1 results

At `4908b956` the new trial cases failed before approval because the
API required torch. The isolated device probe also ignored JAX.
At `8476c16e` the CLI, Python and workspace accept a JAX CUDA
declaration. Both the check and the command require CUDA when JAX
is the selected backend. JAX allocates on demand. Definitions
including torch retain the torch check. The real CPU-only JAX
installation failed the CUDA check with no local backend as expected.
The CPU metadata test caught an extra unused field in the probe
request. Restored its original format before verification.

Follow the [experiment](../../../examples/jax-trial/) with Linux,
private PostgreSQL 16, Python 3.12.3 and JAX 0.12.2. See the
[environment, run IDs, file hashes and observations](j1-runs.json).
Used two separate project folders and a separate CUDA interpreter
without torch. The first CPU invocation put `--yes` after both
positionals and failed argument parsing. Put it before the project
to run the reviewed command noninteractively. Direct CPU output
matched both CPU trials. All four working runs matched fresh
committed builds byte for byte on the same device. Both plans
showed zero builds. Cross-device file bytes differed.

| Features | CPU error at 16 | GPU error at 16 | Largest absolute difference from scalar reference |
| --- | ---: | ---: | ---: |
| Linear | 0.75013825 | 0.75013824 | 1.39e-7 or less |
| Interaction | 0.00020866 | 0.00020866 | 9.06e-7 or less |

The interaction encodes the exact dynamics as a linear map. The
result demonstrates the effect of that representation on these
states only. Checked each full report. Disposable copies with one
wrong weight, altered loss, NaN, missing rollout value, wrong device
or swapped feature flag all failed the independent check.

On December 28, 2026 the four training commands on the RTX 5090
Laptop GPU took 1.919–1.999 seconds each. Held the workstation
lock across the private project check and launch. Three idle checks
before and after each passed. No new matching kernel errors.
Fourteen in-run monitor samples saw at most 536 MiB for the job,
53.05 MiB background and at least 22,710 MiB free. Sampling can
miss short peaks. No claim about large-model JAX throughput or
PyTorch-specific allocator details. GPU serving was checked with
a stand-in only.

With CUDA hidden run `python -m unittest -q` on the project test
modules below with tests and the checkout on PYTHONPATH. All 254
passed in 167 seconds. After improving the CLI label, the CUDA
trial, environment and CLI suites passed 88 tests together.

```bash
python -m unittest -q test_tuldok_project_{environments,serving,gpu_guard,cuda_trial,script_capture,script_preview,trial,trial_decline_cli,service}
python tests/acceptance_cuda_project.py
```

The Chromium journey verified JAX authoring, torch scheduling and
scratch and committed execution using the CPU stand-in. Ruff,
JavaScript syntax, shell syntax, local example links and Git
whitespace checks passed.

## G19 · Measure a decoder before committing a study

At 47a33663 G5 has simulated GPU evidence and the real decoder has
process readings. Give researchers a short trial with the same Fit,
packed training data and optimizer as the study. Use a separate
`examples/byte-decoder/pilot.py`, guide and CPU tests in
`tests/test_tuldok_decoder_pilot.py`. Leave the training tree intact.
Own this plan, issues and `g19-pilots.json`. Report selected tensor
storage, allocator peaks and process peaks separately. Sample the second
warmup only. Require equal traces and final parameters with sampling
off and on. Check weight, gradient, optimizer, activation and input
bytes independently. Refuse mismatched devices. Start with CPU tests,
including the existing memory and GPU guard suites.

On the reference GPU use up to five sequential 60 s trials. Time
65,536 tokens per pilot after two warmups. Compare BF16 at batch four
with contexts 256 and 512, FP32 at four by 512 and BF16 at eight by
512 with and without observations. Use the shared GPU slot, no other
training, the G14 guard, 8192 MiB free reserve, 6144 MiB process limit
and 128 MiB combined background allowance. Check kernel logs and idle
readings before and after each trial. Stop the series on refusal,
missing telemetry, driver error, excess memory, timeout, failed check
or display trouble. Keep only counts, timings and digests. Do not infer
overnight throughput or physical equality of warmup costs.

### G19 results

At `4ef6ae17` the [decoder pilot](../../../examples/byte-decoder/README.md#check-gpu-memory-before-a-study)
ran in an isolated project on Linux Mint, PostgreSQL 16 and CPython
3.12.3. With CUDA hidden and torch 2.14.0+cpu the missing script
failed both new tests before implementation. Run
`python -m unittest test_tuldok_decoder_pilot test_tuldok_project_memory test_tuldok_project_gpu_guard`.
All 50 tests passed in 40.09 s. Two managed quick CPU trials reproduced
identical results. The documented shell function also ran short and
small with the CPU interpreter and device. Ruff and Git checks passed.

The [GPU trials](g19-pilots.json) used a GeForce RTX 5090 Laptop GPU,
driver 595.84, PyTorch 2.10.0+cu128 and nvidia-ml-py 13.620.70. Follow
the guide with the limits shown. We used the equivalent `v1.trial`
and `v1.budget` calls, holding the workstation slot outside the private
project home. Checked three idle samples and the kernel log before and
after each run. All ten checks passed. Training had at least 20,735 MiB
free and 53.05 MiB peak background use. All 40 monitor samples passed.

| Case | Timed tokens/s | Allocator peak bytes through warmup | Sampled process peak MiB |
| --- | ---: | ---: | ---: |
| short | 36,463 | 1,131,607,040 | 1,478 |
| small | 61,559 | 1,488,929,792 | 1,816 |
| fp32 | 26,265 | 1,899,987,968 | 2,232 |
| study | 82,174 | 2,175,288,320 | 2,498 |
| control | 82,636 | unavailable | 2,498 |

Each case recorded 65,536 timed tokens. The study and control matched
byte for byte across all 18 trace rows and the final parameter digest.
All measured shapes matched the parameter count from the layer sizes,
four bytes per parameter and gradient, two FP32 AdamW moments and
132 four-byte CPU counters. The study had 203,038,720 weight bytes.
The last block's expansion held 16,777,216 bytes. The logits held
2,113,536 bytes. Inputs shared storage with labels, totaling 65,536
bytes. Selected tensors omit other saved activations and workspace.
Allocator peaks include earlier allocations and exclude driver costs.
The monitor samples the process and can miss brief peaks.

These are single feasibility observations with a separate CPU benchmark
running. The controls check numerical equivalence. Timing differences
cannot establish a stable overhead or predict a full study with saves.

## G6 · Scheduled validation and storage

Verified on da1b94b2 plus the working tree. G4 projects eight
one-second updates in 15 seconds given five updates with one four-second
validation every fourth update. The second validation makes that 16
seconds. Preserve existing unscheduled reports. Add optional cadence,
whole updates and measured additive storage to tuldok_log/work.py,
tuldok_project/work_budget.py, __main__.py, the workspace speed reading
in screens.js, examples/work-budget and the project contract. Cover
strict validation, missing samples, overlapping schedules, terminal
events, rounding, invariance of already recorded predictions and CLI
and browser presentation in test_tuldok_project_work_budget.py,
test_project_author.cjs, acceptance_cuda_project.py and text_study.cjs.

Gates include exact synthetic elapsed and capacity checks against
enumeration, scheduled storage under varying counts and a prospective
CPU PyTorch pilot with validation every 40 updates, a retained snapshot
every 100 and fixed final weights. Use a 175-update pilot then 850
updates with the same batch 8, context 96, FP32, one thread and seed
1729, each limited to 60 s. Aim for absolute time error within 25%
and exact retained output bytes. Check weights against a plain run and
replay in Git. Save prediction and actual in g6-*.json here. No desktop
GPU. Real sustained performance and compute matching remain separate.

### G6 evidence

The [contract](../../contracts/project-folder.md#periodic-validation-and-snapshots)
preserves the original unscheduled format. Scheduled measurements count
all tasks due at the boundary. Integer search with rational costs matched
direct enumeration one nanosecond before, at and after each of 69 successive
boundaries for two schedules, including coincident tasks. The example above
now fits seven steps. Unobserved phases suppress forecasts, missing
retention suppresses scheduled storage and inconsistent reports cannot
supply estimates.

Used Python 3.12.3, PyTorch 2.14.0+cpu and a single thread on the Intel Core
Ultra 9 275HX with isolated PostgreSQL. Ran the [scheduled pilot](../../../examples/work-budget/README.md#budget-validation-and-retained-snapshots)
through `v1.trial` under the limits above. Saved the [forecast](g6-prediction.json)
with `v1.budget(..., hours=8, units=652800)` before running the longer trial
(local name `longer`). Verified unchanged projections in the
[actual check](g6-check.json) and inspected the [longer window](g6-observed.json).

| Quantity | Pilot | Forecast | Observed |
| --- | ---: | ---: | ---: |
| Measured updates | 175 | 850 | 850 |
| Validation passes | 4 | 21 | 21 |
| Snapshots | 1 | 8 | 8 |
| Total seconds | 1.711 | 3.729634 | 4.039 |
| Total output bytes | 370850 | 1668825 | 1668825 |

Time error was −7.66%. Scheduled output matched exactly. The fixed
and linear scenarios missed by −1,297,975 and +132,447 bytes. Ran
`tu budget project PILOT --units 652800 --actual LONGER` and `tu run`.
Rebuilt periodic, longer and plain via `tu build --recover --yes`
with the checkout on PYTHONPATH at isolated fixture commit
`846ccc4e9bd44216a389a73be757070fa4a208d6`. `tu check-trials project PILOT --control LONGER`
matched both declared outputs. Independently compared filenames and
SHA-256 digests for all 12 files, including the nine snapshots, to
their committed replays. The 850-step final weights also matched the
plain uninstrumented schedule control on both runs at
`e399e2d6ece5ec15f444a71148acec92185383ef94a9ee3fe0286a6f17051cd9`.

`python -m unittest` with CPU PyTorch passed 37 checks in
`test_tuldok_project_work_budget`, `test_tuldok_project_memory` and
`test_tuldok_log`, including execution of the new example commands.
The repository interpreter passed 87 in project CLI, v1, training
and trial tests. `node --test tests/test_project_author.cjs` passed 16.
`python tests/acceptance_cuda_project.py` passed in headless Chromium
with GPU disabled and the simulated device. Inspected the scheduled
reading at 1440 by 900. Ruff, Node syntax and Git whitespace checks passed.

This short pilot measures synthetic input on one CPU. The probe overlaps
training data and provides timing evidence only. The overnight counts
are extrapolations. Irregular intervals, rotating checkpoint storage,
long-run throughput and physical GPU operation remain unverified. Next
separate token parity from matched training compute in comparisons.

## G7 · Matching declared training compute

Verified at da1b94b2 with G6 in the working tree. The reference,
wide and short pilots in G4 timed 122,880 tokens each. Their five
warmup updates and different attention shapes make the training
matmul estimates unequal. Add opt-in fixed-update FLOP accounting to
tuldok_log/work.py, __init__.py and tuldok_project/work_budget.py,
v1.py, __main__.py, a run reading in screens.js, the CPU work-budget
example and project contract. Preserve older reports and their timing
checks. Expose exact whole-update plans under a common ceiling and
verify held-out runs against pilot IDs in order. Distinguish the
declared arithmetic proxy from hardware work and scientific controls.

Use tests/test_tuldok_project_work_budget.py and a dedicated compute
test module, test_project_author.cjs, acceptance_cuda_project.py and
text_study.cjs. Require exact integers beyond JS safe range, agreement
with enumeration, explicit exclusions for incomplete or incompatible
controls and disjoint observed runs. Test CPU training projections,
retained reports, CLI and Python parity and headless browser readings.
No GPU actions. On the G4 configurations above, use FP32, seed 1729,
one CPU thread, five warmup steps and 60 s per job. Count only dense
matrix products in forward and backward, two operations per multiply
and accumulate, full square attention and no recomputation. Check
against CPU PyTorch operation counts using unfused math attention.
Plan before launching held-out training at 60 billion FLOPs per arm.
Require exactly equal totals including warmup, no overspend, rejection
of an off-by-one run and byte equality on committed replay. Save
g7-*.json evidence here. No generalization or efficiency claims.

### G7 evidence

The [private measurement and comparison contract](../../contracts/project-folder.md#match-estimated-training-flops)
uses trainer-declared estimates, fixed work per update and a distinct
variant identifier. All counts of FLOPs travel as exact decimal strings.
Pilot and verification runs must be disjoint. Changed precision,
environment, visibility mask, cost model, schedule or input controls
cannot silently validate a different experiment. Continuations are
excluded pending cumulative cost accounting.

Ran on the Intel Core Ultra 9 275HX with Python 3.12.3, CPU PyTorch
2.14.0+cpu, disposable PostgreSQL and the settings above. In
`test_tuldok_project_compute.Accounting`, PyTorch FlopCounterMode
observed the following counts for the forward and backward pass with
the math attention backend. The three columns sum to exactly the
independently calculated estimate for each shape.

| Batch × context | addmm | mm | bmm | FLOPs per update |
| --- | ---: | ---: | ---: | ---: |
| 8 × 96 | 44,040,192 | 88,080,384 | 56,623,104 | 188,743,680 |
| 16 × 96 | 88,080,384 | 176,160,768 | 113,246,208 | 377,487,360 |
| 8 × 48 | 22,020,096 | 44,040,192 | 14,155,776 | 80,216,064 |

The original `v1.trial` pilots with `--count-flops` timed 122,880
tokens each. Saved the [plan](g7-plan.json) with
`v1.budget(directory, pilots, flops=60_000_000_000)` before creating
the comparison runs. The largest common total was 57,755,566,080
estimated FLOPs per run, leaving 2,244,433,920 unused. Verified
unchanged predictions, exact targets and [observed durations](g7-verified.json)
with `verify=observed` and identical CLI JSON from
`tu budget project A B C --flops 60000000000 --verify X Y Z --json`.

| Shape | Pilot FLOPs with warmup | Timed steps planned and observed | Total updates | Forecast seconds | Actual seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 × 96 | 31,142,707,200 | 301 | 306 | 2.693 | 2.653 |
| 16 × 96 | 32,086,425,600 | 148 | 153 | 2.557 | 2.557 |
| 8 × 48 | 26,070,220,800 | 715 | 720 | 2.223 | 2.321 |

A separate 302-step run for the first shape reported 57,944,309,760
and failed verification. Rebuilt the six original runs with
`tu build --recover --yes` and the checkout on PYTHONPATH at isolated
Git commit `78dd82c04f2dcd8d1336296b42ebe4999585281f`. The
[committed checks](g7-replay.json) preserved the target and all six
weight files byte for byte. Ran the [example driver](../../../examples/work-budget/README.md#match-training-compute)
from a fresh folder with `python examples/work-budget/match.py DIRECTORY --cpu "$CPU"`.
It created the comparison runs via `v1.vary` and produced the same
six SHA-256 values. [Automation results](g7-automation.json) include
a +30.5% time error for the first shape. The committed replay of that
shape took 5.831 s while a browser check overlapped part of the replay.
There is no causal attribution for the timing variability.

Ran `python -m unittest` in three groups against isolated local state.
All 179 tests passed. With CPU PyTorch, 46 covered project compute,
work budgets, memory and tuldok_log. In the repository environment 87
covered project CLI, v1, trial and training and 46 covered offline
evidence v1, build commands and completion. Enumeration checked 405
two-cost and ceiling combinations. `node --test tests/test_project_author.cjs`
passed 16. `python tests/acceptance_cuda_project.py` passed scratch and
committed paths in GPU-disabled headless Chromium with a CPU fixture.
Inspected the 1440 × 900 reading, including 27,021,597,764,222,979 FLOPs
without numeric rounding. Ruff, Node syntax and Git whitespace checks
passed. Stopped the disposable clusters.

This verifies arithmetic matching for declared fixed-cost training.
Physical instructions, changing sequence shapes, routed experts,
optimizers and measured long-run throughput fall outside this example.
No GPU action was taken. Independent fits, paired evaluation and
uncertainty still need a separate demonstration. Next address temporal
data leakage across windows and sources before evaluating rollouts.

## D4 · Temporal exclusions for sequence data

Verified on da1b94b2 plus G7 in this working tree. At seed 17
two distinct clips of one episode with windows [0,10) and [5,15)
and separate clip labels yielded test and train respectively under
equal shares. Existing groups can keep an entire trajectory together
but cannot express separated windows or chronological boundaries.
Catalog sequence bundles already protect whole trajectories and initial
families. Preserve their semantics.

Own this plan, issues.md, tuldok_project/{freeze_groups,temporal,steps,
check,dependencies,plan}.py, tests/test_tuldok_project_{steps,temporal}.py
and docs/contracts/project-folder.md. Add two explicit policies to
project freeze. Use sorted intervals per source to protect overlapping
and close windows under shares. For forecasting, use shared chronological
cutoffs instead of shares and record every eligible window dropped across
a cutoff or gap. Read integer half-open input-through-target intervals.
Preserve exact content, existing splits and metadata links through
unselected records via the shared component graph. Refuse ambiguous
metadata, conflicts, impossible requests and silent loss of evidence.

Gates include a pairwise overlap oracle, nested and adjacent intervals,
clock bounds, transitive links, canonical source identity, deterministic
output under input reordering, exclusions and empty partitions. Use
real isolated Git and disposable PostgreSQL to check planner notes,
changed policies and selective reuse. Exercise at least 20,000 windows
on CPU with a separate cross-split check of the emitted records, record
time and peak memory, and run project and catalog sequence regressions.
Keep prior behavior without a temporal policy. No desktop GPU use.

The Annotate drawer currently creates only ordinary share splits.
Extend this milestone to static/project-workspace/annotate.js and
tests/browser_project_workspace_annotate.cjs. Expose source fields,
chronological cutoffs and gaps, preserve ordinary and map-based
selections and verify saved settings, field visibility, validation
and narrow layout in an isolated headless GPU-disabled browser.

### D4 evidence

On 2026-12-27 the [two temporal policies](../../contracts/project-folder.md#time-windows)
passed the following checks on Linux, Intel Core Ultra 9 275HX, Python
3.12.3, CUDA hidden, with temporary Git projects and isolated PostgreSQL.
The original overlap case now refuses an impossible two-split assignment
when grouping windows of one source. A pairwise oracle validated connected
components on 100 shuffled inputs including nested intervals. Separate
tests enumerated every integer window with endpoints from −9 to 12 for
gaps 0–3 and checked the records against allowed tick sets. An omitted
bridge still linked records across the cut and prevented leakage.

For a binary trajectory of 100 frames with six observed frames and
four target frames per example, the freeze omitted 24 of 91 windows
at cutoffs 50 and 75 with gaps of three ticks. Reading the emitted bytes
independently found exactly frames 0–46, 50–71 and 75–99 in train,
validation and test. In the committed dataset build, widening a gap
from one to two retained 12 instead of 14 of 20 windows. Only the
freeze rebuilt. The earlier product still held all 14 records, and
removing recorded temporal policy evidence made the new one stale.

With `PYTHONPATH=tests:.`, ran `/usr/bin/time -v .venv/bin/python -m
unittest -v test_tuldok_project_temporal.Windows.test_twenty_thousand_windows_against_per_frame_ownership`.
Two full freezes of 20,000 synthetic windows across 20 sources and
independent readback took 3.83 s wall time including fixture generation,
126,768 KiB peak RSS. Grouping formed 5,000 indivisible blocks and
16,000/2,000/2,000 records. Checked individual frame ownership including
gap ticks. Chronological cutoffs yielded 12,000/4,000/4,000 records.
This measurement uses small text payloads and integer frame metadata.

Passed 273 distinct Python tests via `python -m unittest`. Project
temporal, steps, completion and curation passed 117 plus three added
temporal cases. Plan, check and offline check passed 99. Catalog
allocation, sequence release, sequences, scientific release and
release preview passed 54 including the external NumPy test, initially
skipped and then run with `TULDOK_NATIVE_READER_PYTHON` set to the
isolated CPU interpreter with NumPy 2.3.5. Ruff, Node syntax and Git
whitespace checks passed.

`node tests/browser_project_workspace_annotate.cjs` saved both methods,
rejected an unsafe integer and checked the existing default definition.
Fixed a premature read of a form still loading in the test. The screenshot
also exposed a default dataset without a task. The drawer now prefers
an annotated dataset with records, preserving explicit choices. Repeated
the browser journey in light and dark at 1440 × 900 and 1000 × 800.
Inspected the updated 1000 × 800 layout. The form fit within the drawer.
`node tests/browser_project_workspace_curation.cjs` retained exactly
the 97 map-selected records through Freeze and passed the near-copy
review and layout checks. Both used headless Chromium with GPU disabled.

This verifies declared intervals. Missing source relationships, omitted
target ticks and clock misalignment cannot be inferred from arbitrary
payloads. Per-source separation can still allow correlated examples.
Whole-trajectory catalog protection remains unchanged. Next address
benchmark contamination between separately produced datasets and
evaluation inputs. Physical GPU approval remains pending.

## D5 · Check benchmarks against independently prepared training data

Freeze membership digests are local to one set of IDs. A new test
collection can copy earlier training material without sharing any IDs.
Compare two explicit run products, optionally two partitions of one
product. Use the full verified record lists for transitive links and
limit the reported matches to the requested sides. Include exact bytes,
normalized text, declared source fields and optional contiguous phrases.
Report coverage, reproducible example IDs and uncertainty. Support a
nonzero exit on overlap for automated checks. Do not execute project code.

Own this plan and issues.md, tuldok_project/{contamination,freeze_groups,
integrity,v1,__main__}.py, tests/test_tuldok_project_{contamination,steps}.py
and docs/contracts/project-folder.md. Check renamed files, transcripts,
shared excerpts, source bridges, duplicate IDs, missing or changed files,
input limits, deterministic sampling, unknown independence and empty
selections. Exercise CLI and Python with historical runs in disposable
Git and PostgreSQL. Compare to an independent oracle and measure a larger
CPU corpus. Preserve existing freeze, integrity and inspection behavior.

### D5 evidence

On 2026-12-27, da1b94b2 plus working tree, Python 3.12.3 on the
Intel Core Ultra 9 275HX. [Usage and limits](../../contracts/project-folder.md#benchmark-contamination)
cover both interfaces. A disposable Git/PostgreSQL study verified
an original training import against a separately imported benchmark
after the training data changed. The original matched one of two
questions on a three-word excerpt. The replacement matched zero.
CLI prefixes resolved to the full Python report. With
`--fail-on-overlap`, the respective exits were 3 and 0. Altering a
same-size historical manifest gave exit 1 without a report.

Ran `.venv/bin/python -m unittest -v` with `PYTHONPATH=tests:.` on
test_tuldok_project_{contamination,steps,integrity,inside,temporal,cli,
v1,case_inspection,replay}. All 196 passed. Independent exhaustive
pair comparisons agreed on matching IDs for phrase lengths 2 through
10. Duplicate IDs, stale hashes, malformed lines, oversized products,
links, FIFOs, substituted bytes between verification walks and
missing labels on unselected records prevented reports.

Measured with `/usr/bin/time -v .venv/bin/python -m unittest` on
test_tuldok_project_contamination.Contamination, including fixture
creation. The fifty-thousand-record test found all 500 planted
excerpts among 5,000 benchmark records with no extra matches.
Indexing the benchmark reduced peak RSS from 100,088 to 81,012 KiB
on this fixture (0.84 s and 0.81 s wall respectively, single runs).
The million-phrase test used 42,564 KiB and 0.72 s. It checked
1,022,000 distinct training trigrams against two benchmark trigrams
and matched only the one inside the final document. Synthetic inputs
do not establish throughput on a full pretraining corpus. The current
checker expects bounded manifests, explicit data run IDs and aligned
source fields. Undeclared relations and arbitrary transformations
remain outside this evidence.

## W2 · Partially paired comparisons

At da1b94b2 with D5 changes, comparing two case maps with keys
{common, train-only} and {common, second-only}, values [0,1] and [7,8],
yielded an unpaired mean difference interval [−8,−6] marked significant.
That design shares a case. One pair cannot supply resampling variation.

Own this plan and issues.md, tuldok_project/comparing.py,
static/project-workspace/{compare,tabs}.js and compare.css, tests/test_tuldok_project_comparing.py,
tests/test_workspace_approval_summary.cjs, tests/browser_project_workspace_compare.cjs
and docs/contracts/project-folder.md. Keep legacy return shapes and
arithmetic for disjoint and sufficiently paired samples. Suppress the
one-shared-key fallback. Show how many unpaired measurements paired
comparisons omit and the limits of case resampling. Exercise missing
measurements, distinct group keys, frontier suppression, comparison
regressions, browser layouts and old response shapes. Separate work
remains for inference across fits, nested groups and hardware repeats.

### W2 evidence

On 2026-12-27, da1b94b2 plus D5 and W2 working tree, same CPU,
Python 3.12.3 and torch 2.14.0+cpu. The failing example now gives
no difference interval in either direction for every supported
statistic. A second common key enables paired resampling. Disjoint
keys preserve the earlier unpaired calculation. One unavailable
axis suppresses a two-axis separation claim. See [case interval
semantics](../../contracts/project-folder.md#interpreting-case-intervals).

With disposable PostgreSQL and `PYTHONPATH=tests:.`, ran
`python -m unittest -v` on test_tuldok_project_{comparing,wave_timing,
case_inspection}. The repository interpreter lacked torch and skipped
both wave checks. Repeated the entire group with the CPU interpreter.
All 25 passed including both wave subjects. Eight overlap the D5 suite.
`node tests/test_workspace_approval_summary.cjs` verified omitted
counts of five and one on hover and focus, and no invented totals
on incomplete responses. `node tests/browser_project_workspace_compare.cjs`
passed with display variables unset, GPU disabled and light and dark
themes at widths 390 and 1440. Repeated after darkening the light
theme interval text. Checked the screenshot and interval numbers,
charts, field comparisons, layouts and absence of request failures.
Ruff on changed Python, node syntax checks and git diff --check passed.

The legacy method still treats individual measurement keys as independent
units. Next add explicit experimental units, including paired seed
blocks, distinct fit IDs, nested source families and timing sessions.
Check known effects and missing observations before exposing intervals
for those designs. Physical hardware checks still await approval.

## W3 · Paired uncertainty by experimental unit

The legacy case bootstrap cannot distinguish a hundred random seeds
from a hundred correlated horizons of one fit. Build a separate
read-only CLI and Python analysis of explicit pairs of committed
benchmark run IDs. Verify original products and retain fit IDs, seeds,
benchmark split and dependencies. Support paired fit seeds, case IDs,
nested source groups and timing sessions. Compare equal-weight means
from the declared outer units. Use whole-unit paired resampling and
show its scope. Surface incomplete pairs, shared training and unknown
independence without claiming a significant advantage.

Own this plan and issues.md, tuldok_project/{uncertainty,study_runs,
__main__,v1}.py, tests/test_tuldok_project_uncertainty.py and
docs/contracts/project-folder.md. Keep existing result formats stable.
Gates include exact arithmetic, a separate resampling oracle, repeated
observations and unequal clusters, source nesting, nulls and unmatched
keys, shared or mispaired fits, corrupt or mixed products, selective
rebuilds and reproducible reports from pinned historical runs. Exercise
the CLI and Python on real CPU fits in isolated Git and PostgreSQL.
Record synthetic data and limits separately from GPU evidence.

Predeclare the small workflow check on the tiny project's CPU waves.
Pair seeds 3, 7, 11 and 19, 200 Adam updates at batch 256 per arm.
Compare 0.002 against 0.001 learning rate on the same 400 cases.
Use mean error, candidate minus baseline. This exercises attribution
and numerical agreement within 1e-12, with no quality threshold or
winner selection. Require four fit units, eight distinct training
runs, a separate 400-case analysis of a single pair and no rebuilds
when repeating the unchanged target.

Promote this procedure into examples/paired-waves/{study.py,README.md}
so a researcher can prepare the paired recipes and analyze their
products without copying IDs from the test. Use the same code for the
integration test. Write only to a new destination and check the regular
project plan and build flow. Preserve the tiny project unchanged.

Retain w3-wave.json and w3-replay.json here. Replay a clean Git clone
against new local storage and a separate isolated database on the same
CPU. Check all 3,200 error values, all model tensor values, fit means
and interval for exact agreement. Compare timing passes separately.

### W3 evidence

2026-12-27, da1b94b2 with this working tree, Intel Core Ultra 9 275HX,
Python 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5 on Linux. No physical GPU
use. See the [experimental units contract](../../contracts/project-folder.md#paired-experimental-units)
for the estimator, historical inputs, coverage guards and assumptions.

Executed the [paired wave workflow](../../../examples/paired-waves/README.md)
using `python examples/paired-waves/study.py prepare`, a new Git commit
c11303723afb8782345a80dbebf426baddefc28f of the generated project and
the documented connect, plan, build and report commands. Used
`--yes` only for the inspected CPU fixture. The harness initially
expected 17 separate plan steps. Inspection showed one benchmark
step expands to eight subject evaluations. Corrected the harness
and reused the prepared fixture. Both builds planned ten steps, zero
GPU steps, ran 17 jobs and scheduled zero more on a second build.

The [fit report](w3-wave.json) gives a candidate mean error of
0.05650062 against 0.06172451 for the control, a difference of
−0.00522388. The exploratory paired interval across four seeds is
[−0.00609066, −0.00440118]. The case interval conditional on the
first fixed pair was [−0.00632347, −0.00252899] from 400 waves.
These estimates address different questions. Four fit pairs are
insufficient for a strong claim about learning rates. No model
selection or final performance claim follows from this check.

Replayed with `git clone --no-local`, clean status, an independent
temporary PostgreSQL cluster initialized via `scripts/local_postgres.py`,
new TULDOK_PROJECT_HOME and TULDOK_SETTINGS, and the same interpreter.
The [replay evidence](w3-replay.json) compares each subject by name.
All four NumPy data arrays matched. Loaded CPU state dictionaries
with `torch.load(..., weights_only=True, map_location='cpu')`. Checked
equal key sets, types, shapes and contiguous bytes for all 48 tensors
(692,352 parameters across eight fits). Recorded SHA-256 of concatenated
tensor bytes in sorted key order. Compared all 3,200 numeric error
values by case and hashed sorted-key Python JSON maps. The complete
fit estimates, unit means and intervals were identical. The 400 raw
timings all varied. Run IDs belong to the separate disposable stores.
This was a same-host replay, without an independent operator.

With a disposable database and `PYTHONPATH=tests:.`, CPU
`python -m unittest -v` passed 98 tests across
test_tuldok_project_{uncertainty,comparing,wave_timing,case_inspection,
benchmark_variants,v1,cli,contamination} and test_project_recorded_lineage.
Ruff and git diff --check passed. The numerical oracle used separate
paired draws and statistics.quantiles on twelve known effects.
Duplicating readings 100 times left the fit interval unchanged. With
uneven submitted readings the same observations produced means of 13
across families, 9 across cases and 32/3 across episodes. Four hundred
passes of one session yielded no session interval. Missing values,
unmatched keys, drift, omitted controls and shared training ancestors
prevented unsupported claims. Changing only the fixture evaluator
reran both evaluations, preserved the fit and retained the historical
comparison. Mutating same-sized results invalidated inspection.

These are paired conditional comparisons. Unknown dependence, hidden
external state, omitted groups on both sides and seed use inside
arbitrary Python remain researcher responsibilities. Next automate
controlled seed and ablation matrices for user projects with fixed
budget checks, explicit validation versus final panels, and a
discoverable route from a comparison to its paired cases.

## W4 · Matched seed and ablation matrices

The W3 example still has to create definitions and find paired IDs
itself. The general sweep scheduler searches training logs. It does
not predeclare matched cost per arm or compare seeded held-out panels.
Give projects a reusable design document and preview, save and report
commands. Keep generated definitions ordinary, create-only and Git
reviewable. Use existing plan and build approval and verify the
WorkMeter measurements of every fit before reporting paired contrasts.
Save a separate final evaluator only for a manually selected candidate
and its control after validation. Reject incomplete or stale evidence.

Own this plan, issues.md, w4-*.json evidence, docs/contracts/project-folder.md,
tuldok_project/{matrix,matrix_design,work_budget,study_runs,__main__,v1}.py,
tests/test_tuldok_project_matrix.py and examples/ablation-matrix/.
Gates include exact integer cost arithmetic including warmup, setting
paths, strict input validation, transactional preview, stale reviews,
collision safety, missing and unequal work, distinct seed propagation,
unchanged reuse, validation versus final selection and preservation of
negative findings. Exercise CPU training in a disposable committed
project and compare results against independently computed values.
Check project, uncertainty, planning and budget regressions. Continue
to leave the physical display GPU untouched.

W4 CPU pilot declaration at da1b94b2 plus the working tree. For a
synthetic nonlinear regression with eight Gaussian features, train
one hidden layer with Adam at 0.01, batch 32, on 1,024 fixed examples.
Pair seeds 3, 7, 11, 19. Compare 16 tanh units with 32 tanh units and
16 ReLU units under 1,250,000 dense matrix FLOPs per fit. Include two
warmup updates. Require PyTorch operator counts to match 19,456 and
38,912 per update, hence 64 or 32 updates at 1,245,184 each fit.
Use mean absolute error on 128 validation examples to pick the better
non-control arm (first in order if tied), even if both lose. Preserve
both contrasts. Require all current fits reused for a distinct 128-case
test panel and zero runs on repeat. Independently recompute all errors
from weights with NumPy within 1e-5 absolute and paired estimates from
recorded rows within 1e-12. One CPU thread per run, 180 seconds per
command, no GPU steps. This tests workflow correctness only.

### W4 evidence

2026-12-27 on Linux Mint 22.2, Core Ultra 9 275HX. Working tree at
`da1b94b2` plus the changes above. Python 3.12.3, torch 2.14.0+cpu,
NumPy 2.3.5, PostgreSQL 16, CUDA hidden. No physical GPU calls.
The [matrix command and Python API](../../contracts/project-folder.md#matched-seed-and-ablation-matrices)
reuse the existing project preview transaction, commit, plan, build
and result evidence. See the [runnable study](../../../examples/ablation-matrix/)
for the commands. CPU pilots ran in disposable Git projects with local
settings, product roots and database clusters separate from the user's.

- First project `7589d6b` held the design. `c8a3799` added 12 recipes
  and one panel. Plan showed zero GPU steps and 14 build steps.
  The first build completed 25 runs. PyTorch's mm and addmm dispatch
  counts on the first update matched every planned cost. All 12
  training windows agreed with the budget, totaling 14,942,208 estimated
  linear FLOPs. Repeated validation started zero commands.
- [Original report](w4-final.json) contains both validation comparisons,
  every fit and benchmark ID, trainer windows, per-seed means, intervals
  and worst case changes. Validation MAE was 0.782983 for the control,
  0.799495 for width 32 and 0.580234 for ReLU. Wider training had half
  as many updates and lost on average. Its paired interval crossed zero.
  Kept both findings in `889a640`. Applied the predeclared rule and
  added only the ReLU and control test panel in `79df221`.
- Final plan showed nine reused dependencies, one build and no GPU work.
  Eight evaluations reused the selected fits. Mean error changed from
  0.680358 to 0.503640, difference −0.176718. Of 128 test cases, 48
  worsened, including test-88 by 0.394254. Repeating started zero runs.
  Verified `tu values` on the first validation subject of the wide arm.
- [Replay evidence](w4-replay.json) used `git clone --no-local` of
  `79df221` and a new PostgreSQL cluster, settings and product store.
  Reconnected the same interpreter and rebuilt validation and final
  in order. The first check expected equal historical commits for
  all 33 runs and failed. The original validation ran at `c8a3799`.
  Git showed exactly two added files since then, the validation CSV
  and final benchmark. Checked the appropriate revision per stage
  and unchanged training code, design and validation definitions.
  All 33 products had new IDs. The selection digest retained the
  original ID set's fingerprint and correctly flagged the replay.
- Compared keys, shapes, types and array bytes for all splits and
  all 12 models. Compared all 2,560 result records, paired estimates,
  intervals, seed examples and case summaries exactly. All matched.
  The evidence hashes use SHA-256 on concatenated arrays in sorted
  output and array name order or Python sorted-key JSON of the ordered
  values list. Both independent NumPy checks passed. Maximum absolute
  discrepancy was 4.10e-7 or less, and all three direct paired contrasts
  agreed within 1e-12. Wall times are local observations.

The CPU suites used `PYTHONPATH=tests:. python -m unittest -v` and
a disposable `TULDOK_DATABASE_URL`. The run across test_tuldok_project_
{matrix,plan,compute,work_budget,v1,uncertainty,cli} passed 105 tests.
After adding per-case diagnostics and stronger controls, 56 passed
across {matrix,compute,plan,v1}. After displaying both arm means,
36 passed across {matrix,cli}. The suites overlap. Coverage includes
stale reviews, rollback on late collision, pending drafts, noncanonical
numbers, mismatched cost, changed work within an arm, incomplete panels,
case ID overlap, and preservation of the losing arm. Ruff and
`git diff --check` passed.

Limits remain. Equal declared cost cannot establish how a trainer
used the data or whether uncounted work varied. Case IDs cannot prove
independence. The final panel reuses selected fits, with only four seeds
and no selection or multiplicity correction. This was one operator on
one CPU host. The study checks the workflow and gives no evidence of
leadership, GPU throughput or general model superiority.

## G22 · Run CPU evaluations with CUDA hidden

From `be3b4d1e` use `fix/cpu-evaluation-cuda-runtime`. In a real
transport project the first evaluator edit planned zero GPU steps
but failed on the environment's CUDA check with the device hidden.
The dataset, fit and first evaluation used the same interpreter.
The second evaluation never launched.

For CPU-only work on a previously verified CUDA binding, check the
exact Python executable, version and package pins without querying
the device, waiting for the GPU slot or replacing the last hardware
record. Refuse drift. Keep explicit environment checks, failed binding
handling, GPU launch verification and approval checks intact.
Own tuldok_project/builds.py and environments.py, focused tests in
tests/test_tuldok_project_cpu_runtime.py, docs/research-projects.md,
this ledger and issues. Verify refusal before the fix, behavior with
the slot occupied and the mask empty, unchanged records, stale inputs,
ordinary CPU and GPU admission regressions and a real evaluator edit
on the existing fit. Do not train another model for this fix.

After the original transport comparisons end, reuse each of the three
complete Tuldok projects. Change the report from eight cases to three,
five and seven in order, committing each edit. Hide CUDA and hold
the corresponding project GPU lock for the entire build. Require one
new CPU evaluation at each revision, unchanged dataset and fit IDs,
an empty worker mask, the original 72 scores, all spatial fields and
the requested ranking. Confirm zero builds on replanning and compare
the environment record before and after. Preserve the excluded project's
refusal before its fourth command as a separate baseline observation.

### G22 verification

With a CPU stand-in for the connected CUDA interpreter, the original
build failed on the occupied slot. Four metadata failure cases also
replaced the saved binding status. At `3402b6ca` all six focused tests
passed. The CPU command runs with the device hidden. Python patch
version, executable or package drift and missing probe evidence block
launch. An unverified binding still needs its full check. A mixed plan
ran the CPU command then refused the simulated replacement GPU under
reservation. A hidden GPU could not launch GPU work.

Use the [transport example](../../../examples/plume-world/README.md)
with a ready CUDA environment and existing fit. To reproduce the
original failure, use the application at `be3b4d1e` in a disposable
project, commit an evaluator-only edit, then run the build with
`CUDA_VISIBLE_DEVICES=""`. The plan requested one CPU evaluation.
The launcher asked for CUDA before starting it and marked the
binding failing. Recheck that binding explicitly with a visible GPU
before reuse. The fix preserves an existing successful verification.
It does not convert a previous failure into success.

On the same Linux workstation, use the three completed seed 17
transport projects from the iteration benchmark and run the controller
at `3402b6ca`. With CUDA hidden, open the private project's
`gpu.lock` through `builds.gpu_slot(True)`. For each committed
`report_count` change run `tu plan PROJECT benchmarks/validation`,
then `tu build PROJECT benchmarks/validation --yes`. Review
`tu products` and `tu run`, verify the full validation panel with
`scripts.benchmark_research.verify_results` and repeat the plan.
The initial audit used the run listing for worker masks. The mask
belongs to run details. Correcting this lookup required no new runs.

| Project in trial order | Three cases | Five cases | Seven cases |
| --- | ---: | ---: | ---: |
| 3 | 4.170 s | 4.076 s | 4.139 s |
| 5 | 4.133 s | 4.032 s | 4.091 s |
| 7 | 4.037 s | 4.225 s | 4.119 s |

All nine builds produced exactly one new evaluation each with an
empty CUDA mask, the requested case ranking, identical 72 scores
and matching field arrays. The dataset, fit, environment check and
remaining work stayed unchanged. Median build wall time was 4.119 s.
The report sizes and order differ from the original timing series.
Use this evidence for CPU availability and reuse only.

With CUDA hidden and private PostgreSQL 16, run `python -m unittest -v test_tuldok_project_{cpu_runtime,environments,builds,gpu_guard,cuda_trial,completion}`
in Bash with `PYTHONPATH=tests:.`. All 178 tests passed in 119.658 s.
Ruff passed for the changed Python files.

## G24 · Wake a live sweep on logged scores and cancellation

At `90f5daf1` the two 50 ms polling loops can add work after a
rejection. The runtime maintainer owns tuldok_project/{sweeps,
launcher,_file_events}.py, launcher and sweep tests, the project
contract, this log, issues.md and g24-wake.json. Use Linux file
events only as hints. Recheck the actual metrics, cancellation file
and child status. Preserve polling on unsupported filesystems and
unavailable watches, ordinary launch timing, final reads, shutdown,
reaping and GPU supervision. Bound log wakeups and descriptor use.

Compare the G12 CPU decoder at 240 updates per rate on the parent
and candidate, in AB then BA order. Use step 20 then doubling with
exact observations. Extend a one-fit search in a new process, with
the better rate first for pruning, then second for a full trial.
Verify full and partial traces against unpruned direct controls,
reuse, all decisions and the winner. Target at most two logged
updates beyond rejection per candidate run, at least 50% reduction
in median extra steps and at most 10% increase in median time for
an extension that keeps the trial. No GPU work. Check unavailable
notifications, unrelated events, late metrics and child exit.

### G24 results on December 28, 2026

The delayed-poll test timed out on the old reader. At `fdeaecee`
the halving reader watches the training directory after it appears.
It reads immediately after registration, then coalesces bursts with
a 2 ms delay. The custodian waits on its own directory and the
leader's pidfd. Directory events never prove cancellation or child
exit. The original 50 ms timeout still works if a watch fails or
events are lost. The two owners each close their own inotify fd.
The existing launcher keeps sole ownership of the leader's pidfd.

The [paired CPU measurements](g24-wake.json) used CPython 3.12.3,
PyTorch 2.14.0+cpu, NumPy 2.3.5 and a private PostgreSQL 16 cluster
on Linux. Times include startup and shutdown of the command adding
the second candidate. All 16 distinct fits matched the direct
controls through their final logged training and validation rows.
The first fit was reused each time. Every search selected 0.002 at
validation loss 2.4600486755371094. With that rate first, the other
trial crossed its cutoff at step 20. With 0.002 second both finished.

| Order | Version | Extra updates | Pruned extension s | Full extension s |
| --- | --- | ---: | ---: | ---: |
| 1 | Parent | 17 | 3.776 | 4.662 |
| 2 | Candidate | 1 | 3.787 | 4.670 |
| 3 | Candidate | 1 | 3.762 | 4.747 |
| 4 | Parent | 11 | 3.808 | 4.734 |

Both candidate runs met the two-update limit. Median logged waste
fell 92.9%, from 14 to one update. The median full extension took
0.22% longer, within the 10% allowance. Median pruned extension
time fell just 0.46%. No claim about general elapsed time, GPU
savings, or unlogged work follows from two pairs.

Use a trusted checkout, a fresh absolute directory in BASE, a
CPU interpreter in CPU with the application requirements and the
packages above, and an isolated database. Export both revisions
and use the same external measurement script from the
[Optuna comparison](https://github.com/MrScripty/Tuldok/pull/365)
in each. Only its Tuldok path runs here. The trainer comes from
each export, with identical original G12 source.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir "$BASE/A" "$BASE/B"
git archive 90f5daf1 | tar -x -C "$BASE/A"
git archive fdeaecee | tar -x -C "$BASE/B"
for version in A B; do
  git show a2128aed:scripts/benchmark_halving.py > "$BASE/$version/scripts/benchmark_halving.py"
done
for label in A1 B1 B2 A2; do
  PYTHONPATH="$BASE/${label:0:1}" "$CPU" -P - "$BASE" "$label" <<'PY'
from pathlib import Path
import sys
from scripts import benchmark_halving as bench, benchmark_research as b
root = Path(sys.argv[1])
where = root / sys.argv[2]
where.mkdir()
base = root / 'controls'
if not base.exists():
    base.mkdir()
    for rate in bench.RATES:
        bench.control(base / str(rate), rate)
controls = {r: bench.trace(base / str(r) / 'output') for r in bench.RATES}
rows = {}
for key, order in [('prune', bench.RATES), ('keep', bench.RATES[::-1])]:
    rows[key] = bench.extend(where / key, 'tuldok', order, controls)
b.write(where / 'check.json', rows)
PY
done
```

On the candidate with private test storage and CUDA hidden, all
199 tests passed in 142.783 seconds. The separate
`test_tuldok_project_sweeps.SweepMeasurements` readback also passed.
It checks the two orders, 16 unique run IDs, final digests, decision
steps, medians and ratios. Run from the checkout using Bash.

```bash
export PYTHONPATH="$PWD/tests:$PWD" CUDA_VISIBLE_DEVICES=''
python -m unittest -q test_tuldok_project_{launcher,sweeps,gpu_guard,training,work_budget}
```

A disposable integration of the pending branches with `f4053230`
passed 65 focused checks including the search comparison and earlier
decoder references. SafeTensors 0.8.0 enabled the optional decoder
source test. The integration was local and did not change any PR.

## G15 Preparing and recovering a CUDA study

At 7a2eec50 all three study preparations rejected a CUDA 12.8 build.
PyTorch reported 2.10.0+cu128 while the installed distribution recorded
2.10.0. Check the imported build without a device probe, retain the exact
distribution pin for connection and leave CPU profile requirements intact.
Own the three reference examples' prepare scripts, documentation and
study tests. Reproduce with devices hidden, check both misleading and
absent suffixes and run the CPU suites with isolated Git and PostgreSQL.

For a bounded recovery test use the G14 host monitor at 7fed0645 and
the new byte decoder preparation. Use the study shape, full attention,
seed 17 and BF16 with 128 total updates, saving every 64. Compare a
managed uninterrupted control against a separate cancelled run and its
reviewed continuation. Require identical packed offsets, per-update
metrics and final weights. Check validation outputs and record lost work,
time and sampled memory. Limit each command to 120 seconds, reserve
8192 MiB and stop above 6144 MiB sampled job memory or 128 MiB existing
background usage. Check for driver trouble and stop on any monitor
failure or instability. Do not increase load after an unsafe reading.
Record the result here and in the issue list. This tests recovery at
study shape. The full four-seed comparison remains a separate gate.

### G15 verification and stopped hardware test

At 61d7f580 all three `--profile study` preparations worked with CUDA
hidden and `tu check` returned zero errors and warnings. Used Linux Mint
22.2, CPython 3.12.3, PyTorch 2.10.0+cu128, NumPy 1.26.4 and SafeTensors
0.7.0. The environment definition pinned the installed torch version
2.10.0. All three new tests first failed on the old preparation scripts.
With CPU torch 2.14.0, private Git projects and disposable PostgreSQL
16, `PYTHONPATH=tests:. python -m unittest test_tuldok_{byte_decoder,character_flow,plume_world}`
in Bash passed 32 tests. The skipped managed image test passed separately
with `TULDOK_KMNIST_CACHE` pointing to the four verified publisher archives.

For the control, set recipe steps to 126 plus two warmup updates,
`save_every` to 64 and `wall_hours` to 0.033333. Use the default full
attention arm, context 512, batch 8 and the study's deterministic CUDA
settings. Commit the definitions, connect the interpreter and build
`recipes/decoder` with the policy above. The first trainer import
failed before training because SafeTensors 0.7.0 required `packaging`.
Installing packaging 26.4 in the private environment fixed that import.
The next build reused the prepared dataset.

The RTX 5090 Laptop GPU attempt **failed**. The trainer completed 128
updates and the supervisor recorded exit zero, 11.549 seconds and no
strays. The GPU monitor reported `external` after 22 execution samples.
Tuldok rejected the result and published no product. Peak job memory was
2498 MiB, background 53.05 MiB, minimum free 20,765.88 MiB and peak
utilization 99%. No matching NVIDIA kernel errors appeared. The report
cannot distinguish a genuine new client from a trainer exiting between
the driver query and the ownership check.

CPU inspection verified the 609,280,539-byte step-64 checkpoint against
its receipt, all optimizer step counters, scheduler position and both RNG
states. All 128 logged updates had eight offsets and finite metrics. The
132 final tensors contained 50,759,680 finite values. The longer position
table adds 196,608 parameters over the CPU reference. For diagnosis only,
the synchronized 516,096-token window reported 7.112 seconds, including
6.475 seconds compute, 0.034 seconds data wait and 0.594 seconds saving.
No physical retry, interruption, validation or continuation followed
the monitor stop. Reproduce the process exit race in isolation before
returning to the original recovery gate.

## L3 · Test attention over the full decoder context

Start `feat/decoder-study-context` directly from `main` at `8c177015`.
The study trains on 512 positions but evaluates only 128. Every query
in the existing panel fits inside the local attention window. Preserve
the 128-position CPU benchmarks. For new CUDA studies sample 32 distinct
513-byte windows per split with the existing overlap rule. A CPU probe
found enough qualifying modules on CPython 3.12.3. Score positions
1–512 including separate descriptive means for the first 128 and last
384. Keep all positions in the primary analysis. Check the validation
panel against its pinned sources.

Own decoder preparation, corpus, validation audit, verification,
guide, decoder and audit tests, this ledger, issues and `l3-results.json`.
Expose effective updates and per-command limits before preview. Require
complete retained and replayed traces, matched pack offsets and learning
rates, exact weight contents, scores and completions. Prove the checks
with CPU fixtures and managed CPU recovery before CUDA. Do not change
the trainer, optimizer, evaluation kernel or recovery policy.

Use the study profile without recomputation. Run seeds 17, 29, 43 and
59, reversing arm order for alternating seeds. Compare 16 layers of full
attention against a local window of 128 at the same dense cost. Each fit
has two warmups and 4,094 measured updates of 4,096 tokens. Preselect
local for test irrespective of validation. Report mean local minus full
next-byte loss in nats with the default paired fit bootstrap, paired t
sensitivity on the same fixed panel, all four differences, the largest
case regressions and the two segments. Require each fit to beat uniform
prediction on each panel, independently recomputed loss within 1e-5
and exact generation. Preserve failures. Use validation only to inspect
overlap sensitivity. Do not infer a benefit from a small sample alone.

On the shared RTX 5090 Laptop GPU, hold the workstation slot, require
three idle readings and check kernel errors before and after every
command. Use an 8,192 MiB desktop reserve, 6,144 MiB job ceiling,
128 MiB background allowance and 480 s per training attempt. Stop on
lost monitoring, pressure, driver errors, display trouble, failed
checks or under 8 GiB free product storage. No automatic retries.
Cancel full seed 17 after update 2,080. Review and resume its scheduled
2,048 checkpoint. Measure lost work, elapsed time, storage, sampled
memory, data wait and throughput. Require zero GPU steps for both
evaluation panels. Rebuild all eight fits uninterrupted in a clean
clone with new products and an empty database. Require distinct run
IDs and exact training, generation and evaluation replay.

### L3 preparation and CPU verification

At `8c177015`, a three-attempt trace with a different discarded
third batch passed verification. The new panel and recovery options
were also absent. The checks at `98483a68` require the same complete
overlap rows at every boundary and compare all fit seeds, schedules,
learned weights, scores and generated bytes on replay. Verify the CPU
path under a private home and database, CUDA hidden, repository and
tests on PYTHONPATH and one OMP, MKL and OpenBLAS thread. Run
`python -m unittest -v test_tuldok_byte_decoder test_tuldok_decoder_audit test_tuldok_decoder_sensitivity test_tuldok_project_gpu_guard`.
On Linux Mint 22.2 with CPython 3.12.3, PostgreSQL 16, torch
2.14.0+cpu, NumPy 2.3.5 and SafeTensors 0.8.0 the first 69 tests
passed in 248.27 s. The two additional schedule, identity and
full-context verifier tests passed separately in 3.79 s. The managed
tests include direct PyTorch, recomputation and recovery after a
scheduled save. Ruff and Git whitespace checks passed.

The [longer study](../../../examples/byte-decoder/README.md#longer-study)
uses a separate PyTorch 2.10.0+cu128 interpreter with NumPy 1.26.4,
SafeTensors 0.7.0 and packaging 26.0. With CUDA hidden, the extractor
packed 4,560,914 training pairs from 153 modules. It found 32 windows
per split and the audit verified every validation byte against the
pinned sources. The matrix preview declared 47,394,173,837,377,536
estimated dense FLOPs. Keep the hardware measurements and replay
evidence in a separate follow-up from main after this change lands.

### L3 reference compatibility

The source check in `test_tuldok_decoder_benchmark` failed on the
original CPython inventory. The new corpus module changed the prepared
source digest from `883a9bac` to `d343c306`. Compatibility includes
the extractor even on the unchanged CPU path. Extend this branch to
own the reference lookup in `scripts/benchmark_decoder.py`, its tests
and `l3-decoder.json`. Rerun the G18 protocol on core 4. Require all
eight 50.56M direct and managed CPU runs to match B1 data, traces,
weights, scores, samples and rankings. Require one identical checkpoint
digest per mode across both engines. Keep earlier records and refusal
tests. These trials overlap GPU work and only assess correctness.

Using the same CPython inventory and CPU packages as G18 with
a separate PostgreSQL 16 database, run
`python scripts/benchmark_decoder_recompute.py "$NEW_DIRECTORY" --core 4`.
The [eight new trials](l3-decoder.json) preserved every scientific
fingerprint and ranking. In both modes only the source-bound checkpoint
hash changed. All four trials in each mode agreed, including direct
and managed fits. The source lookup now checks the full new record
alongside G18 and L2. The original B1 and G10 identities still resolve.
All 17 tests passed in 1.78 s with
`python -m unittest -v test_tuldok_decoder_benchmark`.

### L3 GPU results

On December 28, 2026, the [full study](l3-results.json) used
`98483a68` on one NVIDIA GeForce RTX 5090 Laptop GPU with 24 GiB.
Follow the [decoder instructions](../../../examples/byte-decoder/README.md#longer-study)
using CPython 3.12.3, NumPy 1.26.4, SafeTensors 0.7.0 and PyTorch
2.10.0+cu128. Use a private PostgreSQL 16 database and separate
product storage. Keep generated products outside tracked paths. A
clean-tree check initially stopped the continuation because a private
product directory appeared as untracked work. After inspecting the
tree we excluded just that directory locally and checked again.

Use the L3 schedule and monitoring limits above. For the first fit
use `scripts.benchmark_recovery.interrupt` with recipe
`recipes/span-full-s17` and `Schedule(2048, 2080, 4096)` on the empty
project. The cancellation took 0.770 s from request to exit. The
last complete step was 2,091. Review the step 2,048 identity, save
the continuation plan and build that exact review. The 609,280,539
byte checkpoint took 0.421 s to stage, 0.165 s to verify and 0.472 s
to restore. All 43 repeated updates matched. Only 4,096 updates
contributed to this model. The recovered fit took 219.628 command
seconds including lost work. We did not time a direct GPU control.

The nine training commands took 1,756.825 s. Across both arms, 32,768
effective updates included 16 warmups and processed 134,217,728 tokens.
The retained windows timed 134,152,192 tokens in 1,717.632 s, including
32.734 s for 55 saves and 6.645 s waiting for data. These windows
exclude warmup, the interrupted boundary save, its discarded tail and
launch overhead. The sustained 78,103 tokens/s was 5.0% below the
short G19 pilot's 82,174. Separate CPU work overlapped some commands.
Do not attribute the difference to any one cause. Across 3,500
samples the job peaked at 2,498 MiB, background clients at 53.05 MiB
and free memory stayed above 20,725 MiB. Sampling can miss short peaks.
The original products occupied 6.65 GiB.

### L3 comparison

Use the saved design with `matrix --report`. After validation save
the results, commit the original choice of local attention, build
the final target and report again with `--finalist local`. Both
panels used only CPU evaluation. All eight fits were reused on test.
Here are the changes in nats per byte, local minus full. Positive
values favor full attention.

| Training seed or statistic | Validation | Test |
| --- | ---: | ---: |
| 17 | −0.04321 | −0.05657 |
| 29 | +0.05506 | +0.07231 |
| 43 | +0.06233 | +0.06648 |
| 59 | +0.03858 | +0.04948 |
| Full mean | 1.06337 | 1.08909 |
| Local mean | 1.09156 | 1.12201 |
| Paired difference | +0.02819 | +0.03292 |
| Primary 95% bootstrap | [−0.01864, +0.05869] | [−0.02581, +0.06939] |
| Secondary 95% paired t | [−0.04918, +0.10556] | [−0.06326, +0.12911] |

Each model beat uniform next-byte prediction on both panels.
Three seeds favored full attention but both intervals include zero.
These four pairs do not settle the architecture choice. Rechecking
the recovered comparison through `v1.uncertainty` at `6f3f6885`
required the matrix design. Explicit pairs alone withheld inference.
The secondary endpoints matched the independent calculation from
the four per-seed differences with three degrees of freedom within
1e-9. Both methods assume independent fits on the fixed cases.

For predictions 1–128 the average differences were −0.02718 on
validation and −0.02308 on test. For 129–512 they were +0.04665
and +0.05159 respectively. The arms learned different weights and
the two segments use different targets. This contrast alone cannot
identify which keys matter. Local attention worsened 21 validation
and 19 test cases on average. The largest regressions were
`unittest/__init__.py@2712` (+0.15516) and
`multiprocessing/context.py@3985` (+0.19705). Seven validation
windows matched training phrases at five words and 31 at three.
Neither partition reversed the sign. A single unmatched case at
three words gives little information. No test case was removed.

### L3 clean replay

Clone the saved project at `7c659ad5` with `git clone --no-local`.
Verify a clean tree, a separate project home and an empty PostgreSQL
database with zero runs. Rebuild in the same order. Each project
produced 26 successes including corpus preparation, validation audit,
eight fits and 16 evaluations. The original cancellation and one
unknown replay attempt bring the total to 54 distinct run IDs.

After four successful replay fits, the supervising shell exited with
status 143 during full attention at seed 43. The cause is unknown.
Tuldok recorded an unknown outcome and accepted no product. A local
record suggested cancellation after 89.352 s with exit status −15.
It lacked a verified hardware report. After checking for surviving
processes, kernel errors and three idle readings, we explicitly ran
a separate fit from step zero. We left the step 1,536 checkpoint
unused. All 1,645 logged updates matched the original and the new fit.
The unknown attempt counts toward storage only. The eight successful
uninterrupted training commands took 1,769.648 s and averaged 77,282
timed tokens/s. Across 3,527 samples, job memory peaked at 2,498 MiB
and free memory stayed above 20,677 MiB.

Run the [verification steps](../../../examples/byte-decoder/README.md#inspect-failures-resume-and-replay)
on CPU with `--weights` in both projects. Pass the first report to
`--replay-of` in the clone. All 32,768 retained updates, batch offsets,
learning rates, final tensors, 512 case scores and 16 generated
completions matched exactly. Independent float64 checks of the
512 predictions per case put the maximum absolute loss discrepancy
below 4.11e−7. The replay reproduced both paired intervals. This
establishes repeatability on this workstation. The replay adds no
independent seeds and does not measure another researcher's experience.

## L1 · A decoder at reference size

The attention cost pilot has a single tiny layer and synthetic sequences.
It cannot exercise an end-to-end language-model workflow. Own this plan,
issues.md, l1-*.json evidence, examples/byte-decoder/ and
tests/test_tuldok_byte_decoder.py. Include an entry point in
docs/research-projects.md for the worked example and connect the verifier
to the existing streaming weight comparison operation. Build real next-byte prediction on
local CPython standard library files, without committing their contents.
Pin the corpus by digest, separate module families, audit example overlap,
stream packed training pairs with document boundaries, evaluate unseen
windows, sample completions, and compare dense attention with restricted
lookback using a fixed cost convention. Keep the learner ordinary Python.
Include a small CPU path and the full 16-layer, width-512, eight-head
model. Use the existing Git, measurement, checkpoint and matrix contracts.
No new public operations. Never probe a physical GPU in CPU mode.

Before tuning, establish direct PyTorch and managed Tuldok baselines.
Same interpreter and code, single host, CPU FP32, four threads, seed 17,
batch two by 128 tokens, 48 AdamW updates, including two warmups.
Publish one checkpoint after 24 updates to measure the storage budget.
The compiled project and bare loop must match every input block, loss,
final learned tensor, generated token and validation score exactly on
this machine. Measure process duration, work throughput, peak RSS,
stored bytes and incremental rebuild counts. Target under 4 GiB peak
RSS per process, under 600 seconds per command and under 5 GiB combined
pilot storage. Require zero GPU steps, exact repeat reuse and no model
rebuild on evaluation edits. Record negative or inconclusive outcomes
even if the loss does not improve. This CPU sizing exercise cannot
establish a speed advantage. Keep comparisons with established tooling
and repeated hardware trials open.

On the quick path exercise BF16, masked attention against an independent
oracle, causality, sample coverage, corruption refusal, explicit restore,
selection and paired evaluation. Require loss agreement within 1e-5
against an independent FP64 scoring calculation and exact local
continuation. Never substitute these for the substantive 24 GB study.
Predeclare separate budgets and thresholds before hardware comparisons.

L1 paired CPU extension before comparing the alternatives. Use the
same reference budget for each combination of seeds 17 and 29 with
full and 32-token per-layer attention. Keep the dense kernel and
mask, count the full attention square and charge 80,733,536,256
estimated matmul FLOPs per update. Use the matrix's full seed 17
subject for the managed baseline. Quick uses the same panel with
width 96, three heads, three layers, 16 updates and CPU BF16. Each
panel has 32 fixed 128-byte prediction windows. Report both directions
of change. Evaluate the sole predeclared candidate on test even if
its validation mean is worse. The two seeds are exploratory only.

L1 additional reproduction gate. A first unpinned reference comparison
missed exact equality. The same CPU recipe retried with the same
OMP, MKL and OpenBLAS thread count settings as the direct process passed.
The quick direct evaluator also required the same thread environment.
Repeat from a fresh Git checkout of the version with explicit settings,
comparing direct execution and all four managed fits. Require exact
seed 17 full-attention equality for the training trace, weights,
validation and generation again. Keep the same per-process limits,
a 5 GiB peak storage target and predeclared evaluation rule. Retain
the original adverse evidence, retiring disposable product data before
the next large run.

### L1 initial evidence

Linux Mint 22.2 on the Core Ultra 9 275HX, CPython 3.12.3, torch
2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0, PostgreSQL 16. Working
tree at `da1b94b2` plus the goal changes. All generated repositories,
products and local settings were disposable. No physical GPU calls.
See the [walkthrough](../../../examples/byte-decoder/) for commands,
architecture, exact counting convention and reproduction instructions.

- On the test machine the extractor pinned 256 files, 153 distinct
  training files and 4,560,914 input/target pairs. It considered 62
  validation and 41 test files. No interpreter source text, completions
  or model payloads are included in the repository evidence.
- [Reference CPU experiment](l1-full.json) used template commit
  `dc3824f`, paired definitions `f6053c3`, validation summary `f5fa893`
  and final panel `658ccef` in a generated Git project. Each model saw
  12,288 tokens, of which 11,776 were timed. Each training window
  reported 3,875,209,740,288 estimated FLOPs including the first two
  updates. Local minus full was −0.018656 nats per validation byte
  and −0.029787 per test byte. It lost on two validation and six test
  cases, including urllib/parse.py at byte 32,508. No reliable ranking
  follows from two seeds or 48 updates.
- The first direct control used `train.py DATA SETTINGS OUT --bare`
  with four OMP and MKL threads and one OpenBLAS thread. GNU time
  recorded 50.62 seconds. The first managed training command took
  83.0 seconds. Both called `torch.set_num_threads(4)`. The managed
  environment lacked the explicit math-library declarations.
  [Numerical and timing evidence](l1-comparison.json) retains the
  failure. Inputs and schedule matched, but 15 losses and 27 gradient
  norms differed, beginning at update five. All 132 final tensors
  differed. Largest absolute parameter delta was 7.90e-7, maximum
  change to validation loss 2.21e-7 or less. The completion matched.
- A separate recipe at `e3de52e` with the explicit thread settings,
  same source and same training dataset reproduced the full trace,
  all 50,563,072 values and the 32 validation scores and generation
  exactly. The rerun took 62.0 seconds, 221.18 measured tokens/s
  against 252.28 direct. The direct and managed timers include a
  checkpoint. These single timings are sensitive to load. Some
  diagnostics and tests overlapped other fits. They do not isolate
  orchestration overhead. The first round occupied 5,008,752,601
  bytes under the study root before retiring its large temporary
  files. The database and Python environment are separate.
- Tuldok `weights_compare` streamed all 132 SafeTensors arrays using
  the two seed 17 validation fits. L2 distance was 7.7488951264
  across attention variants, 0.0000528912 across thread environments.
  Direct NumPy float64 differences agreed to 1e-10. Independent
  single-sequence log-sum-exp in float64 agreed with all 256 original
  reference measurements within 5.64e-8. This checks reduction and
  row mapping using the same model. The training implementation is shared.
- [Quick CPU experiment](l1-quick.json) used `56a033a`, `0661ad6`,
  `19928d5` and `fb7e666`. An initial BF16 backward failed on this CPU.
  Torch anomaly detection identified GELU. Changing attention backend
  did not help. Running GELU in FP32 on CPU BF16 inputs kept the
  projections mixed precision. Quick training then passed. The first
  quick direct evaluator inherited one OMP and MKL thread instead of
  four. With identical weights, 21 of 32 scores differed by up to
  3.54e-8. Explicit evaluator settings restored exact equality. The
  256 quick score checks agreed within 4.87e-8. Committing only a
  comment in evaluate.py at `03aa6a0` caused four new validation
  evaluations and retained all five dataset and model run IDs.
- In the separate quick project `703d75a` a controlled exception
  after update 10 stopped the managed trainer. Used `run --json`,
  `plan --continue-from RUN 8 IDENTITY --save-review FILE` and
  `build --review FILE --yes`. The child restored in 9.57 ms,
  excluding staging and process startup. Total child runtime 1.697 s.
  Two updates repeated. Ten parent and eight child rows agreed exactly
  with their portions of the uninterrupted trace, as did all 28 final
  tensors. The compatibility check rejects a different attention mask.

### L1 fresh checkout with recorded thread settings

2026-12-27, same workstation and interpreter. Prepared `reference`
again with the CPU GELU adjustment, explicit environment and revised
disk declarations. Used commits `9ab6484` and `035c4af` in a new
generated study. Dropped its unused temporary database schema, then
used `git clone --no-local`, a fresh schema and product root, and
reconnected the interpreter. Ran `direct.py` before the managed
validation build. Committed the summary at `d0d0c21` and the final
panel at `38e24ce`. [Replay evidence](l1-replay.json) includes the
independent checks, original run IDs, step and trace fingerprints,
timings, coverage and largest movements by tensor. This used the same
operator and machine. Changes to source and thread controls preclude
an exact replay claim for the earlier unpinned run.

- The version with explicit settings matched across the direct and
  managed full-attention seed 17 processes. Checked the packed byte
  stream, both evaluation arrays, all 48 training records, 606,915,037
  bytes of checkpoint state at step 24, 132 final parameter tensors,
  all 32 validation scores and completion bytes. The same sample
  also matched through `sample.py`. A different prompt produced the
  requested 24 bytes. Completion quality has no acceptance claim.
- Direct training command 40.037 s, 329.31 timed tokens/s. Managed
  training command 61.808 s, 244.15 timed tokens/s. The four managed
  trainers peaked at or below 1,243,720 KiB RSS. Total study scratch
  footprint at capture was 4,218,204,100 bytes. Timings exclude
  researcher setup. These are unrandomized process observations.
  Regression tests overlapped some later fits. Both trials showed
  slower managed training. A controlled causal attribution is open.
- One dataset, four fits and four validation runs. Four final
  evaluations reused the five upstream products. Both repeat builds
  ran zero commands. Checked all 256 case scores against the separate
  reduction, maximum absolute difference below 5.64e-8. Test NLL was
  3.151734 for full attention and 3.121947 for local attention. Six
  of 32 cases regressed. The verifier inspected all 50,563,072 learned
  parameters per side, with no sampled or unread arrays.
- On the same isolated CPU interpreter, `PYTHONPATH=tests:.
  python -m unittest -v` passed 65 tests across test_tuldok_
  {byte_decoder,project_matrix,project_weights,project_continuation,
  checkpoint_training}. The quick integration test uses the scripts
  and checks all 256 scores and weight coverage. A separate CPU test
  slices each query's keys by hand and compares softmax at 1e-12.
  The cost check sums mm, bmm and addmm in PyTorch's math attention
  backend. This bias-free network omits addmm, which the first test
  incorrectly counted as a required counter. Corrected the test
  to treat missing operator counts as zero.

Open L1 work includes a sustained 24 GB run and recovery at that scale,
generated-code quality, additional context lengths, independent
operators, profiling and matched trials against an established trainer.
The local standard library is a limited corpus. Larger data, delivery
licences and hardware budgets must be checked before broadening claims.

## G17 · Compare effective training updates across interruptions

I3 at a0dc308d restored every tensor and reproduced validation, but its
last command measured 1,024 of 2,048 updates. Repeating all four fits
to recover a cost comparison wastes GPU time. Start from 947a739e.
Keep existing designs and budget projections strict. Allow a study to
declare in advance that it compares useful training updates. Disclose
attempt time and repeated work separately. Do not infer prior training
from a step index or turn disjoint timings into a throughput observation.

Bind a trainer's optional counted, phase-free work window to an atomic
checkpoint. Keep old manifests byte identical. Carry only checked
measurements into restoration evidence. Validate every interrupted
segment, selection, runtime, step boundary and cost before comparison.
Require a common commit, input runs, precision, cost per step and batch.
Refuse missing, mixed, damaged or incomplete evidence. An invalid
comparison must leave training products available. Exercise the real
matrix through validation and final selection with no duplicate fits.
Use isolated CPU tests and a private database. Check the image trainer's
weights, logs and timing against its uninterrupted control.

Own `tuldok_log/checkpoints.py`, project continuation, work budget,
matrix design and report modules, their tests, the character flow
trainer, guide and tests, the project contract, this log and issues.
Keep changes on one focused branch directly against main.

The first two-interruption integration test reproduced a second
refusal. Paired statistics classified continued fits as descriptive
even after the work check. Extend the write set to
`tuldok_project/uncertainty.py` and its tests. Require the full checked
attempt chain in the ancestor set before fit-level analysis and keep
the shared-training exclusion. Ordinary comparisons with no such proof
must remain descriptive. Check final selection and fit reuse.

Extend the image example check to `examples/character-flow/verify.py`.
Its direct comparison currently hashes only the last command's trace.
Hash the exact prefix contributed by each attempt, discarding updates
after the selected step. Inject failure at update ten after saving
eight in an isolated copy of the quick trainer. Require exact recovery
against direct PyTorch, all held-out panels and zero additional fits
at final evaluation.

### G17 verification

At 3ffac99e on Linux with CPython 3.12.3, PyTorch 2.14.0+cpu,
NumPy 2.3.5 and private PostgreSQL, run the following with the test
directory and checkout on PYTHONPATH and CUDA hidden.

```bash
python -m unittest -v test_tuldok_{checkpoints,checkpoint_training,project_training,project_matrix,project_work_budget,project_continuation,project_uncertainty}
python -m unittest -v test_tuldok_character_flow
```

The first suite passed 143 tests in 186.29 s. Both disk pressure tests
skipped there passed separately in 14.44 s using the private R8 Linux
volume with `-k test_private_volume_full`. With `TULDOK_KMNIST_CACHE`
pointing to the four verified archives, eight image tests passed in
75.93 s. Ruff and Git whitespace checks passed.

The two-interruption matrix retained 1, 2 and 2 timed updates plus one
initial warmup. It matched the expected 1,200 estimated FLOPs despite
the child reporting 400. The report separately recorded two logged
updates beyond checkpoints. Tests rejected missing or damaged evidence,
commit, precision, cost or batch drift and unreviewed recovery. A shared
ancestor prevented fit inference. The default design still refuses
continuations.

The CPU image study restored step 8 after failing at 10. It retained
two warmups, six measured updates and eight more in the child. The
assembled trace, raw and EMA weights, validation arrays, values and PNGs
matched direct training exactly. Validation then planned only the
three remaining fits and evaluation. The final panel reused all four
fits. GPU verification of this new policy remains open. The effective
update policy does not cover scheduled phases, physical compute parity
or a trainer that misreports its work.

## G18 · Keep scheduled decoder checkpoints in paired studies

At 8fb0ea32 the decoder measures rotating saves. A matrix rejects its
continued fits even when the design permits effective updates. Bind
the measured prefix at a checkpoint due before the final update, with
the same single global checkpoint interval and retention policy across
attempts. Count earlier completed saves only. Do not fabricate a time
for the save in progress, publish an incomplete meter or combine
throughput across attempts. Preserve existing unscheduled and strict
designs. Refuse shifted schedules, off-boundary saves and mixed evidence.

Own `tuldok_log/{work,checkpoints}.py`, `tuldok_project/work_budget.py`,
the byte decoder trainer, verifier and guide, tests for those paths,
the project contract, this log and issues. Use isolated CPU PyTorch,
Git and PostgreSQL. Compare an interrupted managed fit with a direct
control, including retained rows, tensors, sample and all validation
values. Require the four-fit study to reuse its recovered model for
both panels and leave zero repeat builds. Test invalid windows,
cadence, retention, offsets, partial steps, skipped updates and damaged
evidence. Keep hardware tests separate from the CPU change.

The pinned CPU environment also rejects the trainer source on a clean
8fb0ea32 checkout. Extend the decoder benchmark and its tests to bind
the updated source to fresh evidence in `g18-decoder.json`. Run the
unchanged L2 protocol on core 4. Require all eight direct and managed
fits to reproduce B1 scientific results in both modes and agree on
each mode's checkpoint. Preserve earlier evidence and reject unknown
source trees.

### G18 verification

Before the change the interrupted CPU study failed when asked to
establish effective training work with scheduled phases. With
`9baf1be1` and `01276f62` the BF16 trainer stopped after update 10,
restored update 8 and completed 16. The first two warmups and six
measured updates preceded the child's eight. The matrix reported two
repeated updates and the declared cost. The retained trace, all tensors,
sample and validation values matched direct training. Validation needed
only the other three fits and evaluation. The final panel reused all
four fits. Replanning each panel scheduled zero builds.

The twice-interrupted fixture retained 1, 2 and 2 measured updates
plus one initial warmup for 1,200 estimated FLOPs. Changed retention,
offset, interval and final-save behavior all prevented comparison.
An active save cannot contribute a speculative duration to its own
receipt. Other periodic work and physical compute parity remain outside
this design. The intermediate decoder inspector still requires a
continuous trace. GPU recovery under this comparison policy remains open.

On Linux Mint 22.2 use CPython 3.12.3, the L2 CPU packages, PostgreSQL
16, temporary project and Git homes, CUDA hidden and one OpenBLAS,
MKL and OMP thread. Run from the repository root with tests and the
root on PYTHONPATH.

```bash
python -m unittest -v test_tuldok_{checkpoints,checkpoint_training,project_work_budget,project_matrix,project_continuation,project_uncertainty,project_training,decoder_diagnostics,decoder_audit,byte_decoder}
python scripts/benchmark_decoder_recompute.py "$NEW_DIRECTORY" --core 4
python -m unittest -v test_tuldok_decoder_benchmark
```

The first command ran 176 tests in 353.11 s on cores 8–11. The two
skipped private volume tests passed separately in 13.76 s using the
R8 mount. The last command passed all 17 tests. Ruff and Git checks
passed. A clean `8fb0ea32` checkout also failed the original source
assertion, so `69d2c17e` retains the older reference and adds the
[new L2 runs](g18-decoder.json). All eight 50,563,072-parameter fits
reproduced the B1 corpus, trace, learned weights, observations, scores,
artifacts and ranking. Both modes had new source-dependent checkpoint
digests, each identical across the two engines and repetitions. Some
measurements overlapped other tests. Use them for correctness only.

## W4a · Math library settings across arms

L1 showed that the trainer's internal thread count and matching
interpreter can leave small differences between executions. Check
whether an entire arm can differ from the other in OMP_NUM_THREADS,
MKL_NUM_THREADS or OPENBLAS_NUM_THREADS while still receiving a fit
interval. If reproduced, require consistent declarations in the
matrix report and before selection. Keep private runtime values out
of diagnostics. Own this plan, issues.md, tuldok_project/work_budget.py,
tests/test_tuldok_project_matrix.py and docs/contracts/project-folder.md.
Exercise committed builds, an explicit override on one arm and an
equal-settings control. Recheck compute and matrix reports.

Verified on the disposable PostgreSQL cluster. Before the change,
committed controls at OMP_NUM_THREADS=1 and candidates at 2 passed
both report and finalist preview after saving the results. Each arm
was internally consistent. Reproduced both missing refusals in
`test_math_threads_differ_between_complete_arms`. Now read only the
three thread declarations alongside the existing cost controls.
Reject unequal or one-sided declarations before returning a report
or preview. Identically absent declarations still allow analysis.
No private values appear in the response. The settings do not prove
the native library honored them. CPU `python -m unittest -v` passed
38 tests across test_tuldok_project_{matrix,compute,work_budget},
overlapping L1 checks. Rechecked the updated L1 matrix on both
panels. Ruff and `git diff --check` passed.

## I3 · CUDA image generation and recovery

On a fresh branch from dff96641 add a `cuda-pilot` profile to
`examples/character-flow/prepare.py`. Use the study architecture,
precision and batch with 2,048 total updates and one checkpoint at
1,024. Pair additive and gated conditioning at seeds 17 and 29 with
identical dense compute. Keep the existing profiles intact. Own the
example guide, character flow tests, this ledger, issue entry and
aggregate results and generated grids in this directory.

First use CPU tests, including the G14 guard at f0cff20a and a
disposable database. For hardware use that guard, the G15 build check
at 9ec78212 and verified publisher archives. Reserve the shared GPU
slot and 8192 MiB desktop headroom. Limit each training command to
120 seconds and 6144 MiB sampled job memory with 128 MiB combined
background allowance. Check the kernel log and three idle samples
around each run. Stop on driver or monitor failure, pressure,
unexpected compute, timeout or desktop trouble. No automatic retries.

Run an uninterrupted additive seed 17 control. In a separate matrix
request cancellation after 1,040 updates and resume from 1,024 by
receipt. Require identical training data, checkpoint payload, batch
digests and logged metrics including repeated updates, all named raw
and EMA tensors, generated observations, validation values and images.
Retain the original learning checks and verify all 70 metrics per fit
and split within 0.000001. Keep the gated candidate for final evaluation
regardless of validation rank. Require no new fits for final evaluation.
Report paired energy changes by seed, label failures and sampling costs.
Two seeds cannot establish a winner. The four-seed 20,000-update study
and independent recipient comparison remain separate.

### I3 first control and refusal

The profile test passed on the branch. With G14 and G15, 19 CPU tests
passed against an isolated database and verified KMNIST archives.
The [additive control](i3-control.json) trained 24,856,336 parameters
in 23.55 seconds on a 24 GB RTX 5090 Laptop GPU. In 2,046 timed updates
it processed 523,776 images at 26,149 images/s. Sampled peaks were
1,060 MiB for training and 53 MiB for background clients.

Replaying all 640 validation endpoints and five trajectory states per
label on CPU reproduced 70 measurements within 9e-9. Mean energy distance
fell from 0.33438 for noise to 0.05626. Nearest training bank agreement
was 50.16% against 10% for noise and 90.31% for real images. Class 5
failed most often with only 19/64 correct. Sampling took 7.98 seconds.
The [samples](i3-control-samples.png) and [paths](i3-control-trajectory.png)
retain noise and similar shapes across labels.

The cancelled fit logged 1,120 updates. Its 397,791,645-byte checkpoint
matched the control. The child repeated 96 updates and its supervised
command exited zero. The GPU monitor stopped on `ownership` at shutdown.
Tuldok recorded failure and published no child product. The series ended
there. Offline diagnostics matched every recorded update and all 54 raw
and 54 EMA tensors to the control. This failed run cannot establish
successful recovery or contribute to a model comparison.

### I3 confirmation with the revised guard

After the CPU reproduction and guard tests, start a fresh matrix with
9374d964. The previous unpublished attempt stays excluded. Reuse only
the successful uninterrupted control as the reference, verify identical
source, training inputs and settings and run the original I3 checks.
Keep the same write set, deadlines, desktop allowance, lock and stop
conditions. Limit this series to one interrupted parent, one reviewed
continuation and the other three fits, one at a time. Check the host
before and after each command. Advance only after a clean prior check.
Use the existing CPU verifier and recompute the validation comparison
against the successful control before accepting recovery.

The [new series](i3-recovery.json) passed 21 CPU tests before launch.
The parent stopped at update 1,134. Cancellation took 0.99 s. The child
restored the exact checkpoint in 0.29 s after 0.28 s staging and 0.10 s
verification. It repeated 110 steps. The continuation command took
15.99 s and published a product. All training rows and tensor bytes
matched. The eight observation arrays, 70 scores and both validation
PNGs matched the control. Background usage peaked at 53 MiB and trainer
usage at 1,070 MiB. No guard stop or matching kernel errors occurred.

The matrix correctly refused the recovered fit. Its work window includes
only the last 1,024 updates. A successful continuation cannot establish
the cost of the complete run. Keep all four fits out of the comparison.

### I3 independent cost comparison

Use a new isolated project with the same 9374d964 runner and unchanged
design, data and source. Keep the original I3 scope, admission, stop
rules and thresholds. Run four uninterrupted fits exactly once each.
Require the same validation observations and 70 values as the recovery
series for each arm and seed. Require matrix cost verification before
the predeclared final evaluation. Keep the control, recovery and these
four new fits distinct. Verify all eight panels independently in FP32.

### I3 matched results

The [fresh matrix](i3-panel.json) trained four fits in 20.56–22.27 s
each, with 77,441,481,572,352 estimated dense FLOPs per fit including
warmup. Each 2,046-step timed window covered 523,776 images. Peak job
memory was 1,070 MiB, background 53 MiB and minimum free 22,163 MiB.
No guard stop or matching kernel errors occurred. The source trees
and design matched the recovery series. All four validation panels
matched its observations, values and both PNGs exactly.

After saving validation we selected the predeclared gated candidate.
The final build used the same four training run IDs and launched only
four CPU evaluations. The example verifier replayed 5,120 endpoints,
five saved points per label per panel, and 560 measurements. The worst
absolute measurement discrepancy was 1.55e-8 or less. Each panel took
7.91–9.90 seconds to sample. Both learning checks passed on all eight.

| Gated minus additive energy distance | Seed 17 | Seed 29 | Mean |
| --- | ---: | ---: | ---: |
| Validation | +0.001868 | +0.002378 | +0.002123 |
| Test | +0.000898 | +0.001969 | +0.001434 |

Lower energy favors additive here. Gated test label agreement was
53.44% for both seeds against additive 50.31% and 49.38%. Real images
scored 78.44% and noise 10%. Class 5 gave only 23/64 correct on the
first additive test fit. The [paired draws](i3-paired.png) still show
noisy strokes and similar shapes across classes. Neither the nearest
bank proxy nor two seed pairs establish model quality or superiority.
The longer study, matched workflow comparison and independent user
replay remain open.

## B8 · Full image training and iteration

Use the B7 runner at `224af781` with the I4 additive seed 17
study. Extend `scripts/benchmark_gpu_iteration.py` and its tests
for both studies. Own the image verification helper, these notes,
issues and `b8-images.json`. Keep the transport report reproducible.
Use the same controller revision across all trials. Compare direct
PyTorch, DVC 3.68.0 and Tuldok. Rotate the first engine by one per
round over three rounds. Use new disposable repositories, private
storage and the same four verified publisher archives in each.

Measure one first build and three cycles of an unchanged request,
a note and an evaluator-only change per trial. Count automatic
reuse only when the tool chooses what to run. Time setup separately.
Require zero warm fits and one evaluation per evaluator change.
Track scores and increasing error rankings. Verify I4 partitions,
20,000 trace rows, batch schedule, raw and EMA parameters, 19 saves,
step 19,000 checkpoint equality across workflows, 640 validation
draws, samples, trajectories and all 70 scores. Independently
recompute scores within 1e-6. Do not use test cases for timing.

Target at least 90% of direct median post-warmup throughput across
the nine runs. Report each round and each miss. Use 19,998 updates
of 256 images, including checkpoint time. For a task advantage require
at least 10% less median time than the fastest applicable alternative.
Aggregate warm requests within trial before comparing across trials.
Record absolute seconds, save costs, GPU peaks and limitations.
These are timing repetitions on one machine and one training seed.

Start with CPU tests including malformed evidence, published transport
results and a quick three-engine run. Follow I4 hardware monitoring
and stop conditions. One job per invocation with a 420 second fit
ceiling, 2 GB run limit, 8 GiB free GPU reserve, 6 GiB sampled job
limit, 128 MiB background allowance and shared device lock. Check
driver logs and idle status before and after each trial. Stop on
pressure, new work, display trouble, missing telemetry, verification
failure or less than 8 GiB free product storage. Review failures
before proceeding. Keep all private paths and local data out of Git.

### B8 follow-up on the evaluator

After round one, use `scripts/benchmark_image_edits.py` and the GPU
iteration tests for a paired check of the CPU environment change.
Keep all nine original training trials and scores in the baseline.
After that series finishes,
use the same three Tuldok projects and new committed requests for
two, four and eight worst labels. Time both controllers per request.
Alternate which goes first across the nine pairs, starting with the
baseline. Use a distinct comment per edit to ensure neither request
can reuse an old report. Verify the evaluator source matches within
each pair apart from that comment.

Use `de7ed06e` and `3402b6ca`. The only application differences are
the environment and build changes. Keep the same controller visibility,
private settings, host reservation and G14 safeguards for both. Plan
only the CPU validation step. Time the CLI build through exit. Require
exactly one new CPU run with a hidden GPU, no new dataset or model,
the original scores, observations and grids, a correct ranking and
no remaining work. Record command and wall seconds and compare the
median of the three project medians. Report timing differences even
below the 10% task threshold and the gap to direct Python. No claims
about other evaluators or statistically independent fits.

### B8 reproduction and controls

Use revision `de7ed06e` for the benchmark and application with the
same workstation, private PostgreSQL 16 database and three isolated
interpreters as in [B7](#b7-reproduction). Include Pillow 12.3.0
and install the SafeTensors PyTorch extra. Set `CACHE` to a new
private directory for the four publisher archives. See the
[image study](../../../examples/character-flow/README.md) for data
attribution and the reference recipe. Set `BASE` to an empty private
directory outside Git. Use trusted absolute executable paths and
keep the shared host project home for the GPU reservation.

```bash
CUDA_VISIBLE_DEVICES="" "$CPU" examples/character-flow/fetch.py "$CACHE"
CUDA_VISIBLE_DEVICES="" "$CUDA" -c 'from safetensors.torch import save_file'
export CUDA_VISIBLE_DEVICES=0 TULDOK_GPU_RESERVE_MIB=8192
export TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
"$CPU" scripts/benchmark_gpu_iteration.py "$BASE" "$CUDA" "$DVC" 1 --kmnist "$CACHE"
```

Use each trial number once from 1 through 9. Before proceeding review
the kernel log, headroom, desktop and the previous result. The shared
slot covers all stages. The monitor covers DVC's first full pipeline
or the individual trainer for the other engines. Every evaluation
runs on CPU. The baseline controller can see the GPU during a build.
The first-result clock includes startup and validation. Setup covers
connecting the interpreter or initializing DVC. It excludes installation
and generating the common study. The CPU verifier runs separately
outside the clocks after the initial build and after the final edit.

With CUDA hidden and one thread, the quick profile produced identical
training and evaluation results across all three workflows. As expected,
the full learning gate rejected the 16-update quick model. It had
10% agreement and mean energy 0.464 against 0.334 for noise. The
first full launch then exposed a missing `packaging` dependency.
The direct trainer exited in 0.068 s during import with no fit, no
monitor stop and zero running GPU samples. Restored packaging 26.0 and
CUDA bindings 12.9.4 in the private environment. Verified dependencies,
imported the trainer and constructed an optimizer with CUDA hidden.
Started the measured series in a fresh directory. The refused start
is excluded. Some CPU setup checks overlapped the first training run.

### B8 results on December 28, 2026

All [nine trials](b8-images.json) matched I4 for additive seed 17.
A separate read of the files checked 180,000 trace rows against I4,
compared all 54 raw and 54 averaged tensors per fit byte for byte
against direct PyTorch, and checked each 397,791,645 byte step 19,000
checkpoint. All 18 retained validation panels had the same 70 scores,
640 draws, trajectory arrays and PNGs. Direct and DVC retained only
the most recent panel per trial. The runner checked every request
before the next edit and recomputed scores within 1e-6.

| Round in execution order | Direct images/s | DVC images/s | Tuldok images/s | Tuldok / direct |
| --- | ---: | ---: | ---: | ---: |
| Direct, DVC, Tuldok | 26,558 | 26,517 | 26,718 | 100.6% |
| DVC, Tuldok, direct | 26,514 | 26,253 | 26,879 | 101.4% |
| Tuldok, direct, DVC | 27,223 | 26,956 | 26,217 | 96.3% |
| Median by engine | 26,558 | 26,517 | 26,718 | 100.6% |

Every round cleared 90%. The small differences changed direction.
The data support similar sustained throughput on this workstation.
Across 3,573 readings, peak compute memory was 1,060 MiB in each
workflow. Background use peaked at 53.05 MiB with minimum free
memory of 22,173.94 MiB. Sampling can miss transient peaks.

| Median seconds | Direct | DVC | Tuldok |
| --- | ---: | ---: | ---: |
| Workflow setup | None | 0.761 | 1.768 |
| First result | 206.366 | 208.434 | 208.477 |
| 19 saves within training | 4.634 | 4.562 | 7.179 |
| Unchanged request | Manual | 0.867 | 0.463 |
| Note edit | Manual | 0.862 | 0.513 |
| Evaluator edit | 10.349 | 11.269 | 12.106 |

All 27 evaluator changes ran exactly one evaluation apiece. Neither
automated engine rebuilt after an unchanged request or note edit.
Tuldok saved 0.404 s (46.6%) and 0.350 s (40.6%) respectively against
DVC. Direct Python used a hand-selected stage list. Tuldok took
1.0% longer for a first result and 17.0% longer to change the
evaluator than direct Python. These are timings for specific tasks
and do not establish a general researcher productivity advantage.

### B8 paired reproduction

Use the driver at `10755768` after the nine trials in the same
database. Retain the three managed projects. Set `ORIGINAL` to a
clean checkout at `de7ed06e` and `FIXED` to one at `3402b6ca`.
Keep the same GPU settings. The old controller checks CUDA during
setup even when only a CPU step runs. Repeat the command for 5 and
7 after checking each result and the kernel log.

```bash
"$CPU" scripts/benchmark_image_edits.py "$BASE" 3 "$ORIGINAL" "$FIXED"
```

The raw report includes each `edits.json` row in execution order.
The clock excludes committing, inspecting plans and checking results.
The original baseline stays separate from these 18 new builds.

| Project | Original wall s | Fixed wall s | Original command s | Fixed command s |
| --- | ---: | ---: | ---: | ---: |
| 3 | 12.024 | 10.908 | 10.298 | 10.244 |
| 5 | 11.953 | 10.927 | 10.233 | 10.271 |
| 7 | 11.956 | 10.653 | 10.233 | 9.999 |
| Median of project medians | 11.956 | 10.908 | 10.233 | 10.244 |

The fixed controller finished sooner in all nine pairs. Each build
launched one CPU evaluation, preserved both upstream run IDs, matched
the full panel and rankings and left no work. Median elapsed time
fell 1.047 s (8.8%). This misses the 10% task threshold. The median
of project medians for wall time minus command time fell from
1.726 s to 0.656 s. The remaining end-to-end gap to the earlier
direct Python measurement is 0.560 s (5.4%). The direct run was
timed separately. The measurements support avoiding the CUDA check
for CPU work on this host. They do not isolate every startup cost.

### B8 regression checks

The initial image test failed on a missing reference comparison.
With CUDA hidden, PostgreSQL 16 and `PYTHONPATH=tests:.`, use
`python -m unittest test_tuldok_gpu_iteration test_tuldok_project_gpu_guard
test_tuldok_research_benchmark`. All 60 original tests passed.
Ruff passed for the modified Python files. After adding the paired
protocol and published evidence, all ten iteration tests passed.
The driver refused the wrong controller revision before editing.

In an isolated export of `70433074` with `4e155ecb`, `1bee9889`
and `363cc2f2` applied together, the CPU regression set also included
the decoder GPU benchmark, CPU runtime, study preparation and three
CUDA preparation checks. Eighty passed. The packaging marker case
skipped on CPU and passed among 12 checks in the CUDA build with
the device hidden. A three-engine quick CPU repeat again matched
the outputs and expected stage counts for every request type.

## I4 · Recover a full image study and replay it from scratch

At 47a33663 I3 needed to repeat a fit to establish cost. Exercise G17
with all eight study fits and fresh storage. Own the character flow
preparation CLI, verifier, guide, character flow tests, this ledger,
issues, `i4-results.json` and a fixed seed comparison grid. Expose
effective updates and a per-fit time limit before the first preview.
Keep uninterrupted fits as the default. Start with CPU PyTorch, a
private database, the original publisher archives and G14 guard tests.

Use the study recipe as published, with a 420 s command ceiling, one
managed fit at a time, shared GPU slot, 8192 MiB free reserve, 6144 MiB
sampled job limit and 128 MiB combined background allowance. Check
the kernel log and three idle readings before and after each command.
Stop on monitor failure, pressure, driver warnings, timeout, desktop
trouble, under 8 GiB free product storage or a failed acceptance check.
No automatic retries. First cancel additive seed 17 after 10,100
updates. Review the step 10,000 receipt and continue exactly once.
Require both attempts together to establish 20,000 effective updates.
Complete the seven other fits at the same dense FLOP ceiling.

Pair seeds 17, 29, 43 and 59. Primary measure is gated minus additive
energy distance, lower is better. Freeze gate as finalist regardless of
validation. Report every paired change, agreement, sampling costs and
weakest labels. Require learning over noise on all panels, independent
score checks within 1e-6, and reuse of every fit for the test panel.
Compare with eight uninterrupted fits from a clean clone, fresh local
products and fresh database. Require distinct run IDs and identical
training traces including repeated rows, raw and EMA tensors,
observations, case values and generated grids. Report total time and
lost work separately. Same-host replay cannot establish independent
adoption or superiority over another workflow.

### I4 preparation and verification

On Linux Mint 22.2, CPython 3.12.3, PostgreSQL 16 and PyTorch
2.14.0+cpu, the preparation tests first rejected the missing keyword
arguments. The two-interruption fixture then accepted a changed fifth
batch on an earlier attempt. `7cf2ffd0` adds the configuration options.
`ae5d84b4` compares overlapping rows without counting them twice.
The test also checks a torn last line and a parent with more updates
than the complete run. The counted prefix still requires whole lines.

Use a private home, Git identity and database, one OMP, MKL and OpenBLAS
thread, CUDA hidden and `TULDOK_KMNIST_CACHE` set to the directory from
`examples/character-flow/fetch.py`. With the repository and tests on
PYTHONPATH run
`python -m unittest -v test_tuldok_character_flow test_tuldok_project_gpu_guard`.
All 49 tests in the original invocation passed in 368.90 s. The new
two-interruption test passed separately in 3.63 s. Both CPU matrices
used all four publisher archives. Ruff and Git whitespace checks passed.

For hardware use the [study commands](../../../examples/character-flow/README.md#full-cuda-study)
with runner and trainer from `ae5d84b4`, torch 2.10.0+cu128, NumPy 1.26.4,
SafeTensors 0.7.0, Pillow 12.3.0 and nvidia-ml-py 13.620.70. The project
check found no errors or warnings. The matrix preview declared
6,050,115,747,840,000 estimated dense FLOPs across eight fits.
Reserve the workstation slot even when using separate project homes.
For the first fit request cancellation after 10,100 complete trace
rows using `scripts.benchmark_recovery.interrupt` with
`Schedule(10000, 10100, 20000)`. Inspect the receipt and use
`plan --continue-from` with its identity and `--save-review` before
building the reviewed selection.

### I4 recovery

On the RTX 5090 Laptop GPU, additive seed 17 cancelled at step
10,159. The cancellation call through exit took 0.76 s. Checkpoints
9,000 and 10,000 survived. The latter held 397,791,645 bytes.
Staging took 0.277 s, verification 0.101 s and restoration 0.294 s.
The reviewed child repeated all 159 complete rows byte for byte and
published raw and EMA weights at 20,000. The two commands took 107.842 s
and 98.105 s. The 410 GPU samples recorded at most 1,060 MiB of job
memory, 53.05 MiB of background use and at least 22,186 MiB free.

The matrix fit check joined two warmups, 9,998 measured updates from
the selected prefix and 10,000 from the continuation. It accepted
756,264,468,480,000 estimated dense FLOPs and reported 159 repeated
updates separately. This establishes the individual fit's accounting.
Panel reuse and exact equivalence to uninterrupted training need
the complete comparison and replay.

### I4 interpretation

Before either panel is evaluated, keep the matrix's default fit
bootstrap and also report a paired t interval for the same energy
differences using `v1.uncertainty`. Use this second analysis to check
sensitivity to the method. It assumes independent normal differences.
The [W6 calibration](#w6-verification) shows why four pairs do not
justify a confident choice under unknown skew. Check each mean from
the ten class values per fit, and t endpoints against the independent
three-degree-of-freedom critical value within 1e-9. Keep fixed draws
and classes out of the seed count. Use the same analysis for replay.

The first secondary call on the original validation pairs returned
the same estimate as the matrix and withheld the interval. The
standalone analysis cannot verify a continued fit's ancestors from
benchmark IDs alone. Preserve the refusal and inspect a separate
matrix-aware read path before accepting that secondary analysis.
The training, panel, score and driver checks all passed. The
uninterrupted replay can proceed under the original bounds. It
also provides a control for the withheld interval.

### I4 pairing check

At 05b81f69 an uninterrupted trace could end early after any complete
row. A paired recipe could change the training batches or learning
rates without changing its declared seed or dense cost. After checking
the first two seed pairs manually, extend the example verifier and
its CPU tests to require all declared steps and compare the recorded
batch index digests and rates across arms. Preserve older replay
identities. Require all four pairs to pass on both GPU series.

### I4 measurements

The final verifier at `122c1da2` passed all 51 CPU and GPU guard tests
in 440.52 s with CUDA hidden, including both CPU integrations. On the
GPU study, both arms trained 24,856,336 parameters using batch 256,
BF16 and identical schedules within each seed. The nine commands
took 1,617.777 s. The retained windows timed 40,955,904 images in
1,595.02 s including saves between measured steps. They exclude two
warmups per fit, the boundary save at step 10,000 of the cancelled fit
and its discarded tail. That is 25,677 images/s. There were 3,223 GPU
samples. Peak job memory was 1,070 MiB, peak background memory was
53.05 MiB and minimum free memory was 22,163.875 MiB. Sampling can
miss short peaks. The product tree occupied 8.32 GiB.

The two CPU evaluation plans each required eight evaluations and zero
GPU steps. The test panel reused all eight validation fits. Each of
the 16 evaluations generated 640 conditional samples with 32 Euler steps
using EMA weights. The solver took 131.74 s in total. All 16 improved
over noise on energy with label agreement above chance. Regenerating
10,240 samples and checking 1,120 score values independently gave a
maximum absolute error below 1.18e-8.

Gated minus additive energy on the fixed panels is shown below.
Negative values favor the gate.

| Training seed | Validation | Test |
| ---: | ---: | ---: |
| 17 | −0.00039137 | −0.00046779 |
| 29 | −0.00023312 | +0.00001685 |
| 43 | −0.00033984 | −0.00014003 |
| 59 | −0.00038084 | +0.00005201 |
| Mean | −0.00033629 | −0.00013474 |
| 95% paired bootstrap | [−0.00038611, −0.00027005] | [−0.00034663, +0.00003443] |
| 95% paired t | [−0.00045131, −0.00022128] | [−0.00051219, +0.00024272] |

For the secondary check only, the separate matrix reader at `64b444e7`
reverified the saved attempts. Both intervals agreed within 1.6e-18
with a calculation from the ten class values per fit using the t
distribution with three degrees of freedom. The explicit run pairs
alone still withheld intervals. Four seeds and a fixed panel give
little evidence about new runs or different images.

Nearest-neighbor agreement rose from 78.09% to 78.59% on validation
and from 81.29% to 81.91% on test. Validation agreement was lowest
for label 4 with additive conditioning and label 2 with the gate.
Both reached their lowest test agreement on label 4 at 66.41% and
67.97% respectively. Only label 5 worsened in mean test energy
(+0.001505). In the [fixed draws](i4-paired.png) for seed 17, label
5 still has disconnected strokes, while the first two examples of
label 3 show a much clearer arc. This classifier and visual comparison
cannot establish legibility. The test results leave the better
conditioning method unsettled.

The grid shows generated samples and trajectories, using models trained
on the [KMNIST Dataset](../../../examples/character-flow/ATTRIBUTION.md)
created by CODH and adapted from Kuzushiji Dataset by NIJL and others.
The grid is shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

### I4 clean replay

The [results](i4-results.json) record local project revisions,
per-command times, aggregate memory readings, per-seed changes and
shared content digests. After validation, commit the evidence, save
the declared finalist and clone that commit with `git clone --no-local`.
Use a fresh product root and an empty PostgreSQL database. Reconnect
the interpreter, check for zero runs and build the saved definitions
in the same order. Avoid changing the saved selection. Compare
`verify.py` reports with `--replay-of` and use `compare.py` to render
the seed 17 test panel again. For the per-class digest, hash the UTF-8
bytes of Python's `json.dumps(by_class, sort_keys=True, separators=(',', ':'))`
with SHA-256.

On December 28, 2026 the new clone ran eight fresh fits without
interruptions. The original 24 completed training and evaluation runs,
cancelled attempt and 24 replay runs had 49 distinct IDs. The matrix
correctly flagged changed validation runs. The replay matched all
160,000 retained trace rows, paired schedules, raw and EMA weights,
observations, 1,120 class scores, 32 panel grids and the paired figure
exactly. The test plan reused all eight new fits. With no interrupted
fit, `v1.uncertainty` on the plain benchmark pairs reproduced both
secondary intervals exactly. The changed validation runs and independent
storage do not add new training seeds.

Replay commands spent 1,670.293 s on training. The timed windows
averaged 24,809 images/s. Across 3,329 GPU readings, the job peaked
at 1,070 MiB, existing clients at 53.05 MiB and free memory stayed
at or above 22,149.68 MiB. The product tree occupied 7.56 GiB.
Validation and test builds including the check for no further work
took 83.58 and 81.71 s versus 83.93 and 82.27 s originally. The
replay solver accounted for 131.48 s of those builds. Neither series
had a monitor stop. Different machine load and the single replay
preclude attributing the timing difference to recovery. Independent
recipient testing and comparison with alternative tooling remain open.

## I1 · Conditional image generation

Own examples/character-flow/, tests/test_tuldok_character_flow.py,
the example link in docs/research-projects.md, this plan and issues.md,
i1-*.json evidence and i1-*.png generated sample comparisons here.
Run on CPU only with fresh temporary Git projects, a disposable
PostgreSQL service and the isolated CPU interpreter. No physical GPU
calls. Use the published Kuzushiji-MNIST NumPy files, verify digests,
preserve attribution in prepared projects and keep the input archives
out of Tuldok source. Refuse duplicate pixel contents. Hold out 500
images per class from training by deterministic index selection, keep
the official test partition separate, and disclose unknown authorship
and common sources.

Before tuning, use direct PyTorch and managed execution with the
same seed, CPU thread count, training data, update schedule, safe
weight export and EMA. Quick uses width 96 and two residual blocks
for 16 updates. The CPU pilot uses width 256 and three blocks for
1,600 updates with batches of 64, AdamW at 0.001, EMA decay 0.99.
Use one thread per fit. Pair seeds 17 and 29, adding 43 and 59 for
the eventual longer CUDA study. Compare additive conditioning with
a multiplicative residual gate using the same time and label projections
and the same number of dense matrix operations. Count the two warmup
updates. Verify PyTorch operator counts against the declared formula.
Require exact local agreement on the training trace, raw and EMA
weights, samples, per-class scores and trajectory on the first baseline
seed. Require a resumed trajectory matching the uninterrupted run.
Allow at most 600 seconds and 3 GiB RSS per CPU command and 3 GiB
of study storage per pilot, excluding the interpreter and database.

Score validation and test with different fixed Gaussian draws and
the same 32-step deterministic Euler sampler, using EMA weights.
Primary outcome is the empirical energy distance (two cross terms
minus within-sample terms with diagonals) on 14×14 pooled grayscale
pixels, using RMS distance. Measure per class and average over ten
classes, 64 generated and 64 held-out examples apiece. Independently
verify in float64 within 1e-6. Also report held-out velocity MSE,
within-class dispersion and nearest-training-exemplar label agreement,
with a held-out reference and an untrained Gaussian control. Include
the full fixed grid and intermediate states. Judge the pilot learning
check by lower mean test distance than the Gaussian control and
better-than-chance label agreement, separately from the architectural
contrast. Evaluate the sole predeclared candidate even if worse.
Two seeds provide exploratory evidence only. Check zero-work repeats,
fresh checkout reproduction and failure recovery. Do not infer
GPU readiness, perceptual fidelity or improvement over an established
tool from these CPU checks.

### I1 evidence · 2026-12-27

The [walkthrough](../../../examples/character-flow/) and
[measurements](i1-pilot.json) describe a local CPU experiment on the
working tree based on da1b94b2. The JSON records source and input
hashes, model and trace digests, per-class scores, uncertainty,
sampling costs, recovery receipts and run IDs. The temporary study
commits were 92ef63b6 for validation and c51cd60e for final evaluation.
The [dataset credit](../../../examples/character-flow/ATTRIBUTION.md)
travels with each prepared project. All 70,000 images passed exact
pixel uniqueness. Source independence remains unknown.

On Linux Mint 22.2, Core Ultra 9 275HX, Python 3.12.3 and
torch 2.14.0+cpu, followed the quick and pilot commands with CUDA
hidden, OMP, MKL and OpenBLAS each set to one thread. The direct
pilot ran the same scripts with the baseline settings before launching
the matrix. The four quick fits passed the workflow and failed the
learning check. All four 1,399,568-parameter pilot fits passed both.
PyTorch matrix operation counts agreed with the dense estimate of
508,690,432 per update, 813,904,691,200 per fit, including warmup.
The quick estimate was 42,295,296 per update. Both arms and sizes
were checked with backward passes.

| Panel and arm | Energy ↓ | Within-class RMS | Velocity MSE ↓ | Requested class |
| --- | ---: | ---: | ---: | ---: |
| Validation additive | 0.023975 | 0.282726 | 0.787279 | 57.73% |
| Validation gated | 0.024249 | 0.284296 | 0.788474 | 58.44% |
| Test additive | 0.032287 | 0.267038 | 0.830113 | 60.70% |
| Test gated | 0.032074 | 0.267660 | 0.830955 | 60.55% |

The test noise control scored 0.323846 and 10% label agreement.
Nearest-exemplar agreement on real images dropped from 90.31% on
validation to 78.44% on test. Each split uses different draws and
different real images, so the effect of either change in isolation
is unknown. The gate worsened mean energy on eight validation classes
and four test classes. Test differences for seeds 17 and 29 were
+0.000122 and −0.000548. Two fit pairs cannot settle the question.
In [the paired comparison](i1-comparison.png), strokes are blurry
and several labels retain the same structures from the shared noise.
For class 4, gated agreement was only 27/64 and 28/64. The held-out
signal is measurable. Fidelity and useful conditional control remain
open research questions.

| Test fit | First eight draws per class | First draw at five times |
| --- | --- | --- |
| Additive 17 | [Samples](i1-add-s17-samples.png) | [Trajectory](i1-add-s17-trajectory.png) |
| Gated 17 | [Samples](i1-gate-s17-samples.png) | [Trajectory](i1-gate-s17-trajectory.png) |
| Additive 29 | [Samples](i1-add-s29-samples.png) | [Trajectory](i1-add-s29-trajectory.png) |
| Gated 29 | [Samples](i1-gate-s29-samples.png) | [Trajectory](i1-gate-s29-trajectory.png) |

The seed 17 additive control matched all 1,600 trace rows, raw and
averaged tensors, the 22,439,947-byte step 800 checkpoint, validation
scores, endpoint and path arrays and both PNGs. Recomputing all
560 measurements from stored fits and source panels gave maximum
absolute error below 2.16e-8. Standalone sampling at seed 821 reproduced
both test PNGs. Label 8 also ran on fresh noise at seed 757.

Direct training took 31.78 s wall and 28.96 s after warmup. Managed
training took 28.5–47.9 s wall and processed 2,409–3,867 timed images/s
including checkpoint overhead. Peak trainer RSS was 392,828 KiB.
Sampling throughput ranged from 343 to 1,090 images/s in the solver.
The shared machine ran other tests concurrently. Timing variation
precludes a speed comparison. Combined scratch use was about 1.3 GiB
including replay and failure exercises. Only trainer RSS was recorded
systematically. Other command peaks need measurement.

In separate prepared projects, raise once before the update following
step 10 or 810 when no resume was requested. Inspect the failed run,
review continuation and build the child as in the walkthrough.
Quick restored at 8, repeated two updates and matched 18 tensors in
each export. Pilot restored at 800 in 0.078 s, repeated ten updates
and took 42.44 s for the child command. All 800 child trace rows,
24 tensors per export, validation measurements, samples and trajectory
matched uninterrupted training. Failure injection was present in the
committed trainer throughout each recovery.

Both stages repeated with zero work. On quick, committing a note
scheduled zero builds. Editing only evaluate.py reran four evaluations
with the same fit IDs and identical estimate. A fresh pilot clone with
a separate PostgreSQL cluster, settings and product storage rebuilt
the dataset, four fits and eight evaluations. All fit and panel hashes,
class scores and paired estimates matched under new run IDs. The replay
checker rejected reuse of the same runs and a changed class score.
This is a same-host replay. Independent replication, comparisons to
established tools and sustained physical GPU measurements remain open.

With disposable PostgreSQL and TULDOK_KMNIST_CACHE pointing to the
verified files, 25 tests passed in 259.55 s.

```bash
PYTHONPATH="$PWD/tests:$PWD" python -m unittest -v test_tuldok_character_flow test_tuldok_project_matrix test_tuldok_byte_decoder
ruff check --no-cache examples/character-flow tests/test_tuldok_character_flow.py
```

## I2 Sampling quality at a fixed inference budget

Branch `feat/flow-sampler-study` starts from `7a2eec50`. Own a separate
sampler benchmark and guide under examples/character-flow, its tests,
this ledger and i2 evidence. Keep the original training and evaluation
sources and their dependencies unchanged. Use the I1 CPU pilot and
reuse all four EMA products. Compare eight Euler steps with four
explicit midpoint steps, both eight velocity evaluations, against
I1's 32 Euler steps. Hold all methods, fits and labels to the same
64 Gaussian draws per panel. Reproduce I1 validation at seed 419.
For final evaluation use seed 2821 and positions 64–127 per label
in the shuffled test split, excluding I1's first 64. Evaluate every
method regardless of validation. No fitting or selection on this panel.

Use I1's class-mean energy and label agreement. Call a cheaper method
competitive here only if each final fit stays within 0.002 absolute
energy above Euler 32 and 0.02 absolute agreement below it, with at
most half its measured sampling time. Record median wall time for
three calls of 640 images on one CPU thread after one warmup. Retain
all timings, spread and per-class failures. Compare midpoint with
Euler 8 at matched work even if neither meets the gate. These margins
are study choices. They do not establish perceptual equivalence.

Require zero new fits, unchanged I1 run IDs and zero work on repeat.
Check analytic trajectories, actual network call counts, unchanged
initial noise, validation endpoints against I1 and an independent
float64 metric calculation within 1e-6. Use private Git and PostgreSQL,
CPU-only PyTorch and the verified publisher archives. Keep the I1
600 s and 3 GiB RSS per command and 3 GiB project storage ceilings.

### I2 results

On the held-out panel both cheaper methods passed all three gates on
each of the four fits. The table averages per-fit means and per-fit
median sampling times. Lower energy and higher agreement are better.
Spread measures pairwise distance within a class. It has no preferred
direction.

| Panel | Method | Model calls | Energy | Agreement | Spread | Seconds per 640 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Validation | Euler 32 | 32 | 0.024112 | 58.09% | 0.28351 | 0.523 |
| Validation | Euler 8 | 8 | 0.025318 | 58.71% | 0.26643 | 0.142 |
| Validation | Midpoint 4 | 8 | 0.024508 | 58.71% | 0.28587 | 0.146 |
| Final | Euler 32 | 32 | 0.032849 | 60.27% | 0.26758 | 0.503 |
| Final | Euler 8 | 8 | 0.034485 | 61.05% | 0.25144 | 0.134 |
| Final | Midpoint 4 | 8 | 0.033066 | 60.59% | 0.26994 | 0.147 |

At eight calls midpoint reduced energy relative to Euler 8 for every
final fit. Label agreement was mixed. The largest class-level increase
from Euler 32 was 0.00357 with Euler 8 on class 7 for additive seed 17.
For midpoint it was 0.00167 on class 7 for gated seed 17. Inspect the
[paired samples](i2-samplers.png) and [per-class energies, run IDs and
all timings](i2-pilot.csv). The [data attribution](../../../examples/character-flow/ATTRIBUTION.md)
applies to the KMNIST study. Two independent seeds, the same noise
across labels and a pixel-based classifier limit the conclusion.
Desktop GPU timings, larger models and perceptual comparisons remain open.

Follow the [character-flow guide](../../../examples/character-flow/README.md#can-i-sample-faster-with-the-same-weights)
after the original pilot. Linux on an Intel Core Ultra 9 275HX with
Python 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0,
Pillow 12.3.0 and PostgreSQL 16.15. Protocol `1617f7aa`, evaluator
`43a2ec8e`, local study commit `b254754d82a9ebb84429d0e5dd85757a373b2ff9`.
All 13 original runs were unchanged. The two new builds took 58.93
and 57.34 seconds for 12 evaluations apiece including interpreter startup,
scoring and exports. Peak evaluator RSS was 407,728 KiB. Study and
product storage used 361 MiB. All four repeat plans showed zero work.

The checker reproduced every endpoint and saved intermediate field,
checked held-out IDs and independently checked 720 class metrics within
1e-6. Validation Euler 32 matched all four original generated panels
exactly. Standalone sampling at seed 2821 with each method matched both
PNG files for additive seed 17 byte for byte. The CLI case ranking
returned the class 7 loss first. Repeating the report left all 37 run
records unchanged. The experiment measured solver time inside the
evaluator. It cannot establish a proportional reduction in workflow time.

The checker at `5ef0f12a` also refused two modified copies of results
after changing one class energy by 0.001 and one pixel in the last
draw by 1. The following suite passed all nine tests in 192.798 s
including a separate quick study on new storage and its 24 evaluations.

```bash
PYTHONPATH=tests:. TULDOK_KMNIST_CACHE="$KMNIST" CUDA_VISIBLE_DEVICES="" \
  python -m unittest -v test_tuldok_character_flow
```

## S4 · Does action conditioning help a plume JEPA?

Start from `a6b32336`. The study maintainer owns a standalone
`examples/plume-jepa` project, focused tests, research guide and ledger.
Reuse the existing simulator unchanged. Train a context encoder and
predictor to forecast the stop-gradient features of a moving-average
target encoder eight steps ahead. Compare commanded velocities against
zeroed velocities with identical dimensions, initialization, draws and
training budgets. No reconstruction loss. After training freeze the model
and fit one linear density readout per target encoder on training scenes.

Use CPU FP32, one thread, 8 windows per step, 512 updates including
two warmup updates, width 16 and four paired seeds 17, 29, 43 and 59.
Match estimated forward and backward convolution FLOPs including the
teacher forward. Exclude the linear readout, optimizer and elementwise
operations. Limit each job to ten minutes and 256 MB of output.
Keep the simulator's 96/12/12 family split. Each case averages both
futures from the shared frame at step 8. Fix the action arm as finalist
before validation regardless of the result.

Primary metric is mean relative density L2 error at step 16. Report
paired seed differences and a paired t interval conditional on the
fixed panel. Four seeds cannot establish normality. Check persistence,
swapped commands, error in the difference of the two futures and target
feature spread. Require lower mean test error than blind JEPA and
persistence, and a degradation with swapped commands for each seed,
to claim useful conditioning on this panel. Report misses. Verify the
blind predictions are identical for paired histories. Check the frozen
target, window boundaries, compute parity, raw fields against scores,
unchanged fits for test and a clean CPU replay.

### S4 verification

On December 28, 2026, [the study](../../../examples/plume-jepa/) at
`76c95781` trained eight CPU fits on a Core Ultra 9 275HX with CUDA
hidden, Python 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0
and PostgreSQL 16. Follow the example's commands for the quick workflow
and the full run. Keep the original design and initial project commit.
The full run used 105,394,470,912 estimated convolution FLOPs per fit.
The estimate counts multiply-adds twice, a backward as two forwards
and the frozen encoder as forward only. Input gradients and kernel
optimizations can change actual work. Paired window digests matched.

[Results](s4-jepa.json) met the three conditioning criteria. Test relative
L2 error averaged 29.67% against 45.30% blind and 41.37% persistence.
The paired difference was −15.64 percentage points with a 95% t interval
of −18.39 to −12.88 on the fixed scenes. Swapping commands raised
error to 59.37%. The response error was 65.88%. Across the four action
fits the mean channel standard deviation on training features ranged
from 0.062 to 0.210. This rules out a fully constant target on those
frames but does not establish how much information the features retain.

A fresh clone at the initial study revision `024328a`, new storage and
independent database reproduced every model tensor, fit report and all
768 measurements. Both test builds reused eight validation fits. The
offline verifier checked the two command orders and recomputed each
score. Both quick runs matched through separation of evaluator code.
Chromium exercised all 96 branch and seed combinations with and without
the swap. Displayed errors agreed within 0.0051 percentage points.
Only scene 29, turn, seed 59 regressed. The [example view](s4-jepa.png)
shows a different scene. Branch counts describe dependent observations.
Keep the four training pairs as the units for this interval.

The private `plume-jepa-2026-12-28` collection holds all four projects,
their Git bundles, reports, trained weights and the interactive viewer.
The next comparison should hold actions fixed and change the learning
objective. This study alone cannot attribute any advantage to JEPA
over predicting future density directly.

## S1 · Controlled transport world model

Own examples/plume-world/, tests/test_tuldok_plume_world.py, the
walkthrough link in docs/research-projects.md, this plan and issues.md,
and s1-*.json, s1-*.png and standalone s1-*.html evidence here. Work on isolated CPU projects.
Before fitting, fix the simulator, split, arms, horizons and scoring.
Use synthetic 24×24 periodic positive scalar densities with externally
controlled compressible flow. Simulate two futures per initial scene,
shared through step eight. Assign 96/12/12 entire scene families to
train/validation/test before extracting windows. Reject shared initial
states and duplicate families. Give the model only its current field
and the commanded velocities. Forecast all 48 steps without real
intermediate states. Compare to holding the initial density fixed
and to one-step predictions with the true input. Record every horizon.

Compare a learned local convex mixture of incoming neighbors (gather)
to a conservative outgoing redistribution (scatter). Use the same
two-hidden-layer network, unroll horizon, dense forward/backward work
and paired seeds 17 and 29. Verify declared dense work with PyTorch.
Quick uses 16 updates, width 16, batch 4, two-step training. Pilot uses
1,200 updates, width 48, batch 6, four-step training. Include two
warmup updates. Evaluate scatter even if it loses on validation.
One CPU thread per fit. Allow 600 s per training command and 3 GiB
scratch per pilot excluding dependencies and database. No desktop GPU.

Use relative L2 error at step 48 averaged over the two branches per
family as the primary endpoint. Record mean error over time, one-step
error, paired response error, maximum relative mass drift and minimum
density. Verify against separate calculations within 1e-6. Check all
reference sequences against an independent update formula. Pilot success
requires both scatter fits to beat persistence at step 48 and zero
response on the paired change, with no negative values, non-finite
trajectories or relative mass drift above 1e-5. Record architectural
losses and uncertainty separately. Make aligned fields inspectable via
Tuldok and an interactive synchronized viewer. Exercise the controls in
a CPU-only browser. Require exact direct PyTorch agreement for the
first gather fit, interruption and reviewed recovery, rollout inference
with new commands, zero-work repeats and exact same-host replay in
a fresh clone and storage. Keep physical GPU and user studies open.

After observing the test result, add a separate extrapolation check.
Use unseen scenes 120–131 and 192 commands, cycling four 48-step
blocks (continue, reversed turn, negated continue, reversed negated
turn). Use only the initial field for prediction. Compare both seeds,
both rules and an untrained version of each with the simulator, with
errors at 48, 96, 144 and 192, worst final case and maximum mass drift.
This post hoc analysis cannot change the primary acceptance gate.
For a numerical point of reference, also score a first-order upwind
solver with constant diffusion 0.030 (the midpoint of the simulated
range) and the same commanded velocities on both panels. This comparator
uses prior knowledge of the simulator's functional form. No tuning.

### S1 evidence · 2026-12-27

Followed the [quick and pilot walkthrough](../../../examples/plume-world/)
on Linux Mint 22.2, Core Ultra 9 275HX, CPython 3.12.3 and
torch 2.14.0+cpu. Masked CUDA and set OMP, MKL and OpenBLAS to one
thread. The study used the working tree based on da1b94b2. Temporary
project commits 1a0c5c6 and 8041c17 hold the paired design and test
selection. The [evidence file](s1-pilot.json) records source hashes,
run and fit identities, class of update, costs, per-family scores,
full mean error curves, held-out comparisons, recovery, browser checks
and separately labeled post hoc analysis.

Generated 120 distinct scenes with two 48-step futures per scene.
Checked all 11,520 simulated transitions in float64 using an independent
outgoing-fraction calculation. Maximum absolute difference from stored
FP32 values was 1.20e-7 or less. The shared prefixes remained identical
through step 8. All 96 training families were disjoint from the two
12-family evaluation panels. Branches and overlapping training windows
remain dependent within a scene. The experiment uses one synthetic
data generator with known controls and complete state observation.

The quick models had 485 parameters. The pilot used 2,981 parameters,
AdamW at 0.004 with cosine decay, six windows of length four per
update, two warmup updates and 1,198 measured updates. PyTorch dense
operator counts including backward matched 11,870,208 FLOPs per quick
update and 236,556,288 per pilot update for both rules. Pilot estimates
were 283,867,545,600 per fit. Shifts, activations, optimizer operations,
data and evaluation are outside this count.

| Test relative L2 | Step 1 | Step 8 | Step 16 | Step 32 | Step 48 | Mean one-step error with real input |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gather | 0.0433 | 0.2980 | 0.4929 | 0.6645 | 0.6738 | 0.0324 |
| Scatter | 0.0094 | 0.0429 | 0.0509 | 0.0672 | 0.0808 | 0.0074 |

At step 48, validation means were 0.7236 and 0.0724. The conservative
rule lowered average error on all 12 validation and all 12 test families.
Test persistence scored 1.0349. Mean error on the change between two
possible final states was 0.8406 for gather and 0.1011 for scatter.
Zero predicted response scores 1. Both rules kept densities positive.
Peak test mass drift reached 78.27% for gather and stayed below 1.39e-7
as a fraction for scatter. Both scatter fits passed the pilot gate.
Quick scatter also passed that gate despite 0.7650 endpoint error.
Use error magnitudes alongside the threshold. Two fit pairs provide
weak interval evidence. Keep conclusions conditional on this panel.

Scene 33 had the highest family endpoint error for every pilot fit.
At seed 17 on the turn branch, gather spread the peak and reached
81.26% error. Scatter retained the concentration with 11.54% error.
See the [interactive scene](s1-scene-33.html) and [screenshot](s1-scene-33.png).
At steps 1, 8, 9 and 48 on both branches of each fit's worst validation
and test scenes, Tuldok's field API returned the expected reference,
prediction and signed differences. Replaying forecasts and checking
one-step results, curves and 576 family measurements gave a maximum
score discrepancy below 5e-16. A headless Chromium check with GPU
disabled compared all five canvases through time and across commands
and scenes. Play and pause worked. The checks covered widths 375,
640, 960 and 1440 with no horizontal overflow or external requests.

The first managed gather fit matched direct PyTorch on all 1,200
updates, final weights, the 54,037-byte midpoint checkpoint, validation
rollouts and scores. Direct training took 17.67 s wall. Managed commands
took 10.7–29.6 s, with 275–783 training windows/s after warmup. Peak
trainer RSS was 394,536 KiB across controls and managed fits. Test
rollouts of 1,152 fields per model took 0.196–0.228 s for inference.
The shared workstation had concurrent CPU work. These timings cannot
establish a throughput advantage. Scratch including replay was 753 MiB.

In the separate pilot project 0500fd14, raise before update 611 on
the first attempt. Select the checkpoint from step 600, review and
build the continuation. Restore took 0.0028 s and the child command
6.423 s including 10 repeated updates. The child trace matched updates
601–1,200 and all six tensors, curves, spatial arrays and validation
measurements matched the control. Both matrix stages repeated with
zero builds. A fresh Git clone with a separate PostgreSQL service,
settings and storage reran 13 commands. New run IDs reproduced the
training traces, tensors, field and curve hashes, scores, estimates
and intervals. This is same-host replay.

On the extra 192-step panel, mean final error was 0.9877 for gather
and 0.1118 for scatter. Scene 127 was hardest for both trained scatter
fits. Untrained scatter averaged 0.8098 despite conserving mass.
Standalone inference also ran with only the initial state and commands
of scene 120. The constant-diffusion upwind solver scored 0.0276 on the
primary test and 0.0321 on the extended panel, outperforming the
learned models when this physical law is available.

The first recovery test incorrectly expected a child trace to include
the parent. It now checks the child suffix, reconstructed trace and
final weights separately. All 36 tests passed in 70.335 s with a
disposable cluster. Use the walkthrough's exported viewer and a local
Chromium headless executable for the browser check.

```bash
PYTHONPATH="$PWD/tests:$PWD" python -m unittest -v test_tuldok_plume_world test_tuldok_project_matrix test_tuldok_project_fields
ruff check --no-cache examples/plume-world tests/test_tuldok_plume_world.py
BROWSER=/path/to/chrome-headless-shell node examples/plume-world/check_viewer.cjs "$base/forecasts.html"
```

## S3 · Locate the first conservation failure

Own the plume example's offline comparison, browser checks, example
guide, plume tests, this plan, the issue row and S3 measurement record.
Keep existing exports self-contained. Reuse the S1 simulator and paired
CPU pilot at `77064817`. Retain the Git project, outputs and standalone
views for seeds 17 and 29. Recheck the direct control and the four fits
against the original pilot. Preserve selection and leave training alone.

Before changing the viewer, calculate a NumPy reference on the two
commands, two rules, two seeds and 12 held-out families. For each of
the 96 rollouts find the first step 1–48 where absolute change in total
mass from step zero strictly exceeds 1%. Use float64 sums on the stored
FP32 fields. At each step identify the first row-major cell maximizing
absolute forecast error. Record the signed error and local x,y command
from the transition ending at that step. Step zero has no command.
A maximum error is a location to inspect, not evidence of causality.

Require exact scene, rule, command, crossing step or absence and cell
coordinates. Require displayed values within half a unit of their last
decimal place. Check step 0, the fork, final step and every crossing
in Chromium offline, pause on jump, preserve fixed scales and run IDs,
check keyboard operation and narrow screens. Exercise equality, gain,
loss, ties, no crossing and malformed controls. Bound the two-seed
exports to 32 MiB total. Record timing and distinguish an automated
task from researcher speed. Use isolated CPU storage with no GPU.

### S3 verification

On December 28, 2026, repeated S1 on the same CPU host and package
versions with CUDA hidden. Used fresh local PostgreSQL, settings and
products. The source at `77064817` reproduced all four 1,200-update
training traces and weights, both panels' fields, curves and cases
with new run IDs. The direct Gather control matched. The two-stage
selection reused every fit. The final plan had no pending builds.

The [crossing record](s3-drift.json) lists first steps by scene, with
Continue above Turn for each rule. Null means the threshold was never
exceeded. Each `turn33_step9` entry gives x, y, signed error, horizontal
and vertical command. All 48 Gather rollouts crossed by step 9. None
of the 48 Scatter rollouts crossed. These observations share 12 held-out
families and four fits. In the [seed 17 turn](s3-turn.png) the largest
Gather deficit occurred at (7, 11) even as total mass increased.

The independent NumPy calculation on raw predictions took 29 and
26 ms for seeds 17 and 29, including array reads with paths already
known. Generating the entire HTML including discovery, imports, all
fields and controls took 1.196 and 1.158 seconds at `a8908cd9`.
Offline Chromium checks took 2.995 and 2.947 seconds, including startup
and playback. These workloads differ. No timing describes human effort
or proves a comparative diagnosis advantage. The two exports together
used 21,959,533 bytes. The original exports remain unchanged.

Follow the [pilot instructions](../../../examples/plume-world/README.md)
with the pilot profile. Pass the earlier `s1-pilot.json` object's
`pilot` member as a separate file to `verify.py --replay-of`.
Repeat the full export and drift check with seeds 17 and 29 in separate
files. All 96 jump decisions and 4,608 peak coordinates, five-place
signed errors and velocities agreed. In scene 33 with Turn selected,
pressing Enter jumped to step 9. Markers aligned at 375, 640, 960
and 1,440 pixels.
Both the restored export and all 13 relocated products passed their
checks. Also ran the following on the disposable database with 55 tests
passing in 71.307 seconds.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_plume_world test_tuldok_project_fields test_tuldok_project_matrix
ruff check --no-cache examples/plume-world tests/test_tuldok_plume_world.py
```

## S5 · Does feature prediction help beyond knowing the commands?

From a6b32336, compare action-conditioned JEPA with direct density
prediction on CPU. Keep the 96 training and 12 validation families
from the plume experiment. Reserve new families 120–167 for one
locked test, predicting step 16 from step 8 and eight velocity fields.
Fix seeds 71, 83, 97, 109, 127 and 139, width 16, batch 8, AdamW at
0.001, smooth L1 and the shared backbone. Check initial weights and
the first 687 sampled batches by digest. JEPA fits a frozen ridge
readout on training features. Direct learns a scalar head end to end.
Compare systems, since the objectives and readout procedures both vary.

Match estimated training convolution work at 141,417,971,712 FLOPs per
fit including two warmups, 687 JEPA or 698 direct updates. Exclude
calibration, elementwise operations, optimizer and evaluation. Also
score direct at update 687. Average endpoint relative L2 over both
futures within each family then over families. Use a paired 95% t
interval across fits for JEPA minus direct on this fixed panel.
Call a practical win only if the interval excludes zero and the mean
advantage exceeds one percentage point. Check response error on
turn minus continue and command swaps as diagnostics. Preserve the
projects, repeat in isolation and use the reporting experience to
guide a focused Tuldok improvement with regression tests.

### S5 results

Protocol b945227e preceded training. The private project at d58646d
used Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors
0.8.0 with one thread and CUDA hidden. Training and validation arrays
matched the preceding project exactly. The original held-out scenes
were excluded. All six pairs shared the starting backbone and the
first 5,496 window indices. With 400 encoder and 6,912 predictor
MACs per cell, multiply 2 × 8 × 24² by 4 × 400 + 3 × 6,912 for
JEPA or 3 × (400 + 6,912 + 16) for direct. The extra encoder
forward is the frozen target. The 16 direct MACs are the scalar head.

[Seed results and intervals](s5-objectives.json) use relative L2 error.
The gap is JEPA minus direct in percentage points. Only the first row
governs the decision.

| Test outcome | Direct | JEPA | Gap | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Endpoint at matched work | 14.48% | 20.56% | +6.08 | +1.16 to +11.01 |
| Endpoint at 687 updates | 13.72% | 20.56% | +6.85 | +2.59 to +11.10 |
| Change under a turn | 34.78% | 49.81% | +15.03 | +5.46 to +24.60 |
| Swapped commands | 55.44% | 55.55% | +0.11 | −1.63 to +1.85 |

Direct cleared the decision threshold, leading on five seeds and
all 48 scenes when averaged over seeds. Seed 97 favored JEPA by
0.25 points. Both beat persistence (42.28%) and degraded under
command swaps on every seed. The extra updates did not explain
the direct advantage. These intervals assume independent, normally
distributed fit differences. Six seeds give limited evidence for
that assumption. Replay checks reproducibility and adds no samples.

In an exploratory validation check, decoding the teacher embedding
of the *actual* future gave 2.92% mean error. Decoding the predicted
embedding gave 22.26%. The former cannot serve as a forecast.
Check prediction error along the frozen readout direction in a
follow-up before changing the encoder. The present result compares
two whole training procedures on a small simulator. It cannot isolate
the effect of the loss or establish transfer to other tasks.

### S5 verification

The endpoint has two readings per scene and response has one.
Rebuilding the fit pairs by hand lost the connection to the selected
panel. At 430ff7d8, the following command reads both outcomes from
the same verified products. Repeat with `matched` and `swapped`.

```sh
tu uncertainty project endpoint --matrix design.json --arm jepa --final \
  --unit fit --interval-method paired-t --secondary-metric response
```

Checked original and fresh runs in separate local databases. Each
produced 12 fits, 24 evaluations and one dataset. Recomputed all
observations from the raw fields, compared every model tensor,
checked pairing and reconstructed the intervals. The archived
`jepa-objectives-2026-12-28` project includes both histories, a
CPU replay script, the audit and an offline viewer. Verified 325
files after extraction and 37 products per execution. Exercised
all 2,304 viewer settings at 375 and 1,200 pixels. The two suites
below passed 61 tests on disposable PostgreSQL, including missing
cases, changed source groups and the combined reading limit.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_project_uncertainty test_tuldok_project_matrix
```

## S2 · Full CUDA transport study

From 28866785 own the plume example, tests/test_tuldok_plume_world.py,
this record, issues and s2 evidence here. Keep the original 5,000-update
study. Add a capacity profile using the same shape and precision. Record
counted checkpoint prefixes on capable runners and reconstruct full
traces for recovered fits. Require original CPU checks and an isolated
integration check with guard 9374d964, work accounting c7819386 and
the interruption helper at a8eeef24. Use disposable local projects
and PostgreSQL. No change to global runtime or device configuration.

On the 24 GB desktop, serialize commands under the workstation GPU
slot. Keep 8,192 MiB free, limit sampled job use to 6,144 MiB and
allow up to 128 MiB combined for existing same-user clients at no
more than 10% utilization before launch. Check three samples and
kernel errors before and after each command. Stop the series on a
monitor refusal, missing readings, pressure, timeout, driver or desktop
trouble. No automatic retries. First run seed 17 gather and scatter
with 128 updates including two warmups, width 128, training horizon
12, batch 32, BF16 and a checkpoint at 64. Allow 30 seconds per
training command. For each, forecast the full command as observed
seconds outside the window plus the timed rate scaled to 4,998 steps.
Advance only if each estimate is below 135 seconds and sampled peak
below 4,096 MiB. Cap each full command at 180 seconds.

Keep S1 panels, controls, metrics and learning gates. Compare gather
with scatter at seeds 17, 29, 43 and 59, retaining scatter regardless
of validation. Predeclare effective updates with checkpoint work.
Use a separate uninterrupted gather 17 control. Cancel its matrix
counterpart after 2,520 updates and continue at 2,500 by receipt.
Require all update rows including the overlap, model tensors, scores
and validation fields to match exactly. Verify every reported score
and simulated family within 1e-6, unchanged validation fits for final,
zero repeat work and aligned spatial inspection. Require each scatter
fit to improve over persistence and zero response, remain nonnegative
and stay within 1e-5 relative mass drift. Report endpoint differences
by seed, failures, runtime, forecast error, held-out control response,
192-step extrapolation and the upwind reference. Keep the claims
conditional on these scenes, hardware and four training seeds.

### S2 first capacity series and revised admission

All 24 isolated CPU checks passed. Gather completed in 4.471 seconds,
forecasting 46.87 seconds, with 780 MiB sampled peak. The next command
stopped on the 10% idle check before training. The same idle check
failed after refusal. No matching kernel errors appeared. A read-only
12-second observation saw 0–12% whole-device utilization, 53 MiB held by
one client and 23,252 MiB free throughout. No app attribution is possible.

Run both capacity commands anew in a separate project after CPU tests
with G14 at 1d5c1db0. Keep the same bounds and stop conditions. For an
initial 11–20% device reading, G14 takes two more samples 0.5 s apart.
Require mean and last utilization at most 10% with no sample above 20%.
Maintain memory and identity checks on all readings. Keep this first
series separate from the forecasts and study times.

### S2 recovery comparison

The repeated CPU integration subset passed 16 tests. An attempted
project clone retained the first project's identity and the local
database refused the new path. Prepare a fresh project instead. Check
the recipe settings and the 30-second cap against the first project.
The fresh capacity fits at seed 17 took 4.435 and 4.439 command seconds.
Both forecasts and memory readings passed the gates.

Freeze the same study code, data and gather configuration in two
separately prepared projects. The uninterrupted control has one subject
in `benchmarks/validation`. In the matrix project, request cancellation
after update 2,520 and review the step 2,500 receipt. The cancelled
attempt left 2,587 complete trace rows and no accepted product. The
231,890-byte state passed integrity checks. Read it on CPU and check
the scheduler, six AdamW step counters, model weights and three RNG
states. Verify equal training arrays. The checkpoint retained two
warmups and 2,498 measured updates. The reviewed child restored the
state in 2.90 ms and ran 2,500 measured updates.

The uninterrupted control took 47.357 command seconds. The two attempts
took 28.999 and 31.163 seconds including the 87 repeated updates. The
cancel request through builder exit took 0.945 seconds. The continuation
build took 32.751 seconds including launch. Every trace row matched the
control, including the overlap, with identical batch hashes, losses,
learning rates and gradient norms. Joining at the checkpoint reproduced
the complete control trace byte for byte. All six final tensors were
finite and equal elementwise.

### S2 results · 2026-12-27

See the [data and integration revisions](s2-results.json) and
[instructions](../../../examples/plume-world/README.md#gpu-sizing).
Use the S2 training code with the listed guard, measured checkpoint
and interruption changes in a disposable checkout. Prepare capacity,
study and control projects separately. Set the control validation
subject to the original transport recipe and the matrix argument.
Leave the control uninterrupted. Use the schedule (2500, 2520, 5000)
with `scripts/benchmark_recovery.py` for the first matrix fit. Review
the step and identity explicitly. Keep one active training command.

The 18,181-parameter transition model took 463.689 training command
seconds across eight fits, including both attempts at gather seed 17.
Of 40,087 logged updates, 40,000 contributed to the final models.
The table of attempts reports timings for the retained post-warmup
windows. Command seconds include lost work, startup and shutdown.
For full uninterrupted commands, actual minus forecast ranged from
−0.48 to +13.54 seconds for gather (including the control) and +6.82
to +9.43 for scatter. The short pilots underpredicted all seven later
uninterrupted fits. Allow margin for longer studies. Order and shared
desktop use confound comparisons of speed between architectures.

The revised series recorded 1,032 GPU samples across the two sizing
commands, control and nine study attempts. Peak job memory was 780 MiB,
background 53 MiB and minimum free memory 22,464 MiB. No guard stops
or matching kernel errors. This small study does not establish safety
at higher loads or explain the earlier display problem.

Build validation, save its scores and request the predeclared scatter
pair for final testing. Each panel ran eight CPU evaluations with zero
GPU steps. Replanning found zero builds. All fits were reused. All 72
validation scores, curves and spatial fields for the continued fit
matched the control exactly. Run `verify.py`, `stress.py`, `forecast.py`
and `compare.py` as in the example. Verification covered 120 simulator
families (maximum discrepancy 1.20e-7 or less), 1,152 scores and both
branches at each horizon. Maximum score discrepancy was below 5e-16.
Worst-case aligned field slices matched the API exactly. Headless
Chromium with GPU disabled passed `check_viewer.cjs` on all 12 seed 17
test scenes and the S1 single scene. Check both commands at steps 8
and 48, playback and four viewport widths. A separate prediction for
scene 120 from the saved scatter 17 model produced 192 finite,
nonnegative fields with maximum relative mass drift below 1.32e-7.

On test, scatter reduced step-48 relative error from 64.12% to 4.47%.
Mean response error fell from 79.09% to 5.66%. No scene regressed on
average. All scatter fits passed the gates on both panels. Gather failed
the mass gate, with up to 66.93% drift on test. The paired difference
was −0.5964, with a descriptive 95% percentile interval of
[−0.6005, −0.5927] conditional on 12 families. Only four training
pairs contribute. Coverage can be poor. At 192 steps on new scenes
gather was worse than its untrained control (89.86% versus 80.49%).
Scatter reached 8.64%. The numerical solver still won at both horizons.
Repeat in fresh GPU storage and measure researcher outcomes separately.

### S2 fresh replay gate

At 8c292966 repeat the eight fits from a local clone of the committed
study, with no original products, separate settings, home, PostgreSQL
cluster and freshly unpacked integration code. Retain the exact package
installations, hardware and host GPU slot. Use the same limits, checks
and stop conditions as the revised series. No interruption this time.
Build each recipe once, then both CPU panels. Require distinct run IDs,
identical training trace and tensor hashes, identical panel cases,
scores, curves and fields, and zero work on replanning. Use
`verify.py --replay-of` against the first study. Record the result,
counts, elapsed command seconds and monitored peaks here and update
the issue. No cross-hardware or independent researcher claim.

The verifier should also catch a missing final row on an uninterrupted
fit without needing a second trace for comparison. Use the accepted
training window and warmup count in `examples/plume-world/verify.py`.
Exercise truncation and malformed update indices in the plume tests,
then verify the original and replay with the same stricter reader.

### S2 replay result

All 12 standalone CPU tests passed. The stricter reader at 3ad7094c
reproduced the original verification report byte for byte. In fresh
storage, 15 CPU checks passed before launch. Replay training took
475.892 command seconds. In seed order the gather times were 59.461,
57.264, 57.863 and 68.229 seconds. Scatter took 64.409, 52.210,
60.510 and 55.946. All 946 GPU samples passed, with peaks of 780 MiB
for training and 53 MiB for the client, and at least 22,466 MiB free.

All 40,000 retained update rows and eight sets of weights matched.
Both panels built exactly eight CPU evaluations and replanned to zero
builds. The verifier matched all 1,152 scores, curves and field arrays
with distinct training and evaluation run IDs. An extra assertion
initially expected `original_runs` to be true in the clone. That flag
compares current runs to the selection committed in Git. Confirmed it
was false, the recorded selection was unchanged and each test fit was
the exact validation fit from the fresh project. This establishes
same-machine replay with independent storage. Independent user and
workflow comparisons remain open.

## F2 · Does four-bit storage preserve adapter learning on Python source?

Start from 681fe5fb and the reference CPU byte decoder. Limit changes
to examples/decoder-adapters, example links, focused checks and this log.
Train the 50,563,072 parameter decoder for the existing 48 updates.
Freeze it and pack all 64 attention and feed-forward projections in
groups of 32 weights with symmetric codes and FP32 scales. Keep the
embeddings and normalization in FP32. Compare rank-eight adapters on
the joint query, key and value projections using either frozen base.
Use seeds 29 and 43, 48 AdamW updates each, batch two, 128 bytes,
learning rate 0.002, identical adapter initialization and training
offsets within each pair. Hold the base in evaluation mode. No tuning
on validation. Keep test data unused. Compare mean next-byte loss
before and after adaptation on the existing 32 validation windows.

Require identical base weights to the retained reference, all packed
codes and scales checked independently, packed base tensor storage
below 20% of FP32, unchanged frozen tensors, and gradient agreement
with explicit FP32 dequantization within 1e-5 absolute and relative.
Verify adapter-only reload and continuation at midpoint against the
uninterrupted fit. Check fresh project replay and selective reuse.
The research hypothesis requires both packed runs to improve over
their frozen starting point and finish within 0.05 nats per byte of
their paired FP32 result. Preserve all failures. Shared base training
precludes independent pretraining claims. Report wall time and process
peak separately from storage. Bound CPU commands to one math thread
and 600 seconds per fit. Retain the study and restore a second copy.

### F2 results on December 28, 2026

Ran the [decoder adapter walkthrough](../../../examples/decoder-adapters/)
at e312fa48 on Linux, Core Ultra 9 275HX, Python 3.12.3, NumPy 2.3.5,
torch 2.14.0+cpu, safetensors 0.8.0 and disposable PostgreSQL 16.
CUDA was hidden. The [quick run](f2-quick.json) used four adapter
updates per fit and the [reference](f2-adapters.json) used 48.
The reference first built `recipes/decoder` from byte-decoder at
58331984 in the study, then added the new code and definitions via
`extend(root, False)` at f1bce5b1. Building `benchmarks/adapters`
reused the dataset and base. All 202,252,288 master tensor bytes
matched the earlier decoder recovery study. The compatibility keys
differ with trainer source. The tensor payload SHA-256 was
`b96f617bee7d04aa17d600d3fb143fc90989d8afb1d49e93c8fed60fc86b7fd3`.

| Seed | FP32 loss | Packed loss | Packed minus FP32 | FP32 / packed fit seconds | FP32 / packed peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 29 | 3.108452 | 3.119513 | +0.011061 | 22.32 / 28.25 | 661,904 / 496,504 |
| 43 | 3.113271 | 3.090328 | −0.022943 | 22.37 / 31.06 | 664,360 / 498,716 |

The frozen baselines scored 3.151464 and 3.151625 nats per byte.
Both packed fits passed the hypothesis. Each improved on 29 or 30
of 32 cases. FP32 won one pair. The study shares a single short
pretraining run and the D11 validation overlap caveat. Measure
independent base seeds before generalizing. Peak RSS includes the
interpreter. Fit times include the midpoint save and exclude loading,
packing and export. Some runs overlapped other CPU verification.
These observations cannot establish a performance advantage.

Frozen storage was 16.01% of FP32 on the reference. The initial
verifier stopped on the quick profile at 24.38%. Its uncompressed
embeddings and normalization make up a larger share. Kept the 20%
criterion visible as a boolean and continued the other numerical
checks. The quick profile misses this criterion.

* `python examples/decoder-adapters/test_adapter.py` passed both CPU
  tests, including a flipped code, zero groups and wrong-seed restart.
  The full verifier checked all 64 matrices against NumPy, gradients
  against dense multiplication and retained buffers via autograd hooks.
  Merged dense updates matched all 384 validation readings at the
  declared tolerances.
* Continued the packed seed 29 fit directly from the managed midpoint
  using `adapt.py` with the original data, packed file and settings,
  `--resume-from` the fit output, `--step 24` and `--identity` from
  its checkpoint receipt. All 24 remaining trace rows matched byte
  for byte and all 32 adapter tensors matched exactly. This exercised
  a saved midpoint from a completed run.
* Fresh Git clone and separate database and storage reproduced all 11
  products with new IDs. The verifier checked every weight tensor,
  update trace and validation observation. Checked the saved validation
  note at c827e5d6 with `tu saved-case --check` against the second set
  of runs. Adding the note launched nothing. An evaluator comment
  changed four evaluation run IDs, preserved all seven upstream IDs
  and reproduced all four result files byte for byte.
* Restored the archive into an empty directory, checked 160 file hashes,
  cloned the Git bundle, verified both product inventories and reran
  `verify.py outputs --replay SECOND_COPY --resumed resumed` from the
  archived source. The resulting JSON matched the saved report exactly.

## F1 · Extending a study to other model families

Own examples/model-families/, tests/test_tuldok_model_families.py, the
walkthrough link in docs/research-projects.md, this plan, issues.md,
f1-*.json evidence and f1-*.wav from the learned synthesizer. Work
only in isolated CPU Git projects with a disposable PostgreSQL service.
Keep model training and evaluation in ordinary Python. Demonstrate
adding a new module without editing the runner or Tuldok. Use shared
training, logging, checkpoint, work and evaluation plumbing. Exercise
the CLI, independent direct training, field-level result checks, replay
and failure recovery. No physical GPU calls.

Before fitting, use paired seeds 17 and 29 and one CPU thread. Set a
300 s limit per command and 2 GiB total scratch excluding installed
dependencies and database. Record quick and substantive CPU results
separately. The pilot gates below apply to each seed on fixed held-out
inputs. Preserve failed measurements. The small tasks only establish
capability and numerical behavior, with no model ranking across tasks.

* Generate 8 kHz notes with a learned conditional diagonal state-space
  layer. Require mean relative waveform L2 below 0.25 and dominant
  frequency within one Fourier bin on at least 90% of held-out pitches.
  Check the parallel impulse response against a time-domain recurrence.
* Train a depthwise-separable image encoder with text-conditioned
  selection on pairs of rendered objects. Require at least 90% query
  accuracy and a drop of 25 percentage points or more when withholding
  either modality. Keep both queries to an image in one case.
* Adapt that exact fitted base for mirrored camera inputs with rank-two
  LoRA, in FP32 and with packed 4-bit frozen kernels. Require at least
  85% mirrored accuracy, a gain of 30 points over frozen inference,
  byte-identical frozen tensors, and a smaller packed base. Check
  quantization, gradients, base lineage and merged predictions.
* Train a policy from fresh simulated control episodes with a custom
  momentum optimizer. Require mean held-out cost at most 60% of coasting,
  and better than the untrained policy. Verify optimizer steps against
  a hand calculation and replay the actions to check episode costs.

Require exact local agreement on every fitted tensor, update trace
and evaluation with direct PyTorch. Exercise new storage, reviewed
continuation and selective rebuilds. Avoid new engine dependencies.

### F1 evidence · 2026-12-27

Ran [the walkthrough](../../../examples/model-families/) on the current
working tree based on da1b94b2. Temporary project revisions 595e5308
and 4ab4d3a0 hold the quick and pilot designs. Cloned the pilot at
1fc13e3f with saved observations. Used Linux Mint 22.2 on Core Ultra
9 275HX with CPython 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5 and
safetensors 0.8.0, CUDA masked and one thread per math library.
[Measurements and source hashes](f1-pilot.json) include every
per-case value, fit and evaluation IDs, tensor, trace and sample
digests, time, memory, quick results, controls and recovery receipts.
The shared code lives entirely in the example.

The quick run used 12 updates at seed 17. Only sound met its learning
threshold. The pilot used seeds 17 and 29 and 2,384 updates in total.
All ten fits met the declared checks. The two seeds are descriptive,
with no claim about uncertainty across other seeds or distributions.

| Experiment | Seed 17 | Seed 29 | What the control showed |
| --- | ---: | ---: | --- |
| Waveform relative L2 | 0.00842 | 0.01122 | All eight held-out pitches per seed within one FFT bin |
| Two-query scene accuracy | 100% | 100% | Withholding the image gave 34.38%, withholding the text gave 34.77% |
| FP32 base with LoRA | 100% | 100% | 0% on the mirrored task before adaptation |
| Packed base with LoRA | 100% | 100% | 0% before adaptation, 1,432 kernel values stored in four bits each |
| Greedy policy episode cost | 1.165 | 1.137 | Coasting cost 15.533, untrained greedy policies cost 85.49 and 169.13 |

The [seed 17 notes](f1-notes.wav) are 8 kHz, 16-bit mono PCM from
the trained conditional oscillator. Recurrent complex128 evaluation
matched parallel synthesis within 6.1e-6 absolute sample amplitude.
The given harmonic frequencies simplify this learning problem.
The vision model sees two fixed crops and a two-word query vocabulary.
Both adapter fits trained 32 values on each base. The verifier compared
frozen parameters, every packed code, every scale and the base lineage,
then checked merged and unmerged predictions within 1e-5. Retained
base tensors shrank from 6,284 bytes to 1,700, with 128 bytes of
trainable adapter values in either variant. Compute used FP32 after
unpacking. The control verifier replayed 7,680 actions per seed over
the learned, untrained and zero-thrust policies with independent
float64 integration. An independent optimizer test checked updates
and momentum at absolute tolerance 1e-14.

Direct training, the managed builds and a fresh clone with new
database storage, product directory and settings agreed exactly on
all ten model states, update traces, 2,592 observations and WAV or
NPZ artifacts. The clean clone allocated 20 new runs. Repeating each
complete build scheduled zero commands. Managed pilot training
commands took 3.3–9.9 s each and peaked at 336,056 KiB trainer RSS.
The shared host performed other CPU work, so no speed advantage can
be inferred. Combined scratch use including the replay was 71 MiB.

Injecting an exception immediately after control update 190 in a
separate project at 62309e79 left step 180 available. Reviewed
continuation took 4.229 s for the child command, repeated ten updates
and matched the final four tensors, all remaining update rows, action
arrays and measured costs. All five quick tasks also matched direct
execution after injected failures at step eight and recovery from six.

The first implementation put evaluators beside the training functions
in each module. Separating their sources preserved every original
quick and pilot result. A note edit at 451ea38a scheduled no work.
Changing only sound evaluation at a16c0b60 reran two evaluations
and reused all ten fits and the other eight evaluations. A quarter-bin
tolerance reduced the pitch count from eight to three in each run
because a discrete maximum can be more than a quarter bin from the
true frequency. This was a reuse check after the experiment. The
registered one-bin endpoint remains unchanged.

The independent pulse module exposed a verifier assumption that new
families were installed inside the example. The generic verifier now
checks coverage, training receipts and reference equivalence without
importing an unfamiliar family. Scientific checks are explicit for
the included tasks. A test added a separate linear model, changed
absolute error to squared error and retained the original fit.
The following 31 tests passed in 44.843 s with disposable PostgreSQL.

```bash
PYTHONPATH="$PWD/tests:$PWD" python -m unittest -v test_tuldok_model_families test_tuldok_checkpoint_training test_tuldok_checkpoints test_tuldok_log
ruff check --no-cache examples/model-families tests/test_tuldok_model_families.py
```

## A4 · Try a reviewed capture without retyping it

At `81c4c94b` a real `tu capture --seconds 13` produced a bound
step. Passing it to `tu trial --cpu PYTHON project --from-preview FILE`
failed at argument parsing for missing output and command. The existing
save, connect and scratch build sequence works. Repeating a declaration
manually introduces a second opportunity to change its sources, package
pins, argument boundaries and device.

Add `trial_from_preview` to the local Python API and `trial --from-preview`
to the CLI. Own tuldok_project/v1.py and __main__.py, existing trial
tests, docs/agent-quickstart.md, docs/contracts/script-v1.md and these
two tracking files. Reuse the save-only reader and project binding,
then ordinary trial review and execution. Keep the portable receipt
and service operations unchanged. The caller chooses a trusted
interpreter or existing binding and explicitly selects CUDA. Show the
exact argument array and wall limit before approval.

Check a real capture, first run, decline, subsequent reuse, changed
receipt, source edits, local data pins and mixed options. Reject
benchmarks and mismatched device selection before saving. Check
the same CUDA admission and scratch semantics with the stand-in.
Exercise a PyTorch command from capture through trial to committed
rebuild on CPU. Require identical output, exact definitions, no
second execution for a clean repeat and separate trial provenance.
Run the source, preview, capture, trial and API regressions against
a private PostgreSQL cluster. No physical GPU needed.

### A4 verification

At `f8d8ab7c` an isolated CPython 3.12.3 profile on Linux with
PostgreSQL 16 ran a two-source regression fit under torch 2.14.0+cpu.
The command trains a 1–32–1 tanh network with seed 19, one thread
and 100 AdamW steps at 0.03 on 128 evenly spaced samples of sine
on [−2, 2]. It writes 17 squared errors at evenly spaced positions
on [−1.96, 1.96]. Capture selected fit.py, network.py and only the
torch pin. The draft and direct output stayed outside the Git project.

```bash
"$CPU" fit.py "$direct" 19
tu capture --seconds 60 --interpreter "$CPU" --output cases=cases.csv \
  project sine -- python fit.py '{output}' 19 > "$draft"
cat "$draft"
tu trial --cpu "$CPU" project --from-preview "$draft"
git add project fit.py network.py
git commit -m 'Record the reviewed fit'
tu check-trials project steps/sine --build --receipt ../matched.json --cite-trials
tu check-trials project steps/sine --json
tu plan project steps/sine --json
```

The saved step matched the draft definition. The working-file run
`761dca84fcc24be39ce679ee2d17e166` and committed run
`aa1c00cacb8d4a4ead51d24a237e4768` at
`8d8ad0f4f727fd2fdd8739ff890361043cbb91ce` matched direct output
with SHA-256 `57efee3cce58f13207144eb8fa3dbc6de4189485dab7fc54e0963bee5670ef09`.
Mean squared error was 0.0010590225552107313. Repeat inspection
reported a match and zero steps to build. History showed exactly
one scratch and one committed run.

The [quickstart](../../agent-quickstart.md#capture-an-existing-python-environment)
now takes one invocation after capture to the first trial, replacing
save, connect and scratch build. The local prompt shows the command
and checks the current sources. The first-trial example and its
committed replay agreed on all output bytes. No human timing inferred.
Existing CPU previews without explicit limits still inherit 24 hours.
The CLI discloses the default and explains how to create a shorter
baseline before launching.

At `2fa217c8`, `python -m unittest` on the test_tuldok_project modules
for trial, cuda_trial, trial_decline_cli, local_review_hints, source_review,
offline_sources, script_capture, script_preview, check_trials and v1
passed 130 checks. Both optional skips also passed in the isolated
PyTorch environment among 24 checks of cuda_trial and script_capture.
Ruff and whitespace checks passed. The CUDA path used a stand-in
with slot verification. No new physical GPU claim. The workspace
still needs an equivalent way to try a captured command.

## A1 · Adopt an existing script with its local Python environment

On the da1b94b2 worktree after F1, a two-file CPU fit with a literal
adjacent config and three installed imports gave three paths from
`tu sources` and zero package pins. A saveable preview needs another
command, an explicit Python version for a different interpreter and
manual distribution names and versions. PIL imports come from Pillow.

Add opt-in `tu capture` and `v1.capture_script` for an initialized
project. Reuse the static source traversal and the existing declaration
and save identity. Run only an explicitly selected trusted Python in
isolation with CUDA hidden. Use metadata to match direct imports.
Keep the actual argument array, expose uncertainty and support explicit
corrections. Keep source review and ordinary preview interpreter-free.

Write set covers tuldok_project source_review, scripts, script_capture,
v1 and __main__, dedicated capture tests, agent quickstart, script-v1
contract and this plan and issue log. No schema or saved format change.

Gates

- Against a direct fit, check identical predictions and a managed
  committed CPU build, save from the exact receipt and reuse on repeat.
- Require the real package pins and all local paths, exact explicit
  settings, no path to the interpreter and no unrelated installed
  packages. Compare to the manual preview. Check no driver, DB, project
  import or GPU access during review.
- Exercise ambiguous and absent imports, local shadowing, dynamic
  warnings, override mistakes, malformed metadata and changed previews.
  Run existing source, script, trial and v1 regressions and lint.

### A1 evidence · 2026-12-27

On Linux Mint with a Core Ultra 9 275HX, Python 3.12.3, torch 2.14.0+cpu,
NumPy 2.3.5 and Pillow 12.3.0, the following capture produced the same
definition, environment and save identity as a manual source review
and bound preview. It replaced two invocations with one and removed
three package version lookups from the author's work. The command
and all flags were supplied once. No user timing advantage is assumed.

```bash
tu capture --interpreter "$CPU" --output scores=scores.json project fit \
  -- python fit.py '{output}' --steps=3 --seed 19 > "$draft"
tu script project --from-preview "$draft"
tu connect project cpu "$CPU"
```

The selected paths were fit.py, network.py and config.json. Import
matching found all three distributions in network.py, including PIL
from pillow. The receipt contained neither the interpreter path nor
unrelated packages. The trusted interpreter ran only the metadata
query. The checked-in test includes both source files and exercises
the full capture, save, commit, build and reuse sequence.

In a disposable Git project the first committed build at 82e4c4d5
ran a4e5b9079c1f40daaa606ad690a78d7f. Direct and managed predictions
agreed byte for byte at 0.15699434280395508. Removing incidental
bytecode from the direct run at 619274ea required no work. Changing
only the adjacent JSON learning rate from 0.1 to 0.2 at a1f7a271
ran 315ad5c746244ca1a8bc2b3cc6bc67ce. Both paths then gave
0.04318894445896149. Repeating the build launched zero commands.
The documented scratch path with examples/first-trial/fit.py and
`--scale` produced five predictions, four correct, in a separate project.

With CUDA hidden, an isolated CPU interpreter, one math thread per
library, temporary project storage and disposable local PostgreSQL,
run from the repository root in Bash

```bash
export PYTHONPATH="$PWD/tests:$PWD"
"$CPU" -m unittest -v test_tuldok_project_script_capture
"$CPU" -m unittest -v test_tuldok_project_{offline_sources,source_review,script_preview,offline_local_input_pin,trial,trial_decline_cli,cuda_trial,v1,check_trials,cli}
```

All nine new tests and 147 existing tests passed. A final rerun of
57 capture, source, preview and input tests passed after tightening
unreadable import and manifest change handling. Tests use a synthetic
Python environment to verify isolation even for a CUDA declaration,
ambiguous imports, explicit mapping and optional imports. Other cases
cover missing metadata, malformed replies, query timeout, project edits,
unreadable imports, driver absence, changed commands and duplicate saves.
Ruff and whitespace checks passed.

Only explicitly selected trusted Python installations are suitable.
Startup hooks can run. Dynamic dependencies, defaults and data need
human review. Package versions alone cannot identify editable sources.
Next check setup and transfer from a fresh installation and measure
the effort required to diagnose a missing dependency independently.

## A3 · Check training imports before creating a study

During the image comparison at `de7ed06e` the CUDA interpreter
prepared the study successfully with SafeTensors 0.7.0. Its direct
trainer then failed importing `packaging.version` in
`safetensors.torch` before the first update. The recorded versions
did not include that dependency. The monitor recorded zero running
samples. No fit existed. All three reference trainers use this writer.

Own a shared check under examples, the three study preparation
scripts and guides, a focused regression test, this ledger and issues.
Exercise the writer import before project creation. Preserve the CPU
and CUDA build checks and exact package pins. Include packaging for
the adapter that requires it. Do not require it for the verified 0.8.0
environment without that dependency. Do not probe a device, install
anything, change existing projects or infer dependencies in arbitrary
user scripts. Verify missing modules and usable environments with
CUDA hidden. Exercise preparation for all three families before and
after the change and rerun their focused tests.

### A3 verification

At `02e0f828` injecting an absent adapter during preparation still
created a decoder and a world model. The image study looked for the
archives first. At `f964c234` all three failed with installation
guidance before reading data or creating a directory. A second
check disabled only `packaging.version` with SafeTensors 0.7.0
installed. All three refused preparation with the missing module
named. The first harness tried to reload a PyO3 extension between
examples. Loading SafeTensors once before hiding the dependency
isolated the intended error.

With CUDA hidden on Linux and CPython 3.12.3, run each study's
`prepare.py` in a fresh directory with the image archives verified
as in I4. Check `project/environments/python.json`. All three
`--profile study` preparations pinned packaging 26.0, SafeTensors
0.7.0, NumPy 1.26.4 and torch 2.10.0 (CUDA 12.8 build). With
`--profile quick`, torch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors
0.8.0, all three prepared with no packaging distribution installed.
Both image projects pinned Pillow 12.3.0.

Use `PYTHONPATH=tests:.` and run `python -m unittest -v
test_tuldok_study_runtime` in both environments. Both tests passed
with the CUDA build and the device hidden. The CPU build passed the
missing writer test and skipped optional marker parsing without
packaging. Six additional CPU tests passed, covering all three
`test_cuda_study_uses_the_build_and_pins_the_distribution_version`
cases, transport capacity, the CUDA image pilot and image study
recovery settings. Ruff and whitespace checks passed. No training
code or existing project was modified. This check covers the
reference adapter at preparation time. User scripts can still
depend on other modules loaded later.

## A11 · Inspect a matching evaluation after undoing an edit

At `a6b32336` B24 can locate and copy the files from the terminal.
Benchmarks still requires the researcher to leave the workspace to read
the earlier scores. The workspace maintainer owns this independent change
to replay, measurement reads, the inspect service, Benchmarks, checks and
documentation. Start from main.

On explicit inspection, find the complete matching plan with the same
checks and search limit as the CLI. Read one subject and metric from
verified historical rows. Identify the producer, whether it is active,
coverage, direction and up to five worst measurements with groups.
Keep this separate from the active table. Exclude paths and environment
settings. Do not start a job, publish rows or change product selection.

Check a source round trip against the original and displaced scores,
invalid choices, damaged outputs, missing values, permission boundaries
and rollback. Exercise keyboard and narrow-screen inspection in Chromium.
Compare the displayed measurements with original files on fresh CPU
copies of the three B24 projects. Retain those studies. No human timing
claim follows from these automated checks.

### A11 verification

At `98d04305`, `matching_cases` reuses the complete-panel search and
checks the selected summary's run before reading the temporary rows.
The inspect operation has no path, save, build or plan override. A
changed selection discards delayed replies. After a reader reverts
the evaluator, the active table can still show no comparable scores.
The separate panel identifies the original evaluation and its commit.

On December 28, 2026, with CUDA hidden on the Core Ultra 9 275HX,
Python 3.12.3, CPU PyTorch 2.14.0 and PostgreSQL 16, repeat the B24
quick source sequence with seed 17. Build `benchmarks/validation` at
the first commit, record `tu products PROJECT benchmarks/validation --json`,
build at the second and check out the third. Pass the original product
and plan ID to `tests/browser_project_matching.py`'s `inspect` function.
Use the original results file to sort each metric by its better direction
with case ID breaking ties. Compare the first five with `matching_cases`
and the mean with Python's mean within 1e-12 relative or 1e-13 absolute.

| Project | Original, edited, restored | Metrics | Values | Ranked rows | Values SHA-256 prefix |
| --- | --- | ---: | ---: | ---: | --- |
| Decoder | d3face0, 468b92e, 013bbf0 | 1 | 32 | 5 | 45985b1697ea2a30 |
| Character flow | 2a1b6a7, d48b144, f69c338 | 7 | 70 | 35 | 64e1a2ff4873a926 |
| Plume | 6e38b86, 92974f5, 2f84f33 | 6 | 72 | 30 | 727b5cf5d566b275 |

The diagnostic changed from one case to two. All scores stayed equal,
so the run identity was essential. Each lookup checked two plans and
returned the original producer. The edited evaluation remained active.
The digest covers the ordered values array encoded with Python
`json.dumps(values, sort_keys=True, separators=(',', ':')).encode()`.
The stand-in project also changed its scores to 1000. The preview showed
the earlier values while the active mean stayed 1000.

Run `python -m unittest` with `tests` on the import path for
`test_tuldok_matching_evaluations` and the `test_tuldok_project_`
modules `service`, `http`, `v1`, `history` and `paired_history`.
All 114 passed, covering grouped and unavailable values, rollback,
a damaged peer and authorization. Run `python tests/browser_project_matching.py`
for the disposable browser fixture. Chromium verified keyboard lookup,
the exact run link and five primary scores at 1440 and 390 pixels.
Ruff, Node syntax and whitespace checks passed.

The private `matching-review-2026-12-28` collection retains three Git
bundles, the trainer pins, HTML inventories, screenshots, scores,
Tuldok source and a repeat script. Extraction verified 259 files,
three Git histories and all 12 products without a database.
A second run from the extracted Tuldok source and Git bundles in a
fresh database reproduced all 174 observations exactly, including
all 70 ranked rows. Run and plan IDs changed as expected. Both
viewport checks passed again on all three projects.
Use the same protocol on larger panels to measure verification cost.
The automated checks leave researcher time and usability open.

## A10 · Prepare a paired study from Benchmarks

At `389345df` a researcher can check and inspect existing paired results
in the browser. Creating the study or selecting a finalist still requires
switching to Python or the CLI. The research workspace maintainer owns
matrix staging, the project operation registry and service, Benchmarks
controls, the affected service and browser tests, project documentation
and this ledger. Independent change from main.

Accept the original design as text. Show the primary metric, seeds,
control, estimated equal work, steps, output names and warnings before
changing anything. Use existing matrix expansion and review checks.
Stage only unsaved edits on explicit confirmation. Preserve separate
file save, Git, plan and execution boundaries and the existing CLI.
For a final comparison, reuse the checked validation report and design.
Require an explicit non-control choice. Refuse changed validation runs,
stale previews, collisions, invalid inputs and insufficient permissions.
Do not send private training settings back in the review.

Verify transactional preview and staging, parity with the CLI files,
the public operation contract and stale or unauthorized requests.
Exercise both stages through a real browser, including a narrow layout,
keyboard use and a read-only credential. Confirm that no work starts
during preparation, build the reviewed panels in an isolated CPU project
and check the same fit IDs and results on final evaluation.

### A10 verification

On 2026-12-28 with PostgreSQL 16, Python 3.12 and CUDA hidden, run
`PYTHONPATH=.:tests python -m unittest test_tuldok_project_matrix test_tuldok_project_service test_tuldok_project_http test_tuldok_project_v1`.
All 127 tests passed. These include byte-for-byte expansion parity,
rejection of an old review after identical scores from a new evaluator
run, and the distinction between permission to inspect and to edit.

Run `python tests/browser_project_matrix.py` with Chromium. The editor
prepares validation at 390 pixels and a finalist at 1440 pixels using
the keyboard. The harness checks unsaved edits, unchanged files and
run history before explicit save, commit and build. A separate reader
checks the results. A delayed interval calculation initially closed
the review and discarded the design file. The test holds that response
until file selection and checks that the review stays open.

For the larger check, use [the regression example](../../../examples/ablation-matrix/).
Use the browser in place of both CLI matrix saves, then explicitly
save changes before each Git commit. The local Chromium driver used
the example's design, names, seeds and work counts. The first preview
staged 12 recipes and a validation benchmark. The 12 CPU fits used
14,942,208 estimated training FLOPs in total. Validation mean absolute
error changed by +0.016512 for wide and −0.202749 for ReLU relative
to the control. Select ReLU by the declared rule. The final draft
added one benchmark. Its plan reused the selected fits and ran eight
evaluations. Test error changed by −0.176718.

`python examples/ablation-matrix/verify.py "$root" relu` checked 1,536
validation and 1,024 test scores against NumPy. Maximum absolute
disagreement was below 4.1e-7. Both plans reported zero remaining
steps. This is automated evidence. Designing the original JSON,
committing the definitions and approving execution remain separate
researcher actions.

## A5 · Review a captured script in the workspace

At `6b25742b` the Overview authoring form has no import for the
project-bound JSON produced by `tu capture`. The edit operation
`draft_script` expects manually entered CPU fields. Preserve its
published v1 contract and add an opt-in v2 that also accepts a CPU
or CUDA declaration or the original preview text. Reuse the checked
reader and create-only staging for the step and its environment.
Check the current project binding and code root. A receipt carries
no permission to run, save or connect, or to select local pin paths
on the host. Keep those selections local to the CLI.

Own operations and service in tuldok_project, the project HTTP tests,
static/project-workspace adapter, author, editor and layout CSS,
workspace actions browser checks, agent quickstart, project and
script contracts and these tracking files. Add direct adapter or
author tests in the existing Node tests where needed. Keep web
review local until the researcher explicitly keeps the draft. Show
the exact command, files, outputs, package pins and device. Offer
a clear path to save, commit and review a build separately.

Check legacy digest and arguments, edit permission, missing runtime,
mixed options, changed receipts, project mismatch, collisions and
unchanged source and command selection. No worker, automatic save,
probe or execution during import. Verify in a disposable database
and headless Chromium at desktop and phone widths. Exercise a real
capture, review, refusal, successful draft and explicit save, then
commit, connect, run and verify the resulting product. Use CPU and
CUDA declarations with hardware hidden. Check regression suites
for service, HTTP, Python and web behavior. Keep the branch
independent of the separate CLI trial change.

### A5 browser baseline

The first full browser run stopped before import. Its blocked
plan check expected a Request build button. At `6b25742b` the
workspace deliberately omits that button on unbuildable plans.
Update the same browser test to verify the missing action, a
direct rejection of the blocked request and a working route to
eligible targets. Preserve inline refusal and retry coverage on
the stale plan and add it for the changed script receipt. Keep
the application build policy unchanged.

### A5 verification

At `b1938651` the published v1 digest for project.draft_script
remained `a1d687210d848b989b9d8c47831e4100842187c9473e395a1cba95875efbd475`.
Version 2 has digest
`2fd9d10daf0d2581941366a4a3820bfd80229c1c770e0960ef58641c966012ed`.
The client negotiated both a legacy manifest and the new one. HTTP
checks covered changed bindings, tampering, bad JSON, mixed fields,
edit access, pending changes, runtime pins and no automatic work.

With CUDA hidden and private PostgreSQL 16 on Linux, the following
checks passed under CPython 3.12.3 and Node 24.12.0.

- `python -m unittest` on the test_tuldok_project modules for http,
  service, v1, script_capture and script_preview passed 134 checks.
  The optional PyTorch test skipped here passed in a second
  environment among nine checks of script_capture.
- The local Python [edit example](../../contracts/script-v1.md#stage-a-capture-with-edit-access)
  refused read-only access, staged an exact step and environment
  and left disk untouched until save. With torch 2.14.0+cpu, a
  committed command wrote the expected sum 21 of torch.arange(7).
  Run `3fe32a4c73cb4e3fb1cba27aacfc7eeb` at
  `5dbb2bc2737e1bddeddb1569493b6a9db0202dc8` was reused on repeat.
- At `05b20eca`, `node --test tests/test_project_author.cjs` passed
  19 tests. `node tests/browser_project_workspace_actions.cjs`
  completed 30 checks in headless Chromium. The capture journey
  reviewed a CUDA declaration without submitting it. An altered
  argument received a stale refusal. A file selection recovered the
  original, preserving seed text `9007199254740993` through one
  explicitly requested CPU build. At 390 and 1440 pixels the review
  showed the same arguments, limits and outputs without horizontal
  overflow. Inspection alone offered no import control.
- An isolated export with #351, #352 and #353 passed 26 focused
  Python checks and the same 19 Node tests. Ruff and whitespace
  checks passed.

Capture still starts from a trusted local interpreter. Importing a
declaration does not verify that the host can train on CUDA. Check
a physical script through the complete new path separately and
include capture in the independent researcher walkthrough.

## A7 · Observe an independent researcher reproducing a missed target

The installation checks in A2 use automated recipients. Before a
human session, separate the researcher's tasks from the facilitator's
scoring and record where help, prior exposure or skips change what
the result can support. The workflow maintainer owns
`docs/research-walkthrough.md`, the facilitator instructions in
`walkthrough.md` beside this plan, a link in docs/research-projects.md
and this record. Keep actual observations separate from rehearsal.

Use the published text routing study at a5f5cb62 or a full descendant
with identical example files on a fresh private CPU installation.
Require the participant to find a missing dependency before building,
reproduce both summaries, distinguish reproduction from success,
locate the largest paired loss increase and demonstrate reuse after
a note edit. Record elapsed setup, first result and diagnosis times,
wrong turns, help, execution counts and limitations. Target unaided
completion within 45 minutes with no incorrect builds, including
no new work for a note. One session cannot estimate productivity or
establish advantages over other tools.

Rehearse on an isolated full clone with a new private profile,
an empty study environment, CPU-only commands and an offline wheel
directory. Compare the ranked result with raw observations and
verify unchanged run IDs after the note. Exclude automation, the
authors and anyone who knows the answers from the human result.

### A7 rehearsal on December 28, 2026

Use the [facilitator instructions](walkthrough.md) and
[participant tasks](../../research-walkthrough.md) separately. With a
full local clone of d4b78e72 on Linux Mint, Python 3.12.3 and
PostgreSQL 16, the private install from local wheels took 3.700
seconds. The project check recognized two published rows and exited
1 for missing NumPy. Installing 2.3.5 in the study environment
resolved the error. With CUDA hidden, the first build took 1.714
seconds and produced eight successful runs across seven targets.
These are individual automated command times.

All 12 statistics matched. Enforcing the objective exited 1 for a
single case outside the limit. A separate read of both values.json
files confirmed the order, both losses and the signed differences
on all nine rows. Both prediction traces and recipe producer IDs
matched the expected case and products. The note-only commit in the
disposable clone planned zero builds and kept all eight run IDs and
all eight product producer IDs. The private profile stopped cleanly.
The independent session, elapsed researcher times and intervention
record are still outstanding. Do not count this automated rehearsal
as a participant.

## A2 · Fresh research installation and recipient diagnostics

After A1 a new Python 3.12 venv with all of requirements.txt installed
from local wheels still had no bin/tu. From a second checkout even
`python -m tuldok_project` failed with ModuleNotFoundError. Setting
PYTHONPATH by hand made the command visible but left the database
unconfigured. The manual profile instructions work when followed
from the application checkout.

Add an optional installer for a new private directory and a
checkout-backed launcher. Use the current requirements, project
settings and socket-only PostgreSQL helper. Leave existing profiles,
shell files and global tools alone. Add a read-only CLI check of
the profile and a recipient's chosen interpreter against exact pins,
independent of connecting the project, running code or probing CUDA.
Use explicit online or local wheel selection.

Write set covers scripts/install_research.py, scripts/research_profile.py,
scripts/local_postgres.py if needed, tuldok_project doctor and CLI,
focused profile and diagnostic tests, README, agent quickstart, research
projects guide and the A2 plan and issue entries. No schema migration.

Gates on CPU only

- Install from wheels with an empty home. Run from an unrelated Git
  checkout without activation, PYTHONPATH or environment exports.
  Verify project code cannot shadow the launcher and no installation
  writes enter either checkout. Keep profile state private.
- From a clean text-intents project detect missing NumPy in one check,
  without a binding or project store creation. Repair the test runtime,
  connect, build all eight jobs, restart the private service and require
  zero work on the next plan. Measure elapsed times as observations only.
- Exercise missing wheels, occupied destinations, stopped storage,
  unavailable or incompatible runtimes, redaction, no GPU check and
  CLI regressions. Keep installation and browser acceptance by independent
  researchers open.

The first copy at 56f1e4b9 completed all eight runs but lacked commit
18550763 required by the legacy summary. A full clone at da1b94b2
matched all 12 statistics. Extend A2 to check the committed baseline
for one explicitly named benchmark before launch. Reuse assessment.py
publication validation with a bounded Git read budget. Test both cases
with storage offline, without marking any result reproduced. Also run
the existing two-installation text acceptance journey on CPU with
headless Chromium and a virtual display.

The existing missing-torch probe test failed in the CPU training
environment because torch was installed. Include
tests/test_tuldok_project_environments.py in A2 and give this case
its own empty interpreter. Verify both the application and research
test environments still require the same import failure.

### A2 evidence · 2026-12-27

Linux Mint, Core Ultra 9 275HX, Python 3.12.3, PostgreSQL 16.15,
NumPy 2.3.5. Tests used temporary homes and profiles, local sockets,
one CPU math thread per library and CUDA hidden. The source was the
working tree on da1b94b2. The profile keeps using that checkout.
Follow the [installation and example commands](../../research-projects.md#install-a-private-research-profile).

The offline installer took 4.048 seconds with local wheels and spaces
in both paths. A separate online installation took 4.829 seconds. Its
`tu profile desktop` opened the research picker on a private Xvfb
display and exited cleanly when its test window closed. Installation
times are single local observations, sensitive to caches and network.
No shell configuration files or global Python packages were changed.

From another repository, without activating a venv or setting database
or Python paths, `tu doctor project --interpreter "$CPU"` reported
the missing NumPy 2.3.5 in 0.192 seconds. Only public and
information_schema were visible outside PostgreSQL's own schemas.
Product storage was empty. Installing the wheel into the study venv
took 1.073 seconds. The next check passed. After connection, a first
build ran eight commands for seven targets. Restarting the private
database preserved every product. The next plan had zero work.

The copy-only checkout could reproduce the missed case but failed
assessment because the historical producer was unavailable. The new
`--benchmark routing` check detected that issue without building or
reading local products, even with the service stopped. It
accepted the full clone at da1b94b2 with both published rows. A fresh
profile rebuilt both subjects there, including benchmark runs
e5b3b124c5c04646a89d6509364f51b6 and 5cb87cdb69a7460fbd88b2725244a968.
All 12 statistics matched. The original objective still missed one
of nine cases, with loss 2.3933227545735747 against a limit of 1.
Reopening after a second service restart again required zero work.

For the browser check use two source trees containing the same changes.
Point each scratch checkout's .venv at its own installed application
runtime and use separate NumPy interpreters. With Node 24.12 and
headless Chromium with GPU disabled, run from the first tree

```bash
TULDOK_TEST_DESKTOP=1 xvfb-run -a .venv/bin/python tests/acceptance_text_project.py \
  "$CPU" --peer-app "$SECOND_TULDOK" --peer-cpu "$SECOND_CPU" \
  --bundle-out "$PRIVATE/research.bundle"
```

The automated author created definitions, cancelled a check, diagnosed
a deliberate error, corrected it, reviewed an annotation, branched,
traced the largest loss and published both subjects. The recipient
checked 19 files and two producing revisions in the 9,807-byte bundle,
rebuilt all eight jobs with separate empty storage and matched both
subjects and the saved review. Both temporary checkouts stayed clean.
This used the existing browser harness and its own disposable services.
No independent human participated.

With the disposable regression database active, Python 3.12, application
and CPU interpreters, and a local wheel directory, the following passed

```bash
export PYTHONPATH="$PWD/tests:$PWD" TULDOK_TEST_WHEELS="$WHEELS"
"$PROFILE/runtime/bin/python" -m unittest -v test_tuldok_project_environments.Probe
TULDOK_TEST_DESKTOP=1 xvfb-run -a "$CPU" -m unittest -v test_tuldok_research_profile \
  test_tuldok_project_{environments,desktop,assessment,cli,script_capture}
```

All 11 application probe tests and all 147 CPU regression tests
passed, including the missing-torch case with an isolated interpreter.
The full regression interpreter includes the application requirements,
torch 2.14.0+cpu and NumPy. Repeated all six profile tests after
simplifying stopped-service diagnostics. Verified new links, Ruff
and whitespace checks. The next workflow checks should measure
first-run effort against established tools on matched studies and
observe an independent recipient following the instructions.

## B13 · Describe the evidence across the research workflow

The research documentation maintainer owns docs/research/studies.md,
the link and walkthrough timing in the goal, and this section. Separate
scientific findings, throughput floors, matched software comparisons
and human outcomes. Point to runnable projects and evidence. Check
reported rates against the recorded rounds. Map additional competitors
to tasks with measurable outcomes. Label unrun comparisons. Defer the
human walkthrough until a complete candidate is available.

On December 28 the [guide](../../research/studies.md) was checked
against the project records. All 22 local links resolved. A Python
readback computed the two medians, ratio of medians and lowest paired
ratio from each of B6, B7, B8 and the B9 record on the decoder
iteration branch. All 16 rounded values matched. The guide links
the separate PRs for B9, B10, B12 and J1 so the evidence remains
attributable to each branch. No human session was conducted.

## B13a · Distinguish measured searches from proposed comparisons

The research documentation maintainer owns the guide and its links
in this plan and the issue list. On December 28 we checked the four
extension medians, winners and excess updates against the individual
[B14 searches](b14-halving.json) and the two [G24 runs with file
notifications](g24-wake.json). Only B14 compared against Optuna.
Search quality across larger budgets and researcher time remain open.

The seed sensitivity and overnight forecast records use W10a and G25a
to distinguish them from the panel and storage checks developed on
separate branches. Keep the original result anchors and artifact names.

## B7 · Compare full transport iteration on one GPU

From `be3b4d1e`, use a separate `test/transport-gpu-iteration`
branch. Own scripts/benchmark_research.py, scripts/benchmark_gpu_iteration.py,
tests/test_tuldok_gpu_iteration.py, this ledger, issues and b7-transport.json.
Reuse the B1 stage markers, direct commands, DVC graph and report edit.
Keep previous CPU benchmarks and the production runner unchanged.

Test seed 17 gather with the S2 study profile and a fresh repository per
workflow. Run direct PyTorch, DVC 3.68.0 and Tuldok in that order, rotate
left one position in round two and again in round three. Each of nine
trials trains 5,000 updates including two warmups, batch 32, horizon 12,
width 128 and BF16. Save every 500 updates before the end. Measure the
trainer's post-warmup time including saves, sampled peak job memory,
setup, initial build and three cycles of unchanged, committed note and
evaluator-only requests. Double the number of reported worst cases on
each evaluation edit. Exclude creating commits, inspection after each
request and shared preparation from request time. Give direct Python
only the stages needed and no automatic check time for note or no change.

Require all traces and final tensors to equal S2. Require identical
sources, data, last checkpoint bytes, validation values, predictions
and rankings across trials at the same edit. Require the full initial
build, no later training, zero work on unchanged or note requests
and exactly one evaluation on an evaluator edit. Reject partial runs.
Report each round. Require at least 90% of direct median throughput.
Flag individual misses and report a timing win only for at least 10%
lower median of trial medians against the fastest applicable control.
These are automated workflow timings for a single model and seed.

Before GPU work test the CPU workflows, command protection, exact work
and negative controls in isolation. Use a private database and the
shared workstation slot. Require three idle readings before and after
each trial, 8,192 MiB free reserve, 6,144 MiB sampled job limit and
128 MiB total background allowance. Cap training at 180 seconds and
2 GB, including the full DVC pipeline in its supervised command.
Require at least 8 GiB free for products. Stop on monitoring, driver,
desktop, resource or verification failures. Review before any retry.

### B7 first evaluator refusal

At `d00e7a78` the direct and DVC trials completed. The first Tuldok
build took 62.279 seconds. Three commands succeeded. The fit took
55.606 seconds with 111 samples and a 780 MiB peak. Its trace and
step 4,500 checkpoint matched direct execution. The unchanged and note
requests succeeded. The first report edit planned one CPU step and
zero GPU steps. With the device hidden from the controller, the shared
CUDA runtime failed its environment probe before launching the evaluator.
No fourth command or kernel error appeared. Keep this project for a
separate regression check and exclude the incomplete trial from timings.

For the baseline expose device 0 to Tuldok's controller throughout
build requests under the slot, as required by its current environment
check. The evaluator itself must retain an empty CUDA mask. Keep the
unchanged direct and DVC trials and start the third workflow in fresh
storage from step zero. Keep all original thresholds and tasks.

### B7 reproduction

Use a controller and an isolated PostgreSQL database as in the
[CPU comparison](#b1--matched-cpu-iteration-baseline-before-optimization)
and follow the [transport study](../../../examples/plume-world/README.md#gpu-sizing)
on the RTX 5090 Laptop GPU. Both used CPython 3.12.3. The controller
used torch 2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0 and nvidia-ml-py
13.620.70. The trainer used torch 2.10.0+cu128, NumPy 1.26.4 and
SafeTensors 0.7.0. Install [the DVC pins](b1-dvc.txt) separately.
Use trusted interpreters. Run the baseline at `8cd1f901` from the
repository. Keep the ordinary host project home for the GPU lock.
Each benchmark project receives separate private storage.

Set `BASE` to a fresh private directory outside Git. Set `CPU`,
`CUDA` and `DVC` to absolute executable paths. Review the workload
and workstation before starting. For each number from 1 to 9 use
the command below separately, reviewing kernel logs, desktop health,
headroom and the saved result between trials. Stop on problems.

```bash
export CUDA_VISIBLE_DEVICES=0 TULDOK_GPU_RESERVE_MIB=8192
export TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
"$CPU" scripts/benchmark_gpu_iteration.py "$BASE" "$CUDA" "$DVC" 1
```

The control script uses the same PyTorch trainer with `--bare` and
one synced checkpoint. Tuldok publishes verified checkpoints and
keeps two. All workflows include nine saves and the same diagnostic
edits. The supervised DVC command includes the data and evaluation
stages. The direct fit runs between two separately launched CPU
stages. The GPU monitor samples the full DVC command and only the
trainer for the other two workflows. First request times include
process startup. Setup covers DVC initialization or connecting the
interpreter. It excludes package installation and writing definitions.

The quick CPU study on all three workflows checked control process
identity, exact outputs and stage execution. With CUDA hidden the 64
original benchmark, plume and guard tests passed in 91.993 s. The
six additional checks covered order, reuse, timing, changed results,
admission and pressure. After correcting controller visibility all 18
iteration and B1 tests passed. Some CPU tests overlapped training on
the shared host. No other benchmark fit ran concurrently.

### B7 results on December 28, 2026

The [nine completed trials](b7-transport.json) reproduced S2 for
gather seed 17. Each fit matched all 5,000 trace rows and six named
tensors. The step 4,500 checkpoints matched byte for byte. For each
trial a separate check compared all 48 reference and prediction files
with direct output and recomputed 72 scores on 12 validation families
within 1e-6. Mean step-48 error was 63.74%. Maximum relative mass
drift was 98.92%. The baseline still failed conservation.

| Round in execution order | Direct windows/s | DVC windows/s | Tuldok windows/s | Tuldok / direct |
| --- | ---: | ---: | ---: | ---: |
| Direct, DVC, Tuldok | 3,315 | 3,549 | 3,221 | 97.2% |
| DVC, Tuldok, direct | 3,471 | 3,025 | 2,873 | 82.8% |
| Tuldok, direct, DVC | 3,186 | 3,648 | 3,612 | 113.4% |
| Median by engine | 3,315 | 3,549 | 3,221 | 97.2% |

The ratio of medians passed 90%. Round two missed that target.
Median time for nine saves totaled 0.073 s directly, 0.095 s under
DVC and 0.329 s in Tuldok. Save costs alone cannot account for the
variation. Across 960 samples, peak trainer memory was 780 MiB in
each workflow. Peak background usage was 53.05 MiB and minimum free
memory 22,464.75 MiB. Sampling can miss short peaks.

| Median seconds | Direct | DVC | Tuldok |
| --- | ---: | ---: | ---: |
| Workflow setup | None | 0.753 | 1.751 |
| First result | 57.026 | 55.025 | 59.742 |
| Unchanged | Manual | 0.849 | 0.339 |
| Note only | Manual | 0.857 | 0.344 |
| Evaluator only | 3.459 | 4.426 | 5.065 |

Each warm cell uses the median of three within-trial medians. All
three workflows reused every fit. Only Tuldok and DVC automatically
determined which stages to execute. Tuldok took 60.1% less time on
unchanged requests and 59.8% less after note edits than DVC. These
save about half a second per check. First results took 8.6% longer
than DVC and evaluator changes took 46.4% longer than direct Python.
No overall iteration or human time advantage follows from these two
automatic checks. The nine repetitions add no new training seeds.

With PostgreSQL 16, a private home, CUDA hidden and `PYTHONPATH=tests:.`,
all 88 tests passed in 104.352 s. The retained-series check recomputes
the timing summary and checks the original trace and tensor identity.
Ruff and whitespace checks passed.

```bash
python -m unittest -v test_tuldok_gpu_iteration test_tuldok_research_benchmark \
  test_tuldok_decoder_benchmark test_tuldok_plume_world test_tuldok_project_gpu_guard
```

## B1 · Matched CPU iteration baseline before optimization

Earlier L1, I1 and S1 timings used a direct control and separate Tuldok
studies during other jobs. There was no maintained execution comparison
with a dependency-aware alternative. Add scripts/benchmark_research.py,
a focused test, a protocol and raw local evidence in this plan directory
and a link from docs/research-projects.md. No production optimizations
or changes to the maintained study programs in B1.

Protocol fixed before observing the comparison

- One single-threaded orchestration sequence, no parallel fits, CUDA
  hidden, CPU-only torch, FP32, seed 17, the existing common setting
  and input generators. Byte decoder reference with full attention
  and four CPU threads, character flow pilot with additive conditioning
  and one thread, plume pilot with gather and one thread. Include two
  warmup steps and one checkpoint in each fit. Use one OpenBLAS thread.
  Run the smaller quick profiles separately for harness verification only.
- Compare current Tuldok committed builds with DVC 3.68.0 local
  `repro` and the study's standalone PyTorch commands. All use
  data, fit and validation stages from identical files and the same
  Python. The two controls use the existing bare trainer with fsync.
  Direct Python is given the correct rerun list for free. It has no
  automatic discovery score. DVC retains its local cache and commits
  its lock separately. No remote services or uploads.
- Prepare separate Git repositories. Measure tool setup after shared
  preparation, first end-to-end build, unchanged request, note-only
  commit and evaluator-only change. From a largest-error report with
  one case, change only the evaluator to report two, four then eight
  cases. Pair each edit with a preceding unchanged and note-only request.
  Rotate engine order by study and repetition. Exclude common Git edits,
  evidence inspection, tool installation and human review from timings.
  Report every trial, medians and single cold runs separately. Do not
  infer differences in population performance from these repetitions.
- Require exactly one data build and fit per engine per study, one
  evaluation initially and per evaluator edit, zero commands for
  unchanged or note-only requests. Require exact tensor contents,
  training traces, per-case measurements and ranked cases. Compare
  generated samples or forecast artifacts too. Refuse missing outputs,
  nonfinite metrics, different sample counts or unobserved reruns.
  Cap a command at 600 s, require at least 6 GiB scratch free at
  startup and stop scheduling below 3 GiB. Flag trainer peak RSS
  above 4 GiB or throughput below 90% of direct. Measure timed work
  after warmup, with checkpoint, in tokens, images or windows per second.
- An automatic iteration advantage here requires at least 10% lower
  median elapsed time against DVC in the named operation with full
  agreement. Also give the direct time. An advantage over the fastest
  applicable workflow requires that same margin against the faster
  control. Treat regressions and insufficient evidence explicitly.
  Human effort, independent replay, hardware sustained throughput and
  other established research tools require further trials.

### B1a · Prospective correction after the first failed comparison

All three quick profiles passed the execution check. The four-thread
reference comparison stopped after the first two decoder fits. Direct
PyTorch and DVC disagreed from loss four onward. Across three repeated
direct launches, the gradient at update two differed even without DVC.
Five launches pinned to cores 2–5 with MKL_CBWR=AVX2 and MKL_DYNAMIC
and OMP_DYNAMIC disabled also differed. Three direct launches with
one training thread agreed through five updates.

Retain this failure. For a new comparison set one training thread for
all three reference decoder fits. Preserve four-thread evaluation, the
50,563,072-parameter model, all 48 updates, full input and validation
budgets, order, exact tolerances and gates. Also require checkpoint
files to match exactly. Add the corrected reference setting to
examples/byte-decoder/prepare.py, document compatibility in its README
and test declarations in tests/test_tuldok_byte_decoder.py. Existing
generated projects, the quick profile and CUDA settings stay unchanged.
Add the failed comparison and DVC package versions to B1 evidence.
If the corrected comparison fails, keep the result and investigate.

## B2 · Inspect ranked cases directly from a terminal

B1 changed evaluator source to request two, four and eight example
errors. A researcher asking only for a different number of existing
measurements should never need to rebuild that evaluator. The browser
and local Python already use inspect_cases. The CLI offers raw values
but lacks the same ranked view with verified upstream producers.

After B1 timing ends, add `tu cases` through the existing inspection
in tuldok_project/__main__.py. Include the candidate and optional
baseline producers, unavailable cases, ranking direction, exact groups,
page limit and offsets and the optional first prediction trace. Preserve
the public Python operation and scratch, integrity and staleness rules.
Test in tests/test_tuldok_project_case_inspection.py and document in
the agent quickstart and script contract. Include B2 evidence and the
issue entry here. No changes to the B1 timed application during its run.

For each completed B1 study request two, four and eight errors from
the last committed products in separate CLI processes. Require exact
case IDs, values and order against the corresponding evaluator's
ranked report, recorded upstream recipe and dataset runs and zero
additional runs. Compare observed time to the prior three evaluator
iterations for context. A raw direct Python sort is also possible.
This is a within-tool workflow check, not a cross-tool speed claim.

## B1b · Isolate the slow decoder save

In B1a, saving step 24 took 11.088 s for Tuldok and 0.397 s for
direct PyTorch. Isolate publication from model updates and tensor
serialization before considering an optimization. Preserve the three
original fit reports. Add a CPU-only diagnostic in
`scripts/benchmark_checkpoint.py`, a small file test and evidence
checks in tests/test_tuldok_research_benchmark.py. Include the B2
measurements in the evidence checks. No changes to the writer.

Use the exact 606,915,037 bytes already saved by the decoder, without
deserialization. Copy in 1 MiB blocks from one in-memory buffer to
fresh private directories on the same file system. Alternate direct
file writes with fsync and CheckpointWriter, four pairs in total,
reversing order every pair. Require exact output digests and reopen
each managed receipt. Time writes and syncs on both paths. Include
hashing, manifest and directory durability in managed timing. Keep
verification outside timing. Record wall and process time and Linux
CPU and I/O stall deltas for context. Stop on a mismatch or less than
3 GiB free before a pair. Keep only one output at a time.

Record any save over 10 s. A median paired excess above 1 s would
justify investigating publication as a recurring bottleneck. Treat
smaller or isolated spikes as unresolved until a further matched
training comparison. This test cannot overturn the training gate.

### B1 and B1a · Observations on December 27, 2026

Linux Mint 22.2, Core Ultra 9 275HX, local NVMe, checkout based on
`da1b94b2` with the research changes in this plan. CPython 3.12.3,
torch 2.14.0+cpu, NumPy 2.3.5, safetensors 0.8.0 and Pillow 12.3.0.
The [raw comparison](b1-cpu.json) records the harness digest, generated
source fingerprints, disposable repository revisions, settings, stage
counts, every time and all flags. [Fit reports](b1-fit.json) include
checkpoint timings. The workstation was shared. A concurrent Rust
compilation was visible during plume training and evaluation. Results
describe this sequence only.

The [refused run](b1-four-thread.json) has 23 different losses, starting
at update four. Thirty gradient norms differed by up to 0.0472.
All 32 validation losses differed by up to 6.48e-7. Offsets, learning
rates and sample bytes agreed. Five-step direct-only repetitions
diverged in gradients at update two, even with cores 2–5 and AVX2
pinned. Three single-thread probes agreed at every step. This
implicates repeatability within the training process. It does not
establish a specific kernel or a DVC error. The earlier L1 matching
pair remains one observation. Generate new reference projects to use
the corrected single-thread training setting. Preserve recorded
settings when continuing existing runs.

The quick harness exercised a single edit on each study. In the
corrected full comparison all three workflows agreed exactly for
each study on every declared dataset output, model tensor, training
trace, checkpoint file, validation measurement, ranking and comparable
sample or forecast artifact. Timing records were excluded from
equality. Counts were 32, 70 and 72 measurements respectively. Each
workflow executed data once, fit once and evaluate four times per
study. The two automatic systems ran no stages for all 36 unchanged
or note-only requests combined. Direct reruns were specified by hand.

Times below are seconds. The first build includes all three stages
and excludes setup. Setup here is just initialization or binding after
the harness has supplied declarations. Training rates count tokens,
images or windows per second after two warmups, including the save.
RSS covers the trainer process only.

| Study | Workflow | Setup | First build | Rate | Peak MiB | Unchanged | Note | Evaluator edit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | Direct | 0 | 44.90 | 311.6 | 1207 | — | — | 3.186 |
| Decoder | DVC | 0.71 | 48.14 | 306.8 | 1208 | 1.026 | 0.802 | 3.932 |
| Decoder | Tuldok | 0.49 | 68.20 | 218.1 | 1209 | 0.372 | 0.539 | 3.594 |
| Image | Direct | 0 | 16.74 | 7639 | 420 | — | — | 1.751 |
| Image | DVC | 0.70 | 18.05 | 7555 | 383 | 0.793 | 0.793 | 2.627 |
| Image | Tuldok | 0.50 | 17.45 | 7496 | 383 | 0.194 | 0.244 | 2.158 |
| Plume | Direct | 0 | 10.62 | 968.8 | 420 | — | — | 3.361 |
| Plume | DVC | 0.71 | 14.75 | 724.7 | 384 | 0.988 | 1.012 | 3.048 |
| Plume | Tuldok | 0.48 | 11.15 | 962.6 | 385 | 0.222 | 0.243 | 2.666 |

- Medians of three warm requests each. Tuldok's unchanged and note
  medians were 33–78% lower than DVC's. Direct Python had no automatic
  check. The comparison gives no estimate of researcher setup effort.
- The decoder evaluator median was 8.6% lower than DVC's, short of
  the 10% target. The image evaluator cleared that bar against DVC
  by taking 17.8% less time. Direct Python was faster for both.
  The plume evaluator was 12.5% below the faster control's median
  but individual times ranged from 2.06 to 16.02 s across tools.
  Repeat under quieter conditions before attributing a difference.
- All trainers stayed below 4 GiB. Tuldok achieved 70.0%, 98.1%
  and 99.4% of direct throughput. The decoder **failed** the 90%
  requirement. DVC also missed it on plume at 74.8%. The decoder
  save explains 10.69 s of the 16.21 s training gap. Even excluding
  the save from both runs leaves 42.91 vs 37.39 s. The cause remains
  open. Repeat the entire comparison including the save.
- These are CPU baseline observations with one training seed and
  one first build per workflow. They do not establish a sustained
  advantage on the reference GPU or an independent user outcome.

### Repeat the comparison

Use a disposable account directory outside Git on Linux with a short
absolute path, 10 GiB free beyond the environments, Git, PostgreSQL,
uv and a trusted CPU interpreter in `CPU` with the above packages and
[application dependencies](../../../requirements.txt). The standard
library source files must be present. Review the [KMNIST terms](../../../examples/character-flow/ATTRIBUTION.md)
and set `KMNIST` to an absolute archive cache path. From the checkout,
the optional `"$CPU" examples/character-flow/fetch.py "$KMNIST"`
downloads and verifies these files. Installing the isolated DVC
requirements also needs a package source. The comparison runs locally.

```bash
set -e
umask 077
lab="$(mktemp -d)"
uv venv --python /usr/bin/python3 "$lab/dvc"
uv pip install --python "$lab/dvc/bin/python" -r docs/plans/single-computer-ai-research/b1-dvc.txt
"$CPU" scripts/local_postgres.py init --directory "$lab/pg"
eval "$("$CPU" scripts/local_postgres.py env --directory "$lab/pg")"
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$CPU" scripts/benchmark_research.py "$lab/full" --kmnist "$KMNIST" --dvc "$lab/dvc/bin/dvc"
"$CPU" scripts/benchmark_checkpoint.py "$lab/full" > "$lab/checkpoint.json"
```

Use a separate destination and add `--quick` to the research command
to try one edit on smaller projects. The harness keeps its generated
projects, local products, progress files and `report.json`. Stop the
private service after inspecting B2 with
`"$CPU" scripts/local_postgres.py stop --directory "$lab/pg"`.
The throwaway commits identify a trial locally. Repeating the protocol
creates new IDs. DVC is required only for this benchmark.

### B2 · Ranked results on the same products

Run the following after B1 from the same checkout and database session.

```bash
export PYTHONPATH="$PWD"
for study in byte-decoder character-flow plume-world
do
  (
    cd "$lab/full/$study/tuldok"
    export TULDOK_PROJECT_HOME="$PWD/products" TULDOK_SETTINGS="$PWD/settings.local"
    metric="$("$CPU" -c 'import json; print(json.load(open("design.json"))["metric"])')"
    "$CPU" -m tuldok_project runs project --json > "$lab/$study-before.json"
    for k in 2 4 8
    do
      "$CPU" -m tuldok_project cases project validation --subject baseline \
        --metric "$metric" --limit "$k" --json > "$lab/$study-$k.json"
    done
    "$CPU" -m tuldok_project runs project --json > "$lab/$study-after.json"
  )
done
```

The [nine observations](b2-cases.json) used fresh CLI processes and
the harness's environment filtering. For each page take case, metric
and value in order and use the harness's `digest` on that list.
All nine matched their corresponding evaluator ranking, including
ties if present. Each page identified the last evaluation revision
and original data and fit revisions. All six run IDs per project
were unchanged. No additional commands ran in the study. None of
these evaluators supplied an optional prediction trace.

| Primary metric | Cases | Median CLI seconds | Earlier evaluator edit seconds |
| --- | ---: | ---: | ---: |
| Decoder NLL | 32 | 0.828 | 3.594 |
| Image energy | 10 | 0.438 | 2.158 |
| Plume endpoint | 12 | 0.268 | 2.666 |

These are different operations. Use inspection when the measurement
already exists and edit the evaluator when the question requires new
measurements. A direct script could also sort saved scores. The
timings cannot establish an advantage over such a script.

### B1b · Publication results

Every [saved state](b1-checkpoint.json) matched the B1a digest.
The four direct saves took 0.210–0.272 s. Managed publication took
0.380–0.431 s including 0.153–0.176 s hashing the state file. Median
paired overhead was 0.172 s. No save exceeded 10 s or met the
recurring overhead threshold. Keep integrity checks and durability.
This leaves the original delay unresolved. In particular this probe
excluded PyTorch serialization and competing model work.

### B1c · Prespecified repeat after the isolated saves

Repeat the full B1a protocol once after the unrelated compilation
ends. Require Linux CPU and I/O pressure (some, avg10) below 1%
at launch. Capture system-wide cumulative pressure microseconds at
each task announcement and completion to distinguish quieter and
contended periods. Use the unchanged harness and thresholds, no
concurrent tests and the same source files and seeds. The new
CLI operation is registered but unused during the repeat. Require
the full fingerprints and all rankings to match B1a. Keep both
sets of raw observations and gates, even if the repeat fails.
Record the report, pressure and fit summaries here, and check
agreement in tests/test_tuldok_research_benchmark.py.

### B1c · Repeat observations

The [repeat](b1-repeat.json) took 574.3 s. All nine new fits matched
the first corrected comparison exactly, including source fingerprints,
training traces, saved checkpoints, named tensors, panel measurements,
comparable artifacts and all rankings. Every rerun used the same
stage list. The [second fit reports](b1-repeat-fit.json) include
all checkpoint sizes and times.

Start pressure met the launch criterion at 0.11% CPU and 0.17% I/O.
Another compilation began mid-run. The [pressure log](b1-pressure.json)
records the cumulative Linux `some` totals from `/proc/pressure/cpu`
and `/proc/pressure/io` at each flushed task announcement. The
compiling flag indicates a visible rustc or cargo process and was
true in 65 of 92 readings. Differences in totals describe the whole
host across adjacent announcements, including evidence inspection.
They cannot be subtracted from a specific trainer's elapsed time.

| Study | Workflow | First build s | Rate | Save s | Unchanged s | Note s | Evaluator edit s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | Direct | 52.60 | 265.3 | 0.311 | — | — | 3.508 |
| Decoder | DVC | 85.74 | 155.7 | 0.413 | 2.867 | 1.949 | 4.799 |
| Decoder | Tuldok | 122.08 | 130.0 | 0.872 | 0.700 | 1.030 | 8.095 |
| Image | Direct | 18.26 | 6890 | 0.022 | — | — | 2.075 |
| Image | DVC | 17.97 | 7568 | 0.021 | 0.920 | 0.925 | 3.063 |
| Image | Tuldok | 17.87 | 7509 | 0.056 | 0.229 | 0.298 | 2.500 |
| Plume | Direct | 24.12 | 495.7 | 0.008 | — | — | 1.880 |
| Plume | DVC | 39.56 | 235.7 | 0.013 | 1.522 | 1.175 | 3.136 |
| Plume | Tuldok | 14.13 | 739.7 | 0.041 | 0.246 | 0.283 | 2.706 |

Both automatic systems failed the decoder training gate. For direct,
DVC and Tuldok respectively, system-wide CPU stall time during
the first decoder intervals was 0.74, 7.44 and 28.81 s. The managed
checkpoint delay from B1a did not recur. For plume, Tuldok's interval
had the least CPU contention and DVC again missed the throughput gate.
All trainers stayed below the RSS ceiling.

Direct Python won all three evaluator edits in this repeat. Tuldok
retained the margin against DVC for unchanged and note-only checks
in every study. The image and plume evaluator edits also cleared the
margin against DVC. The decoder evaluator was slower than both
controls. No study has demonstrated a consistent evaluator advantage
over the faster control. Repeat the first builds in counterbalanced
order on an idle host with process CPU time and checkpoint phase
timings before making performance changes. Keep the failed gates open.

### B1 and B2 verification

The six modules below passed 64 tests in 191.334 s including all
three managed quick projects against direct PyTorch. The benchmark
module passed again with five additional tests for publication and
the stored experiments, bringing coverage to 69 distinct tests.
Run from the checkout with a disposable database and the CPU
interpreter above. Use a fresh private product directory and settings.

```bash
export PYTHONPATH="$PWD/tests:$PWD" TULDOK_KMNIST_CACHE="$KMNIST"
export TULDOK_PROJECT_HOME="$lab/test-products" TULDOK_SETTINGS="$lab/test-settings.json"
"$CPU" -m unittest -v test_tuldok_research_benchmark test_tuldok_project_case_inspection \
  test_tuldok_project_cli test_tuldok_byte_decoder test_tuldok_character_flow test_tuldok_plume_world
```

Ruff passed for both benchmark scripts, CLI, decoder preparation
and their changed tests. Git whitespace checks passed. The private
database was stopped and the generated comparison directories removed.
No GPU training, device queries or desktop changes were made.

## B3 · Separate decoder throughput from scheduling delays

The B1 reference decoder missed the 90% throughput floor twice
under differing workstation load. Before changing the training path
add scripts/benchmark_decoder.py and scripts/profile_decoder.py, tests
in tests/test_tuldok_decoder_benchmark.py, a link from the decoder
guide and evidence in this directory. Keep the B1 runner, model,
training source, numerical gates and published checkpoint unchanged.
Install the recorded DVC versions offline and use CPU-only PyTorch
with a disposable database. Do not change host scheduling policy.

Run three complete first builds per workflow in rotating order, each
in fresh local storage. Pin only the trainer to allowed performance
core 4. Keep one training thread and four evaluation threads. Preserve
the full 50,563,072 parameter seed-17 CPU profile, 48 updates, save
at 24 and all 32 validation cases. Require the original B1a dataset,
named tensors, trace, checkpoint bytes, scores, sample and ranking on
every trial. Refuse a mismatch. Use B1's command bounds, 4 GiB
trainer RSS ceiling and at least 6 GiB free before starting each
build. Release temporary products after recording each trial.

Measure process CPU and wall time, scheduling wait of the training
thread where available, system CPU and I/O pressure, time in updates,
serialization, fsync and hashing. Keep the original trainer wall time
including the checkpoint for the throughput gate. Require below 1%
ten-second CPU and I/O pressure before each build, waiting at most
180 s per build. Flag any training window with more than 5% CPU or
I/O pressure or main thread scheduling delay. Keep all trials.
Report individual failures and require at least 90% of direct median
training throughput per workflow, exact results and no pressure or
memory flags before accepting this controlled comparison. Do not
generalize to normal scheduling, other machines or GPU performance.

### Repeat B3

Use the B1 Linux environment, private database and DVC setup from
[Repeat the comparison](#repeat-the-comparison). No image data is
needed. The protocol requires the same CPython sources and package
versions as B1a. Choose an allowed performance core on the local
machine. Run the following with the private database still running.

```bash
"$CPU" scripts/benchmark_decoder.py "$lab/decoder" --dvc "$lab/dvc/bin/dvc" --core 4
```

The runner prepares a fresh repository per trial. The same separate
launcher in each repository pins its process before importing torch.
It times all updates after warmup, Fit.write, os.fsync and
hashlib.file_digest. The host window starts immediately before the
first measured update and ends just after the last. The trainer's
own timer also includes boundary logging. The save duration includes
serialization and other checkpoint work. Do not add these phases
again to the trainer's elapsed time.

In `report.json`, window values are seconds. The process counter is
CPU time for the trainer. The runtime and waiting counters are the
Linux scheduler's execution and run-queue times for its calling thread
when available. CPU and I/O pressure measure system-wide stalls
over the same interval. Null scheduling counters are unavailable.
Read the flags and relative rates in the summary. The command keeps
the evidence on a missed performance gate. Each completed trial also
updates `progress.json`. The temporary trial directory is removed
after the checks. Use a disposable database because its local run
records will refer to the removed products.

### B3 observations on December 27, 2026

On the same Linux Mint 22.2 Core Ultra 9 275HX workstation, core
4 advertised a maximum frequency of 5.4 GHz. No host settings were
changed. All nine fresh [trials](b3-decoder.json) executed data,
fit and evaluation once and matched the B1a fingerprints and ranking
exactly. Each ran 48 updates, timed 11,776 tokens after warmup and
saved the same 606,915,037 bytes at update 24. The profiler and
harness digests are recorded alongside the comparison.

| Workflow | Round 1 tokens/s | Round 2 | Round 3 | Median relative to direct | Median first build s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 307.63 | 305.76 | 304.23 | 100% | 45.82 |
| DVC | 310.89 | 294.17 | 245.12 | 96.2% | 50.05 |
| Tuldok | 306.10 | 285.02 | 264.50 | 93.2% | 53.14 |

Each column below gives an independent median in seconds. The first
build above also includes data preparation, interpreter startup,
evaluation and tool-specific work.

| Workflow | Training wall | Process CPU | Scheduler wait | Updates | Entire save | Serialization | Syncs | Digest |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 38.514 | 38.394 | 0.052 | 38.206 | 0.319 | 0.208 | 0.110 | 0 |
| DVC | 40.032 | 39.885 | 0.053 | 39.698 | 0.330 | 0.210 | 0.120 | 0 |
| Tuldok | 41.317 | 41.155 | 0.057 | 40.814 | 0.508 | 0.212 | 0.140 | 0.153 |

The controlled median gate passed. All trainers stayed below 1,212 MiB
peak RSS. Within the measured windows, the maximum CPU pressure was
2.76%, I/O pressure 0.21% and scheduling delay 0.53% of elapsed time.
The third round missed the 90% floor individually for both DVC (80.6%)
and Tuldok (86.9%). In that round Tuldok took 43.98 s in the updates
and direct Python took 38.39 s. The 0.205 s difference in checkpoint
times and 0.174 s difference in scheduling delay cannot explain that
gap. DVC used the bare direct training path yet spent 47.72 s in its
updates. The remaining variance is inside the numerical loop. The
comparison did not measure clock speeds, memory contention or power
limits while training. It cannot identify the cause.

Keep checkpoint integrity checks. No affinity change is made to
ordinary runs. B1a and B1c remain failed observations in regular
shared desktop use. A future attribution study should interleave
instrumented and bare updates at identical model states, with measured
CPU frequency and memory activity if available. No GPU performance
conclusion follows.

## B4 · Find the largest paired regressions

The current case view ranks a subject's own values. A hard example
that improved can hide a serious regression elsewhere in the panel.
Add an explicit CLI ranking by deterioration in tuldok_project/__main__.py
and case_inspection.py. Keep the default ordering and the v1 operation
contract. Verify both producers before displaying a paired ranking.
Match full case and group keys, use the declared direction, sort the
whole panel before paging, and keep missing measurements visible.
Expose the raw signed difference, outcome and both prediction traces.
Refuse absent direction, missing baseline, unavailable evidence and
unrepresentable differences. Keep counts over the union. Use SQL for
the whole panel with bounded retrieval to the application.

Use tests/test_tuldok_project_case_inspection.py for grouped, missing,
tied, large, extreme, higher-is-better and invalid cases. Verify all
three quick CPU studies in tests/test_tuldok_byte_decoder.py,
test_tuldok_character_flow.py and test_tuldok_plume_world.py with
a shared helper in tests/paired_case_check.py. Compare each ranking
against a separate sort of raw measurements on validation and final
panels and require unchanged run IDs. Document in docs/agent-quickstart.md,
docs/contracts/script-v1.md and the decoder README. Keep the timed
application unchanged until B3 ends.

### B4 observations on December 27, 2026

The CLI now sorts paired changes across the full panel with
`--baseline NAME --rank regression`. The unchanged service operation
continues to rank candidate measurements. In a 65-row fixture the
highest loss improved by ten. The largest decline was 64, outside
the first 50 raw loss ranks. The new first page found it and the
second page retained the improvement and the missing control.
Tests also checked sorting in the opposite direction, ties, grouped
IDs, prediction traces on both sides, missing rows on each side,
stale products and a finite pair whose difference overflows. In that
last case the CLI requires rescaling and the original measurements
remain readable.

Three fresh quick CPU projects trained both arms at seeds 17 and 29
and reused the same fits for their final panels. For seed 17, the
new ranking matched an independent Python sort of the CLI's raw
measurements across validation and final evaluation. The checks
covered 64 decoder pairs, 20 image pairs and 24 plume pairs. They
verified the case IDs, full group keys, order, both values, signed
differences, outcome labels and upstream runs. Each of the six
inspections left the set of run IDs unchanged. This is a per-seed
diagnostic. Assess variation across fits separately.

### B3 and B4 verification

On the CPU environment, local archive cache and private PostgreSQL
configuration described for B1 and B2, the three groups below passed
40, 47 and 73 tests respectively. No tests were skipped. The HTTP
checks included the installed v1 research contracts. Ruff passed
for the changed Python files and Git whitespace checks passed.

```bash
"$CPU" -m unittest -v test_tuldok_decoder_benchmark test_tuldok_project_case_inspection \
  test_tuldok_project_assessment.Research.test_open_checked_case_outside_ranked_page_by_both_run_ids \
  test_tuldok_project_assessment.Research.test_passing_case_from_replay_opens_only_the_selected_producer \
  test_tuldok_project_http.Contracts \
  test_tuldok_project_http.Clients.test_inspector_can_follow_a_miss_but_cannot_substitute_a_newer_run \
  test_tuldok_research_benchmark
"$CPU" -m unittest -v test_tuldok_byte_decoder test_tuldok_character_flow \
  test_tuldok_plume_world test_tuldok_project_cli
"$CPU" -m unittest -v test_tuldok_project_results test_tuldok_project_service.Table \
  test_tuldok_project_build_requests.Requesting.test_recovery_of_an_unassessed_scratch_benchmark_needs_approval \
  test_tuldok_project_assessment.Criteria
```

## B18 · Reduce repeated diagnosis latency across three studies

At `df779116`, profile repeated B11 comparisons in the committed
project reader. Scope any optimization to measured redundant work
inside a request. Keep per-request checks of both evaluations, both
fits and shared data, fresh status after edits and damage, exact
rankings and lineage. The case reader owns the affected implementation,
focused tests, benchmark harness and acceptance record. Stop if a
shortcut requires trusting a previous request. No project format or
public API change.

Run the B10 quick validation matrices in disposable storage on CPU.
Use B11's six alternating pairs of fresh processes per project, both
seeds and 12 warm requests per process. Compare the median of warm
process medians with the unmodified checkout on the same projects.
Target at least 10% less warm time on each, with no more than 10%
increase in first access on any. Require identical complete response
digests and run IDs, 5 product checks per comparison, agreement with
the raw case files and rejection of changed selected products. Record
misses and host pressure. These are automated latency measurements.

### B18 results on December 28, 2026

Profiling 20 plume comparisons at `df779116` found 40 calls to locate
the checkout and 40 checks of tracked edits. At `305ef639` the reader
verifies the selected products first, then reads the checkout once for
both revision and dependency checks. The next request starts fresh.
The regression test saw two calls of each kind before the change and
one afterward. Tests cover unrelated commits, edits during verification,
staging, missing history and read failure.

Repeat the B11 setup on Linux with CPython 3.12.3, CUDA hidden and
one thread per math library. Extract both checkouts on the same
filesystem and use the same private database and projects for both.

```bash
git archive df779116 | tar -x -C "$BEFORE"
git archive 305ef639 | tar -x -C "$AFTER"
taskset --cpu-list 8 "$READER" scripts/benchmark_case_scope.py --check-git "$PROJECTS" "$BEFORE" "$AFTER" > "$REPORT"
```

The [six alternating pairs per study](b18-checkout.json) record seconds.
Below are milliseconds per comparison. Initial measures the first
comparison after opening the client. Warm takes the median of six
process medians. CPU pressure on the shared host rose from 0.59%
to 19.86% over the respective ten-second windows at start and end.
I/O pressure fell from 0.29% to 0.04% (Linux PSI some).

| Study | Initial before | Initial after | Warm before | Warm after | Warm reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 86.25 | 89.69 | 40.07 | 29.06 | 27.5% |
| Character flow | 130.20 | 125.19 | 35.09 | 27.43 | 21.8% |
| Plume | 173.64 | 153.06 | 41.95 | 35.06 | 16.4% |

All three passed both timing thresholds. Initial decoder access took
4.0% longer. The 468 timed responses matched their corresponding page
digests across checkouts. All 27 run IDs stayed fixed. Each of 72
additional instrumented reads checked five products. Independent
checks against 108 distinct raw pairs agreed on values, order and
both producing fits and evaluations. In each disposable project,
changing one decimal digit in the seed 17 candidate output returned
zero rows and an integrity warning. Seed 29 still matched and restoring
the original bytes recovered seed 17. This measures a change within
Tuldok. Repeat the external comparisons before drawing conclusions
about relative speed.

## B25 · Restore a complete earlier evaluation locally

From `f1aa8006` own explicit benchmark restoration, measurement
selection, CLI, tests, documentation and timing evidence. B24
located the earlier products without changing what a subsequent
build would use. Add a separate command which rechecks that match
and restores its run selections and exact measurements together.
Keep lookup read-only. Preserve history, protected publications,
non-target results and all Git files. Refuse stale evidence, changed
fits or sources, incomplete panels and loss of manual values.
Test rollback during selection, pinned plan mismatch, repeated use
and subsequent zero-step plans. Exercise real paired JEPA results.

On the three B24 quick CPU projects, use fresh storage and repeat
the one-case to two-case evaluator edit. Undo it and make the earlier
result active. Compare Tuldok with DVC 3.68.0 restoration and a direct
Python control given both saved directories. All three launch a fresh
process and must leave an active one-case result, identical scores,
ranking and samples without running a stage. Start each timed return
at the two-case result. Exclude edits, preparation and resets. Include
result verification. Rotate tool order over six rounds, one thread per
trainer, CPUs 0–7, CUDA hidden. Require at least 10% lower median time
on each project for an advantage over a control. Keep setup, human
effort, full-size training and cross-machine behavior separate.

### B25 results on December 28, 2026

Protocol 63913d3f preceded timing. At 8336fa0a we tried adding an
absolute error output to the calibration study. After reverting the
evaluator in Git, the ordinary plan scheduled the benchmark again.
The lookup checked two plans. We supplied the full matching ID to
`tu restore-evaluation PROJECT test --expect-plan ID`. The response
identified all 12 displaced runs and restored the original six JEPA
and six direct evaluations. The complete 26-product inventory matched
the first export. The 38-run history was unchanged. Both the next plan
and actual build had zero steps to run.

Repeating from the archived Git bundle in another empty database
reproduced the switch and the same model, probe and evaluation bytes.
Among the 26 original products only training logs varied. Removing
`started_at` and per-step `time` left identical metadata and all 8,310
training records. These are repeated fits of the same seeds.

The [54 timed returns](b25-restoration.json) are round, tool and seconds.
All 18 Tuldok returns reselected the original producer. Every tool
recovered identical scores, ranked cases and sample hashes without
running a stage. The following times are medians.

| Quick CPU study | Tuldok ms | DVC ms | Direct ms | Reduction vs DVC |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 352.61 | 983.57 | 7.28 | 64.1% |
| Character flow | 417.10 | 1,023.57 | 7.91 | 59.3% |
| Plume transport | 370.52 | 972.10 | 10.28 | 61.9% |

All three passed the 10% threshold against DVC. None passed against
direct Python, which received the correct path and replaced a symlink.
Tuldok and DVC identified the earlier result automatically. All three
timers include a fresh command and the same file checks. Additional
Tuldok checks of the next plan, selected ID and history and the DVC
lock commits were outside timing. These are local warm-cache returns
on short histories. Other tests ran on separate cores during part of
the comparison. No researcher time, GPU work or new training advantage
was measured.

Use Linux, Core Ultra 9 275HX, Python 3.12.3, PyTorch 2.14.0+cpu,
PostgreSQL 16 in a private database, the original four KMNIST archives
and DVC 3.68.0 in a separate environment. Set `TULDOK_DATABASE_URL`
and choose a fresh output folder outside Git.

```bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
taskset --cpu-list 0-7 python -m scripts.benchmark_evaluation_restore "$output" \
  --dvc "$absolute_dvc" --kmnist "$kmnist_source"
```

The local research library entry `restore-evaluation-2026-12-28`
links the timings and recovery instructions. We extracted its archive
and verified 1,339 files, ten Git bundles and five product inventories.
The adjacent `-replay` directory retains the fresh reproduction and
comparison script. The nine relevant test modules passed 145 tests.
An integration tree with the other pending project changes passed 26
restoration, lookup and sample sensitivity tests.

## B24 · Find an earlier evaluation after restoring its source

On 5a6bff42 a one-case report requested after a two-case report
ran the evaluator again on all three quick CPU studies. Add an
explicit read-only search to `products` for a complete matching
benchmark. Reuse the historical replay checks, require exact current
upstream runs and keep publication, current selections and assessment
unchanged. The project reader owns the CLI, replay, focused tests,
contract, user guide and record here. Limit the search and disclose
its scope. No permission to execute, replace or promote anything.

Check a return to committed evaluator A after B, more recent
incompatible runs, damaged products, working edits, changed upstream
IDs, partial deployments and independent copies. For three quick
CPU studies repeat A to B then restore A. Require the original
evaluation IDs, all ranked cases and sample files, no run changes,
and unchanged B as the current selection. Compare fresh command
through checked result with DVC and the manually kept direct result
in four rotating rounds. Require 10% less median time on each task
for an advantage over that control. Keep human outcomes open.

### B24 results on December 28, 2026

At e5cda19b `tu products PROJECT benchmarks/validation --matching`
found the original one-case evaluation in the second plan checked on
every request. No job ran and the two-case evaluation remained current.
The [36 timings and identities](b24-matching.json) cover four rounds
on each quick CPU project. Read each row as round, tool and seconds.

| Study | Tuldok ms | DVC ms | Direct ms | Reduction vs DVC |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 361.50 | 916.74 | 0.146 | 60.6% |
| Character flow | 378.55 | 933.60 | 0.828 | 59.5% |
| Plume transport | 389.37 | 918.30 | 3.103 | 57.6% |

All three passed the 10% threshold against DVC. All missed it
against manually supplied paths. The operations have different
effects. Tuldok searched committed plans and verified the recorded
inputs, measurements and products without promotion. DVC reproduced
the output in place from cache. We reset its active result to the
two-case version before each return. The Python control read the
known earlier directory in process. No software had to infer the
path in that control. Tuldok and DVC launched a fresh command each
time. All timers included verification of scores, samples and ranking.
The comparison excludes preparing and committing edits, resetting
the DVC workspace between requests, setup, training and human work.
Four rounds rotate order but cannot balance all positions equally
across three tools. Results cover small validation projects and
short histories. The ordinary build still selects current products.

For each study a separate offline check verified the copied one-case
and two-case reports, including original run IDs. The local collection
retains Git bundles and outputs. The CLI, saved product, history and
build command suites passed 71 tests. The trial and matching suites
passed 61. The final historical publication and matching rerun passed
13. Counts overlap. Coverage includes damaged fits, substituted
measurements, dirty code, scratch inputs, partial panels, evaluator
overrides and a new fit with the same settings. Temporary measurements
rolled back after both successful and failed reads.

Use an empty path outside Git, private PostgreSQL 16 and B1's KMNIST
inputs. We used Linux on a Core Ultra 9 275HX, CPython 3.12.3,
PyTorch 2.14.0+cpu, NumPy 2.3.5, Pillow 12.3.0 and safetensors
0.8.0, with DVC 3.68.0 in a separate environment.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
taskset --cpu-list 0-7 "$CPU" -m scripts.benchmark_matching_evaluations "$NEW_DIR" --dvc "$DVC" --kmnist "$KMNIST"
python -m unittest test_tuldok_matching_evaluations test_tuldok_project_historical_publication
```

## B26 · Locate differences between two saved builds

From 4c7bca30 own offline comparison, integrity traversal, CLI,
Python, tests, docs and benchmark evidence. Comparing the two
JEPA replication builds needed custom indexing by reference and
subject. Provide one command that verifies both entire exports,
matches producers, records shared runs separately and identifies
added, removed and changed paths. Include empty directories and
timing files. Keep the report distinct from tensor or scientific
equivalence. Refuse invalid copies and inconsistent run identities.
Bound detail and never present an incomplete scan as a match.

Compare the retained case replay and seed agreement exports for
the three CPU reference projects and both builds of the new plume
JEPA replication. Require identical path decisions and digests
against an independent Python tree walk. Use the same walk with
serial hashlib, eight Python workers and GNU sha256sum as controls.
Measure fresh processes on Linux CPUs 0–7 with CUDA hidden, warm
storage and an initial untimed round, then eight rounds rotating
order. Include reading the two inventories, hashing all output bytes
and returning the differences. Record elapsed time and peak RSS.
Require median elapsed time at least 10% below the fastest control
on each task for a speed advantage. No human time, training or
model equivalence claims. Test tampering, skipped paths, renamed
producers, same IDs, links, non-UTF8 names and unchanged copies.

### B26 results on December 28, 2026

The [offline comparison](../../contracts/project-folder.md#compare-two-saved-builds)
at 693ce87d reproduced every path decision, count and digest on the four
retained pairs. See [measurements](b26-comparison.json) and the
[timing script](../../../scripts/benchmark_product_comparison.py).
Each row below gives median elapsed milliseconds. Timings include
process startup and exclude optional numerical scans.

| CPU project | Products | Paths changed | Serial | Eight workers | GNU | Tuldok |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Plume JEPA | 49 | 48 / 196 | 116.12 | 78.04 | 116.79 | 171.19 |
| Byte decoder | 9 | 24 / 63 | 47.12 | 41.53 | 47.81 | 138.47 |
| Character flow | 9 | 36 / 81 | 73.92 | 56.11 | 75.60 | 149.65 |
| Plume world | 9 | 31 / 268 | 97.99 | 82.34 | 97.78 | 160.34 |

Zero pairs shared run IDs. In the plume JEPA replay only
`training/metrics.jsonl` and `training/training.json` differed across
24 fits. The same seeds, datasets and evaluation files cannot supply
additional independent observations. The other three comparisons
span revisions. Eight flow and three plume SafeTensors files differed
in header serialization. We checked parsed header equality, identical
payload bytes and PyTorch equality independently. The NumPy scans
agreed on all 162 tensors and 1,989,167 values. Byte identity still
fails. No synthesis of training effects follows from these checks.

Sharing hashing workers across groups of eight products brought
JEPA from 216.99 ms in the first development run to 171.19 ms.
**No speed advantage** on any task. Peak RSS reached 47,836 KiB for
Tuldok and 22,684 KiB across the controls. The controls assume matched
valid inventories. Tuldok additionally checks identities, validates
inventory structure, handles one-sided products and returns provenance.
The timing study cannot isolate the price of any one difference.

To repeat on retained copies, set `before` and `after` to each pair
of output directories. Use a fresh results path for each comparison.

```bash
CUDA_VISIBLE_DEVICES='' taskset --cpu-list 0-7 python scripts/benchmark_product_comparison.py \
  "$results" "$before" "$after"
tu compare-products "$before" "$after" --check-weights numpy --limit 10000 --json
```

On Linux Python 3.12.3, 101 tests passed across product comparison,
integrity, product index, saved products, weights and CLI using an
isolated PostgreSQL instance. The private `jepa-replay-audit-2026-12-28`
companion includes raw runs, scans, source and independent checks.
All 570 files verified after extraction. Original projects remain intact.

## B20 · Diagnose case regressions from a saved study

At `3f7797cf` the local Python comparison needs a live project
database. A recipient with the Git history and saved products can
inspect model weights but must write code to rank cases. The case
reader maintainer owns the offline comparison, product selection,
CLI and Python entry points, focused tests, guide, contract and
evidence here. Keep the saved inventory and live operations unchanged.

Use the metric direction, results path and subjects in the benchmark
at the recorded Git revisions. Match project IDs and require identical
benchmark definitions. Check both output trees and capture the actual
values in the same walk. Reject ambiguous identities, damaged evidence,
missing history and uncommitted products. Show the evaluation runs
and limits of provenance. Match the full case and group, distinguish
unavailable and one-sided measurements, keep ties stable, and count
the entire panel before limiting output. Never guess which fit a
historical evaluation used from today's recipe or a matching name.

Use the B10 quick matrices, two seeds per reference study, fresh CPU
storage, private PostgreSQL and CUDA hidden. Require all 108 case
pairs to agree in order, score, difference and evaluation identities
with direct raw files and the live client. After export, move the
copies, disconnect the database and use a fresh Git clone. Check a
same-size edit, a changed metric direction on disk, missing history,
both metric directions, duplicate and incomplete rows. Also examine
the retained image, plume and regression pilots without editing them.
No speed or human usability claim.

### B20 verification

On December 28, 2026 the offline reader at `614986c3` recovered all
108 measured pairs, including both evaluation IDs, from three moved
copies. A fresh Git clone supplied the committed benchmark definitions.
All 114 checks across the case, integrity, saved product,
comparison, CLI, Python and tracking suites passed. Seven focused
tests passed after adding missing examples and a live export, move
and clone check. Ruff passed.

Use the [B10 setup](#b10--recover-the-worst-regressions-from-local-experiment-records)
with the quick profiles, one CPU thread, Python 3.12.3, torch 2.14.0+cpu
and private PostgreSQL 16. For each study use
`scripts.benchmark_local_tracking.snapshot(root)` to read raw scores
and producer IDs. Check them against the live `query('tuldok', ...)`
for both seeds. Run `tu products "$root/project" --save-to "$copy"`,
move the copy and run `git clone --no-local "$root" "$received"`.
Unset `TULDOK_DATABASE_URL`. In Python, make `psycopg.connect` raise
on any use. For each seed's task, pass the second arm as candidate.

```bash
tu compare-saved-cases "$received/project" "$moved" "$benchmark" \
  "$candidate" "$control" "$metric" --json --limit 200
```

Run `PYTHONPATH=.:tests python -m unittest test_tuldok_project_saved_cases`
with the disposable database configured for the initial export.

The CLI and Python reports agreed. Compare each ordered tuple of
case, baseline, candidate and difference with the raw answer and
the two evaluation run IDs with the second element of each producer
pair. The 27 runs covered one dataset, four fits and four evaluations
per study. No database connection was needed for the transferred read.

| Quick validation | Metric | Pairs per seed | Worse at seed 17 | Worse at seed 29 |
| --- | --- | ---: | ---: | ---: |
| Decoder | nll | 32 | 23 | 5 |
| Character flow | energy | 10 | 10 | 6 |
| Plume | endpoint | 12 | 0 | 0 |

An independent check on retained CPU test outputs matched all 556
scores and rankings. Character flow had 9 declines across 20 pairs,
regression 187 across 512 and plume none across 24. These are paired
observations across seeds. They do not represent 556 independent fits.
The saved inventory alone cannot verify upstream training lineage.

## B10 · Recover the worst regressions from local experiment records

The research benchmarking maintainer owns
`scripts/benchmark_local_tracking.py`, its tests, these notes,
the issue ledger and `b10-tracking.json`. Expand beyond execution
benchmarks to the cost and correctness of diagnosis. Keep MLflow
optional and out of application dependencies.

Use fresh quick CPU validation projects for the decoder, character
flow and plume. Each trains two architectures at seeds 17 and 29.
For each seed, ask which cases got worse, in what order, by how
much and from which two fits and evaluation runs. Use every case
of the primary metric. Compare Tuldok's Python client, MLflow
Tracking with local SQLite and artifacts, and a direct Python
reader with an explicit index. Populate all three from the same
measurements. Give the latter two producer IDs at registration.
Require exact agreement with an independent read of the original
products on every row, identity and rank, including ties. Require
zero additional Tuldok runs. Test invalid or incomplete pairs,
unavailable measurements, damaged results and wrong producers.

Freeze sources and results before timing. For each project run all
three readers in three cyclic orders, one new process per reader per
round. Use the same interpreter with CUDA hidden and one math thread.
Time process start through the first answer at seed 17, then six
additional queries alternating seeds, starting at 29. Read through
the API on every request. Record registration separately. Compare
medians across processes after taking each process's median warm
time. Require at least 10% less time than the fastest alternative
on that task for a timing win. Include misses. These observations
measure local program latency, excluding the person's interpretation,
training and project setup. They cannot establish a general ranking.
Bound each reader to 90 seconds and use private storage outside Git.

### Reproduce B10

Use the trusted checkout at `85e0c644`, Python 3.12.3 on Linux,
PostgreSQL 16, private settings and a new product home. Use B1's
CPU environment with PyTorch 2.14.0+cpu, SafeTensors 0.8.0,
Pillow 12.3.0 and NumPy 2.3.5 for preparation and training.
Use the same Python installation in a second venv with the Tuldok
requirements and mlflow-skinny 3.19.0, SQLAlchemy 2.1.10 and
Alembic 1.20.1 for all three readers. Set CPU and READER to the
respective interpreter paths. Use a private empty BASE outside Git.
The download uses the [original publisher archives](../../../examples/character-flow/ATTRIBUTION.md).
Only the benchmark's private SQLite files and local artifacts are
used. No external tracking service is needed.

```bash
export CUDA_VISIBLE_DEVICES="" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
"$CPU" examples/character-flow/fetch.py "$BASE/kmnist"
mkdir "$BASE/projects"
for example in byte-decoder character-flow plume-world; do
  root="$BASE/projects/$example"
  extra=()
  if [ "$example" = character-flow ]; then extra=("$BASE/kmnist"); fi
  "$CPU" "examples/$example/prepare.py" "$root" "${extra[@]}" --profile quick
  git -C "$root" init -q
  git -C "$root" add project design.json code
  git -C "$root" commit -qm "Pin quick study"
  "$CPU" -m tuldok_project connect "$root/project" python "$CPU"
  "$CPU" -m tuldok_project matrix "$root/project" "$root/design.json"
done
```

Review the plans. For each root repeat the matrix command with
`--save REVIEW_ID` using that study's review. Commit the new project
definitions and build only its validation target with
`"$CPU" -m tuldok_project build "$root/project" "benchmarks/$target"`.
Use span-validation, chars-validation and plume-validation respectively.
The plain validation template has no subjects. The first decoder
attempt stopped there before execution. Recreated the project using
the generated target. Each clean study produced nine successful runs.
For the automated setup the equivalent `v1.matrix` preview and save
calls used the preview's review ID.

```bash
"$READER" -m scripts.benchmark_local_tracking "$BASE/observed" --projects "$BASE/projects"
"$CPU" -m unittest test_tuldok_local_tracking test_tuldok_project_case_inspection test_tuldok_research_benchmark
```

### B10 results on December 28, 2026

The [recorded queries](b10-tracking.json) cover 27 processes and
189 answers on the same workstation. The client received the study,
seed, metric and two subject names. The direct reader loaded a local
index and the raw files. MLflow used a fresh local experiment per
project, a tagged run per subject, `search_runs` by seed and
`download_artifacts` for each results.json. Both used the same Python
ranking code and checked file digests. Registration supplied the fit
and evaluation IDs to both. Tuldok used `Project.compare`, which
checks upstream products and supplies lineage. The benchmark does
not measure creating such lineage from a new MLflow training program.

| Study | First Python / MLflow / Tuldok (ms) | Warm Python / MLflow / Tuldok (ms) | Worse cases at seed 17 / 29 |
| --- | ---: | ---: | ---: |
| Decoder | 25.29 / 1,921.20 / 324.87 | 0.087 / 11.86 / 12.42 | 23 / 5 of 32 |
| Character flow | 24.76 / 1,928.94 / 342.36 | 0.100 / 12.12 / 12.43 | 10 / 6 of 10 |
| Plume | 25.10 / 1,934.63 / 346.58 | 0.107 / 11.91 / 13.35 | 0 / 0 of 12 |

All 108 distinct pairs of case measurements matched the raw panels
in value and order. Both run IDs on each side matched. No additional
runs appeared. Neither plume seed had a regression. The highest
ranked change there was still an improvement. These quick CPU fits
test diagnosis and cannot settle the architecture questions.

The first request includes interpreter startup, imports and opening
the client. It excludes shutdown. Later requests reuse that client
and the filesystem cache. MLflow registration took 5.42, 3.66 and
3.69 seconds including database creation and first import on the
decoder. Index writes took less than 0.1 ms each, excluding extraction
of the original records. Tuldok already owned these products.

Tuldok returned the first answer sooner than MLflow on all three
studies. MLflow was 0.31–1.44 ms faster on repeated queries. Neither
beat the pre-indexed file reader. Tuldok missed the timing gate
against the fastest method on every task. The readers do different
amounts of verification. These results cannot predict human effort,
large-panel performance or the cost of a remote tracking server.

After timing, changed one numeric digit without changing file size
in each seed-17 candidate's disposable output and tracked artifact.
The two explicit digest checks rejected the altered files. Tuldok
withheld the complete comparison. Restored the saved bytes and
verified answers and run IDs again. The checks in the MLflow adapter
were added for this experiment.
All 32 tests above passed in 16.890 seconds. Ruff passed.

## B6 · Sustained decoder throughput on the shared GPU

Start `test/decoder-gpu-efficiency` at `d14554ea` from main. Own
`scripts/benchmark_decoder_gpu.py`, `tests/test_tuldok_decoder_gpu_benchmark.py`,
this plan, the issues table and `b6-decoder.json`. Keep the study and
production code unchanged. Can Tuldok sustain at least 90% of the
median direct PyTorch rate under the same monitored limits?

Use the trusted study generator and a fresh directory per command.
Use seed 17, full attention, batch eight, context 512 and BF16 on the
same RTX 5090 Laptop GPU. Run direct, managed, managed, direct in order.
Each trainer runs all 4,096 updates including two warmups and saves
seven times. The control runs train.py with `--bare` under the same
process custodian and hardware monitor. It overwrites and syncs one
checkpoint. Managed training uses the normal committed project build,
atomic checkpoints, integrity checks, logging and work measurement.
Time both from the trainer's own post-warmup clock including saves.
Also record supervised command time, save durations and sampled peak
memory. Flag either pair below 90% and report both orderings. Require
matching settings, sources, training bytes, every trace row, final
tensors and last checkpoint bytes. Treat repetitions as hardware
measurements of a single fit. No claim about end-to-end user time.

Run CPU tests for refused launches, unequal work, timing, changed
results, missing measurements and order before using CUDA. Check
the private database, storage and monitor with CUDA hidden. Require
the shared slot, three idle readings, an 8,192 MiB reserve, 6,144 MiB
job limit, 128 MiB background allowance, 480 s and 3 GB per trainer.
Start each command separately with at least 8 GiB free on the product
volume. Stop on pressure, lost monitoring, kernel or display trouble,
unverified results or command failure. Keep incomplete attempts and
review before continuing.

### B6 reproduction

Use Linux and the [decoder setup](../../../examples/byte-decoder/README.md#prepare-and-review).
Run from a trusted checkout at `d5d4c1b8`. Set `CPU` to a controller
with the project dependencies, nvidia-ml-py, NumPy, SafeTensors and
CPU-only PyTorch. Use a private PostgreSQL database and keep the
usual workstation project home for the outer GPU reservation.
The benchmark creates separate inner project homes under `BASE`.
Set `CUDA` to the absolute path of the trusted study interpreter.
We used CPython 3.12.3, PostgreSQL 16 and the same 24 GiB GPU.
The trainer used PyTorch 2.10.0+cu128, NumPy 1.26.4 and SafeTensors
0.7.0. The controller used PyTorch 2.14.0+cpu.

First set `BASE` to a new private directory outside the repository.
Run each numbered command separately. Review the previous result,
free storage, desktop and kernel status before proceeding. Stop on
any problems. Skip hardware runs on other setups until the bounds
and local GPU slot have been reviewed.

```bash
export CUDA_VISIBLE_DEVICES=0 TULDOK_GPU_RESERVE_MIB=8192
export TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
"$CPU" scripts/benchmark_decoder_gpu.py "$BASE" "$CUDA" 1
"$CPU" scripts/benchmark_decoder_gpu.py "$BASE" "$CUDA" 2
"$CPU" scripts/benchmark_decoder_gpu.py "$BASE" "$CUDA" 3
"$CPU" scripts/benchmark_decoder_gpu.py "$BASE" "$CUDA" 4
```

The first preparation check looked for the expanded matrix recipe
before saving the design. The base `recipes/decoder` has exactly
the same run definition as full seed 17. Use it directly. With
CUDA hidden the connection correctly reported the device unavailable.
The first GPU guard test invocation inherited the desktop allowance,
changing three tests that expected the default policy. With a private
test home and no GPU variables, the 44 benchmark and guard tests
passed in 21.763 s. Run with CUDA hidden and `PYTHONPATH=tests:.`
using `python -m unittest test_tuldok_decoder_gpu_benchmark test_tuldok_project_gpu_guard`.

### B6 results on December 28, 2026

Both pairs cleared 90%. The [four measurements](b6-decoder.json)
give a median of 79,149 tokens/s with Tuldok and 79,706 directly,
a ratio of **99.3%**. Each post-warmup interval covers 16,769,024
tokens. Command time includes trainer startup and final output.
Preparation, project checks and CLI overhead are outside that clock.

| Pair | Engine in execution order | Command s | Timed s | Save s | Tokens/s |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Direct | 209.990 | 206.176 | 2.527 | 81,334 |
| 1 | Tuldok | 216.694 | 212.971 | 7.027 | 78,739 |
| 2 | Tuldok | 214.665 | 210.773 | 4.231 | 79,560 |
| 2 | Direct | 218.730 | 214.774 | 2.747 | 78,078 |

Tuldok reached 96.8% of direct throughput in pair one and 101.9%
in pair two. In both pairs the first engine ran faster. Seven saves
cost more under Tuldok in each comparison. Differences elsewhere in
the loop reversed the overall ordering. These four measurements
support comparable sustained throughput here. They cannot establish
a speed advantage, quantify a specific overhead in isolation or
predict another model's performance.

All four recipes, source trees, packed training files, trace rows,
schedules, final weights and step 3,584 checkpoint contents matched.
A separate read compared each raw trace file, all 132 named tensors
and the 609,280,539-byte checkpoint with the prior uninterrupted
full-attention replay. All agreed. An independent calculation from
elapsed seconds matched both ratios and the ratio of medians within
1e-12. The 1,714 GPU samples showed at least 20,735 MiB free and
peaks of 2,498 MiB for the trainer and 53.05 MiB for background work.
Short peaks could have escaped sampling. No stop or matching kernel
error occurred.

After measurement, two negative controls exposed gaps in the summary
reader. Four equally incomplete identities could agree, as could
managed work labeled with the wrong precision. The tightened checks
reject both. The unchanged raw comparison passed again. An additional
regression check recomputes the published results from the four
records. All 47 benchmark and GPU guard tests passed in 21.486 s.
Ruff passed for both Python files.

## B9 · Measure decoder iteration against direct PyTorch and DVC

The B6 timer excludes project preparation and evaluation. Complete the
three-engine comparison for the decoder with the same tasks as B7.
Owner is the research benchmarking maintainer. Changes stay in
`scripts/benchmark_gpu_iteration.py`, the shared instrumentation in
`scripts/benchmark_research.py`, the decoder's
`verify_iteration.py`, iteration tests, these notes, the issues table
and `b9-decoder.json`. Preserve existing benchmarks and B6 evidence.

On December 28 at 6b25742b, a profiled CPU evaluator edit on the quick
plume project took 4.20 seconds including 3.70 seconds in the launcher
and 0.045 seconds checking the environment. The next unchanged build
took 0.37 seconds. These exploratory cProfile readings include profiling
costs. Do not extrapolate them to GPU-trained products.

Use the 50,759,680 parameter full-attention decoder with seed 17, BF16,
batch 8, context 512, two warmups and 4,094 timed updates. Keep seven
saves, the CPU data packer and held-out validation. Require the B6
training bytes, trace, schedule, named tensors and last checkpoint.
Independently score all 32 cases within 1e-5 and check the generated
32 bytes. Require exact matching observations, samples and rankings
across workflows. A note or unchanged request must execute zero stages.
Each evaluator edit requesting two, four or eight worst cases must
execute only evaluation. Keep manual stage selection explicit.

Run three rounds in cyclic order starting with direct, DVC and Tuldok.
Keep DVC 3.68.0, the same CUDA interpreter and a fresh project each time.
Require at least 90% of direct median sustained throughput including
saves. Report individual misses and first result and warm timings.
For each task require 10% less time than the fastest applicable measured
alternative to claim a timing advantage. Aggregate warm observations
within each project first. Separate setup, commits and verification.
This measures repeated execution on one seed and cannot establish
researcher time saved or a general performance advantage.

First test refusal cases and all workflows on CPU. On the 24 GiB
reference GPU use G14 safeguards, a single shared reservation, one
trial per invocation and the B6 limit of 480 seconds and 3 GB.
Require 8 GiB free storage on the project volume before launch.
Preserve 8 GiB GPU headroom with a 6 GiB job ceiling and 128 MiB for
existing clients. Check kernel messages and idle readings before and
after work. Stop on pressure, new clients, display issues, monitoring
failure, new GPU errors or failed comparisons. Inspect before proceeding.

### B9 preparation

Use the code at `a982a9e7` with Python 3.12.3 and PostgreSQL 16.
The B1 harness prepends a stage announcement to each Python main.
Doing that here would change the compatibility key stored in the
checkpoint because the decoder hashes train.py and corpus.py.
For all three engines, use a separate Python process image for the
announcement and replace it with the original command via `os.execv`.
The timed requests include this work. The evaluator still gets the
same source edits as B7. Before training, check the entire source tree
and recipe against B6, then instrument the disposable study.

With CUDA hidden, Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5,
SafeTensors 0.8.0 and the [B1 pins](b1-dvc.txt), prepare the quick
decoder. Use `instrument(..., preserve_training=True)` and
`Workflow.request` in scripts/benchmark_research.py for first,
unchanged, note and evaluator requests with each engine. Run
`verify_iteration.verify` with updates 16 and context 128 before
and after the warm requests. All three trials preserved the original
training sources, matched all updates, checkpoint bytes, generated
sample, validation scores and rankings. Each evaluator edit ran
only validation. Both automated engines skipped all work on the other
two warm requests. Manual Python used a preselected list of stages.

An initial dry run on the image branch alone lacked the B6 evidence
and tests. Use the merged main tree at `a5f5cb62` and the B9 changes.
The isolated checkout for the trials has byte-identical benchmark,
verification and test files to `a982a9e7`. With the repository and
tests on PYTHONPATH and CUDA hidden, all 72 tests passed under
`python -m unittest test_tuldok_gpu_iteration test_tuldok_research_benchmark test_tuldok_decoder_gpu_benchmark test_tuldok_project_gpu_guard`.
Ruff passed. The first hardware preflight correctly refused a missing
NVML binding before creating a trial. Installed nvidia-ml-py 13.620.70
in the controller only and verified its packages.

### Reproduce the B9 decoder comparison

Use the B7 controller and private PostgreSQL setup with the same
application revision for all trials. Set `CPU` to the controller
interpreter above, `CUDA` to an absolute path to a study interpreter
with application requirements, torch 2.10.0+cu128, NumPy 1.26.4,
SafeTensors 0.7.0 and packaging, and `DVC` to the B1 DVC executable.
Use a private empty directory outside the checkout for `BASE`.
Keep the shared project home for the outer GPU reservation.

On the RTX 5090 Laptop GPU with driver 595.84, the controller used
the following settings. Check the desktop and kernel log first.
Run one number per invocation from 1 through 9 in order. After each
trial review result.json and the kernel log and repeat the idle
check with the GPU hidden before continuing.

```bash
export TULDOK_GPU_RESERVE_MIB=8192 TULDOK_GPU_LIMIT_MIB=6144
export TULDOK_GPU_BACKGROUND_MIB=128 CUDA_VISIBLE_DEVICES=""
"$CPU" -m tuldok_project gpu-status
CUDA_VISIBLE_DEVICES=0 "$CPU" scripts/benchmark_gpu_iteration.py "$BASE" "$CUDA" "$DVC" 1 --decoder
```

Each invocation keeps data packing and evaluation on CPU. The GPU
monitor covers the trainer for direct and Tuldok commands and the
initial pipeline command for DVC. The first result clock includes
packing, training and validation. Workflow setup covers connecting
the interpreter or initializing DVC. Installation, Git edits, extra
inspection and external checks are outside the request clocks.

### B9 results on December 28, 2026

All [nine decoder trials](b9-decoder.json) matched B6, including
the step 3,584 checkpoint. Independently scoring each validation
window at context 512 gave a maximum absolute error of 1.38e-7
or less. Mean validation loss was 1.106658 nats per byte. All
generated 32-byte completions agreed. Across 3,835 samples peak
compute use was 2,498 MiB, peak background use 53.05 MiB and minimum
free memory 20,735.625 MiB. No guard stopped a run. Sampling may
miss short peaks.

| Execution order | Direct tokens/s | DVC tokens/s | Tuldok tokens/s | Tuldok / direct |
| --- | ---: | ---: | ---: | ---: |
| Direct, DVC, Tuldok | 80,800 | 80,544 | 79,806 | 98.8% |
| DVC, Tuldok, direct | 81,038 | 81,260 | 80,494 | 99.3% |
| Tuldok, direct, DVC | 80,218 | 81,483 | 80,864 | 100.8% |
| Median by engine | 80,800 | 81,260 | 80,494 | 99.6% |

All three rounds passed 90%. Each rate covers 16,769,024 tokens
after warmup, including seven checkpoint saves. These timings do
not establish an ordering between the three training rates.

| Median seconds | Direct | DVC | Tuldok |
| --- | ---: | ---: | ---: |
| Setup | None | 0.747 | 1.834 |
| First result | 218.769 | 219.655 | 221.689 |
| Saves within training | 2.528 | 2.538 | 3.867 |
| Unchanged | Manual | 0.862 | 0.542 |
| Note only | Manual | 0.864 | 0.562 |
| Evaluator only | 8.105 | 9.065 | 8.824 |

Both automated workflows reused all products on unchanged and
note requests. All 27 evaluator edits launched only evaluation.
Tuldok saved 0.320 seconds (37.2%) on unchanged requests and
0.302 seconds (35.0%) on note edits against DVC. Both cleared
the 10% task threshold. First results took 1.3% longer and evaluator
edits took 8.9% longer than direct Python. The latter remains the
fastest option here when the researcher knows what to rerun.

After the series, a separate reader checked all 36,864 training
rows for order and recomputed the trace digests. It compared every
retained validation panel against the first direct run and sorted
each by decreasing loss and then case name. All 18 panels matched
the sample, 32 scores and expected ranked subset. Tuldok retained
four panels per trial, direct and DVC one each at the output paths.
The heaviest loss was 1.646589 on `unittest/__init__.py@2712`.
Nine timings of the same seed do not increase the scientific sample
size. Human diagnosis and recovery time remain separate measurements.
Rerunning the four B9 preparation test modules with the published
result added passed all 73 tests in 22.353 seconds, including summary
recalculation. Ruff passed on the four Python files.

## B5 Inspect paired regressions in the workspace

Branch `feat/workspace-case-regressions` starts from `7a2eec50`.
The CLI ranks a complete panel by paired change. The workspace and
Python comparison only offer candidate ordering. Reuse B4's checked
query via a versioned operation in tuldok_project/operations.py,
the Python project client and the workspace adapter and case panel.
Own their tests, case browser acceptance, contract and ledger.

Require identical CLI, Python and browser results for the largest
decline even when hidden on page two by raw value. Preserve missing
pairs, metric direction, group selection and both producers. Reset
selection and paging when switching order or control. Keep the v1
digest and explicit checked-run semantics unchanged. Verify legacy
refusal, HTTP contracts, keyboard access and a fresh CPU project with
private Git and PostgreSQL in headless Chromium at 390 and 1440 px.
Require no new builds or horizontal page overflow from the controls.

### B5 verification

Before `88b4bd7f`, the Python call failed argument validation and the
server offered no version 2 contract. Version 1 still has its original
digest. The version 2 call keeps the same authority, read effects and
response envelope. A ranked request with an exact producer selection
is invalid. The adapter refuses an explicit ranking on a legacy server.

The [browser test](../../../tests/case_inspection.cjs) uses the same
65-case panel as the Python and CLI comparison. The largest candidate
error, item-00, improved by 10. Item-64 had the lowest candidate error
and was absent from the initial 50 rows. From page two, keyboard
selection of **Worst change first** returned to page one and selected
item-64 with a change of +64. The panel reported 63 declines, one
improvement and one unpaired case. The last page showed the missing
control with its reason. Returning to score order and dropping the
control each reset the page and selection. Run records were unchanged.

Verified on Linux with Python 3.12.3, PostgreSQL 16.15, Node 24.12.0
and headless Chromium 161.0.8219.4 with GPU acceleration disabled.
Checked the controls at 1440×900 and 390×900. No horizontal page
overflow, console errors or failed requests occurred. Run from the
repository with a private database and settings, a scratch project
home, Git identity, `PYTHONPATH=tests:.` and CUDA hidden.

```bash
python -m unittest -v test_tuldok_project_http test_tuldok_project_service \
  test_tuldok_project_case_inspection test_tuldok_project_assessment
python -m unittest -v acceptance_case_inspection test_tuldok_project_case_inspection
node tests/test_project_author.cjs
node tests/test_workspace_approval_summary.cjs
```

The service group passed 131 tests. The second group passed 18,
including five browser journeys. Both Node scripts passed. A temporary
merge of the working changes with `f697ef35`, `9c2547db` and `aa5be96c`
passed both Node scripts and 24 HTTP contract, case and browser tests.
This was a local compatibility check. The PRs remain separate.

The agent API and project v1 suites passed all 30 tests. The reference
suites passed 30 tests in 281.359 s with torch 2.14.0+cpu, NumPy
2.3.5, SafeTensors 0.8.0 and the four verified KMNIST archives.

```bash
python -m unittest -v test_agent_api test_tuldok_project_v1
TULDOK_KMNIST_CACHE="$KMNIST" python -m unittest -v test_tuldok_byte_decoder \
  test_tuldok_character_flow test_tuldok_plume_world
```

The [shared check](../../../tests/paired_case_check.py) verified
validation and final rankings for seed 17 against a separate sort of
raw observations. Both decoder configurations contributed 64 comparisons
each, the character generator 20 and the world model 24. Across these
172 paired rows in eight panels, Python and the CLI agreed on ordering,
measurements, signed changes, outcomes and both histories. Inspection
added no runs. Panels reuse cases across configurations. These are
workflow checks on quick CPU fits. Measuring time to diagnose failures
with independent researchers remains open.

## B15 · Trace a matrix regression to both producers

The workspace shows the worst cases and the ordered seed differences.
Following one case into the evaluator still requires reconstructing the
two subjects and finding the full measurement key. Make it possible to
choose a seed and inspect both recorded runs from the report.

* The matrix reader owns bounded group identifiers for the existing
  regression examples. Keep rankings, case means, scientific units,
  preview digests, selection checks and operation contracts intact.
* The workspace matrix and case views own the controls. Use the existing
  exact case reader with both full evaluation run IDs. Preserve the panel,
  distinguish group scores from means and never substitute a newer run.
  Keep assessment behavior unchanged.
* Verify with managed validation and test panels in private PostgreSQL,
  Python, browser and JS checks. Require exact paired results including
  repeated groups, changed seed choices, stale controls, keyboard access
  and narrow layouts. Check no builds or writes occur during inspection.
  Record scope, limits and the change in manual selection steps.

### B15 image study gate

Repeat the character-flow CPU pilot in new persistent storage. Keep
the original additive control, gate candidate, two seeds, 1,600 updates
per fit and frozen finalist. Compare against the direct seed-17 fit and
I1 numerical evidence. For each displayed regression in both panels,
check every seed and group using the exact case reader against the two
raw result files. Require matching values, producer IDs and count of runs
before and after. Keep the project, generated samples, checkpoints and
data attribution locally. No GPU or new dependencies. Stop on a data
checksum mismatch, direct disagreement, run failure or less than 3 GiB
available. This is an automated inspection exercise, not a user study.

### B15 verification

On December 28, 2026, the [I1 CPU pilot](i1-pilot.json) ran again
with the same design and packages, using the implementation at
`1713c5d3`. The retained Git project at `54df8912` used new run IDs.
The additive seed-17 model matched direct PyTorch. The four training
identities, validation and test scores, generated grids and paired
comparison PNG matched the earlier record. The frozen gate finalist
used all four existing fits. Run the [character-flow pilot](../../../examples/character-flow/README.md)
through the final evaluation, then run the following with the checkout
and tests directory on PYTHONPATH in the isolated CPU environment.

```bash
python tests/check_character_regressions.py "$root"
python -m unittest test_tuldok_project_{matrix,uncertainty,case_inspection,results,assessment,service,http}
python tests/browser_project_matrix.py
python -m unittest acceptance_case_inspection
node tests/test_workspace_approval_summary.cjs
```

The [independent check](../../../tests/check_character_regressions.py)
ranked all ten classes directly from each split's result files.
Gating increased energy distance on eight validation classes and
four test classes. The report shows up to five per panel. All
[18 inspections](b15-image-pairs.json) matched the scores and both
producer IDs. The 13 run records were unchanged. A second read after
database restart matched byte for byte.

The mean test change was −0.000213. Test class 2 regressed by
0.000313 on average, with +0.000833 at seed 17 and −0.000206 at seed
29. The two fits disagree even on the overall direction. This result
does not establish an architecture advantage.

All 241 Python tests passed in 220.395 s. Identical evaluator outputs
from newer producers could not satisfy either old run ID. Headless
Chromium passed the matrix journey at 1440 and 390 pixels, including
keyboard activation, separate group scores and a late reply after
changing seed. Five case journeys and the Node assessment checks passed.
The browser fixture provided scalar prediction traces. The image study
provides separate sample grids. From an open report, one button checks
the default pair. Changing both seed and group adds two selections.
The previous report required finding both subjects and the case outside
the report. These are automated interaction checks. User effort remains
open for the candidate walkthrough.

## B21 · Cut repeated decoder startup costs in installed environments

At 8cae42a5 a fresh uv environment with no bytecode took 4.82 s from
Python entry through the first resumed CPU update. The retained
environment took 2.67 s. Import and construction accounted for the
difference. Those installations differed in other ways. Test this
separately with identical packages and a new environment for each mode.

The environment maintainer owns set-up in environments.py and the CLI,
its tests, scripts/benchmark_decoder_startup.py, the project contract
and research quickstart, this entry, issues.md and b21-startup.json.
Offer explicit package compilation during installation. Leave existing
environments, project code, source verification and default commands
alone. Check dry run, actual command, failure cleanup and offline use.

Use the private R12 50.56M CPU decoder checkpoint, one math thread,
CPUs 4 and 6 and CUDA hidden. Compare ordinary and compiled Tuldok
environments and direct PyTorch in the same compiled environment.
Use the same interpreter version, pinned packages and state bytes.
Rotate through all six launch orders in fresh processes. Include
interpreter startup, imports, model construction, verified restore and
one update. Check offsets, learning rate, gradient norm and loss exactly
on both repeated updates and the first new one. Record memory, CPU and
I/O pressure, setup cost and cache bytes. Require 3 GiB free before
each launch and a 600 s process limit.

Target at least 15% less median time to the first resumed update than
ordinary setup, less than 256 MiB of package bytecode and at most
10% extra time versus the matched direct control. Require a separate
10% saving against direct to claim an advantage. Keep setup and
repeated starts separate. Exclude project review, queueing, staging
and human time. Report misses and costs.

Before closing B21, check both interpreters through real builds as
well. Use scripts/check_study_startup.py with the three quick CPU
projects. Rotate direct PyTorch with compiled packages and the two
Tuldok settings through the three order positions. Check a first
build, a note and one evaluator change in fresh Git projects. Require
exact data, updates, weights, results and ranking matches, zero work
for notes and evaluation alone for the source edit. Keep the single
observations in b21-workflows.json as a functional check. They cannot
estimate the distribution of end-to-end latency.

### B21 results on December 28, 2026

`tu set-up --compile-bytecode` passes the option to uv during installation.
Ordinary setup keeps its original command. The [18 fresh starts](b21-startup.json)
used two installations with uv 0.9.17, CPython 3.12.9, PyTorch 2.14.0+cpu
and identical package lists. The application used CPython 3.12.3.
Both previews matched the actual commands. On Linux with an Intel Core
Ultra 9 275HX, the 10-second pressure readings before launches ranged
from 0 to 1.65% CPU and 0 to 0.44% I/O.

| Median seconds over six starts | Startup and imports | Construct trainer | Restore | Through step 25 | Through step 27 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary Tuldok | 1.326 | 2.018 | 0.444 | 4.676 | 6.334 |
| Compiled packages, Tuldok | 0.532 | 0.715 | 0.449 | 2.598 | 4.310 |
| Compiled packages, direct PyTorch | 0.529 | 0.714 | 0.451 | 2.616 | 4.357 |

The last two columns include all preceding phases and the corresponding
updates. Each column has its own median. Each process loaded the same
606,915,037-byte state with the B12 checks, after disturbing the CPU RNG.
All launches reproduced updates 25–27 exactly, including the two repeated
batches. The managed reader used the original identity. The direct reader
used the B12 inventory and digest. The staging and manifest preparation
preceded timing. Peak trainer RSS was at most 1,229 MiB.

The 44.4% reduction versus ordinary setup cleared 15%. The 0.7%
difference versus compiled PyTorch met the overhead limit and missed
the separate advantage target. Most savings occurred during imports
and model and optimizer construction. The restore itself did not get
faster. Setup took 0.945 s and 6.556 s respectively, once each with
cached packages. Package bytecode occupied 14,833 and 130,071,758 bytes.
At these medians the extra cost equalled 2.7 launches. No study sources
gained bytecode. Existing interpreters may already have caches.

The [nine quick projects](b21-workflows.json) then used these
interpreters through `connect` and the B1 build commands. Each row
below has one first build and one evaluator edit per configuration.
Each cell gives first build / evaluator edit in seconds. Connection,
edits, commits and independent result checks were outside timing.

| Project | Ordinary | Compiled | Compiled direct Python |
| --- | ---: | ---: | ---: |
| Decoder | 7.970 / 3.771 | 3.940 / 1.889 | 5.300 / 1.489 |
| Character flow | 8.231 / 4.103 | 4.192 / 1.921 | 3.155 / 1.462 |
| Plume | 8.226 / 5.708 | 6.513 / 3.530 | 3.567 / 1.742 |

All three settings matched on data, training traces, checkpoint bytes,
weights, validation panels and ranked cases. The panels contained 32,
70 and 72 measurements respectively. No note edit launched a stage.
Increasing the ranking from one case to two launched only evaluation.
Direct Python selected that stage manually and finished sooner each
time. The single runs include scheduling variation on a shared host.

Use disposable PostgreSQL, the CPU research interpreter, a trusted
offline uv cache containing the pinned packages and a fresh directory
outside Git. Supply a trusted `benchmark_recovery` output directory
with the verified reference checkpoint and direct control. The B21
run used the retained CPU replay from R12. For a new control use the
same B19 sources as the checked-out project. The decoder workflow
uses the installed interpreter for both corpus collection and packing.
Allow 6 GiB free initially in addition to the saved replay and cache.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests"
taskset -c 4,6 python -m scripts.benchmark_decoder_startup "$BASE/startup" "$RECOVERY" "$(uv cache dir)"
taskset -c 4,6 python -m scripts.check_study_startup "$BASE/check" "$BASE/startup" "$KMNIST"
python -m unittest -q test_tuldok_project_environments test_tuldok_project_cli \
  test_tuldok_decoder_benchmark test_tuldok_restarts
```

## B22 · Run independent CPU benchmark subjects together

At 01eba146 a fresh CLI plume evaluator change spent 1.47 of
1.95 profiled seconds waiting on one supervised command. Each
additional subject launches another command serially. Extend local
committed CLI builds with explicit CPU evaluation concurrency.
Own the build dispatcher, CLI, contract, integration tests and
timing harness. Default to one. Bound concurrent work, keep each
custodian and product independent, serialize project access and
leave training, GPU and delegated execution unchanged. Verify stop
signals, failure, stale inputs, selective reuse and output identities.

Use new clones of the three quick CPU validation studies, two arms
and two seeds each. At every edit change only evaluator code and
force all four evaluations. Compare fresh CLI serial and two-job
execution against a direct Python two-job control on the same
models and panels. Rotate order over three rounds, cap each request
at 180 s and use a common CPU affinity with CUDA hidden. Require
identical observations, retained fits and dataset, exact executed
subject sets and at least 15% lower median time with two jobs
versus serial on each project. Require 10% less than direct for a
competitive timing win. Disclose resource and scheduling tradeoffs.

### B22 results on December 28, 2026

[All 27 observations](b22-jobs.json) cover 108 evaluations.
Each cell gives the median elapsed seconds over three requests.

| Quick validation study | Serial | Two jobs | Time saved vs serial | Direct Python, two jobs |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 5.700 | 3.556 | 37.6% | 3.041 |
| Character flow | 6.699 | 4.148 | 38.1% | 3.540 |
| Plume world | 7.433 | 4.320 | 41.9% | 3.490 |

All three passed the 15% reduction target. Two-job Tuldok still
took 16.9%, 17.2% and 23.8% longer than the concurrent direct
control. All missed the competitive target. Direct Python started
with the right inputs already identified. Tuldok launched a fresh
CLI, checked the plan, supervised each process and published the
outputs. Timing excludes editing, committing, initial training,
checking results and operator time. These short trials do not
establish a researcher time advantage. Concurrency multiplies
resident model copies and can oversubscribe math threads. We did
not measure aggregate peak memory. Keep one job as the default.

We asked each evaluator to report its worst one, two and three
cases in successive rounds, rotating the three commands each
round. A distinct source comment forced fresh work. For every
Tuldok request all four evaluations ran with new IDs and the
same five upstream IDs. Ordered values (696 per three studies),
sample bytes, images, trajectories and spatial arrays matched.
We checked the requested ranks separately and excluded timing
and generation timestamps. After the timing run we adjusted
failure handling and foreground validation. A separate four-job
run on 1b4481c9 returned the correct four worst cases and matched
the same values and artifacts for all twelve subjects. The local
collection retains the Git bundles, outputs and timing records.
All 269 focused CPU evaluation, build, launcher, plan and CLI
tests passed.

To repeat, start from 01eba146 with the B22 implementation
(committed as 1b4481c9) and the
[timing script](../../../scripts/benchmark_evaluation_jobs.py).
Use trusted B10 quick validation clones with the committed
project, code and design. Save each with
`git -C "$root" bundle create "$root/study.bundle" --all` under
the corresponding study name in a common directory. Use fresh
private PostgreSQL 16 storage, Tuldok home and settings. On
Linux Mint with a Core Ultra 9 275HX we used CPython 3.12.3,
PyTorch 2.14.0+cpu, NumPy 2.3.5, Pillow 12.3.0 and safetensors
0.8.0. From the repository root, choose a new destination
outside any Git checkout.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
taskset --cpu-list 0-7 "$CPU" scripts/benchmark_evaluation_jobs.py "$BUNDLES" "$NEW_DIRECTORY"
```

## B17 · Reduce fresh CLI overhead on evaluator edits

B7–B9 include a fresh command for each edit. A quick CPU plume
diagnostic on December 28 at `7c3bcce8` on a busy host timed a direct
edit at 1.89 s and a managed one at 3.80 s. A repeat on logical CPU 4
under lower pressure took 1.87 s managed, 0.32 s unchanged and 0.34 s
for a note. One profiled edit spent 0.157 s compiling Python sources.
Focus on CLI startup. Keep the model process, environment, verification,
publication, training code and project semantics unchanged.

The research installer owns optional bytecode in the private profile.
Keep existing installs usable. Never write caches in the checkout or
study, follow caller import paths or use stale Tuldok source even on
same-size edits within a timestamp. Test a missing cache, source edits,
isolated entry, offline install, restart, recovery of saved work and
installation failure. Document lifetime, cost and limitations.

Compare fresh baseline and candidate profiles with the same offline
wheels, application source except for launcher changes, separate
PostgreSQL, matched CPU-only Python and fixed affinity. Use the B1
quick plume control and two new projects per profile. Alternate order
for six paired unchanged, note and evaluator requests. Time the complete
command, excluding commits and result verification. Require no commands
on unchanged and note builds, evaluation alone for the two, four and
eight worst cases, and direct PyTorch agreement on all observations,
rankings, fields, fit tensors, updates and data. Report individual times,
medians, CPU pressure, cache size and installation overhead. Target at
least 10% median improvement on both no-work tasks, 5% on evaluator
edits and less than 32 MiB of private cache. Keep misses. No claim of
faster training or advantage over direct manual stage selection.

Write set covers the research installer and launcher, profile tests,
iteration harness, research quickstart, these notes, issues and B17
evidence. Leave unrelated user profiles and running services alone.

### B17 measurement conditions

The first profile series began under heavy load, reaching over 40%
CPU pressure. Both CLI processes and all workload children used CPU 4,
but the baseline database started before affinity was fixed. Preserve
this exploratory run separately. For the controlled run, start both
fresh installations, including both databases, on CPU 4. Use the same
wheel directory, fresh application archives and one math thread.
Measure a pair of complete installations including private database
initialization. Use the first comparison run after ten-second CPU and
I/O pressure fall below 1% on this shared host. Preserve subsequent
pressure changes during the session. Keep all six pairs whatever the
outcome and report any limit missed. Avoid tuning on the outcome.

### B17 results on December 28, 2026

The [measurements](b17-profile.json) use the quick plume study. This
tests the cost of repeating commands on an existing project. The CPU
launcher and torch interpreter are separate. Each CLI invocation opens
its own database connection and exits. A direct call names the needed
stage manually. Use the saved case query from B2 when only the number
of ranked cases matters. The actual edits in this test change the
evaluator source, so Tuldok must rerun evaluation.

The old profile recompiles checkout modules on each invocation when
no valid bytecode is present. A trial that redirected only Tuldok's
cache took 0.327 s for `home` versus 0.321 s before. The standard
library then incurred its own cold import cost. At `df15645f` a new
installation primes the fresh CLI, build and database imports in an
isolated interpreter and recompiles the resulting private entries with
checked source hashes. The launcher retains `-I -B`. Missing entries
and checkout changes use ordinary source loading without repopulating
the private directory. This leaves code in the study and its selected
interpreter alone.

The exploratory profile series had 4.49–43.99% host CPU pressure
at the starts of requests. Median unchanged requests took 810 → 464 ms,
notes 690 → 503 ms and evaluator edits 3.867 → 4.672 s. All six no-work
pairs improved for both types. Five of the six evaluator pairs improved
but one took 79% longer. The ratio of evaluator medians missed the
target. These results remain separate from the controlled run.

Both controlled installs used logical CPU 4 on the Core Ultra 9 275HX
with Linux, CPython 3.12.3, PostgreSQL 16 and PyTorch 2.14.0+cpu.
One installation per revision including service startup took 7.12 s
before and 9.82 s after. The new profile stored 6,593,863 bytecode
bytes. Pressure at the start of the comparison was 0.21% CPU and
0.24% I/O. CPU pressure at request starts ranged from 0.06% to 33.37%.
Matching affinity did not keep the machine idle.

| Fresh CLI build | Before median | After median | Reduction | Faster pairs |
| --- | ---: | ---: | ---: | ---: |
| Unchanged | 0.851 s | 0.568 s | 33.3% | 6/6 |
| Note only | 0.920 s | 0.697 s | 24.2% | 5/6 |
| Edited evaluator | 5.121 s | 4.887 s | 4.6% | 5/6 |

The first two tasks cleared their targets. The third missed 5%.
Manual direct evaluation took 3.361 s in the median of three edits.
It has no automatic dependency check. The comparison does not establish
an evaluator speed advantage, GPU savings or researcher time saved.
Both sessions exactly matched the direct control's dataset, training
trace, checkpoint, named tensors, 72 scores, rankings and 48 field
arrays on every request. The note and unchanged requests ran zero
commands. All evaluator edits ran only evaluation. No trained study
was modified. The installer changes apply to new profiles.

All 66 tests below passed in 42.623 s. Checks include an edit preserving
size and timestamp, a missing cache, failure during preparation, offline
installation, service restart, replay, extra stages and reordered pairs.
Ruff and the Git whitespace check passed.

Use CPython 3.12.3 with a disposable home, local PostgreSQL 16,
the B1 CPU interpreter (CPU), an empty BASE outside Git and the A2
wheel directory. Extract git archives of `7c3bcce8` and `df15645f`
under BASE as control and candidate. Run from the checkout containing
the harness. Keep the private socket paths short. Wait for the B17
pressure condition before each installation and before the comparison.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
time taskset -c 4 python3 -I -B "$BASE/control/scripts/install_research.py" --directory "$BASE/old" --wheels "$WHEELS"
time taskset -c 4 python3 -I -B "$BASE/candidate/scripts/install_research.py" --directory "$BASE/new" --wheels "$WHEELS"
taskset -c 4 "$CPU" -m scripts.benchmark_profile_iteration "$BASE/result" "$BASE/old" "$BASE/new"
"$BASE/old/bin/tu" profile stop
"$BASE/new/bin/tu" profile stop
PYTHONPATH="$PWD:$PWD/tests" TULDOK_TEST_WHEELS="$WHEELS" "$CPU" -m unittest \
  test_tuldok_research_profile test_tuldok_research_benchmark test_tuldok_project_environments
```

## B27 · Do not suggest a verified handoff for exploratory reuse

From 09df5c67 own post-build guidance, planner advice and CLI tests.
A JEPA follow-up adopted the original calibration data and frozen
models. The successful build unconditionally suggested a handoff.
Following that advice required a recovery build including training.
Reproduce with an adopted fixture and the actual retained project.
Direct researchers to a private export and a recovery preview instead.
Keep handoff eligibility and recovery execution unchanged. Test
new and already current benchmarks, scratch reuse and actual recovery.
Require no changes to selected products from following read-only advice.

### B27 verification

At 09df5c67 a committed benchmark using adopted inputs or a
scratch dataset printed the handoff suggestion even though a
recovery plan required more work. Both fixture tests failed on
that suggestion. At 8447e16f the CLI instead prints the command
to save all current products privately and the recovery preview
for the requested benchmarks. The plan also detects retained
scratch subjects of partially rebuilt benchmarks. Replaced inputs
do not count as reuse. The handoff refusal keeps the same eligibility
check and now names the preview command.

On the full [signed-gradient follow-up](https://github.com/MrScripty/Tuldok/pull/409)
the ordinary repeat plan had zero steps. Recovery required **27 steps**,
including every one of the 24 trained recipes. The preview and private
export did not change the selected products. The second export passed
verification with the same 50 inventory rows and content digests.
We did not run those expensive recovery steps. On the small adopted
fixture the recovery ran and the handoff succeeded.

The three suites for planning, adoption and replay passed 83 tests
on isolated PostgreSQL 16 and Linux CPU. After clarifying the refusal,
four focused CLI cases passed again. The combined pending branches
also passed all three new cases and reproduced both JEPA plans.
The guidance concerns the reviewed plan as a whole. A separate
selection may have different evidence eligibility. It remains the
handoff command's job to verify the chosen targets and current files.

## B23 · Recover an earlier evaluator after a research detour

At 5a6bff42 the iteration comparisons cover edits in one direction.
What happens when the researcher wants the earlier result back?
The comparison owns scripts/benchmark_evaluator_reverts.py, focused
tests, the evidence here and the study guide. Keep the tools optional.

Use B1's three CPU projects, including the 50.56M reference decoder
and the image and plume pilots, seed 17, one trainer thread, the same
input bytes and fresh Git projects. Compare Tuldok, DVC 3.68.0,
Snakemake 9.27.2 and a direct Python control. Use each tool's normal
local storage. The direct control can keep its first result and manually
select it again. Show its cost separately from automatic selection.
Hide CUDA and use the same eight logical CPUs. Allow 600 seconds per
command. Require 16 GiB free at startup, stop scheduling below 3 GiB
and flag trainer RSS over 4 GiB or sustained rate below 90% of direct.
Run quick profiles separately to verify the harness.

First build data, train, save a checkpoint and report the single
worst validation case. In four rounds commit a change to report
two, four, eight and six cases respectively. After each change
commit the original evaluator bytes and request the one-case result
again. Rotate the four tools to occupy every position once per task
and study. Require exactly one data build and fit, a new evaluation
on each novel edit and zero additional upstream work after restoration.
Count evaluation reruns on restoration as avoidable work. Require
the exact cases in order, all measurements, sample artifacts, model
tensors, training traces, checkpoint bytes and data to agree. Check
the original upstream identities after edits. Retain the projects.

Report setup separately, then measure from a fresh command through
locating the output and checking its scores, generated artifacts and
ranking. Record command time separately. Exclude shared preparation,
Git edits, lock commits and the audit of producers and fit bytes.
Use the four round medians. A competitive automatic win requires
at least 10% less time than the faster of both other automatic tools
with no extra executions relative to it. Compare against the manual
control separately at the same threshold. Keep all failures visible.
These are automated workflow measurements on one machine.

### B23 results on December 28, 2026

At bd374705 all 36 quick requests passed before the 108 larger
requests. [Full measurements](b23-reverts.json) include preparation,
setup, first result, command and answer times, trainer performance
and fingerprints. Each cell gives median seconds through checking the
answer on a new edit and then on returning to the original evaluator.

| CPU study | Direct Python | DVC | Snakemake | Tuldok |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 5.016 / 0.00036 | 6.699 / 1.555 | 7.021 / 6.749 | 6.634 / 7.735 |
| Character flow | 2.011 / 0.00095 | 3.113 / 1.058 | 3.525 / 3.180 | 2.955 / 2.828 |
| Plume | 1.530 / 0.00316 | 2.445 / 0.924 | 2.517 / 2.566 | 2.180 / 2.188 |

Every workflow trained once per study. Tuldok beat the faster
automatic control on a new edit by 1.0%, 5.1% and 10.8% respectively.
Only plume cleared 10%. Tuldok and Snakemake ran all 12 returning
evaluations again. DVC ran zero and won every automatic return.
The direct control had the right directory supplied in advance.
Its return times cover only selecting that directory and verifying
the answer. No Tuldok task cleared the manual comparison threshold.

Setup includes a project copy, Git and initial connections. Commands
ran serially. Snakemake used directory outputs, four available cores
and the greedy scheduler. DVC used local repro with its run cache.
Both used the same shell commands. Tuldok used a running local database
and a separate products query inside the answer timer. Direct Python
used the trainer's bare option and kept the first output beside the
edited report. We checked stage markers or committed run IDs, upstream
paths, file identities, sizes and nanosecond modification times.
Every panel agreed with the raw ranking. Scores, sample files, data,
training traces, named tensors and checkpoint bytes matched across
all four tools. Compared with the earlier B1 evidence, only the
checkpoint hashes differed on all three projects. Cross-version
checkpoint identity remains unverified.

Tuldok sustained 96.6%, 132.5% and 92.5% of direct throughput.
All trainers stayed below 1.19 GiB peak RSS. Image training missed
90% for DVC (87.2%) and Snakemake (88.3%). One fit per engine,
fluctuating host load and overlapping development checks on separate
cores preclude a general training speed conclusion. Elapsed times
exclude operator effort and tool installation.

Repeat on Linux with a fresh private PostgreSQL 16 database, an empty
parent outside Git, the B1 KMNIST inputs and separate installations
of DVC and Snakemake. Use CPython 3.12.3, PyTorch 2.14.0+cpu,
NumPy 2.3.5, safetensors 0.8.0 and Pillow 12.3.0. The host was a
Core Ultra 9 275HX. Use absolute executable paths.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
args=(--kmnist "$KMNIST" --dvc "$DVC" --snakemake "$SNAKEMAKE")
taskset --cpu-list 0-7 "$CPU" -m scripts.benchmark_evaluator_reverts "$BASE/quick" "${args[@]}" --quick
taskset --cpu-list 0-7 "$CPU" -m scripts.benchmark_evaluator_reverts "$BASE/full" "${args[@]}"
python -m unittest -q test_tuldok_evaluator_reverts test_tuldok_research_benchmark
```

All 19 focused tests passed. The next question is whether an earlier
verified result can be found without running the evaluator or
promoting a different result to current.

## B11 · Inspect only the requested benchmark subjects

Profiling ten repeated Python comparisons of one plume pair found
90 product checks. Each request needs only one dataset, two recipes
and two evaluations, but verifies four of each model and evaluation.
The case inspection maintainer owns tuldok_project/builds.py and
case_inspection.py, tests/test_tuldok_project_case_inspection.py,
scripts/benchmark_case_scope.py for independent paired replay,
this ledger, the issues table and `b11-inspection.json`. Start at
`9d46e2e7`. Keep general project status, plans and evidence checks
complete. Only case inspection may narrow the subject set. Preserve
the original definitions, activity checks, exact producer IDs and
all verification of selected and shared inputs.

Require no product walks for unrelated subjects during inspection.
Verify that a damaged unrelated fit is detected by full status and
on selection. Reject damaged shared inputs and either side of a pair.
Check ordinary single-subject reads, controls without recipes, ranks,
stale products, service and CLI behavior. No schema changes.

Use the existing three disposable CPU quick projects with seeds 17
and 29. Alternate old then new and new then old in six rounds per
project. Give each version a new Python process per round. After
opening the client, time one initial read and twelve warm comparisons
alternating seeds, starting at 29. Verify exact responses across
versions and unchanged run IDs. Count product checks separately.
Target five checks instead of nine per pair, at least 10% less
median warm time across the per-process medians on each study, and
no more than a 10% increase on initial reads. Report all misses.
Keep these paired observations separate from other reader comparisons.

### B11 results on December 28, 2026

The new tests first reproduced checks of unrequested subjects.
At `b1c1bad3`, case inspection narrows the traversal and skips sibling
evaluation rows. Full status still detects damage to the skipped fit.
Requesting that fit as either subject or baseline fails, as does
changing an input shared with a constant control. This change skips
product verification work. The database can still return sibling rows.

Use fresh quick CPU matrices with seeds 17 and 29 for byte-decoder,
character-flow and plume-world. Build the generated validation targets
only, leaving nine runs per project. Keep the same project paths,
settings and private PostgreSQL database for both checkouts. This run
used CPython 3.12.3 on Linux with one thread per math library and
CUDA hidden. From the newer tree with a compatible application
interpreter and an empty directory for the original code, run

```bash
git archive 9d46e2e7 | tar -x -C "$BEFORE"
"$READER" scripts/benchmark_case_scope.py "$PROJECTS" "$BEFORE" "$PWD" > "$REPORT"
```

Each worker checked its run inventory using a separate client first.
Initial measures the first comparison in a newly opened client.
It excludes interpreter startup, imports and connection setup. Warm
is the median of six process medians. Times below are milliseconds
per comparison. The [measurements](b11-inspection.json) use seconds.

| Project | Initial before | Initial after | Warm before | Warm after | Warm reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 46.38 | 39.63 | 11.31 | 10.01 | 11.5% |
| Character flow | 66.66 | 53.61 | 11.79 | 11.00 | 6.7% |
| Plume | 63.71 | 57.89 | 13.00 | 10.18 | 21.7% |

The initial version missed the warm target on images. One of 319
regression tests caught that the pinned case path bypassed the
shared status function. At `d31d1e9d` the case reader supplies its
subjects to that function directly. The original test passed unchanged.
Repeated the complete paired protocol on the same three projects.

| Project | Initial before | Initial after | Warm before | Warm after | Warm reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 44.78 | 42.12 | 12.20 | 10.13 | 17.0% |
| Character flow | 64.23 | 57.66 | 12.00 | 10.13 | 15.6% |
| Plume | 64.44 | 56.54 | 12.93 | 10.31 | 20.2% |

Each series preserved complete response digests and producer IDs
over 468 timed reads and 72 untimed checks. Every measured pair
required five product checks instead of nine. The final series cleared
both timing targets. The initial miss shows that the 10% margin for
images is sensitive to the run. The two versions skip the same work.
Do not credit the change in calling convention for the timing shift.
These observations concern this machine and these small projects.
They do not measure user effort or establish a speed ranking against
other readers.

Verified again with CUDA hidden, private PostgreSQL and the CPU
interpreter using `python -m unittest -q` for the following
`test_tuldok_project_` modules. All 319 cases passed across
case_inspection, case_notes, builds, builds_commands, assessment,
benchmark_evidence, results, service and http. Five additional
`acceptance_case_inspection` tests passed in headless Chromium
with GPU disabled. Ruff and Git whitespace checks passed.

## R4 · Verify interrupted continuations and record recovery cost

R3 rechecks the staged input only on successful exit. Attempt to
publish a later checkpoint from a continued trainer, change its staged
state and exit both successfully and unsuccessfully. A matching
continuation.json alone must never authorize a descendant of that
damaged attempt. Keep the original checkpoint usable, the child's
actual exit state and the command failure explanation. Preserve
normal cancellation and crash recovery when the staged data is intact.

Write set: tuldok_project/builds.py, continuation.py and __main__.py,
static/project-workspace/screens.js and tabs.js, tests/test_tuldok_project_continuation.py,
test_project_author.cjs and browser_project_workspace_training.cjs,
docs/contracts/project-folder.md, examples/continuation/README.md and
the plan and issue log. Use a nullable run report to retain the result
of verification and the trainer's confirmation, staging and postcheck
wall time and optional trainer restore time. Report the distance from
the selected checkpoint to the last complete parent metric step when
available. Treat sparse logs as observations only. Never use timing or
log evidence to authorize a restart. Preserve the original selection
object, published operations and ordinary run shapes.

Require the existing numerical trajectory checks, explicit older-step
selection, refusals of damaged state, interrupted continuation after
owner exit, and handling for historical attempts without recorded
verification. Keep payload reads outside the project lock. Verify
the CLI and service on disposable PostgreSQL, and the run drawer in
headless Chromium with GPU disabled. No changes to user sessions.

### R4 results

On the working tree based on `da1b94b2`, a test trainer changed one byte
of its staged state after reading it, confirmed restoration and saved step 6.
The CLI build path already refused publication on exit 0, but planning a
descendant incorrectly succeeded for both exit 0 and exit 9. The new
regression failed twice before the fix with `ProjectError not raised`.

The builder now checks the staged copy on command return, before taking
the project lock. It records the verification result with the terminal
state and preserves the original error or cancellation. Rewriting the
confirmation cannot turn a recorded failure into a verified source.
For a lost builder, a retained copy can supply the missing evidence.
Planning reads only its metadata. A changed payload fails at staging.
Old interrupted continuations missing both pieces of evidence require
an earlier verified attempt. Ordinary first attempts remain eligible.

On a disposable PostgreSQL cluster with CPU-only torch, 38 tests passed
across `test_tuldok_project_continuation`, `test_tuldok_checkpoint_training`
and `test_tuldok_checkpoints`. These include process exit before finalization,
corruption after review, missing state, incomplete metrics and a real
PyTorch replay from 8 after logging 10. Both original failure paths now
refuse descendants. `node --test tests/test_project_author.cjs` passed
17 tests. `tests/browser_project_workspace_training.cjs` passed in
headless Chromium with GPU acceleration disabled, including opening
the exact parent from the child at 1440 and 390 CSS pixels.

An additional 126 tests passed across project builds, build commands,
completion, training, schema matching, HTTP Contracts and service
Reads.test_shapes in 90.816 s. Ruff and `git diff --check` passed.

### R4a · Cancel and continue the reference CPU decoder

Add scripts/benchmark_recovery.py, tests in tests/test_tuldok_decoder_benchmark.py,
a reproduction command in examples/byte-decoder/README.md and r4-recovery.json
alongside this plan. Reuse B1's single-thread, seed 17 reference and fresh
disposable repositories. Check the uninterrupted direct run against B1.
Request cancellation after seeing update 26. Inspect the terminal attempt,
save a review for step 24, continue through 48 and evaluate. Require the
same checkpoint bytes, every trace row including overlap, all named tensor
contents, validation values, ranking and artifacts. Require one data run
and no remaining rebuilds. Record actual progress, stage timings and wall
times for this observation only. Refuse GPU builds of torch and less than
6 GiB initial free space. Keep disposable products outside the repository.

### R4a results

On the same Core Ultra 9 275HX host with CPU-only PyTorch 2.14.0,
CPython 3.12.3 and an isolated local database, ran
`python scripts/benchmark_recovery.py NEW_DIRECTORY` outside Git.
[The report](r4-recovery.json) includes both disposable revisions, the
script and B1 hashes, the selected attempt and the new run. The control
matched B1. The managed build finished 26 updates before cancellation.
The child restored 24 and trained through 48. Both passes over 25 and
26 and every other trace row matched the direct run. This repeated
512 tokens of completed work. Partial work on the next update is unknown.

The 606,915,037-byte save matched the direct checkpoint byte for byte.
An additional `torch.equal` check passed for all 132 named tensors
(50,563,072 parameters), and byte comparisons passed for results.json,
sample.json and worst.json including all 32 validation scores. Only
one data build ran. The final plan had three built products, zero
blocked steps and zero builds. Seven decoder benchmark tests passed,
including deliberate divergence in each pass through the overlap.

| Observation | Seconds |
| --- | ---: |
| Cancel request through build exit | 0.418 |
| Save review | 0.317 |
| Continued build including 24 updates | 33.347 |
| Evaluation | 5.696 |

Within the continued build, staging took 1.028 s, the trainer reported
0.741 s restoring and verification took 0.271 s. These timings are from
one cancellation on a shared host. They exclude human review and do
not establish a speed advantage or predict GPU recovery.

## B12 · Compare recovery in a fresh trainer

At `4908b956` R4a compared a resumed Tuldok decoder to uninterrupted
PyTorch. It did not measure alternative ways to resume that same
training state. The recovery maintainer owns scripts/benchmark_restarts.py,
tests/test_tuldok_restarts.py, this ledger, issues.md and
`b12-restarts.json`. Keep Accelerate optional and isolated from the
application. Compare the trainer checkpoint layer. Exclude project
planning, cancellation, database, evidence review and user time.

Run the example trainers with one CPU thread, CUDA hidden, seed 17
and unchanged reference or pilot settings. Start with quick rehearsals.
Use 48 decoder updates with the 50.56M model, 1,600 character-flow
updates and 1,200 transport updates. Save at the configured midpoint,
execute two more updates and exit. Start a new interpreter, restore,
redo those updates and finish. Use one uninterrupted control per
study. Rotate three engines through all three order positions.

Compare direct PyTorch, [Accelerate state checkpoints](https://huggingface.co/docs/accelerate/usage_guides/checkpoint)
and the native Tuldok checkpoint writer and trainer restore. Give
both controls an explicit file inventory, digests, durable writes,
atomic publication and step and compatibility checks. Exercise
same-size damage on disposable state. Refuse it before deserialization.
Measure save, validated restore and new process launch through first
resumed update. Compare medians to the fastest control for each
measure. Require a 10% saving for an advantage. Report misses.

Require exact step, batch, learning rate, loss and gradient traces
including both repeated rows, plus exact final weights, optimizer,
scheduler, RNG, stream and EMA state where applicable. Require no
silently skipped restores. Enforce a 600-second limit per process
and at least 3 GiB free before each launch. Record peak RSS, file
sizes, versions and source and result identities. Distinguish these
same-host repetitions from independent research observations.

### B12 results on December 28, 2026

At `10de7552` all [27 restarts](b12-restarts.json) on Linux matched
the uninterrupted controls, including the two repeated updates and
final state. Both RNG streams where present were disturbed before
restore. The three uninterrupted traces and settings matched B1.
All 27 copies with one flipped byte failed the integrity check. This
measures the controls with the added integrity and publication code.
Accelerate also registered the trainer cursor, draws and EMA where
needed. Use only trusted local state.

| Study | Engine | Save ms | Restore ms | Launch through first resumed update s |
| --- | --- | ---: | ---: | ---: |
| Decoder | PyTorch | 494.29 | 434.59 | 4.682 |
| Decoder | Accelerate | 490.48 | 350.68 | 4.643 |
| Decoder | Tuldok | 476.20 | 434.38 | 4.549 |
| Character flow | PyTorch | 55.40 | 21.17 | 3.294 |
| Character flow | Accelerate | 69.56 | 22.37 | 3.426 |
| Character flow | Tuldok | 44.93 | 21.58 | 3.259 |
| Plume | PyTorch | 26.04 | 2.89 | 3.326 |
| Plume | Accelerate | 51.42 | 3.99 | 3.417 |
| Plume | Tuldok | 36.03 | 2.27 | 3.253 |

Each cell is the median of three rounds. Only image saves (18.9%
less time) and plume restores (21.5% less, about 0.62 ms) cleared
the 10% advantage gate against the faster control. Decoder restores
took 23.9% longer than Accelerate and plume saves took 38.4% longer
than PyTorch. Launch includes imports, construction, reading the data,
verified restore and one update. Tuldok's median improved on the faster
control by just 1.1–2.2% here. No project passed the launch gate.
This study measures no human time and excludes project orchestration.
It cannot establish a general recovery advantage.

Across engines the largest saves were 606,915,301, 22,446,557 and
65,712 bytes respectively. Peak process RSS was below 1,246 MiB.
To repeat, use CPython 3.12.3 with the application requirements,
torch 2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0, Pillow 12.3.0
and Accelerate 1.16.0 in a private environment. Set BASE to an
empty directory outside Git. Review the KMNIST terms before fetching.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python examples/character-flow/fetch.py "$BASE/kmnist"
python -m scripts.benchmark_restarts "$BASE/quick" "$BASE/kmnist" --quick
python -m scripts.benchmark_restarts "$BASE/reference" "$BASE/kmnist"
python -m unittest -q test_tuldok_restarts test_tuldok_research_benchmark
```

The nine rehearsal restarts and 17 tests passed. Running the additional
decoder benchmark suite exposed a separate source identity failure on
the unchanged base checkout after the work budget update. B12 checks
the B1 traces directly and does not replace those pinned checkpoints.

## B19 · Shorten the pause while saving a large checkpoint

At `df2b1a70`, B1b recorded 153–176 ms hashing a decoder save after
sync. B12 found no 10% decoder save advantage over either framework.
Test overlapping sync and hashing after flushing the trainer's bytes.
Keep synchronous publication, existing receipts, full verification,
arbitrary stream writes, retention, directory syncs and failure behavior.
The checkpoint maintainer owns tuldok_log/checkpoints.py, focused tests,
scripts/benchmark_publication.py, the folder contract, this ledger,
issues.md and b19-publication.json. Independent branch off main.

Use trusted CPU decoder step 24 and character-flow step 800 saves.
In six pairs per size, alternate order between the existing and new
writer. Use fresh processes, the same CPU PyTorch, one math thread,
CUDA hidden and one disposable directory per publication on local
ext4. Verify and load the source before timing. Include torch.save,
state sync, hashing, manifest and directory syncs in the wall and
process CPU time. Reopen each save, compare all loaded state and
require identical new bytes across revisions. Record each timing,
peak RSS and CPU placement. Require at least 3 GiB free per launch,
one copy at a time and a 90 second limit per process.

Target at least 10% lower median decoder save latency with at most
15% extra process CPU time. Keep the small save serial and flag
median regressions greater than 10% and 5 ms. Exercise both orders
of completion, thread unavailability, same-size edits, sync and
read failure, retention and a fresh reader. Keep resume time,
training throughput and GPU observations separate.

### B19 source qualification

The first recovery attempt refused the new source fingerprint before
training. The CPU harness includes the checkpoint writer in each study's
source tree. Extend B19 to repeat the eight L2 comparisons, bind the new
record in scripts/benchmark_decoder.py and verify it alongside all older
records in tests/test_tuldok_decoder_benchmark.py. Require all four
standard and all four recomputed fits to match the respective B16
fingerprints including checkpoint bytes. Keep b19-decoder.json and the
fresh interrupted 48-update comparison in b19-recovery.json. Verify
the recovery trace, repeated updates, evaluation and reuse exactly as
for B16. Use these runs for correctness, separate from publication timing.

### B19 results on December 28, 2026

The [24 publications](b19-publication.json) used Python 3.12.3, CPU
PyTorch 2.14.0, Linux ext4 and an Intel Core Ultra 9 275HX. The writer
used all 24 logical CPUs as its allowed set. It adds at most one helper
for a state of at least 64 MiB with two or more available CPUs. Times
include PyTorch serialization through return from CheckpointWriter.save.
The table gives medians over six fresh processes per cell.

| State | Bytes | Wall before → after | Process CPU before → after |
| --- | ---: | ---: | ---: |
| Decoder at update 24 | 606,915,037 | 573.68 → 463.21 ms | 472.32 → 492.62 ms |
| Image at update 800 | 22,439,947 | 44.36 → 42.62 ms | 17.24 → 16.80 ms |

Decoder median wall time fell 19.26% with 4.30% more process CPU.
All six pairs improved, by 2.5–30.9%. The median of the paired
reductions was 17.6%. Host CPU pressure averaged over the preceding
ten seconds fell from 2.74% to 0.09% during the decoder series.
Timing varied substantially even with alternating order. The smaller
save remained serial. Its 1.74 ms change does not establish a speedup.
These measurements concern a pause on one local drive. They cannot
establish faster recovery, GPU throughput or an advantage over another
framework.

Independent reads confirmed that torch.save produced identical bytes
across writers in every trial. Reloaded tensors (including strides),
container types, optimizer state and scalar values matched the input.
The decoder also reproduced the source file digest. Reserializing the
image state changed the source digest on both writers. The original
files remained read-only inputs.

During the separate source qualification, the benchmark controller
exited with status 143 while the fourth fit was running. The child
continued to 48 updates. In its disposable project at `138ef29a`,
`tu runs project --json` showed two successes and `tu plan project
benchmarks/validation --json` requested only the evaluation. Building
that target reused dataset `02bd7afa` and recipe `004ef5bc`. Evaluation
`a1617665` cited both IDs. The dataset, trace, checkpoint, weights,
32 case scores, worst case and validation artifacts matched the
recomputed control using B1's fit and validation checks. The next plan
requested no work. This was loss of a caller during an active build.
It gives no evidence about losing the trainer itself.

The interrupted controller could not record the fourth build time or
its prelaunch readings. Exclude this extra fit from the eight L2
measurements. A local continuation script checked the three rows in
progress.json against the B16 fingerprints, case ranking, order and
host checks, verified the runner, package and source identities and
continued from the fourth fit with the same `profile_fit` and L2
summary functions. The command below reproduces the uninterrupted
eight-fit protocol. No extra fit counts as an independent seed.

At `1962da08` all [eight decoder fits](b19-decoder.json) matched
the corresponding B16 fingerprints, including both checkpoint variants
and the 32 validation scores. When the sixth launch exceeded the
180-second CPU pressure wait, the first five measurements were preserved
and verified again. The remaining three used the same prelaunch gate.
These fits pin one CPU, so they exercise serial publication.

The [two-CPU recovery check](b19-recovery.json) exercised the large
save path on CPUs 4 and 6. Cancellation after update 26 took 0.597 s
to exit. Selecting update 24 required a 606,915,037-byte checkpoint.
Staging took 0.504 s, verification 0.255 s and trainer restore 0.511 s.
The two repeated updates and full 48-update trace matched the direct
fit exactly, as did the final tensors, case scores and generated
artifacts. The next plan requested zero builds. This single observation
does not change the B12 recovery timing result.

The 145 distinct passing tests covered checkpoints, training,
continuation, matrices, decoder CPU and GPU benchmark records, research
benchmarks and restarts. This includes both R8 disk-pressure tests run
separately on a private 8 MiB volume. No GPU training ran for B19.

To repeat, use the B12 CPU environment. BEFORE is a trusted checkout
of `df2b1a70`. DECODER and IMAGE are trusted CPU output directories
containing checkpoints-v1 with the indicated steps. Choose a private
BASE outside Git on the target filesystem. Only the decoder qualification
and recovery commands require the disposable PostgreSQL service.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tests" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir "$BASE/scratch"
python -IB scripts/benchmark_publication.py "$BEFORE" "$DECODER" "$IMAGE" "$BASE/scratch" > "$BASE/saves.json"
taskset -c 4,6 python -m scripts.benchmark_decoder_recompute "$BASE/recompute" --core 4
taskset -c 4,6 python -m scripts.benchmark_recovery "$BASE/recovery"
python -m unittest test_tuldok_checkpoints test_tuldok_checkpoint_training test_tuldok_project_continuation \
  test_tuldok_project_matrix test_tuldok_decoder_benchmark test_tuldok_decoder_gpu_benchmark \
  test_tuldok_research_benchmark test_tuldok_restarts
```

## B16 · Reduce the cost of preparing a checkpoint for continuation

B12 measures trainer startup. A managed continuation additionally pins,
verifies, copies and independently verifies the selected payload before
launch. Measure this step separately. The trainer must still receive a
private verified copy. Keep full integrity checks at restore and after
the command. Keep the same checkpoint and public API formats.

* Retain a new CPU reference decoder interruption and its uninterrupted
  direct control. Require all 48 updates, final tensors, checkpoint,
  validation cases and rankings to agree with the established reference.
  Use the G23a source checks at `a8fb7433` for the baseline. Use the
  retained image pilot's midpoint as the smaller case.
* Benchmark the previous and proposed stage operations on the exact
  same payloads. Use six alternating pairs per size with warm sources,
  identical CPU affinity, isolated fresh destinations, no GPU and 3 GiB
  minimum free space. Record wall time, process CPU, peak memory and
  file identities. Verify both copies independently outside timing.
  Target a 10% median wall reduction on the decoder, at most 5% slower
  on images, at most 15% extra median CPU and 64 MiB worker peak RSS.
  Preserve negative results. Exclude claims about end-to-end speed.
* The checkpoint library owns pinning, byte checks and staging. Test
  corruption of either file, replacement, partial writes, disk failure,
  retention, lock release and unchanged managed continuation. Keep the
  decoder source checks current with actual benchmark evidence. The
  runner, targeted tests, contract and evidence live with this slice.

### B16 results on December 28, 2026

The [24 timed copies](b16-staging.json) met all four targets on this
machine. Preparing the decoder checkpoint saved 87 ms in the median at
a cost of 42 ms of additional process CPU. This measures only the
verified private copy on a warm local filesystem. Training, command
startup, restore and final verification are outside the timed region.
The B12 launch finding still stands.

| Selected checkpoint | Bytes | Median wall before → after | Median CPU before → after | Peak worker RSS |
| --- | ---: | ---: | ---: | ---: |
| Decoder update 24 | 606,915,037 | 421.89 → 335.10 ms | 421.31 → 462.95 ms | 24,188 KiB |
| Image update 800 | 22,439,947 | 17.13 → 17.05 ms | 17.12 → 17.05 ms | 23,660 KiB |

The comparison uses a new R4a interruption at `a8fb7433` and a retained
I1 image fit. Each pair alternates which implementation goes first.
Fresh workers share affinity to logical CPUs 4 and 6. Each pre-reads
the source and checks the two payloads and receipt again outside timing.
The earlier development run before serial fallback handling for missing
affinity information gave decoder and image wall ratios of 0.787 and
0.993. The table uses the final implementation at `2842ae91`.

The new [eight decoder fits](b16-decoder.json) pin the current CPU path
through the runner introduced in `af1d57b5`. They cover ordinary and
recomputed training in both PyTorch and Tuldok. All match the G23a
mode-specific checkpoints, traces, final tensors, 32 validation scores
and case rankings. The third pair's direct recomputation recorded 3.76 s
of CPU pressure over 60.45 s, above the 5% threshold. Use these fits for equivalence only. The timing table
above was collected separately before these fits.

The [managed recovery](b16-recovery.json) resumed at update 24 after
cancellation at update 26. Both repeated updates and the 48-update
trajectory matched the uninterrupted control. Validation required
zero further builds. The 85 checkpoint, continuation and matrix tests
passed, including the two private volume tests run separately using
the 8 MiB fixture documented under R8. All 39 decoder and research benchmark tests passed.

To repeat, use the B12 CPU packages, a disposable local PostgreSQL
cluster and an empty BASE outside Git. BEFORE is a trusted checkout of
`a8fb7433`. DECODER and IMAGE are the parent output directories that
contain `checkpoints-v1` for the two steps above. New run IDs can change
receipt identities. Keep each pair on identical source files. Do not
run other measurements during the copy comparison.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tests" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir "$BASE/scratch"
taskset -c 4,6 python scripts/benchmark_staging.py "$BEFORE" "$DECODER" "$IMAGE" "$BASE/scratch" > "$BASE/staging.json"
python -m scripts.benchmark_decoder_recompute "$BASE/recompute" --core 4
taskset -c 4,6 python -m scripts.benchmark_recovery "$BASE/recovery"
python -m unittest test_tuldok_checkpoints test_tuldok_checkpoint_training test_tuldok_project_continuation \
  test_tuldok_project_matrix test_tuldok_decoder_benchmark test_tuldok_research_benchmark \
  test_tuldok_decoder_gpu_benchmark
```

## R5 · Choose a checkpoint in the workspace

Interrupted recipe runs should offer explicit review of a run-bound
manifest in Train, including an older save. Show exact identity, step,
size, verification limits and which command must support restoration.
Keep the selection on reload, during review and deferred approval. Do
not offer scratch mode, automatic selection, silent retries or a fresh
fit when a continuation was intended. Prevent approval of a continuation
from summaries that omit its selection. Keep the existing CLI, Python,
service operations and normal request listing shapes.

Write set includes static/project-workspace/{training,tabs,actions,adapter}.js,
tuldok_project/build_requests.py, tests/test_tuldok_project_continuation.py,
tests/test_workspace_approval_summary.cjs, tests/browser_project_workspace_training.cjs,
the project contract, continuation example and this plan and issue log.
Use disposable project fixtures, CPU stand-ins, headless Chromium with
GPU acceleration disabled and both desktop and mobile widths. Require
explicit review with no build before approval, rejection of unsafe
numeric steps, request coverage and a verified child. Run regression
checks for ordinary plan and approval paths.

### R5 results

Before the change, `build_requests` omitted the checkpoint choice.
The service regression raised `KeyError` and the renderer test found
Approve and Decline on a summary that hid the selection. Listings now
return the choice only for continuations. The summary routes these
requests to Train. The run drawer reuses the training inventory and
opens the existing plan for an explicit choice. The same selection is
required on the returned plan and on submission. Stale plans can be
reviewed again with the original choice. Unsafe step numbers, malformed
links, legacy operations, scratch plans and a substituted choice
cannot submit a continuation from this path.

Verified on 2026-12-27 in the working tree based on `da1b94b2`, with
the same disposable database setup as R4. The first browser check
assumed an empty request list. The earlier live training fixture had
already completed one request. The check now requires that exact
request alone before submission. The initial renderer fixture also
used the separate committed rebuild flag, which is incompatible with
continuation. Covered that refusal and the valid choice independently.

- `node tests/browser_project_workspace_training.cjs` passed in
  headless Chromium with GPU acceleration disabled. At 390 pixels the
  picker opened empty. The test chose 4 with 5 available, reloaded,
  deferred, checked the exact pending choice and original run count,
  then approved. The CPU trainer restored 4. Both 390 and 1440 pixel
  views showed the correct receipt and opened the exact parent.
  No failed requests or script errors occurred.
- `node tests/test_workspace_approval_summary.cjs` passed, including
  read-only inspection, cancelled request review, changed selections
  and refusal before contacting an older plan or build operation.
  Node's test runner passed 36 tests across test_project_author.cjs,
  test_workspace_reads.cjs and test_workspace_project_startup.cjs.
- With `PYTHONPATH=tests:.`, `python -m unittest -v` passed 86 tests in
  94.274 s across test_tuldok_project_build_requests,
  test_tuldok_project_continuation, test_tuldok_project_http.Contracts,
  test_tuldok_project_service.Reads.test_shapes and test_tuldok_decoder_benchmark.
  R4 through R5 covered 221 distinct Python tests. Ruff, JavaScript
  syntax checks and `git diff --check` passed.

The browser test uses a committed stand-in to test interaction and
approval. The full decoder comparison ran through the CLI. Neither
exercise establishes an independent researcher's recovery time.

## M4 · Checkpoint diagnostics and measured probe overhead

The byte decoder records a trace and a checkpoint, but there is no
verified way to inspect the model's internal state on the same update
or trace validation regressions to a matched pair of saves. Add bounded,
opt-in PyTorch probes in tuldok_log/probes.py, a CPU study reader in
examples/byte-decoder/diagnose.py, tests in tests/test_tuldok_probes.py
and tests/test_tuldok_byte_decoder.py, example instructions, contract
guidance and m4-*.json here. Preserve the trainer, existing studies and
checkpoint compatibility. Keep tensor loading inside the trusted study
script. No server deserialization or novel project permissions.

Use the existing CPU matrix with seeds 17 and 29 on the quick BF16 and
50,563,072-parameter reference FP32 profiles. Inspect seed 17 full and
local attention from the predeclared intermediate save (8 or 24) and
report the most regressed validation case at that save, with signed
per-case changes, training curve, generated sample, first and last
block activations, masked attention, gradient, Adam moments and actual
update. Separate saved-state validation from final validation and the
next training update. Never use test cases for diagnosis. Pin the run,
checkpoint identity, settings, inputs, and exact trained output. Refuse
corrupt evidence, a mismatched source, ambiguous or incomplete pairs.

Require exact next trace rows, post-update tensors, optimizer, scheduler
and RNG with probes on and off. Check attention against an independent
calculation, including local and document boundaries, and known tensor
statistics. Counterbalance paired update order for four measured pairs
after warmup on each arm. Include statistic collection and materializing
the report in probe cost. Exclude initialization, loading and post-hoc
validation. Report medians and raw timings even if overhead exceeds 15%.
This is optional offline work. Require zero extra training builds and no
modified products. Limit each CPU reader to 4 GiB peak RSS and 600 s,
with no GPU use. Record commands, scripts, environment and limitations.

The first BF16 replay selected query zero for the largest token loss
increase. At that position both masks permit only one key. Keep this
selection and also measure the last query (127) of the same case on
both profiles. Do not interpret correlation as mechanism. Continue
the last instrumented replay through the end without probes to check
all remaining trace entries and every final tensor. Charge that
verification to total diagnostic cost outside the timed pairs.

### M4 results

2026-12-27 on the Linux Mint Core Ultra 9 275HX host. CPython 3.12.3,
torch 2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0 and disposable local
PostgreSQL. Used the [decoder workflow](../../../examples/byte-decoder/README.md)
through validation for both profiles, starting from fresh directories
and committing the generated matrix after review. Each had nine successful
runs, one dataset and four fit/validation pairs. Both plans had zero
GPU steps. With the repository on PYTHONPATH and CUDA hidden, ran
`timeout 600 python examples/byte-decoder/diagnose.py ROOT --seed 17`.
Product digests passed before and after, run listings were byte-identical
and both subsequent plans had zero blocked steps and zero builds.

[Quick BF16 report](m4-quick.json) and [reference FP32 report](m4-reference.json)
include exact training commits, run IDs, product hashes, settings, selections,
script hashes and observations. Diagnostics ran on one training thread.

| Profile | Save | Case with largest increase | Local minus full at save | At end | Seconds | Peak RSS MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Quick | 8 | asyncio/windows_events.py@512 | +0.00344 | +0.00302 | 2.37 | 371.9 |
| Reference | 24 | email/message.py@35772 | +4.05221 | −0.05517 | 138.16 | 1418.2 |

On the reference pair, loss increased for 24 of 32 cases at update 24
and three at 48. Mean local minus full loss changed from +0.65267 to
−0.02430 nats per byte. At the selected case's query 42 the full model
assigned 72.07% of first block head zero's probability to keys before
the local window. The masked model assigned zero. On the quick pair
both saw only one key at query zero. The last query exposed the full
128 vs 32 keys on both profiles. The largest absolute discrepancy
between reconstructed weighted values and the observed projection
input was below 2.2e−7. One head and one seed cannot attribute causality
or settle the architecture comparison.

Every observed update matched the original training trace. Hashing
all serialized training state after the update, including optimizer,
scheduler and RNG, gave identical answers across five pairs per arm
with and without probes. Continuing the last instrumented replay
matched seven more updates and 28 tensors on each quick fit and
23 more updates and 132 tensors on each reference fit. This work
recomputes updates offline. It consumes CPU time even though it adds
no project runs. The script checks time and RSS after measurement.
The outer timeout bounds wall time. RSS is an acceptance check.

## M4a · Read a diagnostic without a live project

The reference run reversed the sign of its largest checkpoint
regression by the final evaluation. Give researchers an offline view
of the checkpoint comparison and the final results, with inspectable
case differences, paired curves, selected and last-query attention,
update statistics, samples, timing and source IDs. Include the
report digest. Label the source as an exported observation. Do not
claim independent verification of files unavailable to the viewer.
Use escaped local content, no network, active scripts or dependency on
the original product paths. Refuse inconsistent identities, incorrect
ranking, malformed masks and nonfinite observations.

Write set includes examples/byte-decoder/diagnostics_view.py,
check_diagnostics.cjs and README.md, tests/test_tuldok_decoder_diagnostics.py,
m4-reference.html beside this plan and the issue log. Check keyboard
selection, responsive widths at 390 and 1440, legibility, no network
requests in GPU-disabled Chromium, malicious input escaping, numerical
consistency and deterministic rendering. Independently score all 32
cases of both saves and both final fits with FP64 log-sum-exp, tolerance
1e-5 nats per byte, on both CPU profiles.

### M4a results

Independent CPU verification loaded both saves and final weights
through the trusted study code. For each window it computed FP64
`numpy.logaddexp.reduce(logits, axis=1)` minus the target logits and
averaged over 128 predictions, one window per forward pass. All
256 scores matched within 5.64e−8 nats per byte. This checks the
loss arithmetic and batch layout with the same model implementation.
No held-out test observations entered the diagnostic.

Generated [m4-reference.html](m4-reference.html) with
`python examples/byte-decoder/diagnostics_view.py INPUT.json OUTPUT.html`.
The renderer accepted both reports and rejected modified runs, mismatched
seeds, reordered losses, nonfinite values, bad masks and a substituted
case. Injected tags remained text. With BROWSER set to Chromium,
`node examples/byte-decoder/check_diagnostics.cjs OUTPUT.html` passed
on both profiles at 1440 and 390 CSS pixels. Arrow keys changed the
query, Space opened the table, and all expanded content fit. The
browser used software rendering. There were no external requests.

## M4b · Preserve the original benchmark and repeat the measurements

The new importable probe module changed the tree copied into the
decoder study, even though no training script uses it. The B3 input
digest changed from 43cc03cf to 5f7e7334. Excluding only the new module
restored the exact original digest. Keep this offline tool outside
the decoder training snapshot in examples/byte-decoder/prepare.py.
Add a regression in tests/test_tuldok_decoder_benchmark.py requiring
the B1 source hash with the original CPU environment. Preserve all
baseline measurements and checks, including failures.

The first four paired timings include swings from -31% to +29% on
the local reference fit. Repeat both diagnoses on the same products
with the reader confined to logical CPU 4 as in B3. Start each with
10-second CPU and I/O pressure below 1%, wait up to 180 seconds.
Keep both reports here as m4-*-affinity.json. Verify that every
non-timing field agrees, including state digests. Retain the same
time and memory ceilings and 15% overhead target. No new fit.

### M4b results

The regression caught the unexpected training input before the fix.
Preparing a fresh reference project with B1's instrumentation now
reproduces all 11 source files with their original combined digest
`43cc03cfad898095a0f73407b94a48e0245a845761b40ba8e39eed223f998c07`.
The B1 and B3 comparison harnesses and recorded results are unchanged.
The earlier quick study included the unused module in its copied
package. A separate fresh quick study verified the revised preparation.

Repeated the same two reader commands with `taskset --cpu-list 4`
after `scripts.benchmark_decoder.quiet_start()`. The Linux CPU and I/O
pressure ten-second averages started at 0.00% for both repeats.
Background activity returned during the reference repeat. The raw
[quick](m4-quick-affinity.json) and [reference](m4-reference-affinity.json)
observations matched the initial reports after removing only elapsed
time, peak RSS and probe timing fields. The database run listings
remained byte-identical. Quick took 1.46 s at 366.0 MiB peak RSS and
reference took 107.57 s at 1419.0 MiB.

| Profile and mask | Ordinary plain / observed ms | Change | CPU 4 plain / observed ms | Change |
| --- | ---: | ---: | ---: | ---: |
| Quick full | 24.001 / 28.271 | +17.79% | 11.723 / 12.271 | +4.67% |
| Quick local | 16.175 / 16.552 | +2.33% | 11.740 / 12.135 | +3.36% |
| Reference full | 1653.548 / 1641.611 | −0.72% | 911.224 / 893.217 | −1.98% |
| Reference local | 1261.620 / 1045.745 | −17.11% | 803.592 / 789.656 | −1.73% |

Each change divides the two medians. The first quick full comparison
exceeded the 15% threshold. The reference measurements cannot resolve
a small cost under these conditions. Individual ordinary local pairs
ranged from −31.06% to +29.04%. Negative changes do not demonstrate
a performance benefit. More repetitions on an isolated host are needed
to bound cost during sustained use. The diagnostic remains opt-in.

With `PYTHONPATH=tests:.` and the disposable database, ran
`python -m unittest -v` on test_tuldok_{probes,byte_decoder,decoder_benchmark,
checkpoints,log,log_graph,project_memory,project_work_budget,project_matrix}.
All 92 passed in 115.204 s. After restoring the original training sources
and adding the offline comparison, reran test_tuldok_{decoder_diagnostics,
byte_decoder,decoder_benchmark,probes}. All 26 passed in 33.192 s.
These runs covered 97 distinct tests. Ruff, JavaScript syntax checks
and `git diff --check` passed. Physical GPU tests remain outstanding.

## W21 · Compare paired conditions across saved evaluations

From 4c7bca30 own offline grouped diagnosis, its CLI and Python
entry points, regression checks, contracts and evidence. The JEPA turn
diagnostic needed a custom script to reshape four cells per case and
compare the shift by future. Replace that step with one command on
a trusted export and its Git project. Use committed objective and seed
settings to recover pairs. Verify every selected evaluation. Require
all declared subjects, all four observations for each case, the same
cases and one commit. Treat both factors as repeated measures.
Report descriptive gaps, paired shifts, their difference and what
happens when each seed or case is omitted. No lineage or independence
claims from archived outputs.

Before implementation use the field-based W20 diagnostic on the full
replication and replay. Require agreement within 1e-9 percentage points
on both metrics for every gap, shift, direction count and omission
range, plus the original pooled contrasts. Check the small profile
and deliberate damage. Use a clean clone, no database, CUDA hidden,
CPUs 0–7, under 1 GiB peak RSS and 10 seconds per full command.
Record fresh-process elapsed time and peak RSS on warm storage. W20
recomputes fields and uses fixed study details. These costs differ
from generic result verification. No speed or usability claim.

### W21 results on December 28, 2026

[Compare saved conditions](../../contracts/project-folder.md#compare-saved-conditions-offline)
at a4fbf17d matched the plume forecasts on both widths, including the
two-seed wiring check, the 12-seed replication and its clean rebuild.
From the repository root, point `study` to a fresh clone of the
replication project and `copy` to the saved output directory.
Use the matching clone for the quick profile.

```bash
export CUDA_VISIBLE_DEVICES=''
for metric in ordinary sharp; do
  /usr/bin/time -f '%e %M' taskset -c 0-7 python -m tuldok_project \\
    compare-saved-conditions "$study/project" "$copy" test "$metric" \\
    --arms objective direct jepa --change method magnitude density \\
    --split future continue turn --json
done
```

On Linux Python 3.12.3 the six reports reproduced 60 summaries.
For each width, compute relative L2 errors directly from every saved
forecast and its matching target. Subtract direct from JEPA within
each case, seed and readout. Check the pooled and separate gaps,
changes and the difference of changes. Check every per-seed value
and sign count, and delete each row or column in turn to check
omission ranges. Also compare to W20 and the original W19 pooled
estimates. All 860 numerical comparisons agreed within 1.8e-14
percentage points, with exact sign counts. The private
`jepa-conditions-2026-12-28` companion retains the independent NumPy
check, code, reports, timings and reproduction steps.

| Copy | Ordinary seconds | Sharp seconds | Peak RSS KiB |
| --- | ---: | ---: | ---: |
| Wiring check | 0.31 | 0.31 | 52,052 |
| Full study | 0.43 | 0.47 | 52,676 |
| Rebuild | 0.43 | 0.43 | 52,632 |

One timed fresh process per width followed a text report on warm
storage, with the regression suite active. The W20 diagnostic took
0.46 and 0.45 seconds for **both** widths together on the full copies
before implementation. It needs NumPy and study-specific field names.
The generic reader verifies the committed roster and evaluates one
metric at a time. Both met the resource limits. No human time measured.

On sharp plumes the measured change was +9.38 points continuing and
+9.04 turning. Six of 12 seed pairs had a larger change on turns.
The report preserves that variation and shows how dropping each seed
or family affects both rankings. This is the original replication
viewed again. Saved recipe settings cannot verify training ancestry.
The fixed two-by-two design also cannot cover arbitrary subgroups.

175 local tests passed on isolated PostgreSQL and CPU across saved
conditions, saved cases, uncertainty, saved products, matrices,
result rows and CLI. The ten focused tests, including three added
after that run began, passed separately.

## W13 · Find group regressions hidden inside a case

At `a6b32336` the matrix averages repeated measurements for a case
within each seed. In the retained JEPA study the turn on scene 29 at
seed 59 regressed even though the scene improved across seeds.
The study saved one averaged endpoint per scene, so the original scores
cannot identify the losing branch. The comparison maintainer owns this
independent change to matrix reports, CLI, Benchmarks and their tests,
project documentation and evidence here.

For complete measurements count each case and seed with two or more
readings, and flag those with a loss despite a tied or better mean on
that seed. Show up to five examples by worst individual loss. Pin the
exact group, case and both run IDs for inspection. Preserve the original
estimate, uncertainty units, seed order and rankings. Exercise both
metric directions, ties, truncation, incomplete panels and navigation.

Protocol correction after reading the grouped scores. The initial
within-seed filter found two validation examples and no test examples.
At seed 59 on test scene 29, the turn worsened more than the other
future improved. Include all cases where the groups move in opposite
directions for one seed. Count the tied or improved means separately.
This expanded diagnosis is exploratory. Keep the original fit and
test measurements fixed.

Rebuild the archived JEPA study on CPU from its initial commit. Change
only the evaluation to record one endpoint for each named future.
Require identical weights, all original scene means and paired interval
endpoints within 1e-12, a verified match with the raw fields for each
flag, and reuse of all eight fits for test. Keep the original and
grouped studies separately. This is diagnosis of an observed panel.
Do not select a new model or treat branches as independent samples.

### W13 verification

At `4babc36f` the CLI, Python and Benchmarks reported four mixed
validation pairs, including two with better means, and one mixed test
pair with a worse mean. Each panel had 48 combinations of case and seed.
The original report on the grouped data showed zero worse cases after
averaging across seeds. On test scene 29, seed 59, the turn worsened
by 0.0127366 while the other future improved by 0.00170602. The paired
mean change for this scene and seed was +0.00551528. See the
[five readings and evaluation IDs](w13-groups.json).

On December 28, 2026, start at the private plume JEPA revision
`024328a`. In both benchmarks declare `future` as a summary group.
For the endpoint metric replace the average across branches with
individual `continue` and `turn` rows sharing a scene ID. Keep all other
scores and training code unchanged. The grouped revision `12f2708`
used the same four CPU seeds, Core Ultra 9 275HX, torch 2.14.0+cpu,
one thread and 512 updates per fit. Execute the original design on
validation, save results and choose the same action arm for final.
Compare `tu matrix PROJECT design.json --report --json` before and
after this change, repeating with `--finalist action` for test.

All eight fits reproduced the original tensors exactly. Test reused
the fits. All 384 branch scores matched the errors computed directly
from the original arrays within 1e-12. So did all 192 scene means,
both paired estimates and interval bounds. Rechecking the grouped
study preserved comparisons, product IDs and run history. Each of the
five exact `inspect_cases` requests recovered the recorded loss.
The private `jepa-groups-2026-12-28` collection retains the grouped
project, saved outputs, script, earlier and updated reports.

The matrix, uncertainty and CLI unit suites passed 87 tests across
the app and CPU PyTorch environments. The paired wave test needed
the latter. Run `python tests/browser_project_matrix.py` with disposable
PostgreSQL. Chromium checked the two producers of a grouped validation
case and the ungrouped final view. This also passed on a temporary merge
with the seed agreement work in PR #390, where Chromium opened all five
JEPA examples and checked both run IDs at desktop and phone widths.
No training or selection decision used the new breakdown.

## W10 · Check both evaluation panels before spending the fit budget

At `2110f6b4`, check the matrix reader's minimum row budget when
uncertainty settings are omitted. Matrix design and review own the
implementation, managed tests, project contract and evidence. Require
the default and explicit fit paths to refuse impossible validation and
final panels before writing definitions. Report the panel, lower bound,
limit and an actionable case count. Count each contrast separately,
accept equality and preserve inspection of an existing valid validation
panel. Keep the actual file and row checks at report time. Exercise the
CLI, Python and study reports with CUDA hidden in a private database.

### W10 verification

On December 28, 2026, a two-seed matrix with 50,001 cases passed
preview for either panel when `uncertainty` was omitted. Even after
validation, the final panel could still be approved. A complete report
would require at least 200,004 rows for one metric. With `d4f29989`
on `cbe064d2`, the CLI and Python refuse this design before saving
recipes. The error names the offending panel and the 50,000-case
ceiling. Valid previous validation, secondary interval and workspace
reads remained available. A third arm left the per-comparison ceiling
unchanged. A third seed lowered it to 33,333.

In the managed fixture in `test_tuldok_project_matrix`, set both
templates to 50,000 cases and `summary.group_by` to `["reading"]`.
Have SCORE emit those 50,000 cases with reading 1, plus a copy of case
zero with reading 2 on test only. Build the default matrix with seeds
2 and 5. The validation report accepted 200,000 actual rows. The means
were 25,006.5 and 25,010, the expected difference was 3.5 and all
50,000 cases regressed. Save validation results, then build the wide
finalist. The four fits were reused. Actual row verification refused
the 200,004-row final report. The exercise took 39.1 seconds with a
197.4 MiB peak for the parent process on Linux. The preview cannot
predict extra readings or file sizes.

All 45 tests passed in 90.3 seconds on Python 3.12 and PostgreSQL 16
with `PYTHONPATH=tests:.` and
`python -m unittest test_tuldok_project_matrix test_tuldok_project_comparing`.
Ruff and whitespace checks passed.

## W5 · Paired fits across sampled cases or sources

The W3 intervals condition on either a fixed panel or a fixed pair of
fits. Add opt-in crossed resampling for a complete panel. Keep training
seeds paired and use one draw of cases or outer source groups across all
sampled seeds. Withhold intervals for missing evidence, ambiguous grouping,
shared training or too few units on either axis. Allow W4 matrices to
declare this choice before preview and save. Preserve existing defaults.

Scope covers tuldok_project/{uncertainty,matrix,matrix_design,v1,__main__}.py,
the uncertainty and matrix tests, examples/paired-waves/{study.py,README.md},
docs/contracts/project-folder.md and this plan directory including w5-wave.json.
Check both endpoints to 1e-12 against independent draws, irregular nested
groups, reordered inputs, duplicate readings, incomplete data and changed
matrix declarations. Compare both methods on the same eight CPU wave fits
without rebuilding. Use an isolated database, local Git projects and a CPU
interpreter. No hardware or independent user claims.

W5 calibration check before interpreting the example. Keep a short
reproducible NumPy script in this directory (w5_coverage.py). Check
independent Gaussian seed effects alone, case effects alone, additive
effects and independent cell noise alone. Use 2,000 generated studies
per condition at 4 × 400 and 32 × 50, centered on zero. Match the
production resampling stream, verify the first endpoints for each
condition to 1e-12 via the production estimator, and count intervals
containing zero. Include results even if far from nominal coverage.
These scenarios test sensitivity to the variance structure only.

### W5 evidence

2026-12-27, Linux Mint 22.2, Core Ultra 9 275HX, working tree based on
`da1b94b27998`. CPU-only torch 2.14.0, Python 3.12.3, NumPy 2.3.5,
PostgreSQL 16, one math thread, CUDA hidden. Followed the
[wave walkthrough](../../../examples/paired-waves/README.md) in a
new Git project. The ten planned CPU steps expanded to one dataset,
eight fits and eight evaluations. All 17 runs succeeded. Comparing
the same products scheduled zero further work. The fixed-panel estimate,
per-seed examples, interval and warnings exactly matched [W3](w3-wave.json).
The direct CLI call and Python example returned identical crossed
reports. The [saved report](w5-wave.json) includes the temporary Git
revision, run IDs and digests. The product directories were disposable.

| Analysis of learning rate 0.002 minus 0.001 | Difference in mean RMSE | Nominal 95% interval |
| --- | --- | --- |
| Four paired seeds on the fixed 400 waves | −0.00522388 | [−0.00609066, −0.00440118] |
| Four paired seeds crossed with 400 sampled waves | −0.00522388 | [−0.00688616, −0.00357262] |

Independently read all 3,200 error observations from the original
products. For each draw, converted successive uniform variates into
four seed indices and 400 wave indices. Selected their intersections
from each side's NumPy array, subtracted the two means and used
`numpy.quantile`. Absolute errors were 4.26e-17 or less for the lower
endpoint and 2.20e-16 or less for the upper endpoint.

Matrix tests verify changed reviews, case limits before training,
preserved declarations through final evaluation, required labels on
both panels and rejection of shared source IDs even if case IDs differ.
The checks cannot identify the same source under different labels.
The inference assumes independent seed pairs and a separate random
sample of exchangeable cases or outer sources. The observed effect
does not establish which rate is best for other data or architectures.

With `PYTHONPATH=tests:.` and the temporary cluster environment, ran
`python -m unittest -v` on test_tuldok_project_{matrix,uncertainty,
wave_timing,comparing,case_inspection,work_budget,v1,cli}. All 116
passed in 142.544 s. After revising the warnings, reran uncertainty
and matrix. All 31 passed in 58.809 s. Ruff and `git diff --check`
passed. No physical GPU tests.

### W5 coverage check

Run `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 python docs/plans/single-computer-ai-research/w5_coverage.py`
with NumPy. For each shape and condition we generated 2,000 studies
with known population mean zero. All eight initial endpoint checks
matched within 1e-12. Each table entry counts intervals containing zero.
Seed and case effects were independent standard normals shared across
each row or column respectively. The additive condition sums them.
The final column draws an independent standard normal per intersection.

| Fits × cases | Seed only | Case only | Additive | Independent cell noise |
| --- | --- | --- | --- | --- |
| 4 × 400 | 1,631 (81.55%) | 1,906 (95.30%) | 1,629 (81.45%) | 1,994 (99.70%) |
| 32 × 50 | 1,881 (94.05%) | 1,901 (95.05%) | 1,900 (95.00%) | 1,997 (99.85%) |

The four-seed design had poor coverage when seed effects mattered.
With independent cell noise both designs had substantial overcoverage.
The report warns about both limitations. The ten-unit warning threshold
is a prompt for review. It makes no guarantee about coverage. These
simulations cannot establish coverage for the real wave process.

## W18 · Match current evaluation runs by recorded seed

From 9d267962 own the selector, study reader, CLI, Python entry point,
paired waves example, tests and guide. The JEPA readout study built
twelve committed evaluations. Its comparison script had to query run
history, index subjects and expand twelve IDs into six ordered pairs.
Allow the researcher to specify the benchmark and two distinct subject
prefixes. Resolve every selected current product together and pair
by the integer seeds recorded in recipe runs. Keep explicit historical
IDs and reviewed matrices available.

Require numerical seed order, equality with explicit reports, no new
runs, no partial pairing and no inference from subject suffixes.
Exercise overlapping, absent, stale, skipped and damaged results,
missing and repeated seeds, unequal seed sets and shared training.
Test a fresh CPU build of the six JEPA pairs, paired waves and an
integration tree with the pending comparison changes. Compare each
report's evidence and estimates against explicit pairs. For the JEPA
change also require agreement with the separate NumPy calculation
within 1e-12. Compare the number of commands and run IDs supplied.
Do not infer human effort or scientific replication from a replay.

### W18 results on December 28, 2026

Protocol 624d1e41 and implementation a002e2a0 cover the selector.
From the built JEPA readout checkout at 13072ba, this command
compared six paired seeds on sharp plumes.

```bash
tu uncertainty project sharp --unit fit --interval-method paired-t \
  --pair-seeds test direct- jepa- --json
```

The original script queried run history, indexed the subjects and
supplied twelve evaluation IDs in six pairs. The command above used
one invocation, two literal prefixes and no run IDs. The grouping
does not prove that a study included every intended seed. Compare
the resulting list to the design. The updated paired waves example
does this automatically for its four planned pairs.

The [resolved IDs, estimates and report digests](w18-pairing.json)
cover both plume panels. CLI JSON matched explicit pairs byte for byte
and Python returned the same reports. With the pending changes together,
adding `--change method magnitude density` also recovered the planned
+7.08 point change on sharp plumes. Without that option the mean gap
averaged over both readouts was +0.97 points. These answer different
questions. Both panels' changes, intervals, means and gaps matched
the independent W17 calculation within 1e-12. The source array records
main, PRs 399 through 403 in order and the selector. Both comparisons
preserved the complete 26-run history and a zero-step plan.

In separate PostgreSQL 16 databases on Linux, two CPU builds with
Python 3.12.3, PyTorch 2.14.0+cpu and one trainer thread reproduced
36 weight files byte for byte and 17 matching array collections.
The local library entry `jepa-seed-pairs-2026-12-28` includes the
six-pair viewer and both kinds of reports. Extracted the OrangeCream
archive, verified 286 files, cloned and checked its project bundle,
verified both product inventories and compared the arrays again.
Run `repeat.sh` against the included combined source to repeat all
four comparisons. These checks add no independent scientific samples.

The seed, uncertainty and CLI suites passed 57 tests, including a
CPU wave study. The combined tree passed 27 seed, change, sample
sensitivity and restoration tests. The selector refused unequal
coverage, duplicate seeds, unknown seeds, stale results, damage
and a skipped subject. Deliberately reversed subject order still
matched the correct pairs. Shared fits still blocked independent
inference. No human timing or execution speed claim follows.

## W9 · Check independent sources on a single evaluation pair

Starting at `2110f6b4`, the uncertainty reader owns this correction
in `tuldok_project/uncertainty.py`, its managed and arithmetic tests,
the project contract and evidence here. Reproduce a shared case being
counted in multiple source clusters on a fixed pair. Apply the same
one-path requirement as crossed fit and source inference. Verify the
public CLI and Python reports, repeated readings within a source,
nested groups and unmatched rows. Allow sessions to remeasure a case
and preserve fixed-panel estimates. Run the paired study and matrix
regressions with an isolated database and CUDA hidden.

### W9 verification

December 28, 2026 on Linux with Python 3.12 and PostgreSQL 16.
At `2110f6b4`, repeating six matched cases in two batches returned
`estimated` with a 95% interval of [0, 0] when treating the batches as
independent sources. One case under two episodes of the same family
also passed when both fields defined a path. On `3f478270` both
return `incomplete`. The CLI names the conflicting case, preserves all
12 paired readings and exits 3 with `--require-interval`. Reading
the timing metric by session still reports two sessions. Selecting
only the parent family preserves the intended within-family weights.

As a separate arithmetic check, read the retained S1 CPU plume replay
without changing its files. For each of seeds 17 and 29, pair the 12
`plume-final` endpoint values by scene, scatter minus gather. Use
the scene as its own source. Give sorted scenes 1, 2, 3 readings in
rotation with distinct pass labels and reverse the candidate row order.
The old and new source reports matched exactly. The differences agreed
with `statistics.fmean` over the original 12 deltas within 1e-15.

| Seed | Difference | Lower | Upper |
| ---: | ---: | ---: | ---: |
| 17 | −0.599271 | −0.644562 | −0.556377 |
| 29 | −0.586661 | −0.631061 | −0.544424 |

For each scene in turn, add a copy to both sides under the next
scene's source ID, wrapping around after the last. The previous
reader returned intervals on all 24 corrupted panels. The new one
named the conflict and withheld both numbers in all 24. These are
deliberate perturbations of the analysis inputs. They do not establish
independence of distinct scene IDs or add experimental replicates.

All 61 tests passed in 179.7 seconds with `PYTHONPATH=tests:.` and
`python -m unittest test_tuldok_project_uncertainty test_tuldok_project_matrix test_tuldok_project_comparing`.
This included all eight CPU wave fits. Their mean change of −0.005224
and paired fit interval [−0.006091, −0.004401] reproduced W3.
Ruff and whitespace checks passed.

## W11 Cost of a fresh paired study

On top of 681fe5fb, connect uncertainty in a validation pilot to
the cost of a new two-arm comparison on the same fixed panel.
Own the precision calculation and matrix reporting path, CLI,
Python client, workspace view, tests and project contract. Preserve
primary statistics, review tokens, final reports and saved products.
Never launch training. Use a fresh fixed sample size and report both
unchanged pilot spread and a cautious normal scenario.

Check all 2–64 pilot and planned pair counts against independent
quantiles with relative error below 1e-8. Simulate 100,000 independent
pilots with four pairs and target half width 1 in population standard
deviation units. Under normal effects require at most 10% of all
pilots to schedule a study that misses the cautious target. Disclose
how many fit, plus a skew stress test. Exercise the real report, invalid
inputs, row ceiling, exact FLOPs, unavailable estimates and validation
versus final separation on CPU and in the browser.

### W11 results on December 28, 2026

Linux, Python 3.12, PostgreSQL 16 on a private socket, CUDA hidden.
With `PYTHONPATH=.:tests` and the CPU interpreter,
`python -m unittest test_tuldok_project_matrix` passed 38 tests and
`python -m unittest test_tuldok_project_uncertainty` passed 21 including
the wave study. The general interpreter skipped that CPU torch test.
`.venv/bin/python tests/browser_project_matrix.py` passed in headless
Chromium with GPU disabled. Keyboard entry at 1440 px returned seven
pairs for margin 2 and cleared stale results at zero. Verified the
same budget at 390 px and no planner on the final panel. No new runs.

Run `PYTHONPATH=. python docs/plans/single-computer-ai-research/w11_precision.py`
with NumPy 2.5.5 and SciPy 1.18.1 for the [calibration](w11-precision.json).
Two runs produced identical JSON. The production lookup uses inversion
of the regularized gamma integral at 38 decimal digits with 90 bisections
on [0, 200]. SciPy independently matched both margins for all 3,969
combinations to within 1.68e-12 relative error. Neither package is
required by the planner.

Under normal differences, assuming unchanged spread missed the margin
in 43,011 of 100,000 trials. The cautious estimate scheduled 77,029,
missing in 1,467 (1.47% of all pilots, 1.90% of scheduled studies).
For standardized lognormal differences it scheduled 86,504 and missed
in 9,564 (11.06% of scheduled studies). Check the seed distribution.
Few fits, arm selection and new panels still limit inference.

Illustrations from the four validation differences and effective
training costs in L3, I4 and S2, counting each fit mean once.
These are example precision choices. No additional fits were run.

| Study | Target half width | Pairs at same spread | Cautious pairs |
| --- | ---: | ---: | ---: |
| Decoder loss in nats per byte | 0.02 | 26 | Above 64 |
| Character energy | 0.0001 | 5 | 28 |
| Plume endpoint relative error | 0.01 | 3 | 9 |

Before committing compute, choose a scientifically meaningful margin
and predeclare a new design with fresh seeds. Test prospective costs
and achieved precision separately. A narrow interval can include zero.

## W14 · Compare two evaluations of each independently trained model

From a6b32336, use the CPU uncertainty reader, CLI, tests and contract.
Add an explicit within-fit unit for two distinct evaluation arguments
of the same fit. Retain the conservative default. Reject inference
for repeated seeds, different fits within a pair, reused training
history across pairs, incomplete cases or incompatible settings.
Keep the full list of shared runs and check both interval methods.

Before generating new outcomes, fix the JEPA comparison. Reproduce
the six original 687-update fits (71, 83, 97, 109, 127, 139) with a
single CPU thread. Match backbones and readouts to retained tensors.
Use step 16 labels of both branches of all 96 training families for
calibration. Compare the full ridge readout fitted on predicted
features with a scalar least squares adjustment of the corresponding
teacher readout on those same predictions. Fit only scale and offset
in the latter. Keep the teacher readout as a descriptive control.

Reserve new families 2000000 through 2000063. Score endpoint relative
L2 at step 16 from step 8 and eight commands. Give each future equal
weight within a scene, each scene equal weight within a fit and each
fit one vote. Use a paired 95% t interval for adjusted minus full on
the fixed panel. Require the whole interval strictly inside ±0.01
to support a practical match. A lower bound above 0.01 favors full
refitting, an upper bound below −0.01 favors scalar adjustment. Treat
other results as inconclusive. Check response error separately.
Recompute from raw predictions and repeat with new storage.

### W14 results

The protocol at 96503794 preceded training. Each run fitted a JEPA
model with a width of 16 and saved three ways to decode its frozen
features. The teacher head used the true future embeddings from the
training split. The affine variant adjusted the teacher output with
one scale and offset using predicted training embeddings. The full
variant fitted all 16 weights and an intercept on those predictions.
Both ridge fits used a 0.01 penalty and an unpenalized intercept.
At evaluation all three saw the same step 8 density and commands.

| Readout | Mean endpoint error | Mean turn response error |
| --- | ---: | ---: |
| Full | 16.37% | 42.20% |
| Affine | 23.16% | 54.37% |
| Teacher | 23.71% | 55.47% |

[Per-seed estimates and intervals](w14-affine.json) give an affine
minus full difference of +6.78 percentage points (95% interval
+3.62 to +9.95). Full refitting cleared the predeclared one-point
threshold. Its advantage held on each seed. Scalar calibration shaved
0.55 points off the teacher error, with a secondary interval spanning
zero. Response compares the predicted change under a turn with the
simulated change. The exploratory response measurements favor full
refitting too. Use full readout calibration for further experiments
on this task. The comparison leaves other tasks and new training
distributions open. Six seeds give limited assurance about normally
distributed differences. The interval conditions on the test scenes.

### W14 verification

Two clean CPU projects at 1af31329 used separate PostgreSQL databases
and local storage. Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and
SafeTensors 0.8.0 ran on the Core Ultra 9 275HX with CUDA hidden.
Each built one dataset, six fits and 18 evaluations. Replanning after
saving the results requested zero builds. Every backbone tensor
matched its earlier checkpoint. Both reference readouts matched the
previously retained heads. NumPy least squares verified the scalar
coefficients. All forecast arrays and weights agreed across runs.

The [new unit](../../contracts/project-folder.md#paired-experimental-units)
kept all six shared training IDs visible. The ordinary fit check
remained descriptive. The within-fit check used five degrees of
freedom for 768 endpoint pairs. Each scene contributed two readings.
Recomputed all paired differences and interval endpoints from arrays
to 1e-11 absolute or relative tolerance. The second execution provided
no extra votes. The private jepa-affine-2026-12-28 archive contains
the Git histories, both 25-product inventories, producer IDs, raw
fields, heads, reports and independent audit.
Verified all 277 files after extraction. With a fresh PostgreSQL
database and a local Git identity, `bash ../repeat.sh /path/to/python`
from the extracted Tuldok source at e2f160ad trained six fresh models
and reproduced every tensor and score.

At e155cb53 the following passed 61 tests with a disposable database.
After relocating a test, 19 checks also passed in a temporary tree
with the secondary metric implementation at 5719656c.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_project_uncertainty test_tuldok_project_matrix
```

## W6 Paired fit intervals for a fixed panel

Start `feat/paired-fit-intervals` directly from `main` at `16c83a26`.
W5 exposed the risk of narrow percentile intervals with few fits.
Study the separate, common fixed-panel question. Add an explicit
paired Student t option for the mean candidate minus control effect
across seeds, under independent identically distributed normal paired
differences. Preserve the bootstrap default and existing designs.
Keep crossed, source, case and session analyses out of this option.
Apply the existing lineage, pairing, missing-data and weighting rules.
Withhold an interval on zero observed spread. Own uncertainty, matrix
design, CLI and Python bindings, their tests, the contract and ledger.

Compare the original bootstrap against this method on 10,000 studies
per setting with 2, 4, 8 and 32 independent paired differences from
a standard normal or a unit exponential minus one. Use NumPy seed
20261228. Require 93.5–96.5% coverage of zero for the normal model
and improvement over the baseline at 2 and 4 fits. Report skewed
coverage regardless of outcome. Keep the panel fixed throughout.
Require agreement with independent SciPy endpoints within 1e-9 on
standard-scale data for all 2–64 fit counts and real paired CPU wave
runs. Check the declared choice from matrix preview through final
scoring and refusal of stale reviews. Exercise the CLI and Python on
private Git and PostgreSQL projects with CUDA hidden.

### W6 verification

[Reproduce the calibration](w6_coverage.py) from the repository root with
`PYTHONPATH=. OPENBLAS_NUM_THREADS=1 python docs/plans/single-computer-ai-research/w6_coverage.py`.
The [counts and wave results](w6-coverage.json) include revisions and versions.
Each cell counts intervals containing zero out of 10,000 studies. The same
samples feed both methods. Skewed differences follow Exp(1) minus one.

| Fit pairs | Normal bootstrap | Normal t | Skewed bootstrap | Skewed t |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 4932 | 9505 | 4630 | 9083 |
| 4 | 8023 | 9502 | 7519 | 8819 |
| 8 | 8865 | 9482 | 8498 | 9018 |
| 32 | 9342 | 9499 | 9168 | 9222 |

All four normal settings passed the declared range. All four skewed
settings fell below it. With four pairs even the t interval missed zero
in 1,181 skewed studies. Keep this method optional. This experiment
leaves coverage with real seed distributions or a changing panel open.

The calibration ran the project t calculation for all 80,000 studies
and checked each endpoint against SciPy. It batched the 2,000 bootstrap
draws per study using the original seed and sorted sample order, checking
320 studies against the original algorithm within 1e-12. The separate
2–64 pair sweep agreed with SciPy's paired test within 8.89e-15.
To regenerate the runtime quantiles for each degree of freedom v, solve
`I_x(v/2, 1/2) = 0.05` for `x = v/(v+t²)` with the regularized
incomplete beta integral. We used mpmath 1.3.0 with 45 decimal digits,
72 bisections on [0, 13] for t and conversion to binary64. SciPy and
mpmath are unnecessary for running the project analysis.

The [CPU wave example](../../../examples/paired-waves/) built 17 runs
on `16c83a26`. Reporting on those same products preserved the default
JSON byte for byte. Adam at 0.002 versus 0.001 changed mean RMSE by
−0.005224 across four seeds on 400 fixed waves. The percentile interval
was [−0.006091, −0.004401]. The paired t interval was
[−0.006919, −0.003529] with three degrees of freedom. Recomputing from
the eight raw sets of 400 errors with SciPy's `ttest_rel` agreed within
7.81e-18. The CLI and Python reports matched. Requesting paired t for
`fit-case` exited 2. Both reports reused the existing runs.

## W15 · Compare changes under two paired conditions

From `37c98349` own paired condition analysis in uncertainty, v1,
CLI, tests and documentation. For each side subtract the first
condition from the second on exactly matched cases and other labels.
Compare the two changes with the existing unit and lineage checks.
Detect incomplete pairs even for gaps shared by both models.
Exercise invalid fields, ordering, missing values, repeated measures,
hierarchical grouping and hand-computed intervals.

Before evaluating, freeze six paired CPU fits (71, 83, 97, 109,
127, 139) from the JEPA objective study. Reproduce the original
687 and 698 updates and verify every trained tensor. Fit gradient
magnitude readouts on both futures of the first four and all 32
ordinary training families 4000000–4000031. Keep the unpenalized
intercept, ridge 0.01 and step 8 to 16 forecast from the transfer
study. Test on new families 4000032–4000095. Within each family
halve all four initial Gaussian widths for the sharp condition,
holding centers, amplitudes before normalization, commands and solver
fixed. Use both futures, equal weight per family and per seed.

Primary question with four calibration families is whether the JEPA
minus direct relative L2 gap changes from ordinary to sharp plumes.
Require an absolute change above one percentage point and a paired
95% t interval across fits excluding zero. Report individual errors,
the 32-family comparison and the known gradient of direct density
as descriptive checks. No model selection or retuning. One CPU thread
per trainer with CUDA hidden. Independently recompute predictions and
intervals, repeat from a fresh database and keep both projects.

### W15 results

In the subsequent JEPA readout experiment, the change alone obscured
a reversal in the model ranking. The command now reports the two
condition means per model and both gaps. On the sharp panel it showed
−2.57 points for learned gradient strength and +4.51 for density
followed by the known gradient. The change remained +7.08 points.
Across ordinary and sharp panels all 12 displayed quantities before
rounding agreed with the separate NumPy audit within 1e-12. Removing
the new `condition_estimates` field recovered the original JSON on
both panels, including the intervals and all evidence.

#### Original width comparison

The mean ranking reversed with four calibration families. The
change in the gap was **+5.90 percentage points**, paired 95% t
interval **[−1.49, +13.29]**. This missed the declared criterion.
Both an advantage and a penalty for JEPA under the shift remain
plausible on this fixed panel. Six seed pairs offer limited evidence
about the assumption of independent normal differences.

| Frozen features and calibration budget | Ordinary error | Sharp error |
| --- | ---: | ---: |
| JEPA, four families | 48.38% | 63.04% |
| Direct, four families | 51.82% | 60.58% |
| JEPA, 32 families | 45.70% | 56.07% |
| Direct, 32 families | 50.26% | 58.75% |
| Gradient of direct density, no new labels | 21.22% | 30.65% |

All errors are mean relative L2. With 32 families the gap changed
by +1.88 points [−3.01, +6.78]. This was descriptive. The two
budgets share calibration families, fitted backbones and test scenes.
Only one calibration sample and one change of geometry were tested.
For this target the known operator on the direct density prediction
again gave the best result. [Per-fit results](w15-shift.json) also
include the gradient of the original JEPA density readout.

### W15 exploratory calibration check

Only the planned group of four showed a mean ranking reversal. After
seeing the primary result, we divided the same 32 calibration families
into eight consecutive groups of four, with both futures kept together.
We refit the readouts on each group and retained the same frozen
backbones and 64 test families. Group 1 is the planned comparison.
The entries are JEPA minus direct in percentage points. The change
column subtracts the ordinary gap from the sharp gap.

| Group | Ordinary gap | Sharp gap | Change |
| --- | ---: | ---: | ---: |
| 1 | -3.44 | +2.46 | +5.90 |
| 2 | -3.74 | -8.02 | -4.28 |
| 3 | -5.97 | -5.57 | +0.40 |
| 4 | -2.07 | -6.99 | -4.92 |
| 5 | -5.72 | -4.67 | +1.06 |
| 6 | -4.73 | -4.03 | +0.71 |
| 7 | -5.05 | -6.41 | -1.36 |
| 8 | -5.02 | -8.31 | -3.29 |

Averaged across the eight groups, the gap was −4.47 points for ordinary
plumes and −5.19 for sharp plumes. This describes sensitivity to the
choice of calibration examples. It supplies no new independent model
fits and leaves the original interval unchanged. Studies of label
efficiency should predeclare multiple calibration samples and retain
their identities separately from fit seeds and test families.

Both executions reproduced the first group's fields exactly. The
companion `jepa-shift-blocks-2026-12-28` at `d913ddcd` preserves
all 96 readouts per execution. NumPy least squares on the reference
models reproduced all 24,576 measurements per copy within 1e-9
absolute and relative tolerances. Checksums, Git history, the
audit and a fresh calculation from restored inputs passed. The
companion archive SHA256 is
`256bb6573ad137d976c8d866841a148a12da079b556b75d41e076a12d6a5bec7`.

### W15 verification

At `e6df8146` each CPU build produced two datasets, 12 fits and 12
evaluations. The original objective study's trained tensors matched
exactly. All 160 ordinary and sharp initial states were distinct and
disjoint from the 252 earlier pretraining and transfer states.
Each paired change matched on both family and future before aggregation.
The CLI reported 128 changes per seed with zero missing, and six
independent units for the paired interval. The replan had zero steps.

In `jepa-shift-2026-12-28`, both project bundles, the complete raw
outputs and the 304-file archive manifest verified after extraction.
The offline audit reloaded the model states and used NumPy augmented
least squares, padded spatial differences and paired seed arithmetic.
The fields, 9,216 observations per execution and intervals agreed
within absolute and relative tolerances of 1e-9. Repeated runs in
fresh databases reproduced every saved tensor, array and estimate
exactly on this host. Repetitions add no independent fits.

Run `PYTHONPATH=study/source/code python audit.py study replay reference`
at the archive root. To rebuild, extract the included Tuldok source,
point it to a fresh PostgreSQL database and run
`bash ../repeat.sh /absolute/path/to/cpu/python` inside Tuldok.
The offline viewer passed all 1,536 combinations at widths 375 and
1200. These checks do not establish independent human usability.

The condition change, matrix and uncertainty suites passed 66 tests
with CPU PyTorch and a disposable database. Ruff and whitespace checks
passed. See [paired experimental units](../../contracts/project-folder.md#paired-experimental-units)
for `--change`, incomplete pairs, grouping and matrix selection.

After integration with `f1aa8006`, all 71 tests in those suites
passed. The CLI and Python API agreed on a secondary metric changing
in the opposite direction while the verified primary estimate and
interval stayed fixed.

## W7 · Check interval sensitivity after verified recovery

Start `feat/matrix-uncertainty` directly from `main` at `67101245`.
In a four-seed image comparison, explicit benchmark pairs correctly
withheld the secondary fit interval after checkpoint recovery. Only a
matrix report can currently verify the missing attempts. Allow CLI and
Python uncertainty calls to name an existing matrix and arm. Recheck
the entire report, reuse its observations and verified lineage and keep
the primary analysis unchanged. Label the secondary result, preserve
selection and cost warnings and refuse mixed inputs or changed panels.

Own matrix, CLI and Python entry points, managed matrix tests, project
folder contract and this ledger. Verify two recoveries, refusal on bare
pairs and corrupt evidence, both panels, unchanged products, CLI parity
and invalid requests. Check the existing uncertainty and matrix suites.
On the four-seed image products check both secondary intervals against
an independent calculation from per-class values.

### W7 verification

At `67101245` the paired interface rejected the new arguments.
At `64b444e7`, on Linux Mint 22.2 with Python 3.12.3, PostgreSQL 16,
CPU PyTorch 2.14 and a private project home, all 42 tests passed in
92.60 s. With the repository and tests on PYTHONPATH and one math
thread, run `python -m unittest -v test_tuldok_project_matrix test_tuldok_project_uncertainty`.
Ruff and Git whitespace checks passed. The two-interruption fixture
retained all three attempts. Bare pairs still exited 3 with
`--require-interval`. A changed ancestor revision blocked the secondary
analysis. CLI and Python agreed on the final panel. The primary
validation report was unchanged and rebuilding the final target
scheduled zero steps.

On an existing 24.86M character flow study with one resumed fit,
the [matrix commands](../../contracts/project-folder.md) for energy
returned the same observations and estimates as the original reports.
Four paired seeds gave secondary 95% t intervals of
[−0.00045131, −0.00022128] on validation and [−0.00051219, +0.00024272]
on test. Individual run pairs correctly withheld both. For each seed
average ten class energies per arm and subtract additive from gated.
Use the mean of those differences plus or minus half their sample
standard deviation times the t quantile. Independently solve
`0.5 + (atan(z) + z/(1+z²))/π = 0.975` with `z = t/√3` by 64 bisections
on [0, 10]. The largest endpoint difference was below 1.6e-18.
This verifies the calculation. Normality remains uncertain with four
pairs. The held-out interval still includes zero.

## W16 · Check sensitivity to calibration samples

From `f1aa8006` own the verified sample comparison, Python and CLI
entry points, tests, contract and W16 evidence. The JEPA width study
needed a separate analysis script to distinguish changes in the
ranking across calibration samples from changes across training seeds.

Check a complete crossing of declared sample labels, paired fits and
test cases. Match every remaining reading label within each case.
Give each case, sample and fit equal weight. Show all sample gaps and
whether their signs disagree. Separate variation by axis and retain
interactions. Estimate uncertainty across fits conditional on the
fixed calibration samples and evaluation panel. Preserve provenance
and the existing restrictions on fit inference. Test missing, null,
repeated, mismatched and shared observations, scale and direction.

Use the existing JEPA experiment as a known-answer test. Rebuild
the two objectives and evaluate eight readouts on each of the same
64 ordinary and sharp scenes with both futures. Keep calibration
data out of the evaluator. Require all weights and errors to match
the retained arrays, all sample means to agree within 1e-9 and the
single sharp-panel reversal to be found without manual filtering.
Check the decomposition and intervals independently, repeat on CPU
in fresh storage, and verify an evaluator-only revision reuses all
12 fits. No new scientific hypothesis or independent sample.

### W16 verification

The new [sample comparison](../../contracts/project-folder.md#calibration-sample-sensitivity)
recovered the original ranking change from the recorded benchmark
runs. On sharp scenes the first calibration sample favored direct
training by 2.46 percentage points and each of the other seven
favored JEPA. All eight ordinary samples favored JEPA.
[Per-sample gaps and effect sizes](w16-calibration.json) retain
relative L2 errors as fractions. The table uses percentage points
for differences and root mean square deviations.

| Fixed panel | JEPA minus direct | Fit interval, 95% | Fit RMS | Sample RMS | Case RMS | Fit × sample RMS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary | −4.47 | [−7.31, −1.62] | 2.48 | 1.22 | 2.47 | 0.98 |
| Sharp | −5.19 | [−9.22, −1.16] | 3.51 | 3.22 | 5.22 | 3.03 |

Both intervals are conditional on the eight specific calibration
groups and 64 fixed cases, assuming approximately normal independent
differences across six seed pairs. This rechecks a previously explored
panel. It adds no independent seeds or evidence for a difference
between widths. Sample effects describe variation among these choices.

At `bb67a27a`, two separate CPU builds each produced 26 runs on
disposable databases. Training saved the family IDs and coefficients
of the eight frozen readouts. Evaluation received only the frozen
artifact and held-out data. The retained reference models and all
96 fitted readouts matched exactly. Per execution, 24,576 measurements
matched the original values exactly. Independent NumPy projections
recovered the seven mean square terms, their sum and the seed
intervals within absolute and relative tolerances of 1e-9.

The first 12 fits took 57.046 summed run seconds. Adding mean absolute
errors to the evaluator used all the same input run IDs, reran 12
evaluations in 23.091 summed run seconds and required no further
build. These are observed process durations from one host with other
work running. They are not end-to-end speed comparisons.

The conditionally paired arithmetic, known orthogonal interactions,
missing readings, nulls, ties, shared fits, damaged products and CLI
parity were exercised along with the uncertainty, v1, matrix and CLI
suites. All 110 tests passed, as did Ruff and whitespace checks. A
200,000-row in-memory check at the reader limit recovered an additive
grid with zero interactions in 0.321 seconds, peak process RSS
148,240 KiB. This excludes opening the project and verifying products.

The local `jepa-calibration-2026-12-28` archive includes project Git
bundles, all products, Tuldok source, reports and replay scripts.
A fresh extraction verified the 418-file manifest, both original
product sets and the revised evaluation. Run
`python audit.py study replay reference` to recheck the evidence.
With a disposable database and the included CPU package list, run
`bash ../repeat.sh /absolute/path/to/cpu/python` inside the extracted
Tuldok source. The viewer passed checks at widths 375 and 1200 for
both panels and all seven choices of individual or averaged seeds.

## W12 · Find case regressions hidden by averaging seeds

At b9d3a54a the matrix reader only lists cases with a worse mean.
Show how many cases got worse for every seed and how many changed
direction. Separately rank up to five cases with at least one worse
seed despite a tied or improved mean, by greatest single-seed harm.
Keep signed differences, measurement groups and exact run navigation.
The matrix reader owns report data, CLI, workspace, contract, tests
and the evidence below. Leave reviews, selections, intervals and
existing rankings unchanged. Describe the observed fits only.

Before acceptance check ties, reversed metric direction, several
groups per case, limits and navigation in both panels. Rebuild the
three B10 quick CPU studies from their preserved bundles in private
storage. Compare every per-seed value with its earlier saved output,
calculate counts and both rankings directly, and check the drill-down
against raw rows. Require exact case IDs, order, values and producers,
zero new builds during inspection and unchanged primary estimates.
Retain projects and measurements. Exercise desktop and phone widths
in a real browser. No GPU or human usability claims.

### W12 results on December 28, 2026

The original reader at b9d3a54a listed five of the 14 decoder
cases that regressed on average. None of those five could show
that local attention improved the mean on `asyncio/subprocess.py@679`
while worsening loss by 0.001221 on seed 17. Seed 29 improved by
0.002642. At 90ada084 this case opens on seed 17 in a separate list.

| Candidate vs control | Cases | Worse mean | Worse both seeds | Opposite directions | Of those, tied or better mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| Local vs full attention | 32 | 14 | 2 | 24 | 12 |
| Gate vs additive conditioning | 10 | 10 | 6 | 4 | 0 |
| Scatter vs gather | 12 | 0 | 0 | 0 | 0 |

These [quick CPU validation checks](w12-cases.json) used seeds
17 and 29. They measure observed changes in negative log likelihood,
energy and endpoint error. They cannot estimate recurrence on new
seeds. The panels and model sizes differ from the GPU studies.
Each CLI report matched the original JSON after removing the new
`seed_agreement` entry. The [independent check](../../../tests/check_matrix_agreement.py)
matched all 696 raw values from the earlier saved evaluations,
checked both rankings and verified all 30 displayed case and seed
pairs against the scores and producer IDs. Reading left the run
history unchanged. The plume reader correctly offered no regression
examples. The private collection has the three Git bundles, all
27 new outputs and the before and after reports. Restoring the archive
passed all 453 checksums, Git history checks and offline product checks.

Use the B10 quick validation bundles and outputs under `SAVED`,
an empty `BASE`, a private PostgreSQL 16 database and fresh storage.
Use CPython 3.12.3 and PyTorch 2.14.0+cpu as in B22. From the checkout,
build each panel at b9d3a54a and keep its `matrix --report --json`
output. Repeat the report on the same products at 90ada084. Run the
test script from the checkout containing this record.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for name in byte-decoder character-flow plume-world; do
    root="$BASE/$name"
    git clone "$SAVED/$name/study.bundle" "$root"
    target=$(basename "$root"/project/benchmarks/*-validation.json .json)
    "$CPU" -m tuldok_project connect "$root/project" python "$CPU"
    "$CPU" -m tuldok_project build "$root/project" "benchmarks/$target" --yes
    "$CPU" -m tuldok_project matrix "$root/project" "$root/design.json" --report --json > "$BASE/$name-before.json"
done
```

From the checkout containing the diagnostic and test, keep the same
database, storage and CPU environment.

```sh
export PYTHONPATH="$PWD:$PWD/tests"
for name in byte-decoder character-flow plume-world; do
    root="$BASE/$name"
    "$CPU" -m tuldok_project matrix "$root/project" "$root/design.json" --report --json > "$BASE/$name-after.json"
done
"$CPU" tests/check_matrix_agreement.py "$BASE" "$SAVED"
```

The matrix, uncertainty and CLI unittest modules passed all 84
tests across the two environments. The default environment skipped
the wave test. It passed with CPU PyTorch. In Chromium,
`python tests/browser_project_matrix.py` exercised both panels at
1440 and 390 pixels. The sample with differences −6 and +5 opened
the second seed, showed both producer traces and retained the
original ranked list's independent controls.

## W20 · Does the JEPA ranking change survive a turn?

Exploratory follow-up to the December 28 plume readout replication.
The pooled effects are known. Before computing the branch results,
fix the following diagnostic on both saved builds. Own this section,
its evidence and the offline diagnostic. No changes to training.

For each of the 12 paired seeds, 64 families and two plume widths,
measure the JEPA minus direct gap in relative gradient error separately
for continuing and turning. Use both magnitude prediction and the
gradient of predicted density. Compute density gap minus magnitude
gap in percentage points. Compare turn minus continue on this change,
keeping both futures of every family together. Report direction counts
and omit one seed or one family at a time. Check whether the two mean
gaps have opposite signs for each width and future. No significance
claims or extra independent fits from the replay.

Verify the saved inventories. Reconstruct every score from forecast
fields with NumPy and compare to the logged values within 1e-9.
Reject missing or duplicate cells, mismatched targets, changed data
and nonfinite values. Require identical diagnostics on the second copy.
Record what the existing research tools could and could not do.

### W20 results on December 28, 2026

The ranking reversed in all four panels. Entries are JEPA minus
direct training in percentage points of relative gradient error.
Negative values favor JEPA. Each column reads the same frozen
forecasts differently. The final column counts paired seeds with
a positive shift from the first readout to the second.

| Width | Command | Predict magnitude | Predict density then take gradient magnitude | Shift | Positive |
| --- | --- | ---: | ---: | ---: | ---: |
| Sharp | Continue | −4.41 | +4.97 | +9.38 | 12/12 |
| Sharp | Turn | −4.15 | +4.89 | +9.04 | 12/12 |
| Ordinary | Continue | −3.77 | +6.24 | +10.01 | 12/12 |
| Ordinary | Turn | −3.40 | +5.74 | +9.14 | 12/12 |

The mean rankings survived dropping any one seed or any one family.
Individual rankings still varied. On sharp turns two seeds favored
direct training even for magnitude. Three favored JEPA for density.
The readout shift was 0.34 points smaller on turns for sharp plumes
and 0.87 points smaller for ordinary ones, calculated before rounding.
Six and three seeds respectively moved the other way. These exploratory
differences cannot establish a general effect of turning. The simulator
reverses the commanded component after eight shared frames.

[Results by seed and omission ranges](w20-futures.json) use the
[offline diagnostic](w20_futures.py) at 81d9ecd0. Both copies matched
on all 18,432 logged observations per build, within 1e-9 of the fields,
and produced identical diagnostics. The [four checks](w20_check.py)
also recovered all 24 pooled seed contrasts, compared omission ranges
to explicit deletion and rejected missing, repeated or altered scores,
mismatched targets and nonfinite predictions. Reproduce with Python
3.12, NumPy and the private `jepa-replication-2026-12-28` directory.
The [replication project](https://github.com/MrScripty/Tuldok/pull/405)
can produce fresh full-profile inputs for the diagnostic.

```bash
export PYTHONPATH="$PWD"
plan=docs/plans/single-computer-ai-research
python "$plan/w20_futures.py" "$replication/study/outputs"
python "$plan/w20_check.py" "$replication" -v
```

**Workflow gap.** The replication's paired report keeps both readouts
and their pooled change. To see whether a second factor changed that
result we still had to reshape the verified scores ourselves. A useful
extension would present the same paired contrast per future alongside
the pooled result, refuse incomplete combinations, and show whether
one training seed or one family can reverse a ranking. Treat futures
as repeated observations within a family.

## W10a · Check how much one paired seed changes a result

At `63aaa6f4` a matrix reports the full paired estimate and a few
poorly performing cases. It takes a separate calculation to see
whether omitting one seed reverses the overall comparison. The matrix
reader owns an inspection-only summary in Python, CLI, service and
Benchmarks, focused tests, the contract, study guide and evidence.
Keep every seed in the primary analysis. Preserve existing intervals,
estimands, review fingerprints and selection. Add no training work.

For each estimated contrast report the number of lower, equal and
higher candidate scores across fit pairs. Average the remaining
paired differences once per omitted seed with the original panel
weighting. Distinguish a reversal from reaching or breaking a tie.
Preserve seed identity and direction, including metrics without a
preferred direction. Withhold the check on incomplete or descriptive
contrasts. The omission range is descriptive and has no coverage claim.

Verify both panels, missing observations, two and 64 seeds, exact ties,
mixed signs, cancellation, reordered seeds and grouped panels. Check
an authenticated desktop and narrow browser with no builds. Reanalyse
the validation and test seed differences from L3, I4 and S2 without
adding trials. Compare all 24 omitted means with decimal arithmetic
to absolute tolerance 1e-12. Distinguish a stable sign from evidence
for generalization. Record the limits of the four-seed examples.

Repeat the W4 CPU study with its original settings, validation-only
selection rule and tolerances. Compare all omissions with the
individual raw case scores. Require 12 fits, eight final evaluations
reusing their original fits, unchanged validation selection identity,
identical second reports and no new runs when repeating either build.

<a id="w10-results"></a>

### W10a results

On December 28, 2026 at `61bc4ebe`, the reader used one paired
difference per verified seed. The new grouped fixture weights a
four-case source and a two-case source equally. Their changes of
+2 and −8 give −3 for seed 2. Seed 5 gives +5. The full estimate
is +1 and omitting seed 5 reverses its sign. A separate fixture
checks that removing a difference of −10¹⁶ leaves +1 intact.
The report leaves the validation review hash calculation alone.

For a secondary check of the original GPU studies, omit seeds 17,
29, 43 and 59 in order. Entries are candidate minus control means
on the remaining three pairs. Lower scores are better on all three
tasks. The largest absolute discrepancy against decimal recomputation
from the published seed differences was below 6.4 × 10⁻¹⁷.

| Panel | Full | Without 17 | Without 29 | Without 43 | Without 59 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Local minus full attention](l3-results.json), validation | +0.028190 | +0.051990 | +0.019233 | +0.016811 | +0.024726 |
| Decoder, test | +0.032924 | +0.062756 | +0.019797 | +0.021739 | +0.027405 |
| [Gated minus additive](i4-results.json), validation | −0.000336 | −0.000318 | −0.000371 | −0.000335 | −0.000321 |
| Character flow, test | −0.000135 | −0.000024 | −0.000185 | −0.000133 | −0.000197 |
| [Scatter minus gather](s2-results.json), validation | −0.593416 | −0.592335 | −0.592955 | −0.593697 | −0.594676 |
| Plume, test | −0.596446 | −0.597523 | −0.597852 | −0.594277 | −0.596131 |

Every omission preserved the sign. The image test advantage shrank
by 82.4% without seed 17. The original decoder and image test
intervals still include zero. No new GPU fits entered this check.
These overlapping subsets cannot supply independent replications.

Repeat the [W4 example](../../../examples/ablation-matrix/) on Linux,
CPython 3.12.3, PyTorch 2.14.0+cpu and NumPy 2.3.5. Use one math
thread and a private PostgreSQL 16 cluster, with CUDA hidden.
The validation commit `3924b75` and test commit `5b2d6bb` refer
to this generated study. All 12 fits used 1,245,184 estimated FLOPs
each. Validation MAE rose 0.016512 with width and fell 0.202749
with ReLU. ReLU advanced under the original rule. The eight final
evaluations reused the selected fits. Test MAE fell from 0.680358
to 0.503640. The four remaining means of paired differences ranged
from −0.182054 to −0.170345. Both repeat builds did no work, both
JSON reports repeated byte for byte and all 33 run IDs stayed fixed.
The NumPy verifier checked 2,560 scores within 4.10 × 10⁻⁷ and
all 12 omissions within 10⁻¹² against the underlying case scores.

Reading the same final report at `63aaa6f4` reproduced all fields
outside the three new `seed_sensitivity` objects. A separate restore
verified all exported products with `tu verify-products`, cloned the
study bundle at `08f82d5` and rebuilt both panels in a new database
with new local settings and storage. All 33 run IDs changed. All 33
product digests matched, as did both stages' estimates, intervals and
omissions. The selection record kept the original digest and correctly
marked the replay as different runs. This was a same-host replay.

With the repository and tests on PYTHONPATH run `python -m unittest`
on `test_tuldok_project_matrix`, `test_tuldok_project_uncertainty`,
`test_tuldok_project_paired_history` and
`test_tuldok_project_http.Contracts.test_matrix_report_accepts_only_design_text_and_panel_selectors`.
53 tests passed. A separate run of all eight matrix design checks
includes the added GPU arithmetic test. Run
`python tests/browser_project_matrix.py` for the authenticated
Chromium verification. Keyboard expansion at 1440 and 390 pixels
showed the correct two remaining means and preserved the run history.

## W8 · Review multi-seed results from Benchmarks

Start `feat/workspace-matrix-report` on main at `6f3f6885`. A researcher
who opens one of the reference studies can inspect individual subjects
but cannot recheck the matrix design and its paired results in the
browser. Let an inspector supply the original design as UTF-8 JSON text.
Require the active benchmark and an explicit finalist for a final panel.
Use only the verified report path. Keep validation and test separate,
preserve the design's number tokens, show the unit of replication,
uncertainty, direction, warnings and worst changes. A report must not
save definitions, launch jobs or turn a descriptive result into inference.

Own the operations, service and matrix modules, the Benchmarks tab and related
workspace styling and script registration, service, HTTP and matrix tests,
workspace browser checks and their tests.yml invocation, project contract,
research guide and ledger.
Keep all previous wire contracts. Test permission, bounded input,
malformed and lossy JSON, changed evidence, mismatched benchmarks and
missing or incorrect finalist. Compare against Python and CLI results
on managed CPU validation and test. Use a real authenticated headless
browser with GPU disabled, check errors and keyboard use, narrow and
wide screens, stale replies and no extra runs. Check an existing
eight-fit study on a read-only path before merging.

### W8 verification

On December 28, 2026, the first two tests found the operation missing.
On Linux with Python 3.12, CPU PyTorch and isolated PostgreSQL 16, the
matrix, service, HTTP, uncertainty and work budget suites passed
155 tests in 247.197 s during development. Rerun on a private database
with the repository and tests on the Python path and CUDA hidden.

```bash
python -m unittest -v test_tuldok_project_{matrix,service,http,uncertainty,work_budget}
python tests/browser_project_matrix.py
node tests/test_workspace_approval_summary.cjs
```

After giving the panel its own format and clarifying the count of fit
pairs, four focused tests, the missing-case check and all 11 HTTP
contract tests passed. The old operation digests stayed fixed. On
the eight original decoder fits, call `Service.call` with inspect
scope, the study design text and benchmarks `span-validation` and
`span-final` (finalist `local`). Each returned field shared with the
original CLI reports agreed exactly, including 21 and 19 worsened
cases respectively and the 43 repeated updates. Run history did not
change.

At `7a8121a7` the authenticated browser check passed in 16.174 s
on the two-pair fixture. It verified both panels, the +3.5 change,
the [2, 5] interval, all six regressions counted, five displayed,
keyboard use and no overflow at 1440 and 390 pixels. No changes to
runs or activity. The first keyboard simulation omitted the Enter
character. An empty list in Chromium's file setter kept the file
selected. The test now confirms an empty selection before releasing
a delayed response. The panel checks the file itself and ignores that
reply. The earlier approval test needed the new script in its VM.
Ruff passed for the changed modules and tests outside app.py.
The same 24 existing diagnostics remained in app.py before and after
the added asset route. No independent participant has tried this yet.

## D6 · Preserve held-out records in default freezes

Reproduced on the working tree based on da1b94b2 with ordinary
annotations, seed 42 and no grouping option. A train-only freeze
reassigned a test example to train. It also accepted an exact copy
of an excluded test example for training. With two different files
carrying the same inline transcript, equal shares placed one in train
and one in test. These cases bypassed the shared allocation logic.

Use the existing connected-source allocator for inputs carrying
split constraints or multiple linked payloads when they affect
placement. Check the whole manifest before selection. Refuse ambiguous
IDs or invalid lines. Preserve ordering for ordinary inputs and
single-destination support for archive members when no assignment
can change. Invalidate earlier plain freeze policies for committed
and scratch products. Leave grouped, temporal and select policies alone.
Verify both legacy and modern paths, direct and transitive conflicts,
unknown independence warnings, single-share archives, selective reuse,
conservation of emitted bytes, and an independent graph on a larger
synthetic corpus. Work in tuldok_project/{steps,freeze_groups,
dependencies,plan}.py, tests/test_tuldok_project_steps.py,
docs/contracts/project-folder.md, this plan and issues.md. Use isolated
CPU, Git and PostgreSQL fixtures.

The 50,000-record fixture references each of 500 source files 100 times.
Within the D6 write set, use the existing bounded file digest cache for
verified input reads and retain separate output verification. Require
one source read per stable file, checks against every supplied digest
and detection of same-size replacements with restored timestamps.

### D6 evidence

2026-12-27, Linux Mint 22.2, Intel Core Ultra 9 275HX, working tree
based on `da1b94b27998`. Python 3.12.3 with CUDA hidden and disposable
PostgreSQL 16. Retested all three original inputs. Both train-only
attempts refused the unavailable test split and named the record
holding the assignment. The two clips could supply only one independent
group. Two unrelated unassigned records kept their previous seeded
order. Duplicate IDs, duplicate JSON keys and a boolean split all
stopped freezing. A standalone `python -S` freeze carried the test
assignment from an unannotated audio clip to a second recording with
the same transcript. An independent text example went to train.

An isolated Git project imported eight files, then froze them twice
using different seeds and changing 3:1 shares to 1:1. The second
freeze reported eight fixed groups and preserved all original split
labels. A request to train on everything failed without altering either
earlier product. Selecting only training records then rebuilt just the
second freeze. Repeating that request ran nothing.

Simulated earlier `whole-content-v2` and `record-paths-v1` evidence
in separate scratch and committed projects. Both marked only the two
default freezes stale. The shared import and the separate select step
remained built. Rebuilding retained the original assignments for these
unconstrained inputs. [Compatibility and usage](../../contracts/project-folder.md#reuse-and-file-identity)
cover the new `whole-content-v3` policy. Explicit group and temporal
policies are unchanged. The input manifest must be valid before any
filtering. Earlier products remain in history.

### D6a repeated media

The 50,000-row test uses 500 synthetic 32 KiB payloads, 100 records
per file and 250 pairs of files linked by matching transcripts only on
excluded rows. Each pair has one excluded row with a fixed assignment.
An independent traversal of adjacency lists keyed by literal bytes
reached all 50,000 records. All 2,500 accepted IDs matched the expected
splits, including cases linked through the other 47,500 records.

Counted source reads by wrapping `steps.sha256_file` and
`integrity._digest` separately from the output checks. Measured
time and peak RSS on separate invocations of
`/usr/bin/time -v python -m unittest test_tuldok_project_steps.Freeze.test_fifty_thousand_records_share_files_and_transcripts`.

| Input verification | Source reads | Bytes hashed from sources | Wall seconds | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| One per record | 50,000 | 1,638,400,000 | 1.53 | 150,804 |
| Cached by path and verified file identity | 500 | 16,384,000 | 1.07 | 152,728 |

The output writer still verifies each placed file. Tests checked each
record's digest on cache hits and detected a same-size replacement
with restored modification time. The existing integrity cache assumes
reliable Linux change times and has finite capacity. Single timings
include fixture creation on a shared machine. These measurements do
not predict performance for long recordings or larger working sets.
Different encodings, undeclared sources and records absent from the
input still require separate leakage review.

With `PYTHONPATH=tests:.` and the temporary cluster environment, ran
`python -m unittest -v` on test_dataset_releases and
test_tuldok_project_{steps,temporal,contamination,curation,dependencies,
plan,inside,integrity}. All 226 passed in 141.702 s. Reran steps,
temporal, integrity, curation and contamination with the cache change
and two new tests. All 133 passed in 75.352 s, for 228 distinct tests
across both runs. Ruff and `git diff --check` passed. No GPU operations.

## D7 · Match decoded image content across projects and the catalog

Two 8 × 8 RGB PNGs of the same pixel array, saved with compression
levels 0 and 9, produced different bytes. At seed 42 the catalog
assigned one component. Project freeze put one in train and one
in test. The cross-split contamination check returned no match.

Share the catalog RGB digest convention. Check decoded pixels for
image records by default in split decisions and contamination checks,
including unselected links. Keep original bytes intact. Expose an
explicit byte-only option for incompatible formats and scientific
measurements. Bound image reads and dimensions, verify identities
before decoding, fail closed for ambiguous inputs and avoid loading
the whole corpus into memory. Record decoder evidence and version
the affected policy. Preserve standard-library operation without
image decoding. Use isolated CPU, PostgreSQL and Git projects, and
headless browser tests with GPU disabled.

Scope covers source_groups.py, dataset_releases.py, tuldok_project/
{image_pixels,freeze_groups,steps,check,plan,dependencies,contamination,
__main__,v1}.py, static/project-workspace/annotate.js,
tests/{test_tuldok_project_image_pixels.py,test_tuldok_project_steps.py,
browser_project_workspace_annotate.cjs}, docs/contracts/project-folder.md,
this plan and issues.md. Check catalog agreement, different compression
and metadata, EXIF orientation, single-pixel and geometry differences,
unsupported and changed files, repeated references, temporal conflicts,
CLI and API reports, workspace settings, selective rebuilds and memory
use for a larger synthetic image collection.

D7a. A single 40 MP RGB PNG reached 727,400 KiB peak RSS in the
first implementation. Avoid full-size copies when no conversion is
needed. Hash consecutive pixel bands in the shared digest routine
and verify equality to catalog values and independent row-wise hashes
at the size limit. Repeat the original measurement on CPU.

### D7 evidence

2026-12-27 on Linux Mint 22.2, Intel Core Ultra 9 275HX, Python 3.12.3,
Pillow 12.3.0, disposable PostgreSQL 16, working tree based on
`da1b94b27998`. CUDA hidden. [The new image checks](../../contracts/project-folder.md#images-saved-in-different-encodings)
use the catalog convention for EXIF orientation, dimensions and RGB
bytes. Pixel links combine with content, source fields and time rules
across the whole input, including excluded examples. The original PNG
pair now fails the two-way split with too few independent groups.
The contamination check reports the earlier leak as `image_pixels`.

In a disposable committed project, built the two PNGs with the byte-only
setting, then used the same run ID for both splits in the CLI and Python. The
reports matched. With `--fail-on-overlap`, the default check exited 3
and the explicit `--skip-image-pixels` check exited 0 with a warning.
Restoring the default in the definition planned only the freeze. It
refused the split and left the prior product readable. Adding a distinct
third image allowed both splits. The two copies stayed together, the
overlap check found no shared images, and a repeat built nothing. Replacing
the saved policy with pre-image evidence required only a new freeze.
Older freeze runs lack evidence of pixel checks, even on non-image
datasets. Their original files stay available.

The [tests](../../../tests/test_tuldok_project_image_pixels.py) cover
catalog agreement, PNG compression, metadata, orientation, alpha,
different geometry, a single changed channel, static GIF, JPEG, BMP
and WebP. They also check hidden bridges, pinned test assignments,
conflicting time windows, animated and damaged files, unsafe paths,
changed bytes before decode, repeated paths and resource limits. The
ten direct product tests passed again with system Pillow 10.2.0.
The standard-library interpreter with `-S` could import the steps
without Pillow and refused a requested decode with installation guidance.

Ran `node tests/browser_project_workspace_annotate.cjs` twice with
headless Chromium and GPU disabled. The checked default preserved the
original definition. Turning it off saved `image_pixels: false` alongside
source fields and time windows. The second run also captured the option
after scrolling in both themes at 1440 × 900 and 1000 × 800. Inspected
the dark 1000 × 800 view. The control and warning were visible without
horizontal overflow.

### D7a memory and scale

Ran `/usr/bin/time -f '%e %M' python -m unittest test_tuldok_project_image_pixels.Pixels.test_stream_1024_rasters_and_find_every_planted_copy`
on 512 uncompressed PNGs and 512 BMPs of 256 × 256 pixels. All 64
planted matches were found and all 448 independent questions remained
unmatched. The combined 67,108,864 decoded pixels represented 192 MiB
of RGB bytes. Creating the fixtures and checking them took 1.46 s
and 75,692 KiB peak RSS in a single run. The checker holds digests
for distinct file encodings and decodes one image at a time.

Separately generated a solid RGB (23, 51, 60) 8000 × 5000 PNG. Ran
the decoder in fresh processes with `/usr/bin/time` and verified
the expected digest by feeding 5,000 rows to an independent hash.
Both produced `67b248a1e0b0dd62e684fb92a8a03f62f9f3b7ef94569b3d48941e1c1a182c67`.

| 40 MP image, same input | Wall seconds | Peak RSS KiB |
| --- | ---: | ---: |
| Full copies and one RGB buffer | 0.57 | 727,400 |
| In-place orientation and hashing consecutive rows | 0.26 | 183,816 |

These are single measurements on synthetic data. Orientation changes
and conversion from other modes can allocate more memory. Different
decoder versions may produce different pixels. The report records
versions, while freshness checks use the policy version. Exact RGB
identity ignores alpha and can miss lossy transformations. It cannot
establish independence without source evidence.

### D7 regression runs

Ran `python -m unittest -v` with `PYTHONPATH=tests:.` and the temporary
cluster environment. The following suites covered 404 distinct tests.

- 309 passed in 169.761 s across test_dataset_releases,
  test_release_preview, test_image_classification_export and
  test_tuldok_project_{steps,temporal,contamination,check,offline_check,
  plan,curation,dependencies,integrity}.
- After adjusting the RGB buffers and single-destination behavior,
  145 passed in 134.730 s across test_tuldok_project_{image_pixels,
  steps,contamination,temporal}, test_dataset_releases,
  test_image_classification_export and test_release_preview.
- After cleaning up the catalog writer's lint findings, 108 passed in
  160.691 s across test_{dataset_releases,caption_exports,
  image_classification_export,text_corpus_export,instruction_responses,
  preferences,frozen_recipe_inputs,frozen_release_authority}.

Also compared six raster geometries with random bytes against the
original catalog digest, including 1 × 1,000,000 and 1,000,000 × 1.
All matched. Ruff passed on the affected Python files, Node syntax
checks passed on both scripts and `git diff --check` passed.

## R6 recovery after application exit

Reproduce a service exit during a PyTorch checkpoint write with the
exited process still awaiting collection. Compare orderly closure and
abrupt loss. Check custodian cleanup, request and run states, explicit
continuation in a new process, lost steps, restoration time, subsequent
examples, updates and final state against uninterrupted CPU training.
Exercise PID reuse, live owners, older records and unreadable process
metadata. Keep public responses stable. Run the relevant launcher,
build, service, sweep, checkpoint, schema and continuation tests with
isolated projects and PostgreSQL. No physical GPU work.

Own `tuldok_project/{builds,launcher,build_requests,sweeps}.py`,
`tests/test_tuldok_project_{continuation,launcher,build_requests,builds,sweeps}.py`,
`docs/contracts/project-folder.md`, this plan and its issue list.

### R6 evidence

On the working tree based on `da1b94b2`, an exited service left a request
running through the replacement worker's ten-second observation window.
The test observed the exit with `waitid(WNOWAIT)`, leaving the PID
allocated. Injecting a different process start time on the same boot
also reproduced stale ownership in runs, requests and sweeps.

New rows store Linux process start ticks alongside PID and boot ID.
The process check recognizes a reused PID and a dead process still
awaiting collection. A dead thread group leader with live workers
does not suffice. Older rows retain a null start time. Reopening a
schema without the three columns restored them and preserved its
existing run. Inaccessible process metadata falls back to the PID
check. A legacy PID reused on the same boot can still appear busy.

During the second save, the test trainer wrote and flushed a partial
state. The graceful service close cancelled both request and run.
Killing only the disposable service left a failed request and an
unknown run. Neither case published a product or left any process
carrying the run ID after custodian cleanup. In both cases the CLI
listed just step 8 (20,510 bytes) and ignored the private write.
Selecting its exact identity in a fresh CLI process repeated eight
microbatches. All 16 subsequent trace rows matched the uninterrupted
control, including sample indices, losses, updates and weight digests.
Steps 16 and 24 matched on every training state value and tensor byte.

| Service exit | Stage (ms) | Trainer restore (ms) | Verify (ms) | Entire continuation command (s) |
| --- | ---: | ---: | ---: | ---: |
| Orderly close | 0.722 | 3.233 | 0.272 | 3.323 |
| Abrupt exit | 0.383 | 2.898 | 0.266 | 2.406 |

Single observations on the tiny CPU example while other tests ran.
Command timing used a monotonic clock around the CLI invocation and
includes startup and the remaining fit. It excludes discovery and time
before the researcher chooses the checkpoint. These tests did not
interrupt the desktop, storage device or host.

Linux, Core Ultra 9 275HX, Python 3.12.3, PyTorch 2.14.0+cpu, PostgreSQL 16,
CUDA hidden, one thread per math library, disposable homes and Git
projects. With `PYTHONPATH=tests:.`, run `python -m unittest -v` on
each group with the `test_tuldok_` prefix. All tests passed.

| Modules | Tests | Seconds |
| --- | ---: | ---: |
| project_builds, project_builds_commands, project_launcher, project_schema_match | 123 | 136.576 |
| project_build_requests, project_service, project_request_status | 100 | 132.348 |
| project_continuation, checkpoints, checkpoint_training, project_sweeps | 73 | 142.114 |

The final two service interruptions also passed with selection taken
from CLI JSON, alongside all three PID reuse cases in 23.357 seconds.

## R6a hold the GPU reservation during cleanup

Check whether a second job can claim the slot after the builder dies
while its command is still responding to termination. Use the standard
library CPU stand-in with a temporary projects home. Require refusal
during cleanup and release afterwards. Keep the lock out of trainer
code. Own `tuldok_project/{builds,launcher}.py`,
`tests/test_tuldok_project_builds.py`, the project folder contract,
this plan and its issue list. Exercise build, estimate, launcher and
serving regressions with stand-ins only.

### R6a evidence

The test killed its disposable CLI builder after the CPU stand-in
installed a termination handler. Before the fix a second process
acquired the GPU lock while the stand-in was handling termination.
Builds and estimates now share the reservation with the custodian
through a single inherited descriptor. The command starts with that
descriptor closed. The same test verified that the command had no
lock descriptor, the slot was busy during shutdown and available
again after the command finished. Simultaneous loss of the custodian
and builder, processes surviving cleanup and physical GPU behavior
remain outside this evidence.

Using the R6 environment and `python -m unittest -v`, the following
groups passed after the reservation change. Prefix each entry with
`test_tuldok_project_`. Across the five groups for R6 and R6a, 342
distinct tests passed. Ruff passed on all nine touched Python files
and `git diff --check` passed. The disposable database held no project
schemas at shutdown.

| Modules or cases | Tests | Seconds |
| --- | ---: | ---: |
| builds.Ownership, builds_commands.Estimates, launcher, gpu_guard | 79 | 58.401 |
| serving, sweeps.Running.test_gpu_sweep_pins_review_and_stops_after_one_failed_device_check, continuation | 50 | 85.039 |

## D8 review transformed images across products

Two changes to the same 8 × 4 raster, a JPEG at quality 85 and a 64 × 32
resize, both passed the D7 audit with zero matches. Add an optional
review to the existing verified CLI and Python comparison. Report
the nearest training witness under a declared thumbnail RMSE cutoff,
separately from direct overlap. Do not merge groups or change assignments.
Retain exact matches, split filters, deterministic ties and explicit
coverage. Refuse over-budget searches without a partial all-clear.

Own `tuldok_project/{image_pixels,near_images,contamination,__main__,v1}.py`,
`tests/test_tuldok_project_near_images.py`, `scripts/check_near_images.py`,
the project folder contract, this plan and issues.md. Check threshold
boundaries, exact and similar copies, selection, repeated images, EXIF,
corruption, missing images, ambiguous collisions, budgets and CLI/API
agreement. Compare every reported candidate, nearest ID and squared
distance with exhaustive arithmetic. On CPU use a fixed seed and
4,096 training images against 1,024 queries. At threshold 5 target
at least 95% recovery of planted JPEG, resize, combined and noise
variants with correct witnesses and under 1% alerts on the 512
independently generated controls. Record time, memory and limitations.

D8a. Seed 65208 passed the arithmetic comparison but found only
87 of 128 resized JPEGs at the fixed cutoff. Check a half-pixel
Gaussian filter after resizing to reduce compression noise. Keep
the same cutoff and gates. Retain the first result, compare both
representations, then check a second corpus with seed 375123. Use
the D8 files. Include a pair that differs in a small meaningful
region to show the risk of treating similarity as identity.

D8b. On 104 repository screenshots reduced to half size and saved
as JPEG, all copies were flagged but two had the wrong nearest ID.
Show the number of eligible training records and up to two alternatives
in distance and ID order. Check every ranking, tie and qualifying count
against exhaustive search, including the screenshots. Keep the D8
write set and thresholds. Preserve the top-one errors in the evidence.

### D8 evidence

Working tree based on `da1b94b2`, Linux, Core Ultra 9 275HX,
Python 3.12.3, Pillow 12.3.0, NumPy 2.3.5 for the independent
calculation, CPU only. [Usage and limitations](../../contracts/project-folder.md#review-similar-images)
cover the CLI, Python and interpretation. Use a disposable PostgreSQL 16
cluster, isolated Git and home directories, CUDA hidden, one thread
per CPU math library and `PYTHONPATH=tests:.`.

```sh
python scripts/check_near_images.py --seed 65208
python scripts/check_near_images.py --seed 375123
python scripts/check_near_images.py --screens
python -m unittest -v test_tuldok_project_{near_images,image_pixels,contamination}
python -m unittest -v test_tuldok_project_{steps,cli,v1,curation} test_dataset_releases
```

The original 8 × 4 case now reports both transformations under
`near_images` and no exact match. A managed freeze with a copy on
the other side returned status `review` and CLI exit 3 with
`--fail-on-overlap`. CLI JSON and Python agreed, and a follow-up
build scheduled no steps. Ambiguity counts, ordering, truncation,
multiple files sharing pixels, invalid data, excluded records, ties
and refusals at the search limits passed. The test groups passed
33 tests in 6.002 s and 147 tests in 143.804 s respectively.

Each synthetic study used 4,096 unique smooth RGB fields and 1,024
queries. The 512 transformed copies consisted of 128 per change.
The control images were independently generated from the same family.
The first unsmoothed implementation agreed with the exhaustive oracle
but missed 41 of 128 combined changes on seed 65208. Calibration on
this seed compared Gaussian radii 0.5, 0.7 and 1 and a smaller 8 × 8
thumbnail. All recovered the combined changes. Kept the smallest
tested blur at 16 × 16 to preserve detail. Seed 375123 used different
source and query images with the same generation process.

| Seed and representation | JPEG quality 75 | Resize | Both | Noise | Alerts on controls | Audit seconds | Peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 65208, unsmoothed | 128 | 128 | 87 | 128 | 0/512 | 3.684 | 150208 |
| 65208, final | 128 | 128 | 128 | 128 | 0/512 | 1.877 | 154712 |
| 375123, final | 128 | 128 | 128 | 128 | 0/512 | 1.880 | 154772 |

The final runs evaluated 2,297,120 and 2,318,936 tile bounds respectively
and just 512 full distances per study. Both agreed with the separate
NumPy calculation over all 4,194,304 pairs per study, with the correct
source ranked first for every planted copy. Each time covers product
verification through report generation. RSS includes fixture creation
and excludes the subsequent NumPy oracle. Single timings on a shared
machine cannot establish a speedup.

On the 104 PNGs in `docs/plans/finding/reports/screens`, the query
was a half-size Lanczos resize followed by JPEG quality 75. The
verified audit took 1.163 s with peak RSS 63,368 KiB. All 104 queries
had candidates, 41 had multiple candidates and 102 ranked the true
source first. The first choice for `digits-controls` was `train-digits`.
For `direct-report` it was `selected-study`. After adding up to two
alternatives, all 104 sources appeared in the first three. All rankings,
distances, counts and ties agreed with the exhaustive check. A small
plus sign and a minus sign also triggered a review. These are reasons
to inspect originals. No accuracy claim extends to photographs, medical
images, arbitrary crops or semantic similarity.

Thumbnail creation alone on 1 × 1,000,000 and 1,000,000 × 1 rasters and
a 6,400 × 6,250 raster preserved known constant RGB values. Process
peak RSS across the three was 180,624 KiB. Ruff passed on all seven
affected Python files and `git diff --check` passed.

## D9 inspect and resolve image overlap

Add optional private offline review from verified products and inspect
the alternative witnesses side by side. Discard embedded metadata, pin
hashes to the inspected files and never overwrite an existing file.
Make scope, truncation, uncertainty and decisions visible. Allow only
explicit positive decisions to supply freeze settings. Keep assignments
and history unchanged until the user edits a definition and rebuilds.

Verify offline headless Chromium at desktop and narrow widths, keyboard
use, alternative navigation, no remote requests, bounded reads, damaged
files, output collisions and repeat decisions. Check transitive joins,
exclusions, changed inputs, fixed and chronological split conflicts,
selective rebuilding and reaudit on isolated CPU products.

Own `tuldok_project/{contamination,image_review,image_pixels,freeze_groups,
steps,check,dependencies,plan,__main__,v1}.py`,
`tuldok_project/image_review.html`, `tests/test_tuldok_project_image_review.py`,
`tests/browser_image_review.cjs`, the project contract, this plan and issues.

D9a. A smaller example limit can leave later candidates unreachable.
Add an image offset in `tuldok_project/near_images.py` and the D9
interfaces. Verify disjoint pages and complete counts. Check the D8b
wrong-first-choice example with the actual review controls and retain
the local example in `d9-review.html` beside this plan.

### D9 evidence

Verified on Linux, Core Ultra 9 275HX, Python 3.12.3, Pillow 12.3.0,
PostgreSQL 16 and Node 24.12.0 on the working tree based on `da1b94b2`.
Used private temporary projects, a separate cluster and product home,
CUDA hidden, CPU math threads set to one and a disposable Chromium
headless profile with GPU disabled. With `PYTHONPATH=tests:.` and
`BROWSER` set to the headless shell executable, run the following.

```sh
python -m unittest -v test_tuldok_project_{steps,temporal,plan,check,dependencies}
TULDOK_TEST_IMAGE_REVIEW=1 python -m unittest -v test_tuldok_project_{image_review,image_pixels,near_images,contamination,v1,cli}
```

The suites passed 207 tests in 186.254 s and 80 in 63.085 s respectively,
287 distinct cases. A final pass of all 11 image review tests in 3.395 s
checked the expanded previews. The initial browser driver sent only a
raw Enter key down event. Supplying its text activated native buttons.
At 1,360 × 900 in light mode and 390 × 844 in dark mode the tests
verified both previews decoded, no page overflow and no remote requests
or script errors while offline. Keyboard selection, resetting a decision,
repeated pairs, alternatives and JSON download passed. No human review
or assistive technology assessment was performed.

The [offline example](d9-review.html) uses the D8b repository
screenshots and a half-size JPEG. The first choice, `train-digits`,
scored 1.1880. The original, `digits-controls`, scored 1.1968.
The browser selected the second pair and only those encoded file
digests appeared in the downloaded freeze settings. Scripted choices
exercise the controls. They do not establish human judgment accuracy.

In a separate committed project the first freeze put a similar pair
across train and test. The CLI flagged the pair and returned 3.
Python and the CLI exported the same report and preview data. Adding
the downloaded settings to the original freeze rebuilt only that
dataset. Rechecking returned `no_match` on the new split, preserved
the historical finding and reused both products on the next build.
The browser never wrote the definition. Tests also verified propagation
through an unselected bridge and refused missing images, duplicate links,
fixed split conflicts and chronological conflicts. Review settings are
bound to file bytes. Generating suggestions never changes an assignment.

Permission mode 0600, no replacement even through an existing symlink,
metadata removal, safe markup encoding, substituted bytes, excessive
preview size and two nonoverlapping pages passed. The offset changes
only displayed examples. Each case still shows at most three ranked
training images. A changed corpus or changed threshold requires a new
review. [Usage and remaining limits](../../contracts/project-folder.md#resolve-image-pairs-offline).
Ruff on the touched Python files, Node syntax and `git diff --check`
passed. The disposable cluster had no project schemas left.

## R12 · Measure when a continued run makes progress

The recovery maintainer owns continuation.py, builds.py, GPU guard
callback composition, CLI and workspace run details, the folder contract,
focused tests, this record, issues.md and r12-progress.json. Starting
at b3cacd76, the trainer restore time excludes startup and repeated
updates. Observe the first logged step seen beyond the checkpoint and
the first beyond the parent's last logged step. Start the clock before
staging. Keep the two thresholds distinct. Sample on launcher ticks and
at exit. Preserve GPU stops, cancellation and all verification checks.
Only a confirmed restoration can carry these observations.

Check sparse and damaged logs, missed ticks, unconfirmed attempts,
unknown parent progress and desktop and phone layouts. Repeat the
50.56M decoder CPU recovery with CUDA hidden, one math thread, two
allowed CPUs and at least 6 GiB free. Require the uninterrupted trace,
two or more repeated updates, identical weights, evaluation and reuse.
Check observed steps against the saved log and both times against the
enclosing continuation command. No timing advantage is assumed.

### R12 results on December 28, 2026

The sparse trainer test at b3cacd76 reproduced the missing observation.
The builder now samples a bounded tail of the continued run's metrics
at each launcher tick and on return, stopping after both applicable
observations. It checks the device first. The two optional fields in
the [run details](../../contracts/project-folder.md#continuing-training-from-a-checkpoint) reach the CLI,
service and browser only after verification and trainer confirmation.

The [R10 protocol repeated with progress readings](r12-progress.json)
used the B16 decoder sources, Linux, CPython 3.12.3, CPU PyTorch
2.14.0 and disposable PostgreSQL 16. The control and managed commands
ran on CPUs 4 and 6 while other tests ran on the same machine.
Staging 606,915,037 bytes took 0.688 s. The trainer reported 0.916 s
for restore. From the start of staging, the builder first saw step 25
at 6.743 s and step 27 at 10.247 s. The latter passed the interrupted
run's last logged step of 26. Both steps occurred in the child log,
1.835 and 5.356 s after logger creation. Both observations fell inside
the 52.267 s continuation command. Polling can miss intermediate steps.
One run cannot measure a speedup or predict GPU latency.

The first 26 and last 24 updates matched the 48-update control exactly,
including the two repeated rows. Final weights, all 32 validation
scores, case ordering and generated artifacts matched. Committed,
staged and working edits survived continuation from the original
commit. The final plan requested no work.

Repeat with the B16 CPU environment, a new directory and a disposable
database. Run the two private volume tests separately under the R8
8 MiB tmpfs procedure. The 134 continuation, guard and launcher tests
passed across these runs, along with 22 decoder and 19 Node tests.
The browser confirmed step 5 past checkpoint 4 with no observation
past parent step 6 at widths 1440 and 390. Ruff and whitespace passed.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests"
taskset -c 4,6 python -m scripts.benchmark_recovery "$BASE/recovery" --parallel-edits --by-step
python -m unittest -q test_tuldok_project_continuation test_tuldok_project_gpu_guard \
  test_tuldok_project_launcher test_tuldok_decoder_benchmark
node --test tests/test_project_author.cjs
node tests/browser_project_workspace_training.cjs
```

## R10 · Plan continuation by run and step

At `4908b956` a CLI user must transfer the recipe, 32-character
attempt ID and 64-character manifest identity alongside the step.
The normal run view shows only the latest step. Expose a shorter
planning path, retaining the exact selection and explicit review.
The CLI maintainer owns tuldok_project/__main__.py, continuation.py,
tests/test_tuldok_project_continuation.py, the project folder
contract, docs/research-projects.md, this ledger and issues.md.

Require a named run or unique prefix and an explicit whole step.
Resolve only an interrupted committed recipe. Show recent steps and
an actionable preview. Never automatically choose the newest, infer
a parent revision, deserialize state, approve or launch during
planning. Use the same existing plan and saved review as the full
identity command. No new build option or public JSON fields.
Use a private cluster on CPU to compare both selectors, exercise
multiple saves and an earlier choice, refuse bad input and changed
checkpoints, continue through a saved review, and retain explicit
original-commit recovery. Check ordinary build and run commands.

Extend scripts/benchmark_recovery.py with an opt-in comparison for
the 50.56M CPU decoder. Keep the existing modes. Before launching
the shorter review at step 24 require identical saved plans including
the original trainer commit. Preserve committed, staged and unstaged
edits through launch. Require exact trace, weights, 32 validation
scores and final reuse against the existing R7a checks. Record
r10-review.json here. One pair measures agreement only, with no
claim about researcher effort or timing.

### R10 results on December 28, 2026

The first CLI checks failed before parsing the option, then again
at the check for an empty target list. Both now pass. On Linux with
CPython 3.12.3, a disposable PostgreSQL 16 database and CUDA hidden,
129 tests passed with two private-volume tests skipped. Use
`PYTHONPATH=tests:.` and `python -m unittest -q` with
test_tuldok_project_continuation, test_tuldok_project_cli,
test_tuldok_project_build_requests and test_tuldok_project_builds_commands.

The [50.56M decoder](r10-review.json) used the CLI and harness from
`af222de4` against the pinned L3 training sources. The current
budget module changes the prepared source identity, so the original
source check refused it. In a separate export, restore that one
historical file and require the entire source digest to match L3.
Use the B1 CPU environment and a disposable local database. Set
TREE and OUTPUT to new paths outside Git. From the Tuldok repository
run the following with a trusted checkout.

```sh
mkdir "$TREE"
git archive af222de4 | tar -x -C "$TREE"
git archive d279b61e tuldok_log/work.py | tar -x -C "$TREE"
cd "$TREE"
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m unittest -q test_tuldok_decoder_benchmark
python scripts/benchmark_recovery.py "$OUTPUT" --parallel-edits --by-step
cmp "$OUTPUT/explicit.json" "$OUTPUT/review.json"
```

The two saved reviews matched byte for byte. With an explicit
original commit, a 12-character prefix and step 24 selected the same
parent and checkpoint. The run stopped at 26. The child repeated
two updates and matched the control through 48 including all 32
validation scores. The three later trainer versions were unchanged
and the later draft still needed a build. Evaluation with the original
trainer left zero pending builds. This is one agreement check on
historical trainer inputs. No time or ease-of-use advantage follows.

## R7 Continue training after moving to another experiment

Offer the interrupted run's exact commit as an explicit choice in
`tuldok_project/{continuation,snapshot,plan,builds,build_requests,operations,v1,__main__}.py`
and `static/project-workspace/{actions,tabs,screens}.js`. Keep the
current checkout policy by default. Verify the original Git object, source
archive, inputs and runtime again. Preserve the checkout and any existing
current product. Exercise saved plans, approvals, tampering, PyTorch CPU
equivalence and workspace selection in `tests/test_tuldok_project_continuation.py`,
`tests/browser_project_workspace_training.cjs` and associated workspace
tests. Record the contract in `docs/contracts/project-folder.md` and
`examples/continuation/README.md`. Check that Git status and HEAD do not
enter dependency checks or approval for the selected parent commit.
Document the exception to the ordinary checkout requirement in
`docs/decisions/project-finished-commands.md`.
Preserve both published version 2 digests. Use version 3 for the
new input field. Check local, agent and HTTP validation in
`tests/test_tuldok_project_http.py`, and exercise older servers in
`static/project-workspace/adapter.js` and the workspace approval tests.

### R7a Reference decoder while developing the next trainer

Extend `scripts/benchmark_recovery.py` with an optional `--parallel-edits`
run in the disposable CPU repository. Keep R4a available. Cancel after
update 26 and commit an incompatible trainer, then make different staged
and unstaged drafts after review. Require the step 24 checkpoint to
resume through 48 with the approved original commit. Verify HEAD, index
and draft bytes after training and require the normal plan to recognize a
stale recipe. Restore the original source in a new fixture commit for
evaluation. Check the complete trajectory, checkpoint, named tensors,
scores, case ranking and artifacts against B1, with no dataset rebuild.
Record `r7-recovery.json`, update `tests/test_tuldok_decoder_benchmark.py`
and document the command in `examples/byte-decoder/README.md`.

### R7 and R7a results

Verified on the working tree based on `da1b94b2` with a Core Ultra 9
275HX, Linux Mint, Python 3.12.3, CPU PyTorch 2.14.0 and disposable
PostgreSQL 16. The original checkout policy refused the altered trainer.
The new CLI and service tests initially failed because the option and
field were absent. A stricter test then caught a read of HEAD while
verifying the reused data producer. The selected mode now compares the
producer's commit with the interrupted run's commit, and rechecks the
delivered files against the recorded dependencies.

Use **Review with original code** or [select the exact parent commit](../../examples/continuation/README.md#continue-a-project-recipe).
Ordinary launches keep their clean checkout check. Tests covered a later
commit between review and approval, independent staged and unstaged drafts,
an existing product, a rebuilt dataset, a missing Git object, eviction
before launch and damage during training. The CPU PyTorch example restored
accumulated gradients at step 8 and matched the control's trace and tensor
bytes at 16 and 24. The original input runs, project definition, connected
runtime and local Git objects remain required. Arbitrary external reads
by the trainer remain outside the archive guarantee.

Adding the field directly to version 2 would have changed two published
contracts. Compared the previous registry in a temporary package with
the revised registry via `agent_api.capabilities` and `negotiate`.
All 128 prior contract objects matched. The only additions were
`project.plan` and `project.request_build` version 3. Either older peer
negotiated version 2. Two new peers selected 3. The browser refused to
send the new field to an older server. A test initially expected only
two versions in the operation list. It now checks all three, including
the two preserved version 2 digests in the contract suite.

With GPU visibility disabled, one CPU math thread and the disposable
database, 389 distinct Python tests passed across the following suites.
The final contract and continuation checks include the version 3 change.
Node 24 passed 18 tests. The Chromium test passed with GPU acceleration
disabled at 390 and 1440 CSS pixels, including the original-code selection,
reload, deferred approval, restoration report and link to the parent.
Ruff, Node syntax and `git diff --check` passed.

```sh
export PYTHONPATH="$PWD/tests:$PWD"
python -m unittest test_tuldok_project_{build_requests,builds,builds_commands,dependencies,v1,service,cli}
python -m unittest test_tuldok_project_{continuation,snapshot,plan,completion,http.Contracts,http.Requests}
python -m unittest test_tuldok_decoder_benchmark
node --test tests/test_workspace_approval_summary.cjs tests/test_project_author.cjs
node tests/browser_project_workspace_training.cjs
python scripts/benchmark_recovery.py NEW_DIRECTORY --parallel-edits
```

The [R7a report](r7-recovery.json) records the seed 17, 50,563,072
parameter control and managed run. The control matched [B1](b1-cpu.json).
Cancellation after 26 left a 606,915,037 byte checkpoint at 24. Review
took 0.84 seconds, staging 1.66 seconds, trainer restoration 0.98 seconds
and post-run verification 0.56 seconds. These are single observations
on a shared host during regression tests. They do not establish throughput.
Both passes over updates 25 and 26 and every subsequent update through
48 matched the control. A separate direct comparison of the two SafeTensors
files verified the names, shapes, types and bytes of all 132 tensors.

The trainer at `7f371e81` ran while HEAD remained at `52d127e6`.
The committed, staged and working file IDs were identical before and
after the continuation. The ordinary plan correctly classified the
recipe as out of date. Only after checking these conditions did the
benchmark commit the original source again in its temporary fixture
for evaluation at `e0101083`. The dataset ran once. The 32 observations,
ranking and artifacts matched the control. The final plan needed no work.
This verifies historical training recovery. The ordinary evaluator
still requires compatible sources. It does not evaluate an arbitrary
historical product against incompatible code.

## G8 Compare measured training budgets in Train

The run drawer currently gives one eight-hour estimate. Expose the same
forecasts as the CLI in a read-only `training_budget` operation. Compare
measured batch, context and precision choices, a time or work target,
scheduled phases and storage, and exact decimal FLOP ceilings. Offer
bounded matching run discovery. Check a forecast against a separate
observation. Show when runtime, device, data or thread controls differ
without exposing environment values. Refuse mismatched input or thread
controls for forecast verification. Make stale answers unusable.

Own `tuldok_project/{work_budget,operations,service,__main__}.py`,
`static/project-workspace/{training,tabs,base.css}` (JS modules and CSS),
`tests/test_tuldok_project_{service,http,compute,work_budget}.py`,
`tests/browser_project_workspace_training.cjs`, the project contract,
work-budget example guide and these planning files. Compare the served
answer with Python and CLI results on disposable PostgreSQL. Exercise
permissions, missing and partial pilots, invalid changes and no new
builds. Check the original contract set, CPU trainer and browser at
mobile and desktop widths with GPU acceleration disabled.
Record a prospective check in `g8-pilots.json` alongside this plan.
Use four 122,880-token CPU pilots from the example and save the
one-hour, 1,228,800-token forecast before the longer reference run.
Require the CLI, service and Python responses to agree on forecast
and error, with no extra run or private environment fields returned.
Keep the signed errors even for poor predictions. This check tests
agreement and exposes uncertainty on a shared host.

### G8b Variation across repeated pilots

The [first forecast](g8-pilots.json) took a 1.335 s measured window
and predicted 16.089 s for the longer run. It took 8.842 s, a miss
of +81.96% relative to observed elapsed time. Fixed output matched
exactly. Retain this failure against G4's 30% time gate.

Extend G8 in the same files and `tuldok_project/v1.py` with an explicit
repeat mode. Use 3 to 16 distinct matching pilot commands and a work
target. Preserve individual predictions and report minimum, median,
maximum and the count fitting the time budget. These are observed
projections, with no statistical coverage guarantee. Reject different
commands, sources, inputs, environments, measurement windows or controls.
Allow an independently observed duration with matching code and work
controls. Check the median and range with deterministic clocks and
exercise it through the browser.

Reuse the first G8 pilot and run four more identical 160-step CPU trials.
Forecast a new 1600-step run before starting it. Compare the median
against the same 30% time error threshold and 10% fixed output threshold.
Report all five estimates and any miss in `g8-repeat.json`. Use a single
thread, same project, no changes to host scheduling and no GPU.

### G8 results on December 27, 2026

In the working tree based on `da1b94b2`, the CLI, Python and read-only
workspace operation agreed on the projections and observed errors.
The [work budget guide](../../../examples/work-budget/README.md) gives
the commands. On Linux Mint 22.2, Core Ultra 9 275HX, Python 3.12.3,
PyTorch 2.14.0+cpu, PostgreSQL 16, CUDA hidden and one math thread,
run the reference, wide, short and mixed shapes before the longer run.
Each measured 122,880 tokens. Save the one-hour forecast for 1,228,800
tokens. Use the reference command for four additional pilots, save a
second forecast with `--repeats`, then run the longer command again.
All ten trials had a 60 second cap.

| Forecast | Predicted seconds | Observed seconds | Error relative to observed | Fixed output error |
| --- | ---: | ---: | ---: | ---: |
| [First reference](g8-pilots.json) | 16.089 | 8.842 | +81.96% | 0 B |
| [Median of five](g8-repeat.json) | 7.454 | 12.503 | −40.38% | 0 B |

The individual repeat estimates were 16.089, 9.783, 7.454, 6.934
and 7.245 seconds. Both actuals retained 185,425 bytes. Linear growth
overestimated each by 1,668,825 bytes. An independent recalculation
from the saved window durations and pilot elapsed times reproduced the
signed errors. Both fixed output projections passed the 10% criterion.
Both time forecasts missed 30%. The range describes these pilots only.
Next compare longer windows interleaved with held-out runs under recorded
CPU contention. Keep GPU calibration separate.

Tests first reproduced acceptance of mismatched input runs and thread
limits. Checks now refuse those observations and expose only control
names. Repeat checks also require matching recorded sources, settings
and commands for pilots. The previous 130 project contracts matched
exactly. The only new contract was `project.training_budget` version 1.
Chromium with GPU acceleration disabled at 390 and 1440 CSS pixels
checked downloaded JSON against CLI results, exact FLOP counts, missing
phases, repeats, stale replies and no new job. Node passed 18 tests.

```sh
export PYTHONPATH="$PWD/tests:$PWD"
python -m unittest test_tuldok_project_{compute,work_budget,matrix,service,v1,http,memory}
node --test tests/test_workspace_approval_summary.cjs tests/test_project_author.cjs
node tests/browser_project_workspace_training.cjs
```

## G25 · Review storage across a whole build

At `389345df` a plan compares the larger of two independent totals to
free product space. This can miss a fit with a declared limit and a
different step with an estimate. It also counts a benchmark limit
once even when several subjects need work and omits per-trial sweep
budgets. The plan maintainer owns capacity advice in tuldok_project/plan.py,
workspace display in actions.js, plan, command, sweep and browser tests,
the project contract and these records.

Reproduce a mixed shortage on CPU. Check the larger available figure
per pending step, counting the actual number of scheduled subjects
for a per-run limit and the trial cap for a sweep. Count a whole-step
estimate once. Show incomplete coverage and uncertain capacity. Keep
the existing step totals, approval, defaults and execution unchanged.
Verify reuse, blocked work, estimates, equal free space and partial
plans. Exercise live CLI and service plans with private PostgreSQL
and a real browser including the eligible path. Simulate low capacity
without filling the disk. Check the arithmetic on a multi-fit study.

### G25 verification

On December 28, 2026 the original review missed both a 3,010,000,000
byte plan with one byte less available and a three-trial sweep at
2 GB per trial with 5 GB free. Both now warn. Changing free space
alone preserved the review ID. A two-subject benchmark counted both
launches initially and only the changed fit's evaluation on a rebuild.
The CLI counted a benchmark estimate once. The eligible plan showed
capacity with exclusions still collapsed.

On Linux with Python 3.12.3 and private PostgreSQL 16, 238 tests
passed across the seven modules below. Chromium passed both themes
in the workspace actions journey. After refining the shortfall wording,
nine focused tests passed at `70db43e2`, including a new blocked step
check. Ruff and the whitespace check passed.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m unittest test_tuldok_project_{plan,builds_commands,service,sweeps,build_requests,check_trials,cli}
node tests/browser_project_workspace_actions.cjs
```

For an execution check, follow the [plume study](../../../examples/plume-world/)
using `--profile pilot` in a new Git project with one thread per math
library and PyTorch 2.14.0+cpu. Save the CLI JSON plans before building.
Match each build step and pending subject against the run directories
listed by `tu products PROJECT --json`. Sum file lengths in each run
directory after completion. All 13 launches matched the plans.

| Panel | Pending launches | Declared step total | Capacity check | Files after completion |
| --- | ---: | ---: | ---: | ---: |
| Validation | 1 dataset, 4 fits, 4 evaluations | 1.2 GB | 1.8 GB | 113,978,645 bytes |
| Final | 4 evaluations | 0.2 GB | 0.8 GB | 32,076,206 bytes |

All four fits reached 1,200 updates. The independent verifier matched
the direct gather fit at seed 17. Both repeated plans had zero work.
The budget measures exposure to declared limits. The file counts
exclude transient peaks, database storage and filesystem overhead.

Also prepared each full `study` profile with simulated CUDA package
metadata as in the example tests, then saved its validation matrix and
ran `tu plan`. No CUDA device was used. With approximately 11 GB free,
all three printed warnings. The decoder allowed 0.1 GB for data, 3 GB
per fit and 0.1 GB per evaluation, or 24.9 GB across eight fits and
eight evaluations. Image and plume each allowed 0.2 GB for data, 2 GB
per fit and 0.2 GB per evaluation, or 17.8 GB. The raw step totals
remained 24.2 GB and 16.4 GB respectively.

## G8c Deadline checks at high throughput

On `fix/research-budget-capacity` based on `c2afa47e` from PR #312,
check whether omitting an oversized capacity from JSON also loses
the deadline verdict for an ordinary target. Own the calculation in
`tuldok_project/work_budget.py`, its tests in
`tests/test_tuldok_project_work_budget.py`, the project contract and
this ledger. Require the same result for plain, scheduled and costed
pilots, including their repeat totals. Keep unmeasured phases unknown.
Keep unsafe counts out of run records, forecasts and scheduled output.

### G8c evidence

The three fixtures each projected five seconds for a target of
1,200,000,000,000 units. Before the change each returned an unknown
verdict for eight hours. The capacity exceeded the JSON safe integer
limit, so the repeat total counted no pilot as fitting. The correction
compares exact integers before reporting bounded counts. All three
formats now count three of three repeats within time. An unobserved
phase still gives an unknown result. A separate test moved a five-second
deadline by one nanosecond on either side of the largest supported
target and checked the exported counts and verdicts.

On the isolated CPU profile used for the PR, run
`python -m unittest test_tuldok_project_{work_budget,compute,memory}`
with the repository and tests on `PYTHONPATH` and disposable PostgreSQL.
All 44 tests passed. After adding the nanosecond boundary case,
all seven `test_tuldok_project_work_budget.Observations` tests passed.
Ruff and Git whitespace checks passed. G8b calibration remains open.

## G9 Check training forecasts against fresh commands

Work on `feat/research-forecast-calibration` from PR #313 at `f1216dcd`.
G8b left a 40% miss with no breakdown. In `tuldok_project/work_budget.py`,
`tuldok_project/__main__.py` and `static/project-workspace/training.js`,
report signed error relative to elapsed time and separate measured work
from the rest of the command. Preserve the median of totals, including
ties and even sample sizes. Require the components to add to the error.
Cover zero duration, schedules, comparison controls and older responses
in `tests/test_tuldok_project_{compute,work_budget}.py` and
`tests/browser_project_workspace_training.cjs`. Update the project contract.

Add a reproducible CPU check in `examples/work-budget/calibrate.py`,
its README and `tests/test_tuldok_budget_calibration.py`. Record results in
`g9-calibration.json` here. Run four rounds on the same shared host using
the unmodified G8 trainer with FP32, batch 8, context 96, seed 1729,
five warmup steps, one math thread and a 60 s cap per trial. Interleave
three short (160 steps) and three longer (640 steps) pilots. Reverse
the starting order on alternate rounds. Save each median forecast
before observing a fresh 1600-step command. Compare both medians and
the first short pilot against that same observation. Record pilot cost,
host CPU pressure when available, and signed errors for every round.
No retries for poor estimates. Use fresh storage, CPU-only PyTorch,
disposable PostgreSQL and no changes to host scheduling.

For each strategy require under 30% absolute time error and under 10%
fixed output error in every round. Recommend the extra pilot work
only if the longer strategy also lowers median absolute percentage
error against both shorter alternatives. Report its cost even then.
These are descriptive checks on one short CPU task. A separate GPU
study and sustained workloads remain required.

### G9 evidence on December 27, 2026

The calculation and protocol were committed in `444c3054`. The
[driver](../../../examples/work-budget/calibrate.py) ran from the working
tree and was committed unchanged in `bb1c1928`. The G8 trainer hash matched.
Used Linux Mint 22.2, Core Ultra 9 275HX, Python 3.12.3, PyTorch 2.14.0+cpu,
PostgreSQL 16, local scratch storage, CUDA hidden and one math thread.
Use the private CPU interpreter, disposable database and project home
described in the [example](../../../examples/work-budget/README.md).

```sh
export PYTHONPATH="$PWD/tests:$PWD"
python -m unittest test_tuldok_project_{compute,work_budget,memory}
node tests/browser_project_workspace_training.cjs
python examples/work-budget/calibrate.py NEW_DIRECTORY --run
python -m unittest test_tuldok_budget_calibration
```

[Raw results](g9-calibration.json) include 28 unique commands, their
order and 12 checks against four observations. Each row below uses
those same four observations. Cost is summed command time across rounds.

| Strategy | Pilot cost (s) | Median absolute error | Worst absolute error | Fixed output error |
| --- | ---: | ---: | ---: | ---: |
| First 160-step pilot | 14.699 | 0.388% | 1.737% | 0 B |
| Median of three 160-step pilots | 44.492 | 0.462% | 1.481% | 0 B |
| Median of three 640-step pilots | 57.210 | 0.144% | 0.839% | 0 B |

Observed seconds were 6.896, 6.918, 6.924 and 7.049. In the fourth
round the first short pilot underestimated measured work by 0.041 s
and outside time by 0.082 s. The two terms explain the 0.122 s miss
to rounding. Linux CPU pressure during calls ranged from 0.063% to
0.383% of wall time. These measurements cannot establish what caused
the G8 misses on the earlier host session.

All strategies passed both accuracy gates. The longer pilots met the
criterion for improved median accuracy but cost 3.89 times as much as
one short pilot. Their 57.210 s total also exceeded the 27.787 s spent
on the four held-out commands. On jobs this small one short pilot was
sufficient for the stated tolerance. There is no evidence here for
changing the default or extrapolating overnight. Next check costs and
checkpoint cadence on the 50.56M decoder and retain the GPU gate.

Before the implementation the new tests lacked the timing breakdown.
Afterward 46 focused Python tests passed and Chromium verified both
new and earlier responses at 390 and 1440 pixels with GPU acceleration
disabled. All 12 CLI checks reproduced the saved Python forecasts and
errors. The four protocol tests also recomputed the signed components
from raw times and checked the trial order, costs and threshold decisions.
Ruff, Node syntax and Git whitespace checks passed.

## G23a · Verify CPU decoder compatibility after the budget change

At `4908b956` the CPU source check fails on the B1 interpreter.
G23 changed tuldok_log/work.py, part of the prepared source tree,
after L3. The decoder benchmark maintainer owns the source lookup in
scripts/benchmark_decoder.py, tests/test_tuldok_decoder_benchmark.py,
g23a-decoder.json, this plan and issues.md. Keep the historical
records and fail closed on unverified sources. Run the L2 protocol
again in an isolated database. Require eight complete fits with B1
data, traces, weights, scores, generations and case ordering intact.
Require a single checkpoint digest in each mode and correct refusal
of altered evidence. CPU timings are incidental to these checks.

The unchanged L2 command also refused the shared benchmark runner
after `d00e7a78`. The device and interpreter parameters default to
the same CPU commands. Pin that reviewed runner alongside the B1
digest in both decoder entry points, including
scripts/benchmark_decoder_recompute.py. Save the selected digest
with new measurements. Verify the exact old harness for old records.

### G23a results on December 28, 2026

The [eight fits](g23a-decoder.json) at the prepared source digest
`048debe9` agreed with L3 (`d343c306`) in both modes, including
the checkpoints. The G23 change altered the copied log helper.
It left the trainer's continuation key intact. All 48 updates,
32 validation observations, model weights, generations and case
rankings agreed with the original B1 evidence. Peak trainer RSS
was 1,283,960 KiB. Other tests ran concurrently. Use these times
only as context for the compatibility check.

Run from `fc32cf01` with the B1 CPU packages and interpreter,
private PostgreSQL 16 and a fresh destination outside Git on Linux.
The runner digest in the report identifies the exact shared code.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python scripts/benchmark_decoder_recompute.py "$NEW_DIR" --core 4
python -m unittest -q test_tuldok_decoder_benchmark
```

All 19 decoder checks passed. A temporary merge with the other
eight branches caught another runner change in `af1d57b5`.
The new wrapper is optional and disabled for CPU preparation.
The combined source check produced the same prepared digest with
that version. After pinning it explicitly at `793616e8`, all 72
combined checks passed across decoder, restart, local tracking,
baseline, GPU benchmark, CUDA declaration and by-step planning
tests. The measured report remains bound to its own runner.

## G25a · Check overnight forecasts against the pilot's stopping limits

At `63aaa6f4` the budget reader projects eight hours of work from
a trial that defaults to stopping after one minute. The training
budget maintainer owns the reader, CLI and Train displays, their
tests and contract. Keep requested hours and historical estimates
unchanged. Compare them with the limits from the saved run definition,
using launcher defaults where applicable. Include work achievable
within both time bounds. Warn when scheduled retained output alone
exceeds the disk limit. Never imply peak disk or memory fit.

Use an isolated CPU trial, deterministic phase arithmetic, and Train
at 390 and 1440 pixels. Require exact agreement across CLI JSON,
service and Python, including after editing the working definition.
Check equality, a partial next step, unavailable phases, default
limits, fixed overhead and unchanged run inventory. Exercise the
observed, repeated and matched compute paths. Keep private settings
out of the forecast. Do not launch a job or change a limit on read.

For a prospective check run the CPU work-budget decoder for 160
measured steps with a 10 s pilot limit. Use the example's FP32
batch of eight, context 96, scheduled validation and snapshots and
declared compute. Request three times the estimated step capacity
at the cutoff, capped at 10,000 steps. Save the eight-hour forecast
before a separate command with a 120 s limit. Require a warning
if only the original cutoff would prevent completion, the same
projection after observation and exact retained output prediction.
Record whether the longer fit actually exceeded the original limit.
Only this check changes the command duration and allowed wall time.

<a id="g25-results-on-december-28-2026"></a>

### G25a results on December 28, 2026

At `63aaa6f4` the one-minute trial fixture projected one million
tokens within eight hours and supplied no cutoff check. At `55c48087`
the forecast still reports the requested budget and separately flags
the original launch limit. Editing the working definition to allow
12 hours left the pilot limit at 60 seconds. In headless Chromium,
Train showed both time and disk conflicts at 390 and 1440 pixels.
Its download matched CLI JSON. The run inventory stayed unchanged.

The [prospective check and observation](g25-limits.json) used Linux,
CPython 3.12.3, PyTorch 2.14.0+cpu, one thread, hidden CUDA and private
PostgreSQL 16. Follow the [CPU pilot](../../../examples/work-budget/)
with names `pilot` and `longer`. Append `--scheduled --count-flops`
to each training command and use the limits above. Count 768 tokens
per step. Before the second command, use `tu budget project "$PILOT"
--hours 8 --units 2011392 --json`. Afterward add `--actual "$LONGER"`.
The projections matched exactly.

| Quantity | Pilot | Longer fit |
| --- | ---: | ---: |
| Timed steps | 160 | 2,619 |
| Command limit in seconds | 10 | 120 |
| Observed seconds | 4.212 | 27.680 |
| Output bytes | 370,850 | 5,006,475 |

Enumerating steps from the pilot's elapsed time less phase costs,
then adding each validation and snapshot when due, gave 9.99834 s at
873 steps and 10.00579 s at 874. The forecast reported exactly
670,464 tokens at the cutoff. It warned that 2,619 steps would exceed
10 seconds even though the target fit in eight hours. Scheduled
output matched the final weights plus 26 snapshots exactly. Time was
12.45% low at 24.234 s. Other CPU tests overlapped. This short trial
does not measure overnight accuracy, peak disk usage or GPU behavior.
Restoring an archive to fresh storage and running both commands
directly reproduced all 29 weight files byte for byte.

Run `python -m unittest` with the repository and tests on PYTHONPATH,
the private database and the modules below. All 88 tests passed.
Use `node tests/browser_project_workspace_training.cjs` for the
workspace checks with headless Chromium.

- `test_tuldok_project_work_budget`
- `test_tuldok_project_compute`
- `test_tuldok_budget_calibration`
- `test_tuldok_project_trial`
- `test_tuldok_project_http.Contracts.test_training_budget_is_an_inspection_with_exact_flop_strings`

## G23 · Forecast growing logs and rotating checkpoints together

At `70433074`, scheduled output holds everything outside measured
phases fixed. A pilot with two live saves and a per-update trace
can therefore predict no growth for thousands more updates. The
image and transport studies publish no save schedule. Their short
sizing profiles also use a different save interval from full fits.

Extend the private WorkMeter report with opt-in measured step output.
Keep v1–v4 behavior, recovery prefixes and the public budget operation.
Own tuldok_log/work.py, the project budget calculation and CLI,
workspace Train, the work budget unit and browser tests, the project
contract, these notes and issues. Exercise a real growing file with a
rotating save. Require exact bytes at whole and rounded step targets,
zero capacity, overflow handling, invalid measurement rejection and
a correct comparison against a separate command. Preserve time,
deadline and checkpoint behavior. Verify in a private database and
headless browser at desktop and narrow widths.

Apply this accounting to the image and transport trainers, guides
and their tests. Measure only trace and metric bytes added after
warmup, separate checkpoint costs and track the two newest states.
Keep the direct trainer and scheduled checkpoint format compatible
with the existing comparison and continuation checks. Never resume
an old checkpoint under changed training code. Require identical
direct and resumed update rows and tensors on CPU.

Before physical trials, freeze the forecast, commands, GPU limits
and accuracy gates. Use the same study shape, data product, save
interval and seed for pilot and observation. Report actual errors,
including misses. Distinguish end-of-command storage from transient
peaks and measured durations from an overnight extrapolation.

### G23 prospective check

Freeze this protocol before measuring. Use private disposable Git
projects, PostgreSQL and a temporary driver of the public CLI. Rehearse
on quick CPU transport at 22 then 78 measured updates. Publish portable
observations in g23-forecasts.json next to this plan. Use the unexpanded
study recipes at seed 17 with two warmup updates, unchanged data,
training code, batch size, precision, save interval and limits.

| Recipe | Pilot steps | Full steps | Save every | Full measured units | Wall cap per fit |
| --- | ---: | ---: | ---: | ---: | ---: |
| transport | 1,498 | 4,998 | 500 | 159,936 windows | 180 s |
| flow | 2,998 | 19,998 | 1,000 | 5,119,488 images | 420 s |

After CPU regression checks, run one at a time under the host slot
with G14 admission and monitoring. Reserve 8 GiB, cap compute at 6 GiB
and allow up to 128 MiB background compute. Keep the recipe disk
limit. Check idle samples before and after, stop on kernel errors,
lost monitoring, resource violations or fit failure. Review before
any retry. Before each full build require two verified pilot saves,
sampled peak below 4 GiB and a command estimate below 75% of the cap.

Save the eight-hour budget JSON with the full unit target before
changing only the measured step count. Check the same forecast with
`--actual` after a fresh fit. Require two live checkpoints and exact
write counts, log byte accounting, full trace and tensor agreement
with S2 and I4. Target absolute signed error under 10% for retained
bytes and under 30% for elapsed command time relative to observation.
Compare holding output fixed and scaling it all proportionally.
These are single-run predictions for the stated unit targets. No
claim about peak disk usage, overnight accuracy or other workloads.

### G23 results

A real file test at `2be767b0` kept 800 bytes of weights and two
400-byte saves. It appended 120 bytes per update. Scaling from eight
updates to 40 predicted 2,560 bytes for a 6,400-byte output. Reporting
the trace length to WorkMeter corrected the forecast to 6,400. A
separate CLI regression exercises replacement and growth through the
database. Reports through v4 keep their prior behavior.

With CUDA hidden, run `python -m unittest` on the following modules
from `tests` with the checkout on PYTHONPATH, private PostgreSQL and
TULDOK_KMNIST_CACHE set to the verified image archives.

- 69 passed across `test_tuldok_project_work_budget`,
  `test_tuldok_project_compute`, `test_tuldok_checkpoints`,
  `test_tuldok_checkpoint_training` and `test_tuldok_budget_calibration`.
  An earlier shell exited 143 after 68 green tests. Its cause is
  unknown. The final suite exited cleanly in an isolated session.
- 70 passed across `test_tuldok_character_flow`,
  `test_tuldok_plume_world` and `test_tuldok_project_gpu_guard`.
  `node tests/browser_project_workspace_training.cjs` passed at
  390 and 1440 pixels, including CLI agreement and recovery.

For [the measurements](g23-forecasts.json) at `44623d67`, follow
the single-fit instructions for [transport](../../../examples/plume-world/README.md#forecast-one-full-fit)
and [images](../../../examples/character-flow/README.md#forecast-one-full-fit).
Use Python 3.12.3, PyTorch 2.10.0+cu128, NumPy 1.26.4,
SafeTensors 0.7.0, packaging 26.0 and Pillow 12.3.0 on the RTX 5090
Laptop GPU. The CPU rehearsal used PyTorch 2.14.0+cpu, NumPy 2.3.5
and SafeTensors 0.8.0. Use 312 measured windows and eight-step
saves for that check. Run `tu budget PROJECT PILOT --hours 8
--units TARGET --json` before committing the full step count.
The forecast portion matched exactly after adding `--actual FULL`.
Each full plan reused the dataset and rebuilt only training.

| Check | Predicted / actual seconds | Time error | Predicted / actual bytes | Fixed error | Linear error | Scheduled error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CPU rehearsal | 1.667 / 1.692 | −1.46% | 77,244 / 78,799 | −22.75% | +173.90% | −1.97% |
| Transport | 47.913 / 54.141 | −11.50% | 2,016,178 / 2,026,804 | −51.49% | +61.84% | −0.52% |
| Image flow | 177.667 / 203.849 | −12.84% | 1,000,191,219 / 1,000,258,509 | −0.49% | +563.74% | −0.0067% |

Errors use (forecast − observation) divided by observation. Fixed
holds the pilot tree size constant. Linear scales that whole tree
by measured steps. Scheduled scales the logs and handles checkpoint
rotation separately. Recounting bytes after the first two rows of
each trace and metrics file matched all six reports. All 12 retained
states passed digest checks. The full fits wrote nine and 19 saves
respectively. The two retained payloads in each fit had the same
combined size as in its pilot. Additional snapshot metadata and
changes in average row length still introduce error.

The initial idle check immediately after the successful transport
pilot refused admission on utilization. The driver log showed no
matching error. No fit was repeated. A fresh status read showed 2%
utilization. Fresh idle checks under the slot passed before continuing.
Allow three seconds after command exit before post-run idle sampling.
This changed the temporary measurement procedure only. All monitored
commands completed with the same G14 policy. The shared desktop and
overlapping CPU tests during the image run limit timing conclusions.
A separate export of the code with #349, #350 and #351 passed 115 CPU
checks. The one skipped packaging check passed in a second environment
alongside 11 others with CUDA hidden.

Both GPU checks cleared both error gates. Transport matched S2 for
the entire 5,000-update trace and final weights. Image flow matched
I4 for all 20,000 updates, the batch and learning rate schedule,
raw and EMA tensors. Across 601 monitored samples, minimum free
memory was 22,182.75 MiB. Background compute peaked at 53.05 MiB.
Sampling can miss spikes. Both commands took longer than predicted.
Check repeated pilots over longer periods before relying on an
overnight forecast.

## G10 Budget rotating checkpoints on the reference decoder

Base `feat/research-checkpoint-budget` on PR #314 at `93bd9b40`.
The decoder saves at multiples of 24 updates including two warmups,
skips the final save and retains one checkpoint. Plain proportional
estimates blend saves into training time and scale all retained bytes.
An interval counted only in measured updates cannot describe this run.

Extend `tuldok_log/{__init__,work}.py` and
`tuldok_project/{work_budget,__main__}.py` with an opt-in versioned
schedule. Include phase offset, terminal policy and retention in
comparison controls. Show how many files remain in CLI and
`static/project-workspace/{screens,training}.js`. Preserve v1 through v3.
Test counts and bytes against direct enumeration, truncated windows,
malformed reports, mismatched policies and unknown sizes in
`tests/test_tuldok_project_{work_budget,compute}.py` and
`tests/browser_project_workspace_training.cjs`. Update the project contract.

Measure the decoder's existing schedule in
`examples/byte-decoder/code/train.py`. Keep original save positions,
retention, random stream and optimizer updates. Verify direct equality
and restoration in `tests/test_tuldok_byte_decoder.py`. Add a reproducible
CPU comparison in `scripts/benchmark_checkpoint_budget.py`, document it
in the decoder README and record `g10-decoder.json` here. Use one thread,
CPU FP32, seed 17 and identical packed data. Save the 48-update reference
prediction before running 96 updates. Require one then three saves,
one live payload each, no final save, dataset reuse, no extra fit for
budget queries and no stale reuse of the shorter fit. Compare signed
time and retained bytes with the same G4 criteria (under 30% and 10%)
and the previous unscheduled estimate. Include staging costs and limits
when interpreting storage. Keep misses. No desktop GPU work.

### G10a Reference continuity

Inspection found that the B3 source check and R7a checkpoint hash
bind the trainer source. The decoder includes its source in the
serialized compatibility key. Changing its measurement code therefore
requires a new verified source and checkpoint pair. Preserve the B1
runner and evidence unchanged. Run a fresh direct CPU control at
48 updates, require its dataset, all model tensors, trace, evaluation
scores, ranking and sample artifacts to match B1. Require direct and
managed payload digests to agree. In `scripts/benchmark_decoder.py`,
`scripts/benchmark_recovery.py` and `tests/test_tuldok_decoder_benchmark.py`,
admit only the original pair and this exact independently verified
pair. Test an unknown source and a changed baseline. Record the source
digest used in subsequent comparisons. Repeat the parallel-edit recovery
experiment against the current trainer and record `g10-recovery.json`
alongside the unmodified R7 evidence.

### G10 measurements

The [CPU report](g10-decoder.json) uses the trainer and benchmark
committed at `a8560893`. On Linux Mint 22.2 with an Intel Core Ultra 9
275HX, CPython 3.12.3 and PyTorch 2.14.0+cpu, run
`python scripts/benchmark_checkpoint_budget.py /tmp/decoder-budget`
as described in the [decoder guide](../../../examples/byte-decoder/README.md#budget-checkpoint-saves).
All projects and PostgreSQL were disposable. The direct 48-update fit
matched the B1 dataset, weight tensors, full update trace, scores,
case ranking and artifacts. Its checkpoint bytes matched the managed
fit on the new trainer. The source pin initially caught the changed
trainer. Tests now reject an unknown source, a changed trace or either
control's checkpoint diverging. No prior report was replaced. The B3
throughput comparison with DVC was not repeated.

The 42.951 s managed pilot measured 46 updates after warmup and one
save at 24. The forecast was persisted before extending the measured
length to 94 updates in a new commit. The longer fit reused packing
and performed three writes at 24, 48 and 72. Only step 72 remained.
Four managed runs covered packing, the pilot, its evaluation and the
longer fit. Budget queries triggered no builds.

| Quantity | Prediction | Observed | Prediction minus observed |
| --- | ---: | ---: | ---: |
| Scheduled fit | 82.528 s | 81.966 s | +0.562 s (+0.69%) |
| Proportional fit | 82.086 s | 81.966 s | +0.120 s (+0.15%) |
| Scheduled or fixed output | 809,192,555 B | 809,204,237 B | −11,682 B (−0.00144%) |
| Proportional output | 1,653,567,395 B | 809,204,237 B | +844,363,158 B (+104.34%) |

Both G10 thresholds passed. Measured work contributed +0.591 s and
outside work −0.028 s to the scheduled error. The simpler estimate
was closer on time. The schedule correctly modeled retention and tied
fixed storage in this case. Two 606,915,037-byte payloads can coexist
during rotation before the older one is removed. Final output excludes
that transient space and prior runs. One short pair cannot establish
variance, overnight accuracy or a GPU performance advantage.

The [continuation check](g10-recovery.json) used the same CPU settings
and source with `python scripts/benchmark_recovery.py /tmp/decoder-resume --parallel-edits`.
Cancellation after update 26 took 0.848 s to exit. The child staged the
step-24 checkpoint in 0.483 s, verified it in 0.177 s and reported
0.483 s to restore. The full continuation took 28.324 s including those
costs. Some regression tests ran concurrently with recovery. Treat these
as observations of this run. Updates 25 and 26 repeated exactly. The
combined trace through 48, weights, evaluation and checkpoint matched
the direct control. The later commit, index and working copy were unchanged
through recovery. Evaluation on the original code left zero pending builds.

All 121 tests passed in 175.835 s with CPU-only PyTorch and isolated
PostgreSQL. Run from the repository root with the test environment active.

```sh
PYTHONPATH=tests:. python -m unittest test_tuldok_project_{work_budget,compute,memory,matrix} \
  test_tuldok_{checkpoints,byte_decoder,decoder_benchmark,decoder_diagnostics,research_benchmark}
node tests/browser_project_workspace_training.cjs
```

Chromium at 390 and 1440 px verified the counts and CLI agreement,
preserved the staged edit through approval and linked the restored run
to its parent. No failed requests or script errors. Ruff, Node syntax and
Git whitespace checks passed. Next compare multiple durations and seeds
under recorded load before interpreting accuracy for long runs.

## V2 Checkpoint activation during the browser denial test

[Job 161501871169](https://github.com/MrScripty/Tuldok/actions/runs/52225755336/job/161501871169)
timed out at line 553 awaiting an intercepted checkpoint response.
The unmodified browser suite passed locally. In a disposable copy,
enable smooth scrolling only before that click. Require the real
checkpoint request to be intercepted, followed by the simulated
denial, private content removal and exact recovery on explicit refresh.
Check the active run and button state and compare physical pointer
and keyboard activation. Keep the earlier pointer test and the actual
server permission checks unchanged. Limit changes to this record and
`tests/browser_model_development.cjs`. Run the full CPU browser journey
with and without the scroll perturbation, syntax and whitespace checks.

The original test at aa5be96c passed without the perturbation. Add
`* { scroll-behavior: smooth !important }` just before the denial
activation in a disposable copy. It timed out after H4 with the same
comparison status as CI. With the comparison centered, three pointer
attempts missed. The enabled checkpoint began 646 CSS pixels above
the viewport. After scrolling it was under its new center, but no
matching request was intercepted. The current run was correct. Enter
on the focused checkpoint sent the request. The CI log has no pointer
coordinates, so this reproduces one possible cause.

Assert the corrected run and use the existing enabled-control and
focus checks in `activate`. Both the normal and moving-page runs of
`node tests/browser_model_development.cjs` passed with Node 24.12.0,
headless Chrome for Testing 161.0.8219.4, Python 3.12.9 and PyTorch
2.8.0+cpu on isolated PostgreSQL. Both retained the pointer-based
stale response check, private evidence removal and explicit refresh.
All six model HTTP tests, JavaScript syntax and whitespace checks
passed. No CSS or diagnostic instrumentation ships with the change.

## M5 Full billion-parameter comparisons

Base `feat/research-full-weight-scan` on #315 at `6c6798ae`. The M3
fixture refused a full read at one billion parameters. The 315,392-value
sample misses most positions. Provide an explicit local read of up to
one billion matched parameters per side across direct SafeTensors files
or indexes. Preserve all existing service, archive, sample and graph
limits. The scan reads finished products after closing the database,
with existing product confinement and change detection. Return no partial
report after a failed read. Existing same-user trust and retained product
assumptions apply.

Own `tuldok_project/{inside_weights,v1,__main__}.py`,
`tests/test_tuldok_project_weights.py`, `scripts/check_weight_comparison.py`,
`docs/contracts/project-folder.md`, this ledger and `m5-scans.json`.
Reuse the current reader and Python reductions by default. Offer explicit
NumPy acceleration for local scans to avoid Python work per scalar.
Test NumPy 2.3.5 as in the CPU research examples, using bounded raw
buffers, float64 arithmetic and single-threaded sums. NumPy has array
conversion and reductions without needing a training runtime. A mandatory
dependency would affect every reader installation. Keep the optional
import local to the scan and reject an unavailable requested engine.
Validate CLI and Python against the same managed products, including
different partitions, late differences, layers, malformed and unreadable
files, nonfinite inputs, piece boundaries and partial coverage.

Keep the M3 four-value oracle, 77 tensors, fresh Linux processes and
under 128 MiB VmHWM per reader. Check the unsampled norm within 1e-12
relative error, all parameter counts and full coverage. Measure one full
Python BF16 scan at 1B and three NumPy scans there, with eight and nine
shards. Target under 30 seconds per accelerated scan on this CPU.
Also compare three accelerated scans each of 100M FP16 and FP32 and the
original 20,029,440 BF16 case. Retain misses. Use the same host, warm
files, CPU only and no GPU or throughput claims about training.

### M5 Discovery and independent validation

Link from `docs/research-projects.md` so that a user of the installed
profile can find the full scan. Include CLI coverage and exit status in
the contract. Repeat the M3 seed-173 PyTorch check in the weight tests
for both engines, comparing both norms, difference, relative change,
largest change and cosine within 1e-10 relative or 1e-14 absolute error.
Check the raw M5 results against the analytical norm and run matrix.

The timing fixture calls the reader directly. Separately, adopt two
BF16 products into a disposable PostgreSQL project with 77 tensors and
different partitions. Change only element 512 (zero-based) of the last
tensor from 1 to 2. Require a 4,096-value-per-tensor service sample to
miss it with incomplete coverage and the CLI to find exactly one changed
tensor, norm and maximum both 1, with complete coverage. Run the same
fixture at 630,784 and one billion parameters per side.

### M5 measurements

Reader and fixture at `5aad349c`, CLI and Python entry points at
`45c99081`. Linux Mint 22.2, Intel Core Ultra 9 275HX, CPython 3.12.3,
NumPy 2.3.5. The [13 measurements](m5-scans.json) time each reader in
a fresh process, including the optional NumPy import. Peak memory is
Linux VmHWM for the reader. Fixture generation, CLI display, database
access and filesystem cache memory are outside these measurements.
The paired models have different shard partitions. Zero shards means
one direct file per side.

| Engine | Precision | Parameters per side | Shards left/right | Seconds in order | Peak MiB |
| --- | --- | ---: | --- | --- | --- |
| Python | BF16 | 1,000,000,000 | 8/9 | 126.4059 | 37.09 |
| NumPy | BF16 | 1,000,000,000 | 8/9 | 4.2405, 4.2564, 4.2102 | 50.02–50.20 |
| NumPy | FP16 | 100,000,000 | 4/5 | 0.7340, 0.7258, 0.7364 | 49.16–49.29 |
| NumPy | FP32 | 100,000,000 | 4/5 | 0.7228, 0.7156, 0.7225 | 50.20–50.34 |
| NumPy | BF16 | 20,029,440 | 0/0 | 0.2272, 0.2312, 0.2277 | 50.71–50.94 |

Every run read all 77 tensors and matched the analytical L2 difference
exactly. At one billion values the expected norm was 19364.916731037083.
The NumPy path met the 30 s target. These synthetic, recently written
files fit in the host's filesystem cache. One Python run and three
NumPy runs cannot establish a portable speedup. Check cold reads and
representative trained checkpoints separately before budgeting them.

Use an isolated CPU interpreter with the application requirements and
NumPy. The largest temporary fixture needs about 4 GB. Allow headroom.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
reader=scripts/check_weight_comparison.py
nice -n 10 python "$reader" --scan python --dtype BF16 --parameters 1000000000 --shards 8
nice -n 10 python "$reader" --scan numpy --dtype BF16 --parameters 1000000000 --shards 8 --runs 3
nice -n 10 python "$reader" --scan numpy --dtype F16 --parameters 100000000 --shards 4 --runs 3
nice -n 10 python "$reader" --scan numpy --dtype F32 --parameters 100000000 --shards 4 --runs 3
nice -n 10 python "$reader" --scan numpy --dtype BF16 --runs 3
```

Both engines passed the independent CPU PyTorch 2.14.0+cpu check on
3,447,873 BF16/FP32 values written with safetensors 0.8.0. The separate
adoption experiment used one billion ones per model and changed just
one to a two. The service refused the unsampled request at its original
ceiling. The sample reported L2 zero and incomplete coverage. The CLI
returned complete coverage with L2 and largest difference 1 and only
`block.76.weight` changed. The same test passes at its default smaller
size with the Python engine. CLI and Python also passed without NumPy
installed. No model was trained or loaded onto the GPU.

Final verification passed 217 tests in 138.227 s with the CPU reference
packages and isolated PostgreSQL. Run from the repository root after
setting `TULDOK_DATABASE_URL` to a disposable database. The opt-in
large fixture checks for at least 9 GiB free on the temporary volume.
Ruff and Git whitespace checks passed.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
PYTHONPATH=tests:. TULDOK_LARGE_WEIGHT_TEST=1 python -m unittest \
  test_tuldok_project_{weights,inside,model_graph,fields,service,http,v1,cli}
```

## M7 · Compare transferred models without a database

At `7a116f9d`, a recipient can verify archived run products but
`compare-weights` only resolves original run history. The saved product
reader owns offline selection. The CLI and v1 API reuse the bounded
SafeTensors scanner and preserve provenance for both sides. Cover one
and two relocated copies, indexed BF16, layer selection, partial results,
missing and ambiguous IDs, unsafe paths, damage and no dependency on a
project, database or training runtime. Check inventory structure and
the selected complete product trees. Keep unrelated bytes out of the
scan. Document trust, limits and migration in the project contract
and research guide. No restore, upload, model execution or new run.

Run the existing weight and saved product tests and compare the retained
image and plume studies with independent PyTorch calculations. Require
exact coverage, matching identities and L2 norms within 1e-10 relative
or 1e-12 absolute. Check a moved copy with the database disabled and
verify the original studies remain unchanged.

### M7 verification

On December 28, 2026, Linux and Python 3.12, the new
[offline command](../../contracts/project-folder.md#compare-saved-weights-offline)
in `21b69d09` read relocated copies of the retained CPU replays.
Each copy had 13 products. Check the saved SHA-256 list before and
after, move a separate copy of each output directory, unset
`TULDOK_DATABASE_URL`, run `tu verify-products` and compare matched
seeds with both engines. All 461 plume and 82 image output files
including inventories matched their original checksums both times.

For each comparison, open the two files independently with
`safetensors.torch.load_file`. Check identical names and shapes, compute
`torch.linalg.vector_norm(a.double() - b.double())` on every tensor and
combine the squares with `math.fsum`. Both readers covered every
parameter, agreed on every tensor and total within the declared
tolerance and returned both full inventory identities. L2 differences
below are descriptive. Weights alone do not establish accuracy.

| Candidate versus baseline | Tensors | Parameters | Seed 17 | Seed 29 |
| --- | ---: | ---: | ---: | ---: |
| Plume scatter versus gather | 6 | 2,981 | 4.054375 | 4.016768 |
| Character gate versus add, raw | 24 | 1,399,568 | 17.041420 | 17.212690 |
| Character gate versus add, EMA | 24 | 1,399,568 | 16.950373 | 17.125311 |
| Gate EMA versus raw | 24 | 1,399,568 | 0.675342 | 0.673849 |
| Add EMA versus raw | 24 | 1,399,568 | 0.666935 | 0.666853 |

The two documented CLI examples also passed with full recipe names
in a separate app interpreter without NumPy or PyTorch. The saved
product tests compared separate exports before and after replacement
with a live database scan. A missing shard, changed inventory, damaged
selected checkpoint and ambiguous references blocked comparison.
An unmatched tensor produced exit 3. Selecting the matching layer
produced exit 0. An unrelated damaged run still failed full verification.

For a large check, use `scripts.check_weight_comparison.model` with
75 BF16 tensors of 2,000,000 ones each in eight and nine shards.
Change value 512 of block 74 in the ninth shard to 2. Save both
trees as adopted outputs, remove the originals and move the copy.
Scan both indexes in fresh CLI processes. Each found the one changed
tensor, matched 150,000,000 values per side and measured L2 difference
1. GNU time recorded 37.43 s and 53.5 MiB peak RSS for Python, 2.18 s
and 62.5 MiB for NumPy. These were single checks on a shared host with
warm files. Neither measurement predicts cold storage performance.

All 94 tests passed in 110.354 seconds on disposable PostgreSQL 16
with CPU PyTorch, CUDA hidden and one math thread. Ruff and Git
whitespace checks passed.

```bash
PYTHONPATH=tests:. python -m unittest -v test_tuldok_project_{saved_products,weights,cli,v1,integrity}
```

## M8 · Where does a feature prediction error enter the forecast?

Start from a6b32336 and the retained objective comparison. Work in
tuldok_log/probes.py, CPU probe tests, contract and M8 evidence.
Freeze the six existing JEPA models. Test one change to calibration.
Use 96 training families with both branches at step 16. Fit the
same scalar ridge readout (0.01 penalty, free intercept) on either
teacher embeddings of the true frame or embeddings predicted from
step 8 and eight commands. Only training labels enter calibration.
Keep the original step 8 teacher readout and direct fits as context.

Reserve families 1000000 through 1000063 for this test. Use relative
L2 averaged equally across branches, then scenes, then paired seeds.
Use a paired 95% t interval across the six differences conditional
on this panel. Require a mean reduction over one percentage point
and an interval excluding zero for a practical win. Inspect errors
in the response to a turn separately. No changes based on test results.

Add a bounded eager PyTorch probe for scalar linear readouts. Check
feature residual energy along the readout, reconstruction and projected
errors, their signed interaction and actual output error. Compare with
independent FP64 calculations to 1e-10 absolute or relative tolerance.
Cover mixed dtypes, invalid inputs, degeneracy and cancellation. Tie
each diagnosis to its original run and weights, verify against a second
archive, measure CPU time with and without instrumentation and preserve
all outputs. Use one CPU thread with CUDA hidden. No backbone updates.

### M8 results

The protocol at 130a9897 preceded calibration. [Per-seed errors,
probe measurements and timings](m8-readouts.json) cover both
archives. Each uses the same six frozen models. Only training
features and labels enter the two new ridge fits. Each fit sees
192 frames of 24 × 24 cells from 96 families. Each pair of test
futures has a shared history up to step 8. Compute relative L2 on
each future at step 16. For response, compare turn minus continue
between forecast and truth.

| Training input to the readout | Forecast error | Response error | Reconstruction from true future features |
| --- | ---: | ---: | ---: |
| Step 16 teacher features | 24.37% | 55.81% | 2.76% |
| Step 16 predicted features | 16.88% | 42.96% | 7.71% |
| Original step 8 teacher features | 22.38% | 52.13% | 2.63% |
| Direct density model | 16.22% | 37.97% | — |

Calibration on predicted features cleared the threshold. Compared
with calibration on step 16 teacher features, it reduced forecast
error by 7.49 percentage points (paired 95% interval 3.54 to 11.45).
It improved all six seeds and every scene averaged over seeds. The
direct comparison is exploratory. The difference from direct was
+0.65 points (−3.72 to +5.02), insufficient to claim equivalence
or superiority. The t interval assumes independent, normally
distributed paired differences, hard to assess with six seeds.

The [probe](../../contracts/project-folder.md#trace-feature-errors-through-a-linear-readout)
showed that the mean weight norm fell from 6.17 to 1.79 despite an
increase in the fraction of residual energy along the weight
direction. Projected MSE fell from 0.002340 to 0.001061. Reference
MSE increased from 0.000038 to 0.000283 and the signed interaction
changed from −0.000002 to −0.000214. This partial cancellation helped.
The predictor stayed frozen. A follow-up should compare full refitting
against changing only scale and offset before adding predictor capacity.

### M8 verification

Use Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and SafeTensors
0.8.0. At 740fb155 with CUDA hidden, 32 tests passed, including
the pinned decoder source regression and the tiny residual case
where squaring before normalization had erased the direction.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_probes test_tuldok_decoder_benchmark
ruff check --no-cache tuldok_log/probes.py tests/test_tuldok_probes.py
```

The private jepa-readout-2026-12-28 archive retains the complete
project at dd63797d, inputs, heads, arrays, timings and initial
measurements. Verified 304 files after extraction. From the extracted
Tuldok source, run `bash ../source/repeat.sh /absolute/path/to/python .. ../new-output`.
It verifies 37 products from each earlier run and recalibrates both
sets of heads. The arrays and head tensors matched exactly between
runs. All forecast observations matched the saved results after
restoration. NumPy checked each component of the 2,304 per-future
diagnoses plus 18 whole panels against the raw fields in each run.
No extra fit votes were assigned to replay. The offline report passed
all seven selections at 375 and 1,200 CSS pixels.

On logical CPU 4 of a Core Ultra 9 275HX, rotate three modes for 15
warm repeats each on seed 71. Median elapsed time for 128 forecasts
was 23.0 ms plain, 34.0 ms with a whole-panel probe and 36.0 ms with
separate probes per future. Both diagnostic modes include a teacher
forward. Predictions stayed identical. These are local inference
costs. Training and GPU overhead remain open.

## M6 · Does a trained decoder use distant attention keys?

Start `feat/decoder-context-probe` at `8c177015` on main. A paired
training comparison changes the weights too. On validation only,
keep learned tensors, positions, input bytes and target bytes fixed
and switch the attention mask at every layer. Measure both directions
on the same windows. For each fit report the change in mean next-byte
loss after the first local window, then average over training seeds.
Rank worsened cases by mean loss increase. Treat each direction as a
separate descriptive intervention. No retraining, selection or test
inspection. Do not treat target bytes as independent replicates.

Own `examples/byte-decoder/context_probe.py`, its guide, decoder tests
and ledger. Use the current verified matrix and exact input products.
Require each original case to replay within 1e-5 nats and each
unchanged prefix to agree within 1e-5 per prediction. Reject missing
positions beyond the window, bad product identities, changed inputs,
nonfinite results and mismatched fits. Use CPU FP32 without importing
project code or reading optimizer checkpoints. Verify against a manual
mask swap, a restored model and a managed quick CPU matrix. Require
deterministic repeat reports and zero new builds. Check that the same
probe accepts the larger study once validation is available.

### M6 verification

On December 28 at `01909a4c`, with CUDA hidden, private PostgreSQL 16
and CPU PyTorch on Linux, all 24 tests passed in 275.345 s. Run
`python -m unittest -v test_tuldok_byte_decoder test_tuldok_decoder_diagnostics`
with the repository and tests on the Python path. The first managed
run exposed a SafeTensors type mismatch. Pass immutable bytes to the
loader. The rerun produced two identical reports for the quick study,
with checks for changed inputs, broken prefix invariance and restored
model state.

The [guide](../../../examples/byte-decoder/README.md) command took
112.393 s on four CPU threads with PyTorch 2.10.0+cu128 and CUDA hidden
while a separate study ran. The inputs were the eight 50,759,680
parameter models from the first full-length study, with 512 predictions
per case. All fit and evaluation IDs matched the validation matrix.
The run listing stayed unchanged and the next plan required zero builds.
Maximum absolute error replaying each case was 2.80e-7 nats per byte.
The first 128 predictions agreed exactly under both masks.

| Change at inference | Seed 17 | 29 | 43 | 59 | Mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full to 128 keys | +1.90592 | +3.96812 | +12.22923 | +6.93721 | +6.26012 |
| 128 keys to full | +0.44514 | +0.53999 | +0.97215 | +0.70660 | +0.66597 |

Values are increases in mean loss on predictions 129–512. Both changes
hurt all 32 validation cases on average across the four fits. The
largest increases were +6.78840 at `email/_encoded_words.py@1177`
and +1.13438 at `email/headerregistry.py@11543` respectively.
For each of these cases and all four corresponding fits, recompute
in FP64 by slicing keys and values for query i from max(0, i + 1 −
width) through i inclusive, at widths 128 and 512. Apply softmax to
query-key scores divided by eight, then use log-sum-exp minus the
target logit for loss. The largest difference from the reported change
was 2.82e-6, below the 1e-4 cross-precision check.

Each model performed better with its trained mask. This observation
cannot separate useful distant information from disruption of the
learned attention pattern. Keep the paired training comparison separate.

## A6 · Reproduce an ordinary attention experiment on CUDA

Owner is the script workflow maintainer. The CUDA quickstart at 6b25742b
assumes a user-supplied training script. The first-trial example rejects
its device, batch and output flags at argument parsing. Earlier studies
used prepared recipes. Supply a separate runnable PyTorch example under
`examples/cuda-trial`, its isolated CPU checks, a link in the CUDA
quickstart and results here. Keep the existing dependency-free fit intact.

Use one fixed seed and identical data and updates to test whether a
single attention head can recover a symbol at a requested position.
Hold out 256 unique permutations containing all 16 symbols. Require
at least 90% correct with position keys and below 15% without them.
This is a mechanism check. It cannot estimate between-fit variation.
Check disjoint sequences, targets, all paired rows and deterministic
repetition on CPU first. With a private database and separate project
storage, require byte-identical working and committed predictions and
scores per device, plus correct regression counts. Also exercise
import from a saved capture. Record any mismatch or unavailable path.

On the shared 24 GiB host use one reserved slot, three idle checks on
each side and the G14 monitor. Keep 8,192 MiB free, cap the job at
6,144 MiB and allow 128 MiB total for existing same-user clients.
Allow at most eight sequential managed fits of 60 seconds each.
Stop on monitoring, identity, client or memory violations, new kernel
errors or display trouble. Review before continuing if the first fit
exceeds 30 seconds or sampled usage exceeds 4,096 MiB.

### A6 results

December 28, 2026 on Linux Mint 22.2, Python 3.12.3, PostgreSQL 16
and a 24 GiB GeForce RTX 5090 Laptop GPU. See the
[commands](../../../examples/cuda-trial/README.md) at script revision
`8592ceae`. The first CPU design added a learned linear classifier
after pooling. Its visible-key arm reached only 152/256, below the
predeclared threshold. The revised script uses the pooled one-hot
distribution directly and minimizes negative log likelihood. This
removes a second learning problem. The same validation set informed
this revision. There was no final test.

Both standalone checks passed with CPU PyTorch 2.14.0. With tests on
PYTHONPATH and CUDA hidden, all 31 checks passed under
`python -m unittest test_tuldok_project_cuda_trial test_tuldok_project_check_trials`.
Ruff passed on the example directory. Direct runs
and a separate project with `tu trial --cpu "$CPU" --use torch`,
the same variation and `tu check-trials project steps/aware --control
steps/blind --build` produced identical CSVs per arm. The short CPU
trial used the same output and time declarations as capture with
`--device cpu` on the Python script.

On CUDA PyTorch 2.10.0+cu128 with driver 595.84, use the example's
capture, script and connect path. A plain build after the commit
reused exploratory work twice. The comparison correctly returned
`needs-build`. Both explicit recoveries launched fresh trainers.
In another disposable project at `560c2eaa` (PR #353), replace script,
connect and the first scratch build with
`tu trial --cuda "$CUDA_PYTHON" project --from-preview "$draft"`.
The script and captured commands were identical. Commit IDs below
identify disposable project snapshots, not repository revisions.

| Project | Blind trial (s) | Aware trial (s) | Aware rebuild (s) | Blind rebuild (s) |
| --- | ---: | ---: | ---: | ---: |
| CPU b402e89e | 3.423 | 3.463 | 3.447 | 3.486 |
| CUDA fe276781 | 1.972 | 1.937 | 1.910 | 1.905 |
| CUDA capture trial 6e01f188 | 1.940 | 1.925 | 2.003 | 1.953 |

These are run durations, excluding setup and review. The eight GPU
reports contained 25 samples. Peak compute was 480 MiB, peak existing
client use 53.05 MiB and minimum free memory 22,766.75 MiB. The
preflight and follow-up kernel checks found no matching GPU errors.
Samples can miss brief spikes.

Each comparison matched validation files and required zero further
builds. A separate CSV reader reconstructed the 8,448 distinct
permutations with seed 17, checked each held-out target, case order
and confidence range and counted 17 and 256 correct. The CLI reported
239 improvements, 17 both correct, no regressions and no unpaired
rows. Across all 14 files the SHA-256 digests were
`fa9de05721a88ce558b49d935589e5dc413da5316454d2dce60f5aae1a58d60d`
for masked keys and
`ca7898cd96b841ecf84d6a18106c5ca1ac9cc7f4f34ecc4b4b5f55d85fa9d58b`
for visible keys. Cross-device equality is an observation on these
installations. An independent researcher walkthrough remains open.

## G16 CUDA decoder continuation at study shape

Use the original G15 recovery gate with the shutdown fix at f0cff20a
and study setup at 9ec78212. The previous control failed at shutdown.
Use two fresh private projects and a disposable database. Start with
isolated CPU tests, then check the kernel log and three idle readings
before each physical operation. Keep the workstation lock and monitor,
8192 MiB free reserve, 6144 MiB job threshold, 128 MiB background
allowance and 120 second training command limit. Stop the series on
driver trouble, monitor refusal or instability. Never retry automatically.

Compare an uninterrupted managed fit against cancellation requested
after update 68 and reviewed continuation from 64. Full attention,
seed 17, 16 layers, width 512, BF16, batch 8, context 512, two warmup
and 126 measured updates. Require matching inputs, all offsets, losses,
gradient norms, learning rates, named final tensor bytes, validation
scores on all 32 cases and fixed-seed generation. Check the selected
checkpoint, restoration, lost updates and final reuse. No throughput
or scientific superiority claim from one comparison.

Own the reusable trace checks in `scripts/benchmark_recovery.py`,
`tests/test_tuldok_decoder_benchmark.py`, reproduction instructions and
the measured report in this directory and the issue list. Keep the CPU
protocol intact. Store aggregate readings and content digests only.

Add `scripts/check_decoder_recovery.py` to the check above. Read both
projects through the CLI with CUDA hidden, follow the actual validation
and continuation run links, and refuse stale, failed or mismatched
evidence. Exercise the checker on the two private projects and test
swapped inputs, false recovery claims and changed outputs on CPU.

### G16 reproduction

Use the [recorded revisions and settings](g16-recovery.json). The run
used Linux Mint 22.2, Python 3.12.3, private PostgreSQL 16 and Git
projects. The CLI used `nvidia-ml-py` 13.620.70. The trainer used
packaging 26.4, torch 2.10.0+cu128, NumPy 1.26.4 and SafeTensors 0.7.0.

1. Follow [decoder preparation](../../../examples/byte-decoder/README.md#prepare-and-review)
   twice with `--profile study` and the same CPython sources. Before
   committing remove the unused matrix design. Set `run.settings.steps`
   to 126, `run.settings.save_every` to 64 and `run.resources.wall_hours`
   to 0.033333 in `project/recipes/decoder.json`. Set the validation
   benchmark's `subjects` to
   `[{"name":"baseline","recipe":"recipes/decoder","argument":"{recipe}/model.safetensors"}]`.
   Ignore `/products/` and commit the code and project.
2. Use a common projects home or keep the workstation slot reserved when
   using separate homes. Here the parent held `builds.gpu_slot(True)`
   under the regular home during each operation. Each CLI subprocess
   had `TULDOK_PROJECT_HOME` set to its project's absolute `products`
   directory. Set `TULDOK_GPU_RESERVE_MIB=8192`, `TULDOK_GPU_LIMIT_MIB=6144`,
   `TULDOK_GPU_BACKGROUND_MIB=128` and `CUDA_VISIBLE_DEVICES=0`.
   Check the log and admission as above. Connect the CUDA interpreter.
3. Build `recipes/decoder` then `benchmarks/validation` for the control.
   For the second project start the recipe and request `tu cancel`
   after observing 68 complete trace rows. Use the step 64 receipt
   in [a reviewed continuation](../../../examples/continuation/README.md#continue-a-project-recipe).
   Build validation after the continuation succeeds. The measurement
   used `benchmark_recovery.interrupt` and `resume` with
   `Schedule(64, 68, 128)` and no parallel edits.
4. Run the [offline check](../../../examples/byte-decoder/README.md#compare-two-completed-recovery-projects).
   Recheck both validation plans for reuse. The independent CPU check
   also ran `verify_panel` from the example's `verify.py` with four
   threads and deterministic algorithms. It evaluates each case with
   float64 log-sum-exp, absolute tolerance 0.00001, and repeats generation.

### G16 results

The control and continued fits succeeded. The cancelled command
published no product. The 50 samples across three attempts showed
at least 20,781 MiB free and at most 2498 MiB attributed to training.
The kernel log showed no matching NVIDIA Xid, modeset error, timeout or
bus loss. The cause of the earlier rejected control remains unresolved.

| Measurement | Result |
| --- | ---: |
| Uninterrupted training command | 10.734 s |
| Synchronized window including one save | 516,096 tokens in 6.975 s |
| Cancellation request to build exit | 0.604 s |
| Last logged update / restored update | 77 / 64 |
| Repeated updates / tokens | 13 / 53,248 |
| State verification / staging / trainer restoration | 0.195 / 0.426 / 0.462 s |
| Reviewed build launch through completion | 9.812 s |
| Continued training command including restoration | 7.434 s |

The 609,280,539-byte checkpoint payloads matched exactly. CPU inspection
checked all 132 optimizer counters, scheduler position and presence of
CPU and CUDA RNG states. Every logged update agreed, including offsets,
loss, gradient norm and learning rate on both passes over updates 65–77.
All 132 named final tensors matched, covering 50,759,680 finite values.
All 32 validation scores and the seed-23 completion agreed exactly.
Maximum independent scoring error was below 0.000000067 nats. Both
final plans reused all three products. The full four-seed study and
independent replay remain open.

The first isolated test command loaded the checkout's older guard.
Using test dependencies from the same archive as the guard and
checking its import location fixed the setup. All ten trainer-exit
and desktop tests passed before training. With CUDA hidden, all 17
tests in `test_tuldok_decoder_benchmark` passed. The offline checker at
a8a4729c reproduced the independently collected digests and timings.

## V1 Combined workbench browser cleanup

In [CI job 161481445897](https://github.com/MrScripty/Tuldok/actions/runs/52219382205/job/161481445897)
the combined browser completed every assertion, then failed with
`ENOTEMPTY` deleting its private profile. At 947a739e the test waits
200 ms after asking its children to exit. Use the existing
`stopOwnedChildren` helper and bounded directory removal retries in
`tests/browser_combined_workbench.cjs`. Only that test and this record
change. Run the delayed-write and escalation regression plus the complete
headless combined browser with its pinned consumer. Require success,
both downloaded archives and no leftover test profile. Keep application
startup and all browser assertions unchanged.

At 5ad9a25f, `node tests/test_browser_owned_cleanup.cjs` covered the
300 ms late write, ignored termination and already exited children.
`node tests/browser_combined_workbench.cjs` passed with Node 24.12.0,
Chrome for Testing 161.0.8219.4 and the pinned CPU instruction consumer.
The existing headless suite disables GPU acceleration and the browser
sandbox. It ran with no desktop display, a private home, temp and QA
roots, a 32 GiB shared memory mount and CUDA hidden. Both ZIPs were
verified, and the browser profile disappeared. A separate fixture
wrapper wrote into the temporary directory 350 ms after browser exit.
The complete journey still passed, the final write finished and no
profile remained. This checks fixture teardown only. The CI log does
not establish which process made the original late write.

## R9 · Explain a lost builder without accepting an unverified result

Start `fix/interrupted-launcher-evidence` from main at `f9194993`.
After four exact decoder replays the supervising process exited 143.
For full attention seed 43 the run stayed unknown. The command's
local outcome listed cancelled, exit −15, 89.352 seconds and zero
strays. Its 1,645 complete trace rows matched the original. No
training process remained and the kernel check found no NVIDIA error.
The reason for termination and peak usage in this attempt are unknown.
The isolated replacement ran all 4,096 updates and matched the original.
Preserve both observations. See L3 for the complete study protocol.

Own launcher and build detail reads, their launcher and continuation
tests, the project contract and ledger. Show bounded local evidence of
termination in the existing problem text only for unknown runs with
no stored command result. Label it unverified. Ignore successes,
malformed and unsafe files and all free text in the record. Never
modify state, promote a product, infer an OOM, reconstruct timing
telemetry or change continuation eligibility from a file. Test a lost
builder with a real CPU command through CLI and service, verify recovery
and check the original interrupted run without changing its history.

### R9 verification

At `d241af89` on Linux, run the following with the R8 CPU environment
and private database.

```bash
python -m unittest -v test_tuldok_project_{launcher,continuation,gpu_guard,builds,builds_commands}
```

The first focused run failed on the missing hint in a real interrupted
fit. After the change 201 tests passed in 216.592 s and two private
volume tests were skipped. Both passed separately in 32.909 s with
the R8 namespace command and selectors
`test_tuldok_project_continuation.Continuation.test_private_volume_full_during_save_and_restaging`
and `test_tuldok_project_continuation.Continuation.test_private_volume_full_through_outcome_publication`.
Ruff and whitespace checks passed. The CLI and service now show the
unverified cancellation after the CPU builder exits at step four.
Explicit continuation completes. Unsafe files, success records and
untrusted messages never supply the hint.

Read the original full seed 43 attempt through `tu run project RUN
--json` and the project's `run` service. Both returned the same
unverified 89.352 s and signal 15. Run history and the step 1,536
checkpoint listing were unchanged, with no product or confirmed
command status. This observation cannot recover the missing GPU
monitor report or identify the process that sent the signal.

## R8 Recovery from operating-system resource failures

Base `fix/research-resource-recovery` on #316 at `09fb7d00`. R2 raised
an OOM exception and R3 injected ENOSPC during staging. Test the actual
Linux CPU allocator and filesystem paths through a committed managed
trainer, a new CLI process and reviewed continuation. Use an isolated
PostgreSQL database outside the test volume. No GPU, driver, desktop,
host memory limits or host filesystem capacity changes.

Own `tests/test_tuldok_project_continuation.py`, related diagnostic tests,
`tuldok_project/{builds,launcher,continuation}.py` where a failure is
observed, `docs/contracts/project-folder.md`, this ledger and issue list.
Use the existing regression trainer with seed 7, one CPU thread, 24
microbatches, three per update and a save every eight. Apply RLIMIT_AS
only in the trainer for one 64 MiB CPU allocation after step 10. For
disk, use a private 8 MiB tmpfs inside a disposable mount and user
namespace. Trigger ENOSPC in a real second PyTorch save and during
copying a valid checkpoint. The storage test must be explicitly selected
and verify its small volume before filling any space.

Require a failed run, no published product, an intact step 8 with
two accumulated gradients and no partially visible step 16. Require
the staging failure to launch no trainer and allow a fresh explicit
retry. Compare both interrupted prefixes and complete continuations to
direct PyTorch at zero tolerance, including all steps, samples, losses,
updates, scaler, optimizer, scheduler, RNG, sampler, gradients and
parameters. Check parent identity, replayed work and recovery times.
Diagnose confirmed failure modes without copying private log lines or
inferring a GPU failure. Verify missing evidence, spurious matches,
malformed logs and existing cancellation, timeout and GPU diagnostics.

### R8a Missing command outcome

The failed save released its temporary payload before the custodian
wrote the outcome. Test a volume that remains full through that write.
In `tuldok_project/{launcher,builds}.py`, the corresponding launcher and
continuation tests and the contract, distinguish failed outcome publication
from a trainer's reported failure. Require unknown command status, an
actionable storage error, no acceptance without a successful custodian,
no misleading report of surviving processes, and exact continuation
after restoring free space. Check normal commands, cancellation, cleanup,
malformed outcomes and the existing GPU guard with stand-ins.

### R8 Linux verification

Use an isolated test environment with the repository requirements,
CPU PyTorch and `TULDOK_DATABASE_URL` for disposable PostgreSQL outside
the test volume. Linux user and mount namespaces must be available.
The test volume exists only in the private namespace. The test checks
the mount and size before consuming space. If the mount fails, stop
the disk tests. Never fill a host volume for this check.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD/tests:$PWD" PYTHONDONTWRITEBYTECODE=1
(
  set -e
  ulimit -c 0
  volume=$(mktemp -d /tmp/tuldok-pressure.XXXXXXXX)
  trap 'rmdir "$volume"' EXIT
  TMPDIR="$volume" TULDOK_TEST_PRIVATE_TMPFS=1 \
    unshare --user --map-root-user --mount --propagation private -- sh -ec '
      mount -n -t tmpfs -o size=8m,mode=0700,nosuid,nodev tmpfs "$TMPDIR"
      exec python -m unittest -v test_tuldok_project_continuation
    '
)
python -m unittest -v test_tuldok_project_{launcher,builds,builds_commands,completion,build_requests,gpu_guard} \
  test_tuldok_{checkpoints,checkpoint_training}
```

Linux Mint 22.2, CPython 3.12.3 and PyTorch 2.14.0+cpu. Before
`51fda335` both allocation and save failures reported exit 1 alone.
The allocator reported error 12. A 9 MiB tensor in the second save
exceeded the private 8 MiB volume. Closing the archive raised a second
error about stream position after the original error 28. Both diagnoses
now survive inspection from another process. The log checks reject a
generic position error, missing or truncated evidence and signals alone.
The staging check left one 4 KiB page free for a 20,510-byte payload.
It confirmed no command started and no staged copy remained. A separate
injected quota check covers EDQUOT. Neither error copies a payload path
into the run problem.

When the volume stayed full through outcome publication, the original
message incorrectly claimed a process could not be stopped. The run
had no survivors. Before `910a7838`, the consumer also accepted a
success record alongside a failed supervisor exit. The new protocol
requires a successful supervisor exit and checks the result fields.
It reports storage exhaustion separately from the trainer's exit
status, which remains unknown when publication fails. No failed or
unknown attempt published a product.

| Failure | Parent state | Last logged step | Replayed steps | Stage ms | Restore ms | Verify ms | Continued command s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CPU allocation | failed | 10 | 2 | 0.288 | 2.551 | 0.191 | 3.573 |
| Checkpoint save | failed | 16 | 8 | 0.272 | 2.401 | 0.191 | 3.644 |
| Outcome publication | unknown | 10 | 2 | 0.326 | 2.013 | 0.195 | 3.823 |

Each explicit CLI `--continue-from` created a child and confirmed a
restore from the original step 8 payload. Its bytes stayed unchanged.
The new step 16 checkpoint identified that parent. Both traces matched
the corresponding parts of the uninterrupted run, including the replayed
steps. Scalar values and tensor bytes matched at steps 16 and 24 across
the full saved training state. All three children finished eight updates.

These are single observations on a shared CPU host. Command time includes
trainer restore and excludes staging and verification. The continuation
suite passed all 36 tests in 120.227 s. All 225 related tests passed in
178.442 s. The tests used a process-local address limit, private tmpfs
and simulated GPU readings. System-wide memory exhaustion, power loss
and physical GPU recovery remain unverified.

## L2 Decoder activation recomputation

Start `feat/research-decoder-recompute` from #317 at `9ba9f8d0`.
The decoder stores block intermediates for backward. Offer a choice
at project preparation that trades extra work for lower activation
storage. Own the byte decoder model, trainer, preparation, README,
decoder tests, a CPU comparison script in `scripts/`, this plan,
its measurements and the issue list. Keep the default settings and
cost unchanged. Keep existing generated studies on their own code.

Test full and local masks with dropout. Require exact CPU agreement for
samples, traces and final weights with the ordinary trainer. Verify a
BF16 interruption and restore, rejection across modes, offline probes,
inference, the managed matrix, direct control and selective reuse.
Count the extra forward block matrix products in both the work report
and design. Check the estimate with independent PyTorch operation counts.

Compare the existing reference trainer before editing. Then run four
alternating pairs of fresh processes with and without recomputation
on the same pinned Python corpus, seed 17, full attention, 50,563,072
parameters, 48 CPU FP32 updates, one core, one save at 24. Keep all
rounds. Require identical trace and named tensor digests across all
fits. Report per-fit process peak RSS and throughput over the 46
measured updates including checkpoint time. Use the B3 ceiling of
4 GiB trainer RSS and report scheduling pressure. Separately measure
unique non-parameter storage saved by autograd in the first forward
pass, including shared inputs once. Require a reduction in this
storage and report whether median process peak falls. No throughput
improvement is assumed. Never translate CPU results to VRAM or
GPU speed. Physical verification requires separate authorization.

The B3 and recovery checks pin the instrumented source and embedded
checkpoint key. Extend `scripts/benchmark_decoder.py` and its tests
to accept the new default only with independent direct and managed
evidence matching B1, retaining the old source checks. Use B3's
existing profiler. Compare on/off in the same engine within a pair,
in order direct, managed, direct, managed. Reverse the order for
the second pair per engine. Compare evaluation and case ranks too.
Exclude the compatibility-dependent checkpoint digest only across
settings or trainer changes. Require its exact match within each
setting across engines and repetitions.

### L2a Recovery under recomputation

Exercise the highest-risk combination in `scripts/benchmark_recovery.py`.
Add an explicit mode to the existing 50.56M CPU cancellation and
parallel-edit check. Require L2's verified recomputed checkpoint
and the B1 trajectories, weights, evaluation, sample and ranking.
After a committed trainer change, staged replacement and dirty draft,
continue with the original source. Require exact equality through
update 48, intact later versions and zero work on the final plan.
Record timings and lost updates. Cover both modes and rejection of
mismatched evidence in the decoder benchmark tests. Document in the
decoder README and this ledger.

### L2 verification

On Linux Mint 22.2, Intel Core Ultra 9 275HX, CPython 3.12.3, PyTorch
2.14.0+cpu, NumPy 2.3.5, SafeTensors 0.8.0 and PostgreSQL 16, the
[pre-change fit](l2-before.json) reproduced G10's code, data, updates,
checkpoint, weights, scores, worst case and sample. Run
`scripts.benchmark_decoder.run_trial` with a temporary directory,
engine `direct`, core 4, DVC absent and the B1 byte decoder study
record. This used the original decoder from `9ba9f8d0` and the
extracted profiler in `a2bfb863`. Its 291.84 tokens/s and 1,237,592
KiB peak RSS are one baseline observation outside the paired sample.

Before `70975ed0`, the preparation flag was missing and setting
`recompute_blocks` in a recipe silently left the forward calls and
budget unchanged. Four targeted tests reproduced the omissions. The
new setting wraps each block's math in non-reentrant PyTorch activation
checkpointing. The repeat restores the RNG for dropout. Block output
probes remain outside the replayed function. The ordinary forward
path also handles inference. A repeated forward charges the reference
fit 107,577,081,856 FLOPs per update instead of 80,733,536,256. Both
include the output projection once per forward and its two gradients.
Math attention operation counts check the formula on both small masks.
Checkpoint compatibility includes trainer sources and settings.

Use the B1 packages above with Pillow 12.3.0, the project requirements
and a disposable database configured in `TULDOK_DATABASE_URL`. From
the repository root on Linux, choose a private directory with at least
6 GiB available and a permitted core. Keep the CPU-only interpreter
active for all commands.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD/tests:$PWD" PYTHONDONTWRITEBYTECODE=1
base=$(mktemp -d /tmp/tuldok-recompute.XXXXXXXX)
python scripts/benchmark_decoder_recompute.py "$base/paired" --core 4
python scripts/benchmark_recovery.py "$base/recovery" --parallel-edits --recompute-blocks
python -m unittest -v test_tuldok_{byte_decoder,decoder_diagnostics,probes,project_matrix,project_work_budget}
python -m unittest -v test_tuldok_decoder_benchmark
```

### L2 results

The [eight fits](l2-decoder.json) used `70975ed0` for the model and
trainer and `a2bfb863` for the comparison. The four pairs ran in
order on core 4. Each cell below gives the median of two observations
per engine and mode. The raw rows retain order and timings. No process
exceeded 4 GiB RSS or triggered a B3 scheduling flag.

| Engine | Standard peak MiB | Recompute peak MiB | Standard tokens/s | Recompute tokens/s |
| --- | ---: | ---: | ---: | ---: |
| Direct PyTorch | 1214.15 | 1166.33 | 307.99 | 220.78 |
| Tuldok | 1209.51 | 1175.55 | 305.21 | 221.17 |

All fits matched the B1 dataset, 48 update records, final named
tensors, 32 validation scores, worst case and sample artifact. The
606,915,037-byte step 24 payload was byte-identical within each mode
across engines and repetitions. Different source and settings keys
produce different checkpoint bytes. The reference reader requires
separate verified records for both modes and still checks B1 and G10.

Separate first-forward observations using saved tensor hooks counted
154,609,668 bytes across 264 distinct non-parameter allocations and
9,742,340 bytes across 25 with recomputation. The loss was
5.447310924530029 in both. This 93.70% reduction covers storage
retained for backward, including inputs and masks. It excludes
parameters and does not represent all peak live memory. The managed
RSS saving was only 33.96 MiB against 84.04 fewer tokens/s. Leave
recomputation off by default. These short observations cannot settle
the tradeoff for longer contexts, other CPUs or an overnight GPU fit.

### L2a results

The [recovery trial](l2-recovery.json) at `d69ae5a8` cancelled the
50.56M recomputed run at update 26. The saved review selected the
original trainer and update 24. After review, the staged and unstaged
versions both changed again. The child repeated updates 25 and 26,
completed through 48 and reproduced the direct trace, weights,
validation, sample, worst case and L2 checkpoint. The later commit,
index and working copy survived intact. An ordinary plan correctly
reported stale training. Evaluating with the original trainer restored
in the disposable study reused the fit. The last plan requested
zero builds.

Cancellation took 0.501 s. The 606,915,037-byte payload took 0.499 s
to stage, 0.495 s to restore and 0.175 s to verify. Continuation took
37.837 s including recovery and the 24 updates. Evaluation took
6.741 s. These single observations overlapped regression tests and
are separate from the sequential comparison above.

All 67 decoder, matrix, budgeting, diagnostics and probe tests passed
in 258.192 s. All 15 decoder benchmark tests passed in 1.724 s. The
managed quick checks covered both modes with full and local attention,
two seeds, separate validation and final panels, offline replay with
probes and reuse. In the CPU equivalence checks, FP32 and BF16 matched
in gradients, parameters, update records and RNG state. The BF16
interruption checks rejected changed modes and matched all tensors
after resuming. Ruff and the Git whitespace check passed.

## G11 Early stopping with reused trials and sparse validation

Start `fix/research-sweep-stopping` from #318 at `5cb71de4`. The
current implementation skips the rung history of a reused fit. Compare
two trials from a fresh halving sweep with the same schedule extended
from one completed trial. Require identical stopping decisions and
counts at every rung, exactly one new launch and an untouched earlier
run. Replay the recorded log under the current sweep's approved rule.
Never cancel a reused run or claim a completed trial was stopped.

Preserve the default latest-finite crossing rule for existing projects.
Offer an explicit step-only exact observation rule. Never carry a
different step's value or a nonfinite value into a comparison. Support
separate training and validation lines at the same step. Show missed
comparisons and the actual metric step. Verify multiple crossed rungs,
late final reads, time-based legacy sweeps, higher and lower objectives,
ties, missing values and the difference between a decision and actual
cancellation. Preserve completed-trial ranking and historical evidence.

Own `tuldok_project/{sweeps,sweep_definition}.py`, the sweep schema,
the workspace sweep view, its headless browser check, the project sweep
tests, the project-folder contract, this ledger and issue list. Verify
the user-visible rule, trial state and missed observations as text in
the existing table using the actual service in isolated PostgreSQL.
Use the existing headless software-rendered browser fixture without a
desktop session. Run project sweep and related regression suites on
CPU. No GPU loads.

### G11 verification

At `5cb71de4`, a fresh two-trial sweep stopped the weaker trial at
the first decision. Extending the same search from one trial let it
run all 40 steps. The earlier scores were absent at steps 5, 10, 20
and 40. With `ecc12196` the extension launched one fit, counted both
scores at step 5 and stopped the weaker fit. The fresh and extended
decisions matched on target, score, population, cutoff count and
outcome. Earlier products and run history stayed intact. Changing the
approved rule and reusing two completed trials required zero launches
and left both completed. A final log read can record a failed cutoff
without claiming that a finished fit was cancelled.

The default latest-value rule could use a single score at step 8 for
targets 2, 4, 8 and 16. With `60ce8667`, opt-in exact observations
compared only step 8. At `b40905a1`, the browser showed the missing
step 1 in all six rows. Four trials completed after comparisons at 5
and 25. Two were pruned at 5. After editing the definition to use
`loss` and latest values, the saved run still showed `val/loss` and
exact observations. The live count reached six. Light and dark views
at widths 1440 and 390 passed without script or request errors.

On Linux Mint 22.2 with isolated PostgreSQL 16, Python 3.12.3,
CUDA hidden and one math thread, run from the repository root with
`PYTHONPATH=tests:.` and the test database configured.

```sh
python -m unittest -v test_tuldok_project_sweeps test_tuldok_project_check \
  test_tuldok_project_offline_check test_tuldok_project_training \
  test_tuldok_project_build_requests
node tests/browser_project_workspace_sweeps.cjs --shots "$shots"
```

The first shell exited on signal 15 after logging success. A direct
rerun exited zero with 186 tests passing in 82.184 seconds, including
42 sweep tests. Node 24.12 and headless Chromium ran with GPU rendering
disabled and no desktop connection. Ruff, Node syntax checks and Git
whitespace checks passed. These trainers log controlled scores. Polling
can allow extra steps. Verify real optimization and report the historical
decisions from the CLI and Python before assessing compute savings.

## G12 Inspect and reproduce a budgeted search

Start `feat/research-sweep-report` at #319 (`f2d0be23`). The service
already answers sweep queries. Make those same results available from
the CLI and named Python calls. Keep recent history bounded, but accept
an exact older ID only for the sweep that owns it. Show the recorded
rule, goals, values, missed decisions, reuse, observed work and actual
outcomes. Preserve earlier definitions across edits. Do not describe
cancelled or failed trial processes as successful builds. Cover the
empty, unbuilt, historical, wrong-ID and mixed-outcome cases. Own the
sweep lookup and execution result, CLI, v1 helpers, sweep tests,
project-folder contract, ledger and CPU example in examples/work-budget.

Use the existing small attention decoder in a private Git project with
one CPU thread and CPU-only PyTorch. Predeclare a two-rate comparison
(0.002 and 0.000001, seed 1 for order) with identical initial weights,
token batches and separate fixed validation sequences. Train up to 240
updates of 16 × 64 tokens, log training every update and validation
every 20 updates. Compare an unpruned control, fresh exact halving
(first target 10, factor 2), and the same search extended from one to
two trials. Require identical validation scores at common measured
steps, identical decisions for fresh and extended searches, a reused
first fit, one new launch on extension, and no change to prior evidence.
Record actual final logged steps and elapsed times. Expect an early
stop for the slower learner before 240 updates. Report late cancellation,
a different winner or no savings if observed. Do not infer general speed,
test quality or GPU performance from this check.

### G12 verification

At `f2d0be23` exact lookup failed after 20 newer records. The CLI
lacked a sweep read and counted cancelled processes as successes at
the end of a finished schedule. At `0334c370`, the build prints its
own inspection command. The CLI and Python helpers return the service
results. Tests check the exact historical ID after 20 newer records,
reject prefixes and other sweeps' IDs, preserve evidence after editing,
and separate completion from pruning and process failure. At `7ca16a7a`
the text also quantifies how far the log advanced past a pruning
threshold, without inferring a gap on old rows or completed replays.

Follow the [CPU example](../../../examples/work-budget/README.md#inspect-a-learning-rate-sweep)
at `b7e9ae5e`. Run `prepare`, commit in a new repository, connect CPU
PyTorch, build control, fresh and extend, save the first JSON, raise
the trial budget, commit, rebuild extend and run `verify`. Used
`--yes` after review. Two independent project stores on one private
PostgreSQL 16 server, Linux Mint 22.2, Core Ultra 9 275HX, one thread,
Python 3.12.3, torch 2.14.0+cpu and CUDA hidden. The second run used
a folder with spaces during the regression suite. These are workflow
repetitions with the same seeds. [Results](g12-halving.json) include
project commits, trainer digests, fit IDs, elapsed seconds and scores.

| Search | First project, new steps | Seconds | Repeat, new steps | Seconds |
| --- | ---: | ---: | ---: | ---: |
| Full control | 480 | 8.478 | 480 | 9.355 |
| Fresh halving | 382 | 7.888 | 287 | 8.199 |
| First fit | 240 | 4.158 | 240 | 4.600 |
| Extension alone | 155 | 3.745 | 110 | 3.744 |
| First fit and extension | 395 | 7.903 | 350 | 8.343 |

All twelve distinct fits matched their control prefixes on every
logged training and validation loss. All searches selected 0.002 at
final validation loss 2.4600486755371094. Each extension reused the
exact first fit and started one new process. Both skipped step 10,
compared two scores at 20 and made the same decisions as fresh
halving. An in-memory perturbation of one decision score failed
verification. The weaker fits logged through steps 142 and 155 in
the first project, 47 and 110 in the second. These figures bound
observed work only. They do not establish a typical speedup or a
quality advantage. Next, shorten the delay between a qualifying
observation and cancellation and measure overhead on a full fit.

With `PYTHONPATH=tests:.` and the disposable database configured,
the following command passed 227 tests in 136.028 s, including 47
sweep tests. A prior invocation omitted the tests directory and
failed import before running any cases. Ruff and Git whitespace
checks passed.

```sh
python -m unittest -v test_tuldok_project_sweeps test_tuldok_project_check \
  test_tuldok_project_offline_check test_tuldok_project_training \
  test_tuldok_project_build_requests test_tuldok_project_v1 test_tuldok_project_cli
```

## B14 · Extend a learning-rate search after process exit

At `90f5daf1` G13 measured cancellation against earlier Tuldok.
Compare an established search library on actual training. The sweep
maintainer owns scripts/benchmark_halving.py, a score callback in
examples/work-budget/halving_fit.py, tests/test_tuldok_halving.py,
this section, issues.md and b14-halving.json. Keep Optuna optional.

Use G12's CPU decoder and rates, seed 1729, fixed train and validation
streams, one CPU thread and 240 updates per fit. Hide CUDA. Run an
unpruned direct control for both rates. Use two serial trials so both
tools keep one of two at each decision. Report validation every 20
steps with a first comparison at 20 and factor two. Use
[Optuna successive halving](https://optuna.readthedocs.io/en/stable/reference/generated/optuna.pruners.SuccessiveHalvingPruner.html)
with SQLite, an enqueued order and in-process decisions. Use Tuldok
with a private PostgreSQL database, committed rate order and exact
observations. Time the whole command for one trial. Exit, increase
the budget and time the command that adds a second trial. Exclude
environment preparation, definition edits and external verification.
Measure both rate orders with each engine going first once per order.

Require exact training and validation prefixes, the original fit
unchanged on extension, a single new fit, the same winner, and the
same keep or stop decision at each common rung. Report extra updates
after the first rejection and actual process times. Target at most
two logged updates past rejection and 10% less median extension
time than the alternative for an advantage in each order. Report
misses. These are matched repetitions on one task. They cannot
establish general search quality or researcher effort. Limit each
command to 600 seconds with at least 3 GiB free before launch.

### B14 results on December 28, 2026

The [eight two-stage searches](b14-halving.json) at `a2128aed` used
CPython 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5, Optuna 5.1.0 and
private PostgreSQL 16 on Linux. The direct fits reproduced all 24
G12 validation measurements. All 16 search fits matched those two
controls at every logged step. All eight extensions retained the
original trial and added one. Both tools chose 0.002 with validation
loss 2.4600486755371094. Putting the stronger rate second kept
both trials through update 240. Putting it first rejected the
weaker rate at 20. No held-out test data entered the search.

| Second rate | First engine | Tuldok first / extend s | Optuna first / extend s | Extra updates Tuldok / Optuna |
| --- | --- | ---: | ---: | ---: |
| 0.000001 | Tuldok | 4.566 / 3.700 | 5.381 / 4.245 | 8 / 0 |
| 0.000001 | Optuna | 4.444 / 3.653 | 5.354 / 4.193 | 14 / 0 |
| 0.002 | Tuldok | 4.584 / 4.472 | 5.322 / 5.137 | Both kept |
| 0.002 | Optuna | 4.433 / 4.494 | 5.383 / 5.064 | Both kept |

Tuldok's median extension command took 12.9% less time on the
pruning path and 12.1% less on the full path. Both cleared 10%.
Tuldok missed the two-update cutoff twice. Its log observer and
supervisor check separately. Optuna consulted the pruner inside
the trainer. The 22 extra logged updates represent 22,528 token
predictions. An unlogged update might also have started.

Each command starts a new interpreter. Times include imports, opening
the store and process shutdown. Optuna uses a local SQLite file and
Tuldok uses an already running database and separate trainer process.
The result covers this persistent restart workflow only. It does
not measure a warm Optuna process, larger sweeps, development time,
GPU savings or independent seeds. With more candidates, rounding
and early promotion rules can differ between implementations.

Use an empty path outside Git, the application requirements and the
versions above. Configure a disposable database first. The driver
creates new repositories and local stores. Use the checkout root.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m scripts.benchmark_halving "$NEW_DIR"
python -m unittest -q test_tuldok_halving test_tuldok_research_benchmark
```

All 15 checks passed, including recomputing decisions from the
direct scores. Optuna is only required for the benchmark command.

## G13 Reduce work after a stopping decision

Start `perf/research-sweep-cancellation` from #320 at `10190223`.
G12 saw 27–135 extra logged updates. A trial can wait twice, first
for the scheduler's log read (250 ms), then for the supervisor's
cancel check (500 ms). Use 50 ms for both when a trial has a time
budget or enough prior scores for pruning. Preserve ordinary polling
elsewhere, GPU monitoring, process scans, disk sampling, cleanup,
reservation ownership and the distinction between a decision and
confirmed cancellation. Keep final reads observational. Own sweep,
build and launcher internals, focused tests, contract and ledger.

Compare parent A with candidate B in three serial pairs AB, BA, AB.
Use fresh projects and isolated storage for each with G12's fixed
seeds, CPU decoder and settings. Run the two-trial fresh search plus
a second search with the rates reversed so the second trial is
monitored through all 240 steps. Use the same two full fits as
controls for every shared training and validation point in each
project. Require identical decisions across versions, no missed stop,
no false prune, and identical control losses. Target at least 50%
lower median logged step gap from the step-20 cutoff and at most 10%
regression in the median duration of the monitored full second fit.
Record the raw measurements and report inconclusive or negative
results. Run the existing extension check and verify actual shutdown
and child cleanup separately. No GPU loads.

### G13 verification

The scheduler knows the prior scores before a serial trial begins.
At `7d8435b2` it chooses the shorter interval for a deadline or when
one rung already has at least `factor - 1` scores. The supervisor reads
that choice in its private launch description. No other process gets
that setting. The supervisor still owns the process group and reaps
children. The scheduler still joins its log reader before its final
observation. The parent's GPU monitoring callback runs independently.

Used `git archive` for parent A (`10190223`) and candidate B
(`7d8435b2`). Reproduce from each archive root in order 1A, 1B,
2B, 2A, 3A, 3B. Follow the [G12 setup](../../../examples/work-budget/README.md#inspect-a-learning-rate-sweep)
with a new project directory and local product home each time. Before
the project commit, duplicate the search with rates reversed.

```bash
"$CPU" - "$PROJECT" <<'PY'
from pathlib import Path
import json, sys
path = Path(sys.argv[1]) / "sweeps"
doc = json.loads((path / "fresh.json").read_bytes())
doc["title"] = "steady"
doc["parameters"][0]["values"].reverse()
(path / "steady.json").write_text(json.dumps(doc, indent=2) + "\n")
PY
```

Commit, check and connect as in G12. Build `sweeps/fresh` and then
`sweeps/steady`. Read both with `tu sweep PROJECT NAME --json` and
`v1.Project.call("sweep", sweep=name)`. The JSON matched. Use the
second trial's last logged step minus 20 in fresh, and its `seconds`
in steady. The latter includes process startup and shutdown. Read
the unaggregated logs with `halving.curves`. [Raw records](g13-cancellation.json)
include the exact decisions and SHA-256 of each fit's training and
validation points serialized as compact JSON in that order.

| Pair | A gap | B gap | A full fit (s) | B full fit (s) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 68 | 14 | 4.252 | 4.395 |
| 2 | 65 | 14 | 4.264 | 4.256 |
| 3 | 108 | 4 | 4.257 | 4.572 |
| Median | 68 | 14 | 4.257 | 4.395 |

The median gap fell 79.4%. The median full fit took 3.24% longer.
Both met the stated bounds. Median elapsed time for the complete
fresh search was 8.080 s in A and 7.787 s in B. All 24 fits matched
the full control prefix at the same rate on every logged training
and validation point. Every first fit completed. Every weaker second
fit was pruned and every stronger second fit completed. All six
projects skipped the missing score at 10 and made identical decisions
within each order. Reversing the order changes how much work runs,
even with the same final winner.

A separate six-fit G12 replay on B during regression testing stopped
the weaker trial at logged steps 26 and 25 in the fresh and extended
searches. The extension reused the first fit and launched only one.
Both selected the full control's 0.002 rate. The three paired timings
are local observations on a Core Ultra 9 275HX with CPU PyTorch
2.14.0, Python 3.12.3 and one thread. There is no latency guarantee
or evidence here for different hardware, seeds or log rates.

### G13 supervision checks

At `07add3d4`, an additional regression captured the timings sent to
four real supervisors. Cancel checks went from 500 to 50 ms, then back
to 500 in a new search and 50 after reuse. All four kept 500 ms parent
ticks. A controlled clock test observed ten process scans and one disk
scan in 5.25 s of faster checks. Another test had a forked child request
cancellation before the first slow parent tick and checked for survivors,
zombies and leaked handlers.

Use G12's isolated database and Python paths with CPU PyTorch.

```sh
python -m unittest -v test_tuldok_project_launcher test_tuldok_project_sweeps \
  test_tuldok_project_gpu_guard test_tuldok_project_builds \
  test_tuldok_project_builds_commands test_tuldok_project_build_requests \
  test_tuldok_project_continuation
```

The suite ran 279 cases in 282.696 s with 277 passing. The two
private-volume cases were skipped there and passed separately in
29.684 s under the [R8 private mount procedure](#r8-linux-verification).
The additional supervisor timing assertion passed on a focused rerun.
The CPU wheel warned that optional NumPy was absent during recovery
testing. The tensor comparisons ran in PyTorch. GPU tests used stand-ins.
Ruff and Git whitespace checks passed.

## D10 Stream larger training corpora through overlap checks

Start `feat/research-corpus-audit` at #321 (`46ed7eb6`). The D5
checker holds the whole manifest and referenced text bodies, refusing
either above 32 MiB. Test an explicit larger per-product budget in
the CLI and Python. Preserve the current default and the separate
line, individual file, record, link, image and benchmark phrase limits.
Show how many manifest bytes, referenced text bytes and selected word
windows were actually checked, including repeated references. Reject
an exhausted budget or failed verification without a partial report.

Use one verified product identity for all bytes, including rereads.
Refuse unsafe paths, substitutions during verification, malformed UTF-8,
and missing or oversized records even outside the selected splits.
Keep exact overlap, normalized text, direct phrases, image review,
source bridges, deterministic witnesses and truncated examples intact.
Bound line and text reads and the retained size of long source labels.
Own the contamination reader, local file helpers as needed, image
review, v1 and CLI bindings, focused tests, a reproducible CPU benchmark,
project-folder contract, this ledger and issue list.

Compare fresh processes on identical synthetic corpora and CPU with
the parent. Try a sub-limit control and a mixed training product with
at least 128 MiB each of inline and file text and over ten million
training windows. Plant excerpt matches including the final records,
source-only matches and negative controls including a phrase split at
a record boundary. Require all and only expected witnesses, exact
coverage, no partial success, and under 160 MiB peak process RSS on
the larger check. Record timing, peak RSS and remaining constraints.
Exercise an actual managed project through both interfaces on CPU.

After the 256 MiB scan, extend the same protocol to 512 MiB each of
inline and file text, 1 GiB combined. Use a 1024 MiB budget. Sample
the final trigram of every second file and every 256th inline record
to stay within the example cap. Require 513 exact expected witnesses,
no boundary false positive, all 66,048 training records and less than
256 MiB peak process RSS. Record any failure without relaxing the
initial control or its 160 MiB bound.

### D10 verification

The reader at `079065b7` checks the manifest in two passes against the
same recorded product. It reads referenced text individually, including
repeated references and excluded records. A changed file, invalid text
or an exhausted budget stops the comparison. The [CLI and Python API](../../contracts/project-folder.md#larger-text-corpora)
at `0b4f75a7` keep the 32 MiB default and allow 1–4096 MiB separately
for each manifest and each product's total referenced text.

On Linux Mint 22.2, Intel Core Ultra 9 275HX, Python 3.12.3, CPU only,
the [recorded checks](d10-corpus.json) used one fresh process per cell.
Text size excludes JSON overhead. Seconds cover the comparison and peak
RSS covers the process. The harness checks all witness IDs before
omitting examples from the saved reports.

| Reader | Text | Training records | Training trigrams | Matched cases | Seconds | Peak RSS (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent `46ed7eb6` | 32 MiB | 2,064 | 2,093,024 expected | 33 / 35 | 1.324 | 102,252 |
| `079065b7` | 32 MiB | 2,064 | 2,093,024 | 33 / 35 | 1.242 | 45,680 |
| Parent `46ed7eb6` | 256 MiB | refused | — | no verdict | — | 74,460 |
| `079065b7` | 256 MiB | 16,512 | 16,744,192 | 257 / 259 | 9.674 | 62,548 |
| `0b4f75a7` | 1 GiB | 66,048 | 66,976,768 | 513 / 515 | 38.528 | 105,164 |

The 32 MiB control had identical product hashes and 55.3% lower peak
RSS with streaming. The parent exited 1 with empty stdout at its 32 MiB
manifest limit on the larger pair. Both larger scans met their memory
targets. The 1 GiB check found all 512 planted excerpts, including the
last inline and file records, and one case linked only by source.
A phrase spanning a record boundary and unseen words stayed clear
at every size. The checker counted all searched windows on both sides.

Reproduce from the repository root with the harness at `45758ccc`.
Use a fresh temporary directory with room for the archive and products.
Prepare each pair once, outside the measured processes. Each size
argument gives MiB per storage type. Expect the parent refusal below.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
mkdir "$work/baseline"
git archive 46ed7eb6 | tar -x -C "$work/baseline"
script=scripts/benchmark_contamination.py
for size in 16 128 512; do
  .venv/bin/python "$script" prepare "$work/data$size" --mib "$size"
done
for size in 16 128; do
  status=0
  PYTHONPATH="$work/baseline" /usr/bin/time -v .venv/bin/python "$script" check "$work/data$size" || status=$?
  (( status == (size == 128) )) || exit 1
  /usr/bin/time -v .venv/bin/python "$script" check "$work/data$size" --corpus-mib 256
done
/usr/bin/time -v .venv/bin/python "$script" check "$work/data512" --corpus-mib 1024
```

In a managed Git project on private PostgreSQL 16.15, the default,
zero and 4097 MiB requests each exited 1 with empty stdout on a
manifest over 32 MiB. With `--corpus-mib 64 --phrase-words 3`,
the train and test splits yielded 2,048 and one window respectively.
Only training ID `1023` matched case `q`. CLI JSON matched Python
and `--fail-on-overlap` exited 3. Both managed tests passed in 3.904 s,
including historical product tampering and wrong-project refusal.

All 394 tests passed in 209.649 s with the private database, temporary
home, CUDA hidden, display variables unset, `BROWSER` pointing to
headless Chromium and `TULDOK_TEST_IMAGE_REVIEW=1`. This included both
offline browser checks and the managed tests above. Run in Bash with
the same isolated settings and the project virtual environment active.

```bash
PYTHONPATH=tests:. python -m unittest -v \
  test_tuldok_project_{contamination,image_pixels,near_images,image_review,steps} \
  test_tuldok_project_{integrity,inside,temporal,cli,v1,case_inspection,replay} \
  test_tuldok_project_{check,offline_check,matrix,benchmark_evidence,store}
```

These are synthetic checks with small benchmark indexes and single
timings. Cache state was uncontrolled. The input budget does not
predict RAM usage. Limits on records, unique paths, links, individual
files and benchmark phrases still apply. Test natural training text
and larger evaluation indexes before generalizing. A clean scan alone
cannot establish independent evaluation.

## D11 Check the decoder's packed data for validation overlap

Start `feat/research-decoder-audit` at #322 (`b6012ae8`). The managed
quick corpus on CPython 3.12.3 was refused for missing `records.jsonl`
(exit 1, empty stdout). Its existing anchor filter excludes exact
64-byte copies. It cannot quantify shorter normalized excerpts.

Add an optional managed validation audit to the decoder example.
Read only packed training pairs and validation cases from the original
run. Match both sides against the pinned inventory. Keep document
boundaries, exact bytes, source names and case identities. Reject
damage, partial text and ambiguous provenance. Keep the final panel
out of the audit and the audit out of training dependencies. Own the
example, decoder tests, this ledger, evidence and issue list.

On the same installation compare the new managed dataset against
the parent byte for byte for training and validation. Before viewing
matches, choose five consecutive normalized whitespace words for the
primary check and three for a sensitivity check. Independently compute
every window and witness with literal tuples and a direct lookup.
Require exact agreement with CLI and Python including all counts,
source IDs and example witnesses. Record even zero or adverse findings.
Confirm only the audit rebuilds after an audit code change. Exercise
both quick training modes and reuse with private PostgreSQL, CPU only.

### D11 verification

The [optional dataset](../../../examples/byte-decoder/README.md#check-validation-cases-against-training-text)
at `f2eb09fd` accepts the two outputs from a single `datasets/python`
run. It checks both packed columns, boundaries, byte range and each
training document hash. It checks each scored window against the
recorded source file, offset and bytes. It refuses incomplete UTF-8.
The final panel is absent from its declared inputs and records. The
original dataset, training sources and model selection stay unchanged.

Used Linux Mint 22.2, Intel Core Ultra 9 275HX, CPython 3.12.3, NumPy
2.3.5, torch 2.14.0+cpu, SafeTensors 0.8.0 and private PostgreSQL 16.15.
The [measurements](d11-decoder.json) include the run lineage, both
reports, original case IDs and hashes. Repeat using two fresh quick
projects on the same installation. Prepare and connect as in the
example. Run `decoder_project build datasets/python` in the parent
project at `b6012ae8`. Its run ID for both sides of the check below
gave exit 1 and empty stdout. Add the two audit files to a second
project before its first build, then to the existing parent project.
Build `datasets/validation-audit` in each and use the audit run ID.

```bash
for width in 5 3; do
  /usr/bin/time -v python -m tuldok_project contamination "$root/project" "$audit" "$audit" \
    --train-split train --benchmark-split validation --group-by meta.source \
    --phrase-words "$width" --limit 32 --json > "$base/overlap-$width.json"
done
```

The packed train and validation files matched byte for byte across
projects. The existing project built one additional CPU step. It
produced the same audit digest and checks as the new project, apart
from the run ID. All 153 training documents (4,560,761 bytes) and 32
validation cases (129 bytes each) contributed phrases at both widths.
Timings include CLI startup in the new project. One run per setting.

| Words | Training windows | Validation windows | Cases matched | Seconds | Peak RSS (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 479,604 | 318 | 2 | 0.62 | 70,856 |
| 3 | 479,910 | 382 | 16 | 0.66 | 70,820 |

The five-word hits were prose about queue size in `asyncio/queues.py@521`
and `queue.py`, and common wording in `email/_encoded_words.py@1372` and
`profile.py`. No exact document or shared source path matched. The
three-word sensitivity check shows how much the chosen width matters.
Overlap means a phrase was available to the trainer. It says nothing
about whether a particular update used it or whether a fit memorized it.
The full panel remains in the study. Independence remains unknown.

The [independent check](../../../tests/decoder_audit_check.py) at
`0fdab211` reconstructs training text from target columns split on EOS.
It compares each document and each validation row with the audit, then
uses literal word tuples for a second search. Both checks agreed with
the CLI and Python on counts and all displayed witnesses. After a
change to the audit alone, both quick modes rebuilt one audit step,
kept the corpus run and scheduled zero validation builds. Both managed
studies still matched the direct control and completed final scoring.

The combined run passed 76 tests in 181.153 s. The expanded six-test
audit suite passed separately in 0.140 s, including two additional
tests of substitutions and ambiguous sources. Rechecked both measured
reports with the expanded coverage assertions. Repeat with the
disposable database environment active and a private product home.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest -v test_tuldok_decoder_audit test_tuldok_byte_decoder \
  test_tuldok_decoder_{benchmark,diagnostics} \
  test_tuldok_project_{contamination,matrix,benchmark_evidence}
```

Next measure how the result changes across the declared phrase widths
without replacing the original scores. Larger evaluation indexes,
other installations and physical GPU runs remain open.

## D12 Quantify sensitivity to validation overlap

Branch `feat/research-decoder-sensitivity` from #323 (`da8c1552`).
Preserve every validation score in the decoder's primary full versus
local comparison. Report a descriptive sensitivity check on the same
paired observations. Predeclare both D11 widths (five and three words)
and show the matched and remaining cases at each width. Use the
candidate minus control mean NLL per seed, then average seeds equally.
Show reversals or an unavailable subset explicitly. Keep the original
fit pairs and distinguish shared case observations from independent
training runs. No change to selection, scoring, test access or training.

Use a fresh reference CPU project on the D11 installation. Train four
50,563,072-parameter fits, 48 updates each, seeds 17 and 29, using the
existing dense budget and one training thread. Do not run final scoring.
Keep the audit separate. Refuse mixed lineage, incomplete mapping and
unverified inputs. Directly recompute all means from raw scored rows
and D11 case IDs using decimal arithmetic (absolute tolerance 1e-12).
Require zero builds from readback and exact repeat JSON. Check known
reversals, empty and missing subsets and mismatched runs in tests.
Own the example reader, tests, README, plan, issues and measured results.

### D12 verification

Prepared a fresh [reference decoder](../../../examples/byte-decoder/README.md)
at `6fd5251d` on the [D11 installation](#d11-verification). Added
the two optional audit files to the project before its first commit.
Saved the span matrix, committed and built only validation and the
audit. The four CPU FP32 fits took 44.057–45.544 s each. Each used
3,875,209,740,288 estimated dense FLOPs, including two warmup and 46
timed updates. Evaluations scored the same 32 cases. The audit digest
matches D11 exactly. No final benchmark was run for this comparison.

Reproduce with the example's shell functions after the matrix commit.
The [saved report](d12-sensitivity.json) at reader revision `6c51e10c`
includes exact run IDs, digests, per-seed estimates and matched IDs.

```bash
decoder_project build benchmarks/span-validation
decoder_project build datasets/validation-audit
decoder_project runs --json > "$base/before.json"
python examples/byte-decoder/sensitivity.py "$root" > "$base/first.json"
/usr/bin/time -v python examples/byte-decoder/sensitivity.py "$root" > "$base/repeat.json"
decoder_project runs --json > "$base/after.json"
cmp "$base/first.json" "$base/repeat.json"
cmp "$base/before.json" "$base/after.json"
decoder_project plan benchmarks/span-validation
```

Mean local minus full validation NLL in nats per byte, negative favoring
local attention. Each seed contributes one equally weighted paired mean.

| Panel | Cases | Seed 17 | Seed 29 | Mean |
| --- | ---: | ---: | ---: | ---: |
| All | 32 | −0.024298 | −0.015168 | −0.019733 |
| Five-word matches | 2 | +0.004777 | +0.004042 | +0.004409 |
| Remaining at five | 30 | −0.026236 | −0.016449 | −0.021343 |
| Three-word matches | 16 | −0.016423 | −0.011113 | −0.013768 |
| Remaining at three | 16 | −0.032174 | −0.019224 | −0.025699 |

Both seeds favored full attention on the two five-word matches alone.
Removing matched cases left the direction of the full comparison
unchanged at both widths. These are descriptive partitions of one
panel with two seed pairs. They cannot identify a causal effect of
overlap, establish independent evaluation or predict longer fits.

The [decimal check](../../../tests/decoder_sensitivity_check.py) used
the original D11 matched IDs and the four raw result files. It summed
decimal scores by arm before subtraction. The maximum absolute error
over 45 means was below 2e-16. Readback took 1.17 s and 72,164 KiB
peak RSS on the second invocation. Both JSON files were byte identical,
all ten run records stayed unchanged and validation planned zero
builds. Committing a comment to the audit script in the disposable
study made the reader refuse stale evidence with exit 2 and empty
stdout. That change also left all validation fits reusable.

In the [D11 test environment](#d11-verification), all 83 tests passed
in 183.882 s, including the two quick modes, independent phrase checks,
decimal recomputation, exact readback, missing panels and sign reversals.
Run the following from the checkout in Bash.

```bash
python -m unittest -v test_tuldok_decoder_sensitivity test_tuldok_decoder_audit \
  test_tuldok_byte_decoder test_tuldok_decoder_{benchmark,diagnostics} \
  test_tuldok_project_{contamination,matrix,benchmark_evidence}
```

Keep this result conditional on one installation and very short fits.
Repeat on a fresh source panel and more seeds before drawing broader
conclusions. This CPU check preceded the shared GPU studies.

## A12 · Reuse selected saved weights in a different project

From dd1d2393 own adoption, saved product selection, CLI, tests,
contract and A12 evidence. Let a researcher choose saved files by
run ID or reference. Check the source inventory and whole selected
products before adopting anything, isolate the copies, verify staged
bytes against the selected files and retain source identities. Keep
adoption separate from native training history. Cover altered and
missing files, links, invalid paths, replacement and preview.

Exercise the handoff with a frozen JEPA transfer study. Predict the
spatial gradient magnitude of step 16 density from step 8 and eight
commands. Use periodic centered differences on the two axes. Fit
pixelwise linear readouts with an intercept and 0.01 ridge penalty
on frozen predicted features from JEPA and direct density training.
Use both branches of calibration families 3000000–3000031 and
lock families 3000032–3000095 for evaluation. No target features
at inference. Keep untrained features with the same initialization
and gradients of the direct density forecast as descriptive controls.

Primary contrast is JEPA minus direct features at seeds 71, 83, 97,
109, 127 and 139. Average relative L2 equally over both futures,
then families, then paired seeds. Require a paired 95% t interval
on this fixed panel excluding zero and an absolute mean difference
above 0.01 for a practical advantage. No tuning. Use one CPU thread
with CUDA hidden, repeat with independent saved outputs and local
storage, recompute scores and keep the project and evidence.

### A12 results

The lower error depended on what we let the researcher reuse. For a
linear readout, JEPA features won all six paired fits. To predict
plume fronts here, use the known spatial derivative on the original
direct model's density forecast. It gave the lowest error and needed
no calibration.

| Method | Mean relative L2 error |
| --- | ---: |
| Frozen JEPA features with a linear readout | 45.79% |
| Frozen direct features with a linear readout | 50.35% |
| Same readout on untrained features | 53.67% |
| Gradient of predicted density | 20.98% |

The planned difference was −4.57 percentage points, paired 95% t
interval [−7.04, −2.10]. This cleared both criteria in `3c11027e`.
The interval assumes independent, approximately normal seed differences
conditional on the 64 fixed test scenes. The two controls are descriptive.
Each pair reuses earlier models trained with similar estimated convolution
work. The result concerns a single target on one simulator. Replaying the
experiment adds no independent fits. See [paired errors and archive
digest](a12-transfer.json).

### A12 verification

At `167f9825`, the CPU study imported 12 frozen weights by reference
with `tu adopt --from-products` and repeated `--take` selections.
Each destination declared that it could not rebuild the original
weights. The dataset, 18 fits and 18 evaluations completed. A second
plan required zero steps. The 49 saved runs include the adopted inputs.
The first save produced no benchmark CSV and gave no explanation.
The CLI now reports why the summary stays local. The archived script
calculates the exploratory comparison from raw observations separately.
An import receipt cannot establish native training history.

Two separate projects used independent saved copies of the earlier
training runs. The audit checked source run identities, copied bytes,
frozen parameters, initializations, calibration inputs and ridge normal
equations for each shared 16-channel readout with unpenalized intercept.
The 96 new initial states had no digest overlap with the 156 earlier
states. NumPy with periodic padding reproduced the fields and all case
errors within absolute and relative tolerances of 1e-10. The two builds
agreed exactly on tensors and measurements.

The retained `jepa-transfer-2026-12-28` archive includes source, Git
bundles, raw outputs, import receipts, analysis, viewer and Tuldok
source. A fresh extraction verified 468 files and both sets of 37
pretraining and 49 transfer products. From its root run

```sh
PYTHONPATH=study/source/code python audit.py study study/pretraining replay replay/pretraining
```

After extracting Tuldok and setting a fresh disposable database, running
`bash ../repeat.sh /absolute/path/to/cpu/python` inside Tuldok reproduced
the transfer tensors and scores exactly on the same host. It reused the
pretrained weights. The third execution is retained separately in
`jepa-transfer-retrain-2026-12-28`. The offline viewer passed checks
across 768 scene, future and seed combinations at widths 375 and 1200.

The saved products, adoption, integrity, CLI, store and assessment
suites passed 155 tests including mutation, linked paths, preview,
replacement and withheld summaries. Ruff and whitespace checks passed.

## A9 · Find models and evaluations in a saved copy

At `63aaa6f4`, offline verification tells a recipient to look up a
reference in products.json and then find its opaque run directory.
The curves study alone has 33 directories. Give the recipient a
portable offline index with run folders, nested filenames, sizes,
benchmark subjects and enough provenance to distinguish revisions,
working files and adopted outputs. The local product reader owns
the CLI option, index, verification walk, tests and user guidance.
Keep the inventory and ordinary verification unchanged.

Generate only on request, beside the copy. Check the whole copy
before publishing. Collect file sizes in the same integrity walk.
Bound the extra memory. Do not overwrite a file, follow an output
link or load scripts, remote assets or saved file contents in the
page. Expose the status at generation time and how to recheck it.
Retain exact JSON behavior and avoid machine-specific paths.

Check moved copies without a database, nested and unusual names,
altered bytes, broken links, interrupted publication, access modes
and limits. Verify both phone and desktop layouts in an isolated
browser. Check the actual image, plume and nonlinear regression
studies against independent counts and sizes and repeat the restore
from the user's local backup. Preserve all original archives.

### A9 verification

On Linux with CPU Python 3.12 and isolated PostgreSQL 16, the product
index, saved product, integrity, CLI and saved comparison export suites
passed 49 tests. After adjusting recipe order and folder link labels,
the first three passed all 19 tests again. With the saved model
comparison from main at `389345df`, all 55 tests passed. The shared
inventory reader supports both selected model verification and the
full check for the page. The checks cover files with
unusual names, a same-size edit, links, limits, disk failure, permissions
and preserving both existing pages and the inventory.

Restored six checked archives into fresh storage. Ran
`tu verify-products DIRECTORY --index` at the restored and original
locations. The pages matched byte for byte. An independent filesystem
walk confirmed the totals below.

| Study | Runs | Files | Bytes |
| --- | ---: | ---: | ---: |
| Nonlinear regression | 33 | 35 | 260,906 |
| Character flow | 13 | 81 | 212,215,767 |
| Plume transport | 13 | 460 | 146,045,777 |

In headless Chromium at 390 and 1440 pixels, the three pages fit the
viewport, Enter expanded the file lists and a folder link on each live
page reached its local directory. No network requests were observed.
The archives and derived pages stay local. This checks navigation and
integrity. Independent handoff and study interpretation remain open.

## A8 · Keep trained outputs with a local study

The model-family guide starts in temporary storage. A Git export by
itself leaves weights, samples and recovery files in the local run
store. Make the default study location durable and add an explicit
local copy to the products CLI. Keep Git export and publication separate.

* Builds owns selection of current products and their recorded identities.
  Release the project before copying. Preserve the original listing.
* Copy complete output trees into a new private directory outside the
  project and product store. Check each copy against its run digest.
  Publish a relative inventory last and allow offline verification.
  Refuse empty selections, changed evidence, links and overwrites.
* Exercise the CLI against private PostgreSQL and a disposable study.
  Check benchmark subjects, hidden and nested outputs, edit independence,
  corruption, interrupted copies and offline verification after relocation.
  Exercise the model-family quick workflow on CPU and document omissions.
  No database restore, automatic retention, publication or new build.

### A8 verification

On December 28, 2026, Linux, Python 3.12.3, CPU PyTorch 2.14.0 and
private PostgreSQL, the model-family quick build completed five fits
and five evaluations. The [guide](../../../examples/model-families/README.md)
now keeps the study and copied products together. The suite verifier
accepted the fresh study. A separate recursive comparison against each
directory listed by `products --json` matched all 50 files (504,001
bytes excluding the inventory), five SafeTensors exports, five step-six
checkpoints and five results files. Moving the copy and unsetting the
database URL gave identical JSON from `verify-products`.

All 133 tests passed in 138.286 s with the checkout and tests directory
on PYTHONPATH and one math thread. Run in the same isolated environment.

```bash
python -m unittest -v test_tuldok_project_{saved_products,builds,cli,integrity,export_cli,adoption} \
  test_tuldok_model_families
```

The repeated I1 CPU character-flow pilot at study commit `54df8912`
also used `dd0676c1` to copy 13 current products. All four raw and EMA
model pairs, their update-800 checkpoints, the data and eight evaluation
directories verified offline after extracting a separate disk archive.
The independent checksum list matched all 234 study and supporting files.
These are local copies. The original GPU products remain unavailable.

This checks output preservation for existing current products. It
cannot recover lost runs, replace a profile backup, authenticate the
inventory or prove resistance to whole-machine power loss. The large
GPU studies did not run again for this check.

## Remaining acceptance

The decoder, image generator and world model completed training, recovery,
held-out evaluation and replay on the same workstation. Measure sustained
efficiency and researcher time for iteration, recovery and diagnosis
against matched controls on each project. The independent researcher
walkthrough is deferred until a complete Tuldok release candidate is
ready. Until then, continue automated checks and record their limits.
Check each remaining issue and supported workflow against
the goal before claiming an advantage or closing acceptance.
