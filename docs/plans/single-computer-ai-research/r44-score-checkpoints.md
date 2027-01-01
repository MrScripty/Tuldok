# R44 · Are the checkpoints behind this score still intact?

## Before implementation

At c663e70b, run --lineage follows the recorded input IDs and
checkpoint selections for a scored fit. The records survive lost
or damaged payloads. Verifying recent saves on each interrupted
parent separately can read irrelevant states and omit an older
selected step. A successful historical lookup alone cannot tell
a researcher whether that specific state remains available.

Add an explicit read from one committed, successful run. Follow
the original input graph and all recorded restoration chains.
Check the exact parent, step, manifest identity, state size, SHA-256
and preceding checkpoint link for each selection. Close the project
before hashing. Bound the total payload read to 8 GiB and keep the
lineage limits. Identify any incomplete evidence. A complete check
requires at least one selection and confirmed restoration records.
No trainer execution, deserialization, automatic fallback or edits.
A successful check covers the selected checkpoint files. It cannot
prove what an arbitrary trainer loaded, validate all score inputs
or guarantee future compatibility.

Exercise two stops, incomplete and unconfirmed histories, absent
selections, missing or changed bytes with the original timestamp,
late replacement, mismatched identities and parent links, a tight
budget and an invalid unrelated save. Require CLI, Python and
capability discovery, no ambiguity between empty and verified,
no implicit checkpoint hashing on ordinary history reads, and
unchanged histories. Combine with the pending recent audit code
for regression checks. Use isolated CPU storage with hidden CUDA.

## Comparison before timing

Recover the three [measured stops](r21-measured-stop.md) in fresh
storage. Give every method the project and validation run ID only.
Find the resumed fit, its exact checkpoint, interrupted attempt
and parent commit. Return the same ordered answer including the
selected step, manifest identity and verified byte count. Check
against retained receipts independently. Compare the earlier
lineage reader plus recent verification and the new Python call
with direct Python over the same PostgreSQL records and files.
Use fresh connections. Give the direct control knowledge of the
three studies' single-fit, single-parent topology. Include opening
the project or reading its ID, lookup and SHA-256 verification.
Exclude startup, restore setup, display and writing the controls.

Use a persistent Python 3.12 interpreter on one CPU with 4 GiB and
no swap. Warm each method once, then execute each of six orders twice
per project with warm filesystem caches. Compare medians. Require
exact answers, refusal after selected payload damage, recovery
after byte repair and unchanged runs. Record every observation.
Seek 10% less time than the prior workflow on projects with multiple
saves. Separately require 10% less time than direct Python for a
competitive gain. Flag any median slowdown over 10% against the prior
reader. This scripted check cannot establish human diagnosis time.

### Correction after the first read, before timing

The two-stop fixture had one save on the resumed attempt. All three
R21 trainers instead linked a later save to an earlier save within
one attempt. The first implementation treated the previous save as
the previous restore and rejected all three. Step 932 points to 800,
739 to 600 and 27 to a retired slot. Check the parent digest as part
of the exact selected manifest. Return it as manifest_parent. A link
to a retained or retired save does not imply a separate restoration.
Keep the recorded attempt chain and require a matching interrupted
producer and confirmed selection on each hop. Refuse a changed link
when it breaks the selected identity. No additional payload reads.

## Results on 30 December 2026

The new [score check](../../contracts/project-folder.md#verify-the-selected-checkpoints-behind-a-result)
at 63fc072e verified the exact interrupted producer and selected
payload behind all three R21 evaluations. All 117 answers including
warmups matched the R21 receipts. Every approach refused a changed
byte in the selected file even with its size and modification time
preserved. The CLI returned status 1 with the selected step marked
invalid, while recorded history remained readable. Changing the
unselected step 800 or 600 left the new verdict intact. Replacing
the original bytes restored every answer. All run lists remained
unchanged. These checks used disposable copies.

| Validation | Selected step | State bytes | Lineage and recent (ms) | Selected (ms) | Direct (ms) | Selected wins over recent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 27 | 606,915,037 | 280.50 | 280.33 | 267.45 | 6 of 12 |
| Images | 932 | 22,439,947 | 40.99 | 26.69 | 13.99 | 12 of 12 |
| Plume | 739 | 54,037 | 18.95 | 16.44 | 4.46 | 10 of 12 |

The median fell 34.9% on images and 13.2% on plumes. Both had two
retained checkpoints. Decoder time was nearly unchanged with one.
Direct Python was faster by median on every project. It uses a
single join tailored to these three histories, trusts the local
layout and omits general input graph validation, process checks
and the final file replacement check. The new command connects
the score to the checked state without asking a researcher to
join the records. Its impact on researcher time remains unmeasured.

### Repeat

Recover the three R21 archives under ROOT as byte-decoder,
character-flow and plume-world in disposable storage. Keep their
original run IDs. The host used an Intel Core Ultra 9 275HX and
PostgreSQL 16 with the application interpreter on Python 3.12.
Set TULDOK_PROJECT_HOME and TULDOK_DATABASE_URL to the recovery
profile and run from the repository.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for key in byte-decoder character-flow plume-world
do
  python -m tuldok_project runs "$ROOT/$key/project" --json > "$ROOT/$key-runs.json"
done
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 4 python docs/plans/single-computer-ai-research/r44_restore.py "$ROOT"
python -m unittest test_checkpoint_audit test_tuldok_project_continuation \
  test_tuldok_checkpoints test_tuldok_project_cli.EntryGuide test_tuldok_project_builds_commands
```

The [runner](r44_restore.py) checks the selected identity and fit IDs
against the [published attempts](r21-recovery.json) and reads the
expected size from the manifest with that identity. The answer in
[each timing row](r44-times.jsonl) holds score ID, fit ID, interrupted
run ID, commit, step, manifest identity and byte count in that order.
The private score-checkpoints-2026-12-30 archive also retains the
three reports, repeat checks and byte repair log.

On the tree combined with the latest-checkpoint command, 118 of 120
tests passed in the first run. Both remaining tests passed separately
on the [private 8 MiB volume](plan.md#r8-linux-verification). An
isolated combination with the recent audit reader at adb237d2 passed
19 checks. These include a replaced earlier slot during a later read,
a changed manifest link, histories with two stops, a missing report
and selection beyond the remaining byte budget.

The [repeat on 6ccc268e](r44-repeat.jsonl) also matched all 117
answers. Median times rose across all methods. In the same column
order as above, decoder took 439.85 / 431.90 / 424.43 ms, images
65.03 / 40.84 / 22.97 ms and plumes 26.45 / 22.61 / 5.25 ms.
Both multi-save projects again met the internal target. The direct
control again won on each project. These results leave the
competitive milestone open.

### Keeping the reader outside generated training projects

The decoder source check caught an unwanted change to the bundled
checkpoint helper. The audit of a score runs entirely in the project
reader. Moving that audit to tuldok_project/checkpoint_selections.py
keeps the trainer source and its checkpoint compatibility key unchanged.
The public project operations and the shared byte budget are unchanged.
On the updated branch the payload audit, decoder evidence, CLI guide
and three scored continuation checks passed all 39 tests.
