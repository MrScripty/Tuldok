# Research workspace release candidate review

2026-12-13 · Local source candidate · [Setup and walkthrough](../../../research-projects.md)
· [Progress and issues](../execution-ledger.md) · [Decisions](../../../decisions/)

**Ready for local review on Linux with CPU execution.** Tested Tuldok
`493aa13ed5534ef53df072c51d000d391aba3739` with Surrogate Lab
`8d22ea4a63c9dbb0814e67934c8a80f86ebae951`. The last commit on
`rc/release-candidate` adds only the acceptance documents. The lab study
reproduced its published errors, including the five accuracy misses.

## What was exercised

Used new local Git clones, product homes and private PostgreSQL 16.15
clusters. Application dependencies installed with Python 3.12.3, venv
and pip using `--no-index --find-links` and locally cached wheels.
Both installations passed `pip check`. Separate study environments used
NumPy 2.3.5 and the lab's CPU lock with Torch 2.8.0+cpu. The locked native
build used the existing Cargo cache with networking disabled. No historical
checkpoint collection was requested. No existing catalog was migrated.

|Research task|Observed result|
|---|---|
|Create and open|Tk picker created an empty repository and reopened its manifest. The browser showed a finding and two charts in a recipient project with zero local runs. Selecting a point before computation offered a plan.|
|Prepare and curate|Imported 18 training and nine evaluation messages separately. Saved one accepted review and note. One reviewed record was frozen and reconstructed. Both classifier variants still use the full training split.|
|Develop and debug|Connected custom Python and NumPy. Observed a slow test at 1/2 with free disk, cancelled it, then diagnosed a deliberately incorrect conditional probability from standard error. After the correction, one check job reused the existing import.|
|Change the experiment|Three jobs built evaluation data, trained and measured the baseline. Three more built the curated dataset, fitted the new smoothing policy and evaluated only its new subject. Both charts survived saving and reopening.|
|Investigate|The worst loss led to message 6, reference delivery and prediction access. The branch reduced median loss from 0.288 to 0.012 but raised mean loss from 0.500 to 0.897. The selected case showed the classifier source, smoothing value and both datasets.|
|Share|Three picker commits and full-history export. Verified 19 expected files and the classifier at both producing revisions. Clone had its own database, products, application and interpreter. No author path was required.|
|Reproduce|Eight jobs in the recipient. Both variants matched 12 summary statistics in total with absolute tolerance 1e−12 and relative tolerance 1e−9. The original objective still missed one of nine cases. Repeat plan had no work. Separately the shipped example ran 2 + 6 jobs and its second build executed zero.|
|Verify integrity|Equal-size changes, restored timestamps, linked adoptions, moved files, copied and external inputs, corruption between plan and launch, failed Git comparisons, unavailable source and display-only edits have regression coverage. The ledger records the failing controls on the beta.|

## The fluid study

On `8d22ea4a6` the recipient built 13 jobs from scratch. The representative
CPU shear study matched 594 statistics. The grid and grid-time fits each
passed 32/32, the power law 24/32. The new transfer study matched 234
error statistics. Repeating the combined build ran nothing. All 646 file
digests hit the cache on a second in-process status check (0.42 s then
0.23 s on this machine, including Git and database work).

The registered experiment transferred a frozen correction to periodic 3D
velocity diffusion. It skipped 32 NumPy Euler stencil updates. Median
speedup measured 7.51× originally and 7.12× in the independent installation.
All 12 met the 2× speed target. Timing varies and was excluded from numeric
replay tolerances. The transfer beat continuum in all 12 cases but only
seven met the 1% target. The discrete filter passed 11/12 at 1e−10.
Selecting the transfer point in Chromium exposed case `n16-m2-a12`,
26.05% terminal error and 8.33% at the first recorded checkpoint (step 4).
The view included the eight velocity norm pairs and four producing runs.
The error uses the full velocity fields. Refer to the lab's
`docs/shear-transfer-protocol.md` and `docs/shear-transfer-results.md`.
This isolated diffusion test cannot establish whole-solver performance.

## Regression results

* All 966 tests from the 40 `test_tuldok_project*.py` modules passed on
  `493aa13e` with no skips. Six disjoint groups used separate databases
  and ran 101, 93, 134, 244, 203 and 191 tests. Both Node tests passed.
  The final run included the title and generation retry checks together.
* The two-installation text study and fluid case inspection passed on
  `493aa13e`. Six browser suites passed on that revision, covering the
  workspace, actions, comparison, training, annotation and curation.
  The curation suite checked 12 views at widths of 390 and 1440 pixels
  in light and dark modes with no overflow exceptions.
* Thirteen lab tests covered replay, the benchmark contract and both
  studies. Eight Tuldok log tests also passed. The lab installation built
  the two studies using Tuldok `719c1fb1`. The only production change
  since then adjusted the drawer at narrow widths. Reassessment on
  `493aa13e` produced identical JSON for both studies and a zero-job build.

## Verification procedure

