# B103 · Which scores explain the loss hidden by the mean?

## Before implementation

At 6d17f359 the decoder in [B96](b96-matrix-case-trace.md) has
12 cases where at least one fit lost despite a tie or improvement
on average. The other two studies have zero. [A77](a77-mixed-regressions.md)
identifies the strongest such loss and gives its deltas. Even with
`--follow`, obtaining the actual scores behind it takes another
verified selection. The within-arm text view omits the example.

When following regressions, include the two levels for that primary
example on every requested outcome. Select separately per candidate,
and independently for paired subsets. Keep the example outside the
limited mean ranking even if it ranks on a secondary metric. Keep
explicit selections and summary JSON unchanged. Test a tie, an empty
ranking, multiple outcomes, sign conventions, run identities and a
panel with no hidden losses. Require no added file reads. Check
the two independent Steering cohort exports against direct scores.

On each B42 validation panel return the worst five mean losses and
this extra case when available, with unrounded observations, ranks,
signed changes, direction, overall change and fit and evaluation IDs.
Compare the matrix reader to the prior matrix plus a named read only
if needed, and single-pass direct Python with discovered and prepared
settings. Pin the inventory and verify all result and input trees.
Check byte equality with the direct calculation on every call. As in
B96, clear Tuldok's file cache, warm each route and reverse all 24
orders for a second pass. Include encoding and exclude process launch,
writing analysis code and human decisions. Use four logical CPUs,
one math thread, 4 GiB memory, no swap, CUDA or database. Report a
time advantage only for a median at least 10% below every alternative
on both passes per project. Keep negative results. A reduction in
verified requests alone is useful when it preserves all evidence.

## Steering check before intervening

On the two retained Steering cohort exports, the extra case for
contiguous versus interleaved processing was p720304-482. All 24
pairs of values matched the raw readings for three contrasts. The
stored actions diverge at tick six on controllers 303 and 311.
Only the controller getting a longer forecast coasted there. Check
whether toggling that vehicle's forecast alone exchanges the two
trajectories, including all ten commands and the exact cost. Keep
the model, state, other 127 vehicles, their allocations and batch
order unchanged. Replay both assignments on both copies. Reject the
explanation if the ordinary replay differs, any other vehicle changes
commands, or the forced action sequence or cost differs from the other
layout. This is an explanation for one selected case.

## What happened

**The forecast allocation explained the cancellation.** On both
[Steering cohort](../../../examples/model-families/cohort/) copies,
changing only the forecast for vehicle 482 reproduced the other
layout's complete action sequence and cost. The cutoff for extending
a forecast is four simultaneous requests. At tick six, controller
303 had four in a contiguous batch and three in an interleaved batch.
Controller 311 had three and six. Both spent less when they received
the long forecast. The two controllers exchanged the same costs,
0.013368400 and 0.015354025. The other 22 controllers tied on that
start. This explains why averaging over controllers erased the effect.

The [driver](b103_steering.py) checks a fresh replay against stored
episodes before changing the decision. In all [eight interventions](b103-steering.jsonl)
the other 127 vehicles retained every command, forecast extension
flag and cost. A fresh clone of the retained bundle at b9cc2e3e and
the two library exports reproduced the same eight records byte for
byte. The replays reuse the same fits and starting conditions.
They give no estimate of how often this happens in a new cohort.

At 3e54a5c5, use [follow](../../contracts/script-v1.md#follow-individual-cases)
to see the scores. The B42 decoder's largest hidden loss was
`asyncio/subprocess.py@679`. Negative log likelihood went from
4.626115 to 4.627336 on seed 17 and from 4.607974 to 4.605332 on
seed 29. The mean improved by 0.000711. This example identifies
the affected fits. It leaves the reason for their difference open.

All three B42 JSON results matched the Python API. Dropping only
`hidden_case_detail` reproduced the earlier follow results. The
example matched a separate named request. Summary and follow used
the same four score reads and five subprocess calls per project.
The detailed steering check used 24 score reads for three contrasts.
The matrix, saved conditions and public offline suites passed 154
tests. A further within-arm text test passed separately.

## Timing

**No project met the competitive speed target.** Direct Python knows
the B42 layout and skips historical design and recipe validation.
Both direct controls use Tuldok's file verification routines. The
new decoder diagnosis needed one verified request instead of two.
The image and plume studies needed one either way.

Median milliseconds after warm-up, earlier revision 6d17f359.
The first six rows use the [original observations](b103-times.jsonl).
Competing CPU work was substantial. The main thread had accumulated
over 27 seconds waiting to run by the first sample after the decoder panel.
We [repeated the entire sequence](b103-repeat.jsonl) with the same
limits and measured 1.39 seconds of runnable wait during 22.46 seconds
elapsed. Thread wait omits child processes and cannot explain all of
the timing differences. Trust the request counts over precise speed
ratios. All 1,152 timed answers and 48 warm-ups matched direct Python.

| Run | Project | Order | Follow | Earlier | Python with discovery | Prepared Python |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Original | byte-decoder | forward | 350.59 | 724.26 | 152.49 | 191.86 |
| Original | character-flow | forward | 81.30 | 81.67 | 60.69 | 57.58 |
| Original | plume-world | forward | 122.40 | 123.43 | 96.69 | 96.86 |
| Original | plume-world | reverse | 140.38 | 138.93 | 106.68 | 109.25 |
| Original | character-flow | reverse | 89.89 | 90.32 | 66.29 | 63.53 |
| Original | byte-decoder | reverse | 50.51 | 79.93 | 32.06 | 28.54 |
| Repeat | byte-decoder | forward | 20.73 | 31.51 | 11.83 | 10.47 |
| Repeat | character-flow | forward | 36.64 | 35.88 | 28.62 | 26.19 |
| Repeat | plume-world | forward | 62.42 | 61.59 | 52.02 | 47.75 |
| Repeat | plume-world | reverse | 57.35 | 54.63 | 46.47 | 44.79 |
| Repeat | character-flow | reverse | 38.56 | 39.01 | 29.06 | 25.84 |
| Repeat | byte-decoder | reverse | 20.24 | 31.99 | 12.19 | 10.04 |

## Repeat with trusted local archives

Use Python 3.12, CPU PyTorch 2.14, SafeTensors 0.8 and NumPy 2.3.
Use an empty WORK folder, COHORT pointing at Steering cohort under
Reinforcement learning, and B42 pointing at case-regressions-2026-12-29.
Run from the candidate checkout. Each line of the [timing driver](b103_replay.py)
includes a warm-up first and each method's elapsed nanoseconds.

```bash
set -eo pipefail
export CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
unset TULDOK_DATABASE_URL
p=docs/plans/single-computer-ai-research
bounded_cpu() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 2,4,6,10 python "$@"
}
git clone -q -b study/steering-cohort "$COHORT/project.bundle" "$WORK/cohort"
PYTHONPATH="$PWD:$WORK/cohort/code" bounded_cpu "$p/b103_steering.py" \
  "$WORK/cohort" "$COHORT" >"$WORK/steering.jsonl"
cmp "$WORK/steering.jsonl" "$p/b103-steering.jsonl"
mkdir "$WORK/prior" "$WORK/clones"
git archive 6d17f359 | tar -x -C "$WORK/prior"
for name in byte-decoder character-flow plume-world; do
  git clone -q "$B42/$name/study.bundle" "$WORK/clones/$name"
done
PYTHONPATH="$PWD" bounded_cpu "$p/b103_replay.py" "$WORK/prior" \
  "$B42" "$WORK/clones" >"$WORK/times.jsonl"
```
