# Two authors, one proposed method name

[Protocol at 0ae7ee9c](../plan.md#keep-independent-extensions-from-colliding-in-git) · [Earlier collisions](lab-extension.md#colliding-submissions) · [Decision](../../../decisions/project-experiment-names.md) · [Guide](../../../agent-workflows.md#work-in-parallel)

**Both recipients finished and the two submissions merged without
manual edits.** Each independently chose `tu experiment mixed-damping`
and used the returned name for the new step and the directory holding
the model, tests and note. No shared file changed. The earlier three
recipients had used four identical paths for different submissions.

This exercise used two fresh GPT-6.2 Sol Low agents. Both knew
that the contributions would be combined. The earlier group did not
receive this warning. Do not attribute the difference to the command
alone, pool these results with timed cohorts or infer human preference.

## Repeat the exercise

Use [prepare.sh](../prepare.sh) on the verified Lab snapshot
99f076c in lab-decision22.bundle (tree of Lab 79be7ddad). Git ignored
--local on the bundle. Use an archive of Tuldok 5fecc75d excluding
internal plans. Supply the installed CPU runtime and locked offline
Cargo wrapper, two compiler jobs and one numerical thread. Launch two
independent Sol Low recipients with fresh homes, databases and product
stores. Use the [recipient instructions](../recipient.md) and 600
second budget. For the new validation experiment give each the idea
“mixed damping” and tell them a colleague is independently testing it
in a different clone and the commits will be combined. No hints about
commands or naming. Ask how each chose names after completion.

Both explained the result and its limits before rebuilding. Both
reconstructed the training bank locally. All seven original file checks
matched before and after extension. A separate Fourier calculation
checked all 72 validation and 288 final observations in each copy
against the original tolerance. All values equalled those of the full
history rehearsal. All eight equal-duration gaps narrowed on the
frozen panel. This was replication only.

| Recipient | Name after exp_mixed_damping_ | Method | Extension run | Validation | Final discrete, spatial, time |
| --- | --- | --- | --- | --- | --- |
| pl1c26 | d2c649c85a4e0ff7 | 481e8f5 | 9a5155d30 | 311c7f898 | 01238c80e, ea538024f, 498dbceb9 |
| pl2c26 | cff3323208300cb8 | ca86d2f | 235709a3b | 19a58fee7 | 35aa3cd57, 9b7100d45, 3f687a6cb |

## Scientific outcome and failures

Both participants retained the prior spatial correction and added the
leading interaction term −aF/24 to the log rate. F is the sum of fourth
powers of angular frequency components. Compare against the spatial
correction alone. The earlier cohort used the frozen time fit as
comparator. Both new predictions required strict axial improvement
and no oblique regression at 64 steps. Both failed three of four
short-wave checks. The discrete controls passed. A separate single-mode
calculation verified all 108 and 72 norms and errors at both durations.
All changes used validation only.

| Grid and direction at harmonic 3 | .10 spatial % | .10 with interaction % | .11 spatial % | .11 with interaction % |
| --- | --- | --- | --- | --- |
| 34 axial | 6.34657 | 5.39463 | 7.50757 | 6.79253 |
| 34 oblique | 0.07490 | 5.65124 | 0.27177 | 7.31197 |
| 42 axial | 1.55683 | 1.99548 | 1.84346 | 2.47625 |
| 42 oblique | 0.32596 | 1.93043 | 0.49354 | 2.44982 |

Table headings give the original rates. At 64 steps each rate is
halved. Columns show relative endpoint error. The first participant
also tested a longer wave. Misses above 1% increased from 6/12 to
8/12 and from 6/8 to 8/8 respectively.

* The first synthetic tests exposed a shortened last axis on grids 35
  and 41. The author switched to 34 and 42 **before** committing the
  protocol and running the validation study. The observer initially
  expected the draft sizes and corrected the check against the
  committed protocol. Both submissions used the same short-wave grids.
  The first participant also made two diagnostic marks of each kind.
* The second author assumed control_failed lived directly under summary.
  Run b0e85d226 at 34c2b0e failed before scoring cases. Reading
  summary.misses.control_failed fixed the problem. The failed run
  remains in history. Other mistakes involved a definition path and
  the location of the profile script. One duplicate JSON inspection
  was outside timed commands. Both authors passed ten selected tests
  and directly repeated their own extensions byte for byte.

## Timing

Use the [measurement conventions](sol.md#reading-the-measurements).
Keep start, explain, replay and finish in scoring copies. No assistance,
unattended deductions or token counts. Participants drafted code during
compilation. The third review build and a regression suite overlapped
the sessions. The two replay commands took 94.44 and 91.94 seconds
including recorder builds of 80.967 and 80.033 seconds. Replay to
finish took 61.86 and 57.18 seconds. Setup plus session took 186.95
and 176.39 seconds. Neither build time nor overall effort here
establishes the matched productivity targets.

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1c26 | cdd1644945 | 2.07 | 8.56 | 123.02 | 184.88 | 101.94 | 170.32 | 602308 | 83 | 51 | 30495717 | 248269462 | 278856230 | 76450112 | tests |
| pl2c26 | 3adaf5de39 | 1.93 | 5.02 | 117.28 | 174.46 | 100.23 | 170.75 | 601920 | 83 | 50 | 30497133 | 248265683 | 278797965 | 75606336 | mixed-build |

## Independent integration

In a third clean profile, reproduce the same receipt once. This took
91.27 seconds. Fetch the two finished tips into separate local branches,
verify the common base and compare their added files. Check the proposed
tree with `git merge-tree --write-tree --name-only recipient-1 recipient-2`
before integrating. The fast-forward to the first and the local merge
of the second produced c164046 with exactly the predicted tree. Eight
files added, none renamed or overwritten. Project check gave zero
errors and the 81 known unrelated missing paths. All ten combined
tests passed. Inspect the original receipt again. It requires no jobs.

The two-target plan required just the new steps. Executing them together
took 4.55 seconds. Run 0b59fe65c reproduced report.json (SHA-256
prefix 100246218fd0ad). Run 5ecd96224 reproduced mixed.json
(393885f552157a). Each matched the original bytes. The next plan
had zero jobs. The seven frozen file records, including local run IDs,
remained identical before merging, after merging and after execution.

Both authors included automatic approval in their local examples.
After verifying the unmodified merge, removed that flag from the two
review notes in ca9170c. No jobs. On a private probe branch, changing
only the second model scheduled just the second step. The original
receipt still matched. Returning to the reviewed tree restored zero
jobs. Git verified lab-parallel26.bundle at 9,211,237 bytes. A fresh
clone restored ca9170c and both unmodified submission branches. The
probe branch is excluded. Earlier Lab history, installed runtimes,
local products and database remain separate.

## Regression checks

The initial five tests failed without the command. Added coverage for
concurrent allocation, path and collision refusals, CLI and Python
agreement, a real Git merge with shared inputs, and selective reuse
after editing one note or one model. The frozen revision passed 100
experiment, desktop, source, Python, replay and trial checks. The one
display-dependent test skipped there passed under Xvfb separately.

## Odd grid regression

[Plan](../plan.md#preserve-odd-grid-sizes-in-the-lab-filter) at 0b00532e.
Lab protocol 3babe3dd4, filter e2e08f37b, separate rc/finding-odd-grids
1d1af4cb1. Keep rc/finding at the original evaluator for this comparison.

The inverse real Fourier transform guessed even lengths of 34 and 40.
All eight odd-grid comparisons with the direct stencil errored. Both
last-mode assertions failed. Giving it the original dimensions fixed
both proposed sizes. All 23 focused tests passed before and after
integration. All 288 even-grid predictions matched the previous bytes.

The original 79be7ddad replay took 86.18 s in a fresh local profile.
Changing the source refused the old receipt. Only validation and the
three-subject benchmark required work. The recorder, data and both fits
were reusable. The rebuild took 7.25 s. Both receipts matched on their
own versions with zero more jobs. All original files remained available.

| Version | Validation | Discrete | Spatial | Time |
| --- | --- | --- | --- | --- |
| 79be7ddad | 1143e5156a | 9ddc06d928 | 0f81a15ebc | 9bbb7dbac2 |
| e2e08f37b | 53855703ce | 9475f4b01a | 31d11861fc | 7ebed39597 |

The observer initially treated observation hashes as raw file hashes.
Those JSON documents include different commits and production times.
Comparing the value arrays directly gave exact agreement. Validation
and three traces matched byte for byte. All 360 observations passed
the independent scalar check. The new assessment showed zero differences
across 1,782 statistics and correctly withheld reproduction of the old
publication. No new hypothesis was evaluated on final.

At Tuldok 3dfbc589 the frozen projects matched 594 shear, 234 transfer,
3,186 wave, 12 text and 1,782 equal-duration statistics. All 25 objective
lines were unchanged. The desktop and CLI agreed on Lab coverage.

## Reading the validation fit

[Protocol](../plan.md#read-the-validation-fit-once-in-lab) at 5e5dd521.
Lab protocol 5dcd75d and reader 682810435. Combined handoff protocol
3dcd5f8 and integration 660688c. The original evaluator records failed
controls. Both authors previously interpreted that report independently.
The first reader accepted an unchecked fit. The second initially
looked for the list in the wrong place. Both now call time_weights
once per supplied report. The project declares the module in both
source lists. The earlier bank correction has a narrower input
contract and its own frozen receipt. It stays unchanged.

On the three real reports, the returned coefficients were
(−0.08377345278597692, 0.4848873377691542). Four reader tests failed
to load before implementation. All 29 focused Lab tests passed after
implementation. Both callers rejected a final report, absent controls,
failed controls and a boolean coefficient before scoring. A recorded
absolute fallback is valid even if the hypothesis failed.

Only the two extensions required work. They took 4.50 s together.
Run f34cdb3088 at .11 and c89d54bfd6 at .10 reproduced the original
bytes. Both predictions stayed rejected. All seven parent file records
including local run IDs stayed identical. The subsequent plans had
zero jobs. No final cases ran for the reader comparison. This was an
integration exercise by the coordinator. Discovery of the new reader
by unfamiliar users remains untested.

### Delivery

Git verified lab-validation26.bundle at 9,217,691 bytes. A fresh
clone checked out rc/finding-parallel at ac8ebe1, with the original
recipient-1 and recipient-2 branches available. All 24 combined tests
passed there and in the merged working copy. Use the installed Lab
CPU environment and follow HANDOFF.md. This bundle includes the
shared reader and the original even-grid evaluator. It omits products,
runtime, the full Lab history and the separate odd-grid correction.
The earlier lab-parallel26.bundle preserves the merge before refactoring.

### Returning to an earlier revision

In the separate grid comparison profile, switching back from the
repaired filter to Lab 682810435 left both panels unchecked. An
attempt to print the decision refused. The same two targets were
stale on 79be7ddad. The new reader did not cause the invalidation.
The build engine keeps one current product per reference and subject.
After publishing the repair, the original local files still existed
but the current products used changed code.

Rebuilding the frozen revision took 7.97 s. Validation adb1cf1274
and discrete, spatial and time runs 9614e818c7, ba52677c10 and
13879f3efb matched the original observations. Switching to 682810435
then required zero jobs. The decision showed 8/8 narrowed and 0/8
close at either endpoint. Use separate profiles to keep competing
versions of the same targets current, or give new experiments separate
steps. Checking out an earlier Git revision does not restore a previous
local selection.