Use private paths and the database environment from the setup guide.
The test runner needs Node with WebSocket support, local Chromium, Tk and
Xvfb. Use a dedicated disposable database for the tests. The discovery
command below runs the same modules in a single process. Set
`TULDOK_QA_OUTPUT_ROOT` outside Git. See the
[text acceptance harness](../../../../examples/text-intents/README.md#rehearse-collaboration-from-scratch)
for the two-checkout command. For the lab, follow `docs/project-replay.md`
with the locked CPU runtime. In the shell configured by the setup guide,
set `FOLDER` to the absolute path of `projects/surrogate-lab` in the lab clone
and `LABPY` to its CPU interpreter. The commands below run from Tuldok.

```sh
export TULDOK_QA_OUTPUT_ROOT="$PRIVATE/qa"
export PATH="$PWD/.venv/bin:$PATH"
TULDOK_TEST_DESKTOP=1 PYTHONPATH=tests xvfb-run -a .venv/bin/python -m unittest discover -v -s tests -p 'test_tuldok_project*.py'
"$LABPY" -m unittest tests/test_tuldok_log.py
(cd "$FOLDER/../.." && "$LABPY" -m unittest surrogate.tests.test_bench_replay surrogate.tests.test_bench_v2 surrogate.tests.test_shear_resolution surrogate.tests.test_shear_transfer)
node --test tests/test_project_author.cjs tests/test_workspace_project_startup.cjs
node tests/browser_project_workspace.cjs
for suite in actions compare training annotate curation
do
  node "tests/browser_project_workspace_$suite.cjs"
done
.venv/bin/python -m tuldok_project connect "$FOLDER" lab-cpu "$LABPY"
.venv/bin/python -m tuldok_project build --env CARGO_NET_OFFLINE=true --env CARGO_BUILD_JOBS=4 "$FOLDER" benchmarks/shear-resolution-v2 benchmarks/shear-transfer
.venv/bin/python -m tuldok_project assess "$FOLDER" shear-resolution-v2
.venv/bin/python -m tuldok_project assess "$FOLDER" shear-transfer
node tests/acceptance_project_workspace.cjs "$FOLDER" "$LABPY" --inspect-study "$PRIVATE/inspection" shear-transfer recipes/shear-grid-time n16-m2-a12 4
```

## Review order

Both beta branches remained separate from their local main and cached
origin/main at the handoff. The dependencies below follow verified ancestry, so the
final branch includes its predecessors. Preserve original commits during
integration. Squashing or rebasing can break the source links in CSVs.
Review the two beta handoffs first, then the platform and the lab stacks.
The lab has its own history and uses Tuldok through the project contract.

|Repository|Branch|Tip or verified revision|Prerequisite|
|---|---|---|---|
|Tuldok|`feat/reproducible-research`|`d39f5143`|Beta handoff|
|Lab|`feat/reproducible-studies`|`9763e69f0`|Beta handoff and representative replay source|
|Tuldok|`rc/research-integrity`|`f920caa1`|Tuldok beta|
|Tuldok|`rc/research-workspace`|`bfd002f9`|Integrity|
|Tuldok|`rc/execution`|`e44df01f`|Workspace|
|Tuldok|`rc/case-analysis`|`18550763`|Execution. Cited by the shipped example.|
|Tuldok|`rc/research-sharing`|`cc8dc405`|Case analysis|
|Tuldok|`rc/release-candidate` initial work|`719c1fb1`, `3f35a292`|Sharing. Offline setup and test harness.|
|Tuldok|`rc/desktop-test-lifecycle`|`092159fc`|`3f35a292`. Tk fixture cleanup.|
|Tuldok|`rc/narrow-workspace`|`f3577d87`|Desktop test lifecycle. Both branches incorporated by fast-forward.|
|Tuldok|`rc/generation-retry`|`dbe41202`|Independent follow-up to integrity at `f920caa1`.|
|Tuldok|`rc/release-candidate` integrated|`493aa13e`|Local merge of retry into the narrow workspace revision. Include the subsequent review documents.|
|Lab|`rc/shear-study`|`b86dccd17`|Lab beta. Protocol `d269215ac`, producing source `46328a324`.|
|Lab|`rc/shear-provenance`|`8d22ea4a6`|Shear study. Citation repair `cbb85ea8e`.|

For integration, retain the two complete candidate branches after review
of the beta handoffs. Take Tuldok `rc/release-candidate` first and Lab
`rc/shear-provenance` second. Each already contains all earlier commits
in its repository. The intermediate branches need no separate merges.

The separate test project was shared at
`1a56ac8b4921392947c5604932145115b2372f86` in a full-history bundle
of 10,176 bytes. Git verified its complete history. A further clone passed
`git fsck --full`. Both cited revisions (`7c26546` and `3193de1`) supplied
the exact classifier, split files and corresponding recipe. The fixture
uses a fresh project ID and timestamps on each repetition.

## Scope and limits

* Linux, one physical machine, CPU execution. Automated owner and recipient
  sessions used Tk under Xvfb with scripted native dialogs and authenticated
  headless Chromium on loopback with GPU and browser sandbox disabled.
  External steps were preparing interpreters and inputs, editing Python,
  committing source changes, and cloning the bundle. New operating systems,
  a second physical host, CUDA execution and unaided human use remain untested.
* The two named studies have recoverable source. Validation of the broader
  lab project reports 81 historical path warnings and 66 other CSVs with
  rows lacking source citations. Their earlier measurements were preserved.
  The [beta review](../../reproducible-research/issues.md) records numerical
  differences in six historical GPU comparisons. Those remain unresolved.
  A full-history export can contain old generated files. Review history as
  well as the current tree before sharing.
* Local verification assumes reliable filesystem change metadata. It detects
  altered inputs and products, without authenticating the original author.
  Plans depend on declared sources and runtime checks. Free disk and reported
  progress are visible. CPU threads and memory are advisory, with no live
  per-process CPU or GPU utilisation view.
* Git preflight cannot infer undeclared imports or supply missing private
  data. Older products without recorded digests require a rebuild. A JSON
  prediction trace is optional and bounded. Missing evidence has explicit
  recovery guidance. The original retained field readers remain available.
* Keep the review branches and worktrees until the maintainer has integrated
  or declined them. No upstream changes, tagging or release publication.
