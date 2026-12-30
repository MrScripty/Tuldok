# B59 · Did the saved result point to the model it names?

## Reproduction and criteria

At d96dfbd2 the live exporter checks a benchmark's declared inputs.
The offline reader checks the inventory structure and verifies the
score files but silently accepts conflicting input declarations. On
disposable copies of the three [B36](b36-repeated-losses.md) lineage
exports, swap the recipe links for two models on the same seed. Then
separately remove the recipe link or point data at another named
output. Each change left both the two-subject case answer and the
cross-seed answer identical to the original. 18 silent acceptances.
The unchanged output trees still passed their digest checks.

Make both readers check the selected input names, references, output
selectors and subject recipe against the exact historical benchmark.
Use the same rule as the live exporter. Require rejection before
opening score files, identify the affected evaluation and subject,
and withhold partial reports. Apply to conditions and switches too.
Recheck selected link identities before returning. Test a v2 subset
that intentionally omits the upstream files, a constant without a
recipe, a working-tree change, a changed run ID during a read,
a named output and a v1 export. Keep the live exporter and the
database-free reader compatible.

Use fresh Git clones and hidden CUDA. Verify checksum lists before
and after. Check CLI and Python and require all 18 conflicting comparisons to fail
on the repaired version, with exact answers after every repair.
Check that a separate change to unrelated payloads stays out of
scope. These are consistency checks only. The inventory cannot
authenticate who recorded a link or confirm that the named run
was consumed by the evaluator.

## Results on 30 December 2026

At dc6bfb3a all 18 conflicting comparisons failed in both Python
and the CLI. The CLI exited with code 1 and no standard output.
Every repair restored the complete original answer. The original
archives passed their checksum lists before and after the exercise.

| Validation benchmark | Metric | Setting and arms | Refusals per interface |
| --- | --- | --- | ---: |
| span-validation | nll | window 0 and 32 | 6 |
| chars-validation | energy | gated false and true | 6 |
| plume-validation | endpoint | scatter false and true | 6 |

Repeat with a private copy of each B36 lineage folder and clone of
its study bundle. Pick the first evaluation and a different subject
on the same seed. Compare the two with `compare-saved-cases`, then
all subjects with `compare-saved-seeds` using the arms above and
integer or boolean labels. In products.json, edit the inputs indexed
by run ID. Swap the two `{recipe}` entries, change the first data
output to `other`, then delete the first recipe entry, restoring the
original file between trials. Compare full JSON with the v1 calls.

A separate test used the 72 evaluations at 593e6c6 in the JEPA
teacher initialization study. Compare ordinary_raw with objective
arms jepa and center, factors seed and teacher_seed, anchor 71
and future levels continue and turn. Both switch readers refused
swapped recipe links. After repair they agreed on all 36 cells.
Changing a byte of an upstream probe.safetensors left this answer
intact. The full [input trace](../../contracts/project-folder.md)
caught the damage and passed after repair. Use the trace when
verifying the upstream files of a complete handoff.

Python 3.12.3, CUDA hidden, private PostgreSQL 16 for live tests
and an unavailable database for offline checks. Nine regression
cases failed before the fix. All 87 focused tests passed after it.
At 39c63bbc another 202 tests passed across continuation, inputs,
builds, snapshots and generations. Two disk exhaustion tests require
a separate 8 MiB volume and were skipped. A temporary combination
with 52b8a83c, 4753650e and 18dea1ea passed 103 overlapping tests,
the switch check and 27 refusals per interface including multi-metric
seed comparisons. This combination was tested separately from main.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest test_tuldok_project_saved_cases test_tuldok_saved_conditions \
  test_tuldok_saved_switches test_tuldok_project_saved_products \
  test_tuldok_project_offline_evidence_v1 test_project_recorded_lineage
```

## CI follow-up

[The full suite](https://github.com/MrScripty/Tuldok/actions/runs/52804424984/job/163449905711)
found four errors in two input parity tests. Their fixture compiled
selected function bodies from builds.py after the shared validator
moved to documents.py. Reproduced the missing name locally. The tests
now call the production validator directly, retaining the graph,
plan, named output, invalid output and recorded dependency checks.
Adding test_tuldok_project_run_input_parity to the command above
passed all 89 tests on a disposable PostgreSQL 16 instance.
