# R49 · Did the scored model follow the uninterrupted training trajectory?

## Before implementation

At 50f79054 a researcher with the ID of a validation run must open
its input history, identify the subject recipe, copy the training
run ID and then request the [restart comparison](r48-restart-traces.md).
A newer fit can occupy that recipe. Picking the newer model answers
a different question.

Accept the score ID in the same Python and CLI operation. Use only the
recipe link from the historical benchmark subject. Validate its recorded
definition and inputs, resolve a full run ID and check that the producer
matches. Keep the existing committed fit, confirmed chain, complete
trace, file identity and field checks. Report the score, subject and
fit together. Reject constant baselines and malformed or inconsistent
links. Keep recipe results unchanged. Check a superseded fit and a
superseded update in a three-attempt history. Record scope explicitly.
This check cannot prove which bytes a trainer or evaluator consumed.

Recover the four [R48](r48-restart-traces.md) projects to private
storage. Start at their validation IDs. Compare full reports with
the prior two-call route and check CLI parity. Independently reconstruct
the observations from raw logs and reject a false match after changing
one resumed row in disposable storage. Require unchanged run lists
and exact agreement, including the repeated plume steps.

Use Python 3.12, PostgreSQL 16, CUDA hidden, a single client CPU,
one math thread and a 4 GiB client limit without swap. Compare warm
Python time from the score ID, control log and final step to the verdict.
Time the earlier public Python route including the lookup. Also give a
direct Python reader the same score ID and an open database connection.
Let it trust the recorded links and known traces. Compare updates, count
discarded observations and compute SHA-256 digests on each path. Require
all answers to match. Use one warmup followed by all six method orders
twice on each project. Keep all readings. Target one fewer public call
and 10% lower median elapsed time per project against the two-call route.
Separately compare with the faster alternative. Report slowdowns over
10% and keep human task time and release acceptance open.

## Repeat plan after the first timing

The decoder median fell from 20.77 to 5.61 ms. Image time fell by
8.7%. Plume times rose by 22% and 34%. The first image comparison
ranged from 29 to 161 ms on the prior route. The workstation had
concurrent compilation and the client ran at reduced priority.
Keep this first result. Repeat the same wall-clock design twice,
including the same order, client CPU and priority. Also record
client process CPU time to distinguish computation from wait time.
This excludes database CPU. Do not use it as the elapsed time gate.
Do not change machine settings or competing jobs.

## Results on December 31, 2026

Starting from the score now takes one public call. Across all three
series the decoder cleared the internal goal. The image and plume
results did not reliably clear it. Direct Python was faster on every
project in every series. Keep the feature for historical attribution
and fewer manual selections. The competitive milestone remains open.

Each cell gives median wall time in milliseconds for lookup followed
by a fit check, the score check alone and the direct reader, in order.

| Study | Initial | Repeat 1 | Repeat 2 |
| --- | ---: | ---: | ---: |
| Decoder | 20.77 / 5.61 / 0.93 | 34.99 / 23.62 / 5.52 | 38.81 / 21.88 / 1.05 |
| Image | 53.29 / 48.66 / 2.28 | 27.98 / 26.43 / 1.91 | 126.25 / 107.13 / 7.36 |
| Plume | 39.39 / 47.94 / 1.97 | 108.58 / 97.72 / 5.22 | 58.48 / 84.14 / 4.59 |
| Plume with repeated work | 22.14 / 29.66 / 1.82 | 94.84 / 84.03 / 3.68 | 31.62 / 43.11 / 1.77 |

Both plume comparisons were slower by 22–34% initially and by
36–44% in the last series. Client CPU time fell on both repeats
for all four projects. For example, the last plume comparison
took 20.79 and 19.30 ms of client CPU. This excludes database work.
Wall times varied too widely to assign a cause. The direct reader
uses one SQL join and byte comparisons on trusted, prechecked inputs.
It covers the exact-match task here. It does not validate restoration
receipts, parse changed fields or protect against concurrent edits.

All 432 timed answers agreed. The four live score checks and CLI
reports exactly reproduced the previous fit reports plus the original
score identity. Independent parsing checked 4,048 retained updates and
150 superseded observations. Changing the first resumed loss in a
disposable copy identified steps 28, 933, 740 and 601 respectively.
All four run lists were unchanged. No models were trained.

### Repeat

Use the four [R48](r48-restart-traces.md) projects and the original
control logs in isolated storage. Set the same private project home
and database URL used for recovery. Under the recovery root put each
checkout at `STUDY/project` and each control at `STUDY-control.jsonl`.
Find the study names in [the timings](r49-times.jsonl)
under `study`. Supply the private R48 evidence file containing the
original fit reports. Run from the repository root with one CPU
and a 4 GiB client limit. The measured client used nice level 10.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
nice -n 10 taskset -c 4 python docs/plans/single-computer-ai-research/r49_score_trace.py \
  "$ROOT" "$R48/evidence.json"
```

The [runner](r49_score_trace.py) keeps the project client and direct
connection open and excludes selecting the score ID and control.
The first series omitted the process CPU clocks. Published timings
omit local run identifiers. Full reports, fault checks, recovery
receipts and logs remain in `score-traces-2026-12-31` under Tuldok
Research.

The CLI, API, recorded lineage, trace and selected continuation suites
passed 60 tests. The quickstart example passed separately. A temporary
combination with the pending benchmark audit at 60a405ac passed 16
checks including discovery, benchmark origins and restart comparison.
The four live audits also reproduced the same fit identities, repeated
counts and first changed updates in that combination.
