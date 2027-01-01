# B95 · Read a saved validation design with fewer Git calls

## Before changing the reader

The [saved comparison task](b93-comparison-guide.md) on 9075d4f5
recovers the validation question with seven Git calls on each B42
pilot. The reader fetches the validation definition twice, once to
validate it and again when reconstructing the matrix. Test a shared
lookup for the known files while retaining all validation. Aim for
five calls on the pilots. No persistent cache, new format or API.

Keep the exact evaluation commit, project identity, input links,
explicit regular-file and byte limits, optional recipe hints and full
matrix reconstruction. Refuse missing, linked or oversized designs and
changed assignments. Keep definitions independent of current edits and
of any other request. Refuse damage to scores, fits and datasets and
recover identical reports after restoring the files. Check every answer
and the full before and after Python reports. Include all three archived
Git projects with the independent B93 pins. Use stable input copies and
a private database for managed tests.

Compare the prior and candidate matrix readers and the two B93 direct
Python controls in one process. The lookup control recovers labels from
Git. Prepared Python already knows them. Both verify the measurement
and input trees. Use the same comparison and answer encoding as B93.
Measure from method invocation through encoding, excluding imports,
setup and writing any reader. Use a warmup and all 24 permutations
with file digest caches cleared before each call. Repeat in reverse
project and permutation order. Keep raw elapsed nanoseconds.

Run on CPU 4, 6, 8 and 10 with one math thread, CUDA hidden, 4 GiB
and no swap. Record Git counts outside timing. Require all answers
to match exactly, two fewer Git invocations per pilot and no slowdown
above 10% on any pilot in either order to adopt the change. Report
the stronger requirement of at least 10% less median time than both
direct controls on both passes per project separately. If a check
fails, retain the measurements and diagnose it before shipping.
No human time or GPU study outcome is inferred.

## Decision

Keep the batched lookup. Across all three pilots it used five Git
commands in place of seven. The prior and candidate Tuldok reports
matched in full. Every one of 600 encoded answers matched across
all four methods, including warmups. The largest slowdown against
the previous reader was 5.5%, inside the 10% limit for adoption.
**No pilot met the competitive time target.**

| Validation study | Order | Prior ms | Batched ms | Python with lookup ms | Prepared Python ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Decoder | Forward | 40.58 | 36.26 | 24.16 | 20.84 |
| Decoder | Reverse | 35.19 | 37.13 | 21.00 | 17.77 |
| Character flow | Forward | 61.72 | 55.11 | 44.48 | 42.74 |
| Character flow | Reverse | 64.08 | 58.25 | 42.97 | 42.99 |
| Plume | Forward | 98.44 | 96.60 | 81.78 | 82.26 |
| Plume | Reverse | 99.31 | 96.04 | 81.74 | 77.78 |

The image reader took 9–11% less median time than the prior version.
The plume change was 2–3%. The decoder result changed sign between
passes. The shared workstation and warm caches limit interpretation.
The direct controls assume the B42 layout, two arms and known conventions
for the changing field. They check the trees but do not reconstruct all
recipes. The prepared control excludes label discovery. This result
does not establish a speed advantage over a researcher with a suitable
script or measure the cost of writing one.

## Evidence boundaries

The reader at 9f655b07 first resolves the exact evaluation commit
and reads the design. It then requests the manifest, validation panel
and templates together. The manifest keeps its own 64 KiB limit.
Recipe hints can share the batch only under the existing size and
count bounds. Separate settings files can require further commands.
The saved case and matrix readers share the same project and benchmark
checks. Scores and inputs are still verified against the inventory.
A malformed design can now fail before an unrelated manifest problem.

The original regression saw the generated benchmark in two Git
listings. It now appears in one. A follow-up at 0239f9c5 identifies
the exact missing or linked required document and commit. A missing
optional hint still falls back to the ordinary lookup. The pilot
counts and corruption checks passed again after this diagnostic
change. Times describe the first change only.

For each pilot, flip one byte in a score, fit and dataset separately
on disposable copies. All nine corruptions were refused. Restoring
each original file produced an identical full report. All 355 original
files in the three inventories passed their independent checksums
before and after. The private design-lookup-2027-01-01 archive holds
the logs and module lists.

## Repeat

Use the trusted B42 lineage directories and the separate Git projects
from [B93](b93-comparison-guide.md#recheck). Create a second trusted
Tuldok checkout at 9075d4f5 for the prior reader. Set prior to that
checkout, archive to the B42 directory and clones to its sibling
directory containing the three cloned projects. From the candidate
checkout with Python 3.12 on Linux, run

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 4,6,8,10 python3 "$plan/b95_replay.py" \
  "$prior" "$archive" "$clones" > new-times.jsonl
```

The [driver](b95_replay.py) loads the previous package under a
different module name, compares complete reports before timing, then
clears both file caches on every invocation. In the [raw observations](b95-times.jsonl)
index zero is the warmup. Take the median of the following 24
nanosecond values per method, project and order.

## Regression checks

All 271 tests passed in four isolated processes on the fixed checkout
at 0239f9c5. An earlier run loaded the old snapshot module and the new
caller during an edit. Three tests raised a TypeError over the new
keyword. The fixed checkout included both sides of that change.
The module lists and individual results are in the private archive.

A separate local merge at fcc493a5 also included the proposed
within-fit reader and inventory checks from PRs 720 and 721. It
reproduced the three B42 comparisons, rejected incorrect inventory
pins and reproduced seven contrasts on each of two exports from the
same 24 steering fits. This checks integration only. The timings
above exclude both proposals.
