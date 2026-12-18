# From a baseline to a second trial

The [previous two authors](pairs.md) each declared a full second
command. Every run needed its own working directory, definition
and explicit permission. Retyping the command introduced room
for a different source list, CPU setting or input pin to slip in.
A case note only exists after a comparison has been reproduced.

The [new local command](../../../contracts/script-v1.md#change-a-saved-trial)
starts from the saved step. The [same copier](../../../decisions/project-step-variants.md)
also handles variants of a matched case. The latter still requires
a verified observation. A preview of the old Digits project produced
the same command and settings as its manually declared second trial.
Lab kept all ten sources and the same command. Its output name
stayed baseline while the author's second trial had used validation.
The output paths agreed. The guide recommends a stable name for
both files, such as report.

## First attempts

Two new GPT-6.2 Sol Low authors used a6a98cbd with the [unchanged
brief](../adopt.md) and [registered checks](../plan.md#reuse-a-reviewed-trial-when-proposing-a-variant).
Both found vary independently and previewed exactly two edits.
Neither supplied the Python entry point, data placeholder, source
list or time limit in the second declaration. Both still passed
DATA at launch and repeated both edits for approval.

* Digits 156c0f9 → 986faa0 → cf34b37. The author removed the
  baseline flag and changed the output from controls.csv to
  validate.csv. An attempt to export the CLI executable as a
  shell function failed with no trial side effects.
* Lab 30b076717 → 1b3d9facf → 9445d8c1b. The author changed
  the stage and output path together. A mistyped timing command
  failed. A missing bare Python executable left the preview ID
  empty. Tuldok refused the attempt with a stale proposal message.
  The author recovered by extracting the digest with the assigned
  interpreter. The failed attempt created no step or run.

Both Git comparisons matched and the authors checked the files
with cmp too. Neither used an adapter or performed final scoring.
Each delivered six additions and left all original files unchanged.

## Apply the preview once

Following [the second protocol](../plan.md#run-the-exact-preview-without-extracting-a-token),
both new Sol Low authors on 0acdd630 used --from-preview unaided.
Both specified each edit once. Neither parsed a token. The CLI and
Python reconstruct the proposal from the saved parent and the
edits and reject a mismatch before saving.

* Digits 156c0f9 → f608b76 → 0063112. A placeholder timing
  command failed with exit 127 before any trial. The author had
  to map CSV labels to the example and found the proposed
  definition hard to read as an escaped JSON string. The fresh
  receipt table still showed 18 gains, two regressions (1279,
  1409) and 360 paired cases. A matched file can still have an
  exploratory comparison.
* Lab 30b076717 → c2d881f19 → 5ae798c7f. The author used the
  assigned Python instead of missing jq. All 28 archive digests
  matched. The author checked fit equality and both 32-step
  panels in ordinary Python. Both gaps narrowed and both missed
  .001. No failure in either new Tuldok session.

On each task the two deliveries had byte-identical step and
environment definitions. All four authors passed DATA explicitly
for the second job and rebuild. Each had one numerical thread
and a 60-second limit per command. No scientific help. See the
[harness](../README.md) for provisioning. Use a new private
profile and the standalones above with adopt.md as the brief.

| Task and Tuldok | Setup s | Baseline s | Second s | Verified s | Finish s | Timed s | CPU s | Local product home bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits a6a98cbd | 2.11 | 16.81 | 22.61 | 32.93 | 58.39 | 6.62 | 5.48 | 47,500 |
| Lab a6a98cbd | 2.51 | 27.38 | 41.57 | 59.57 | 80.63 | 10.52 | 9.11 | 60,426,671 |
| Digits 0acdd630 | 1.60 | 19.16 | 24.86 | 39.76 | 65.91 | 8.69 | 5.72 | 47,174 |
| Lab 0acdd630 | 2.16 | 29.72 | 36.63 | 68.24 | 83.01 | 12.01 | 9.38 | 60,426,734 |

After setup, clocks run from opening the brief. Timed commands
overlap elapsed time. CPU sums timed user and system seconds.
Storage uses apparent bytes under products including code copies.
Concurrent sessions, one observation per cell, different manual
checks, no token measurements and no wait deductions. The second author on each
task finished later. These findings concern repeated work only.

## Independent reproduction

Each recipient below is a scripted clean Git clone with its own
profile and a relocated data copy. The commands and pins were
reviewed. Altered copies failed before launch. Exactly two jobs
rebuilt each pair, matching the original standalone files byte
for byte. An unchanged repeat scheduled zero jobs. Adding an
unrelated file scheduled none. Editing a required module or,
for Lab, the protocol separately scheduled two. Restoring the
delivery returned to zero. No runs changed during these probes.

| Delivery | Validation and baseline runs | Rebuild s | Repeat s |
| --- | --- | ---: | ---: |
| cf34b37 | bd8436fc and 9b303ebd | 1.65 | 0.47 |
| 9445d8c1b | c8ddd98a and e5c9978a | 2.27 | 0.55 |
| 0063112 | 79747cca and 5ea8079d | 1.72 | 0.46 |
| 5ae798c7f | dc21fcd6 and 09bacbd5 | 2.43 | 0.60 |

The first three variant tests failed before implementation.
The 44 trial, case, v1 and HTTP checks passed. Six focused tests
also covered stale parent changes, input links and precise settings.
The file approval test failed on the initial variant command, then
seven checks passed. At 0acdd630 the integrated 35 checks passed.
These counts overlap. All 5,808 stored statistics matched at the
original tolerances. The matched timing and human preference
decisions remain open.

## Storage after a zero-job plan

The [storage protocol](../plan.md#measure-source-retention-during-a-plan)
counts regular file lengths under code and code-previews. It
excludes receipts, symlinks, directories, database and data. These
are logical bytes. Filesystem allocation can differ.

At 0acdd630 each recipient started with a single run revision.
Create a disposable branch from the delivery for each probe.
Add an unrelated Python file or add one newline to digits.py,
surrogate/bench/results.py or scripts/shear_wave_protocol.json
as applicable. Commit, plan steps/validation and steps/baseline,
then return to the delivered commit. Compare run lists before
and after. The resulting trees include the run snapshot.

| Profile after probes | Trees before | Bytes before | Trees at 6928c19f | Bytes at 6928c19f |
| --- | ---: | ---: | ---: | ---: |
| Digits, two probes | 3 | 47,186 | 2 | 31,457 |
| Lab, three probes | 4 | 120,817,239 | 2 | 60,408,619 |

For a separate probe, add an 18-byte unrelated Python file in
a new commit. Plan twice, then switch back and plan. The old
Lab profile kept 30,204,327 additional bytes. Of its 2,060
files, 2,059 matched the original, totaling 30,204,309 bytes.
Digits kept 15,746 additional bytes. Neither repeat launched
work. The cost came from retaining each new revision.

The [new cache](../../../decisions/project-preview-storage.md)
keeps one replaceable preview. On existing profiles the first
new preview added one tree and another revision of the same
size added zero bytes. All old archives remained. On two new
profiles, each initial preview moved to execution with the same
device and inode. All four rebuilt files matched standalone,
altered data was refused and the same source probes returned
the previous job counts. On the integrated candidate, two more
18-byte probes kept two trees per profile. Lab settled at
60,408,636 bytes and Digits at 31,474. Neither run list changed.

The initial three tests failed. An edit script had a quoting
error and the unchanged code failed again. Four checks passed
after implementing retention. A new test caught two extractions
on the route from preview to build. The first move failed because
a read-only root could not change parents. After restoring the
mode around the move the five checks passed. The 87-test suite
passed, then the shared build and estimate reservation removed
an extra project opening. Ninety snapshot, serving, replay,
approval, dependency, HTTP, service and export checks passed.
Eighteen focused tests passed on 6928c19f. Reassessment matched
594 shear, 234 transfer, 3,186 wave, 12 text and 1,782
equal-duration statistics with unchanged tolerances.

This bounds retained preview storage in normal operation. It
still costs a full extraction to inspect a previously unseen
commit and to revisit an evicted preview. A build can retain
its prepared archive even if the user declines. Older caches
were preserved. No historical training or external publication.
