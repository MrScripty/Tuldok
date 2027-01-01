# B82 · Can verified comparisons use both CPUs earlier?

**Keep the existing reader.** The [measurements](#decision-on-1-january-2027)
show that earlier checkpoint reads helped one part of the comparison
while adding wait time elsewhere. No prototype consistently beat
the direct controls. In this report, released refers to the reader
on main at `2a988865`.

## Protocol before implementation

[B78](b78-overlap-inputs.md) joined a worker reading the largest
dataset file before starting the other inputs. On the three pilots,
each dataset also has other files and the four fits can each have
several files. Compare a bounded head start on large input files
across the dependency graph with the released reader at 2a988865.
Keep the complete verification after reading scores. The hint can
only populate the process cache. It must never accept a tree.

Use only recorded dependencies after inventory validation and any
digest check. Limit the number of workers, files, directory entries
and bytes, skip single-CPU work, avoid symlinks and stop workers on
exit. Cover unavailable workers, changed files, bad inventory, shared
dependencies and failure during the foreground read. Keep ordinary
descriptive requests unchanged. Check exact F8 reports on both
64-evaluation copies.

Use the [B78 driver](b78_replay.py) unchanged with original B42
exports and disposable copies. Match the [B72 task](b72-verified-seeds.md)
and its limits. Include both direct methods, including the one that
checks the entire dataset concurrently. Require exact results for
every run, refusal on damaged evaluation, training and dataset files,
and agreement after repair. Verify source checksums before and after.
Use two logical CPUs 4 and 6, 4 GiB without swap, no GPU, one math
thread, warm filesystem and fresh digest cache on each request.
Warm each method once and run all 24 orders, then reverse orders
and projects. Record raw times including warmups. Exclude warmups,
setup and interpreter startup when calculating median elapsed time.

Require at least 10% less median time than the existing reader in
both orders per pilot. Treat each miss as a miss. Report the same
criterion against the faster direct method independently. Measure
one CPU separately to detect slowdowns over 10%. Keep prototypes
that miss the release criterion in a private bundle for diagnosis.
Do not infer human time or reference-scale acceptance from pilot
performance. Retain the runner, exact revisions and all results.
## Follow-up protocol before changing the schedule

The initial two-worker reader missed the two-CPU threshold on four
of six comparisons with the existing reader. The plume pilot includes
four evaluation trees of about 8 MB each. A score read can start
its own worker pool while the two new workers are still busy.

Test a shared queue with one helper on two CPUs. The caller reads
scores serially while the helper is active and takes remaining
input work when it finishes. Reuse the same file limits and full
verification. Compare the revised schedule against the released
reader and both direct methods again, using the same driver, CPU
limits and thresholds. Preserve the first trial. Treat results
as exploratory because the earlier timings informed the change.
Do not attribute differences between trials to the worker count
alone. Check the combined change for a slowdown over 10% on one
CPU and for exactly matching answers. If the two-CPU target is
missed, retain both trial revisions separately from released code.
## Checkpoint coverage protocol

A phase trace in the queue trial found large fit states two directories
below each decoder and image fit. They could only enter the final
walk. Test whether including nested files reduces residual input time.
Keep the one-helper schedule, score path and bounds on selected bytes,
files, number of runs and entries examined per run. Include files
of 512 KiB to 128 MiB across at most two nested directories of depth,
opening each level relative to a checked directory without following
links. Check replacement of an intermediate directory, unavailable
workers, nested cache reuse and refusal after replacement.

Repeat the same B78 comparisons with the same unchanged criteria
on the three pilots. Instrument separately and require smaller median
time in the final input phase for decoder and images than the earlier
queue in a matched alternating check. The uninstrumented comparisons
remain the release criterion. An internal win requires 10% lower
median elapsed time than released on each pilot in both orders
without a single CPU slowdown over 10%. Report the 10% competitive
target separately. Keep exploratory claims narrow. These same
pilot fixtures informed the design.

## Decision on 1 January 2027

Keep the released reader. The single helper met the internal target
in both orders on plume, saving 19.16% and 24.42%. Compared with
the faster direct control it saved 2.65% in one order and took
0.25% longer in the other. The image and decoder improvements over
Tuldok fell below 10% when the order was reversed. No prototype
cleared the competitive threshold on any pilot in either order.

The trials ran on an Intel Core Ultra 9 275HX with CPython 3.12.3.
Workstation load varied during these runs. In the queue trial the
same released reader took 49.2 and 33.9 ms on the decoder. Compare
the four methods within each row. The schedules ran at different
times, so the measurements cannot isolate why they differed.

Median milliseconds over 24 timed calls per method follow. Direct
uses read-ahead on decoder. Concurrent checks the dataset in a
separate thread while reading history, fits and scores. Both assume
trusted layouts. Positive percentages mean less time for the trial.

### Two helpers at `0bef1504`

| Pilot and order | Released | Trial | Direct | Concurrent | Saved vs released | Saved vs faster control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| byte-decoder first | 69.358 | 52.423 | 45.126 | 48.965 | +24.42% | -16.17% |
| character-flow first | 90.477 | 78.935 | 76.106 | 81.051 | +12.76% | -3.72% |
| plume-world first | 106.954 | 101.158 | 95.611 | 90.923 | +5.42% | -11.26% |
| plume-world reverse | 108.775 | 101.345 | 91.012 | 89.011 | +6.83% | -13.86% |
| character-flow reverse | 75.137 | 69.788 | 62.105 | 59.883 | +7.12% | -16.54% |
| byte-decoder reverse | 44.473 | 40.381 | 30.682 | 29.786 | +9.20% | -35.57% |

### Shared queue at `f4de9f59`

| Pilot and order | Released | Trial | Direct | Concurrent | Saved vs released | Saved vs faster control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| byte-decoder first | 49.213 | 42.644 | 35.944 | 35.828 | +13.35% | -19.02% |
| character-flow first | 91.019 | 79.432 | 74.797 | 71.269 | +12.73% | -11.45% |
| plume-world first | 86.972 | 70.309 | 74.444 | 72.224 | +19.16% | +2.65% |
| plume-world reverse | 72.472 | 54.775 | 65.581 | 54.638 | +24.42% | -0.25% |
| character-flow reverse | 59.169 | 56.480 | 51.958 | 49.316 | +4.54% | -14.53% |
| byte-decoder reverse | 33.910 | 31.523 | 25.230 | 24.358 | +7.04% | -29.41% |

### Include nested states at `71aee328`

| Pilot and order | Released | Trial | Direct | Concurrent | Saved vs released | Saved vs faster control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| byte-decoder first | 69.394 | 51.986 | 45.979 | 42.534 | +25.09% | -22.22% |
| character-flow first | 60.084 | 56.240 | 52.902 | 51.118 | +6.40% | -10.02% |
| plume-world first | 126.495 | 105.682 | 103.850 | 101.431 | +16.45% | -4.19% |
| plume-world reverse | 132.969 | 112.584 | 109.498 | 104.068 | +15.33% | -8.18% |
| character-flow reverse | 96.834 | 87.507 | 85.637 | 77.518 | +9.63% | -12.89% |
| byte-decoder reverse | 52.928 | 50.000 | 41.543 | 39.539 | +5.53% | -26.46% |

All three schedules scanned up to 32 entries in each of up to
16 recorded input trees. The first two considered only top-level
regular files between 1 and 128 MiB. The third lowered the minimum
to 512 KiB and included up to two directory levels beneath the run.
The maximum was 32 files and 192 MiB of selected content with a
one-byte check for growth per file. The comparison still verified
every selected tree, including files outside these bounds.

## What consumed the time?

The [phase trace](b82_profile.py) alternated two versions for
12 rounds after one warmup. Each call had to match the complete
report digest for that project. Below are median milliseconds.
The phase medians need not sum to the median total.

* Open includes inventory lookup and worker launch.
* History includes historical project and recipe checks.
* Scores includes four evaluation reads, ending when the last
  measurement returns.
* Gap includes the last score aggregation and draining the queue.
* Inputs covers final verification and the inventory recheck.
* Finish includes the remaining calculations and report assembly.

[Released and shared queue](b82-profile.jsonl) on two CPUs

| Study and reader | Open | History | Scores | Gap | Inputs | Finish | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| byte-decoder queue | 2.18 | 17.82 | 4.56 | 4.86 | 16.87 | 0.15 | 45.59 |
| byte-decoder released | 0.44 | 14.70 | 2.43 | 0.08 | 30.38 | 0.16 | 48.50 |
| character-flow queue | 2.60 | 18.48 | 20.05 | 20.06 | 21.72 | 0.12 | 80.25 |
| character-flow released | 0.46 | 13.53 | 11.07 | 0.05 | 65.52 | 0.13 | 94.32 |
| plume-world queue | 1.87 | 17.35 | 70.78 | 10.43 | 3.73 | 0.11 | 108.31 |
| plume-world released | 0.43 | 14.58 | 49.20 | 0.06 | 59.13 | 0.12 | 127.83 |

The four decoder checkpoints were each 4,479,965 bytes. Each image
checkpoint was 4,013,135 bytes. All eight were under
`checkpoints-v1/step-8/state`. The top-level scan missed all of them.
The plume fits were small and its four score trees each exceeded
8 MB. This difference motivated the third trial.

[Matched queue and nested trial](b82-nested-profile.jsonl) on two CPUs

| Study and reader | Open | History | Scores | Gap | Inputs | Finish | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| byte-decoder nested | 0.95 | 9.39 | 1.24 | 6.35 | 2.09 | 0.10 | 20.57 |
| byte-decoder queue | 0.80 | 9.59 | 1.27 | 1.96 | 8.98 | 0.10 | 22.44 |
| character-flow nested | 0.98 | 12.93 | 8.76 | 17.02 | 1.99 | 0.08 | 42.94 |
| character-flow queue | 0.75 | 9.76 | 8.59 | 9.12 | 12.27 | 0.08 | 45.65 |
| plume-world nested | 0.86 | 9.90 | 23.39 | 3.91 | 2.18 | 0.07 | 41.29 |
| plume-world queue | 0.83 | 10.26 | 24.25 | 4.21 | 2.10 | 0.07 | 42.88 |

The nested trial met the phase target for both projects. The
decoder input check fell from 8.98 to 2.09 ms, while the gap rose
from 1.96 to 6.35 ms. Images went from 12.27 to 1.99 ms on inputs
and from 9.12 to 17.02 ms on the gap. The earlier reads moved
substantial work into the interval waiting for the queue. The
nested trial also changed the size threshold, so these timings
cannot isolate the effect of directory depth. The next useful check
is how much of the historical lookup can be avoided across related
requests while preserving the exact Git revision and inventory.

## Verification and limits

Across the three prototypes, both CPU settings and both project
orders, all 3,600 calls including warmups matched the expected
answers. All 432 attempts with a damaged dataset, fit or evaluation
failed as required. Each answer matched after repair. The two
64-evaluation steering reflection reports matched byte for byte on
each prototype. All 865 B42 checksums passed before and after.

The nested trial passed 79 tests across integrity, saved conditions
and product selection. The first two trials each passed six focused
scheduling checks. The local archive also contains the replacement,
worker failure and byte-limit checks.

The single CPU checks never crossed the 10% slowdown limit. The
largest observed slowdown versus main was 9.63% for two helpers,
1.34% for the flat queue and 4.51% for the nested queue. All three
bypass speculative input work with one available CPU. Differences
of this size are reason for caution on this shared workstation.

| Schedule | Two CPUs | One CPU |
| --- | --- | --- |
| Two helpers | [elapsed times](b82-times.jsonl) | [elapsed times](b82-single.jsonl) |
| Shared queue | [elapsed times](b82-queue.jsonl) | [elapsed times](b82-queue-single.jsonl) |
| Nested queue | [elapsed times](b82-nested.jsonl) | [elapsed times](b82-nested-single.jsonl) |

The records include clone and copy times separately, elapsed
nanoseconds, complete API report hashes and common answer hashes.
Each time list starts with one warmup. Traces include instrumentation
and measure a separate set of calls. No training or GPU work ran.

## Reproduction

Use trusted copies of the B42 archive, the current repository and
the private `input-prefetch-2027-01-01/all-trials.bundle`. The bundle
requires commit `2a988865` and includes all three prototype revisions.
Set WORK to an empty private directory outside the checkout. Use a
clean clone, the CPU project environment and no database URL. The
directory names before and trial are used by the readers.

```bash
set -eo pipefail
umask 077
unset TULDOK_DATABASE_URL
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
git bundle verify "$BUNDLE"
git fetch --no-tags "$BUNDLE" refs/heads/trial/b82-nested
mkdir "$WORK/before" "$WORK/earlier"
git archive 2a988865 tuldok_project | tar xf - -C "$WORK/before"
git archive f4de9f59 tuldok_project | tar xf - -C "$WORK/earlier"
git worktree add --detach "$WORK/trial" 0bef1504
(cd "$B42" && sha256sum --quiet -c SHA256SUMS)
run_seed_trial() {
    systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
        nice -n 10 taskset -c "$cores" python "$@"
}
for revision in 0bef1504 f4de9f59 71aee328
do
    git -C "$WORK/trial" switch --detach "$revision"
    export PYTHONPATH="$WORK/trial:$WORK/trial/tests"
    for cores in 4,6 4
    do
        run_seed_trial "$plan/b78_replay.py" "$WORK/before" "$B42" "$WORK/$revision-$cores.jsonl"
    done
    cores=4,6
    if [ "$revision" = f4de9f59 ]
    then
        PYTHONPATH="$WORK/before:$PWD" run_seed_trial "$plan/b82_profile.py" \
            "$WORK/trial" "$B42" > "$WORK/queue-profile.jsonl"
    elif [ "$revision" = 71aee328 ]
    then
        PYTHONPATH="$WORK/earlier:$PWD" run_seed_trial "$plan/b82_profile.py" \
            "$WORK/trial" "$B42" --nested > "$WORK/nested-profile.jsonl"
    fi
done
(cd "$B42" && sha256sum --quiet -c SHA256SUMS)
```
