# B73 · Which evaluations share a fit or use different inputs?

## Protocol before implementation

At 03526335 a researcher can verify a benchmark export and read its
input graph. The graph alone leaves the researcher to group scores
by fit, distinguish a repeated evaluation from a different fit with
identical output bytes, and compare training and evaluation inputs.
Test one offline CLI and Python operation on one or two trusted v2
exports of the same project. Select the benchmark by name. Keep
different subject sets visible. Verify the complete recorded chain
of each selected run and check both inventories again before returning.
Support a separately recorded inventory digest per copy.

Report repeated evaluation IDs separately from multiple evaluations
using one fit. Group distinct fit IDs with identical output trees.
For each direct input name at evaluation and fit time, group subjects
by complete producer tree digest and selected output key. Surface
missing roles. Preserve exact source IDs, commits and edges, including
nested upstream history. Fail on missing fits, conflicting histories
for the same run, unavailable inputs, damaged selected trees or
metadata drift. Keep unrelated payloads out of scope.

These observations concern recorded links. They cannot prove equal
examples, matched Git declarations, model equality, independent fits
or correct evaluation. Different output keys can name different splits
of the same dataset. A saved tree can include logs and previews.

## Comparison before timing

Use the three [B42](b42-saved-inputs.md) CPU exports and the linked
W19 JEPA study and replay from [B72](https://github.com/MrScripty/Tuldok/pull/643).
Use one export per B42 study and both W19 copies together. Start from
directory, inventory digest and benchmark name. Include locating all
scores, finding producers, verifying selected trees, identifying reuse
and comparing role assignments through encoding the answer. Compare
the API with the existing benchmark traces grouped in Python and with
two direct Python readers using the same tree digest. Give direct
readers the trusted schema and complete acyclic graphs. Check inventory
bytes and membership twice. Test both sequential and shared parallel
hashing. Require equal run IDs, SHA-256, assignments and groupings.
Test damage and shared fits separately with disposable fixtures.

Use a persistent CPython 3.12 process on Linux CPUs 4,6,8,10, CUDA
hidden, one math thread, 4 GiB memory, no swap. Keep filesystem caches
warm. Clear the file digest cache before every call. Take one warmup
and all 24 method orders per task. Keep every timing and report median
milliseconds. Require at least 10% less median time than the faster
direct reader for a competitive advantage, separately for each task.
Report the comparison against grouping existing traces separately.
Exclude interpreter startup, preparing controls, writing code and
training. This measures software time for one diagnostic task.
Independent researcher outcomes remain open.

## Additional question before timing

The first audit found zero matching fit trees in the W19 replay,
although all 24 evaluation trees matched their original subjects.
In one inspected fit the probe file matched but training logs differed.
Add an optional relative file selector for the subject recipes. Collect
its SHA-256 during full verification and group distinct run IDs with
the same file bytes. Also group distinct matching evaluation trees.
Require the file to exist in every subject fit, reject invalid names,
and keep missing files separate from a finding of no matches.

Include this question for all methods in the timing above. Use
model.safetensors for decoder and plume, ema.safetensors for character
flow and probe.safetensors for JEPA. Let direct readers collect file
hashes during the same walk. For existing traces use the public
file verification call with the process cache still warm within each
request. Verify each digest independently from raw file bytes outside
timing. This tests one exact file per fit, including its header.

## Follow-up before changing verification order

At 03157ddb the JEPA audit median was 97.713 ms against 77.714 ms for
direct parallel verification. The first group of 16 trees contained
only evaluations. The 64,144,878-byte training archive in the next
group could not overlap those reads. Test up to 64 selected trees per
group while capping speculative work at 1,024 pending files. Leave
the authoritative ordered walk unchanged. Verify that damage past a
prefetch limit still fails and nested links still fail. Use the same
B73 driver and limits. Keep both series. The direct controls retain
their original uncapped scheduling. The existing trace API will share
the updated reader. Repeat the original schedule once and the proposed
one twice after the regression tests exit. Require at least 10% lower
JEPA audit median in both repeats relative to the new original-schedule
measurement and report any slowdown above 10% on the three other
tasks. This secondary check is about scheduling, separate from the
competitive threshold. The host is shared.

## Results on December 30, 2026

The [audit](../../contracts/project-folder.md#did-the-scores-use-different-fits)
verified 4 scores and 9 products on each CPU pilot. Each used four
distinct fits and the same recorded dataset with separate train and
validation selections. The two JEPA copies had 48 scores, 48 distinct
fits and 2 dataset runs. All 24 corresponding evaluation trees and
all 24 corresponding probe files matched. No pair of complete fit
trees matched. The direct-s203 example had differing training logs.
The recorded fit inputs selected train and validation for calibration.
The evaluations selected test. We cannot infer sample independence
from those names.

All 1,600 encoded responses including warmups matched the independent
reference for their task. Raw file digests matched separately.
[Timings](b73-times.jsonl) are nanoseconds in execution order for
each method, warmup first. These are median milliseconds.

| Series | Study | API | Traces | Direct serial | Direct parallel |
| --- | --- | ---: | ---: | ---: | ---: |
| timing | span-validation | 11.473 | 13.733 | 23.636 | 10.514 |
| timing | chars-validation | 23.348 | 24.379 | 40.982 | 29.236 |
| timing | plume-validation | 39.343 | 41.434 | 57.574 | 42.105 |
| timing | test | 97.713 | 102.774 | 148.793 | 77.714 |
| repeat-base | span-validation | 11.304 | 11.125 | 20.058 | 11.627 |
| repeat-base | chars-validation | 22.765 | 23.499 | 42.267 | 22.425 |
| repeat-base | plume-validation | 37.158 | 34.215 | 56.285 | 36.307 |
| repeat-base | test | 93.973 | 98.013 | 139.278 | 71.837 |
| repeat-1 | span-validation | 11.768 | 10.903 | 21.602 | 9.337 |
| repeat-1 | chars-validation | 22.001 | 25.727 | 37.727 | 19.940 |
| repeat-1 | plume-validation | 34.361 | 38.156 | 51.920 | 38.895 |
| repeat-1 | test | 74.586 | 77.816 | 139.350 | 74.805 |
| repeat-2 | span-validation | 12.242 | 13.276 | 21.308 | 11.055 |
| repeat-2 | chars-validation | 22.482 | 24.637 | 35.809 | 21.477 |
| repeat-2 | plume-validation | 35.288 | 36.585 | 49.812 | 37.774 |
| repeat-2 | test | 73.218 | 79.434 | 137.298 | 71.479 |

The first series at 03157ddb overlapped regression tests on other
cores. The repeat-base ran with the same code at c8e5717e. At 3f3e1ad3
the larger groups reduced JEPA median time 20.6% and 22.1% relative to
repeat-base. No pilot slowed more than 10% relative to repeat-base.
The new API beat grouping existing traces by at least 10% only on
decoder in the first series and images in repeat-1. Against the faster
direct reader, images cleared 10% only in the first series. Plume
cleared it in repeat-1 with 11.7% but saved only 6.6% in repeat-2.
The decoder took 26.0% and 10.7% longer in the last two series.
No task demonstrated a repeatable competitive advantage.

### Replay

Use the [driver](b73_replay.py) with the original private B42 fixtures
and W19 linked copies under w19-study and w19-replay. Check the original
checksum lists before and after. The driver computes pins once outside
timing. They must match the recorded inventory hashes.

```sh
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 nice -n 10 taskset -c 4,6,8,10 \
  python docs/plans/single-computer-ai-research/b73_replay.py "$B42" "$W19" "$NEW"
python -m unittest test_tuldok_benchmark_origins test_tuldok_project_integrity test_tuldok_select_products
```

All 34 focused tests passed after the scheduling change. The earlier
116-test regression run used PostgreSQL 16. The combined tree
9fa1d76f4052e100a90d377d4c66b0bff82cc2e2 passed 173 tests, including
saved seed conditions, older exports and restart traces. This included
a local resolution of the common input traversal also extracted by
PR 643. Both callers used the same reader. See the private
benchmark-origins-2026-12-30 archive for test and integration logs.
