# B67 · Where does a plume restart spend its time?

## Decision before new timings

In [B33](b33-restart-progress.md) the nine CPU plume resumes spent
2.56–5.72 ms restoring state but 1.46–2.54 seconds through update
603. The median Tuldok gap against the faster alternative was 10.7%.
Separate process launch, PyTorch imports, trainer import and setup,
engine preparation, state restoration and the three updates. Keep the
same endpoint, fresh interpreters, trusted input copies, checkpoint
formats and all integrity checks. Use the original generated trainer
and data. Recreate a new save at 600 per engine. Require exact agreement
through the interruption at 602. Use fresh disposable copies for each
launch. Keep copying outside the clock as in B33.

Warm up each engine once. Then use all six permutations of PyTorch,
Accelerate and Tuldok, one fresh process per method per round. Keep
all observations, including busy starts. On every launch require
identical next samples, learning rate, gradient norm and loss through
1200, final model, optimizer, schedule and random state equal to the
uninterrupted reference and detection of one-byte checkpoint damage
after training. Distinguish CPU seconds from elapsed time. Report the
median paired wall difference against each control and both phase
totals. Call a group dominant only when it exceeds half of the total
time in all three engines by median per-launch share, on both clocks.
Sum import and trainer construction for this test. Check whether the
B33 slowdown of at least 10% recurs. A competitive win requires at
least 10% less median time than the faster median control through 603.

Use CPU 4, one math thread, hidden CUDA, CPU PyTorch 2.14.0, Accelerate
1.16.0, Python 3.12, a private 4 GiB scope without swap, at least
3 GiB free on disk and 600 seconds per process. Record Linux CPU and
I/O pressure at launch. Retain raw traces. This measures the checkpoint
layers and does not time choosing the parent, staging, scheduling or
recovery after application loss. These are repeated timings of one fit.

## Results on 30 December 2026

**Tuldok took 1.8% longer than PyTorch to make new progress.** The
earlier 10.7% slowdown did not repeat. No 10% win either. Measured
Tuldok launches took 1.588–2.134 seconds. Cutting its median restore
time of 3.98 ms to zero would save about a quarter of one percent
at the median launch time. The next comparison should include finding
the right checkpoint and preserving work before a stop. State loading
alone offers little room to improve this CPU workload.

Each cell below gives elapsed / process CPU milliseconds, using six
launches per engine after the warmup. The phase medians need not add
to the median total. The final row is the median per-launch share for
the PyTorch import, trainer import and fit construction together.

| Phase | PyTorch | Accelerate | Tuldok |
| --- | ---: | ---: | ---: |
| Launch through worker imports | 58.07 / 57.78 | 59.12 / 58.83 | 57.85 / 57.53 |
| Import torch | 772.16 / 771.11 | 771.83 / 771.37 | 774.34 / 773.94 |
| Import trainer | 4.38 / 4.38 | 3.69 / 3.69 | 4.08 / 4.08 |
| Read settings and construct fit | 732.24 / 730.69 | 730.09 / 729.04 | 734.79 / 732.93 |
| Prepare engine, receipt and seeds | 0.36 / 0.36 | 43.02 / 42.89 | 15.55 / 15.55 |
| Restore | 3.28 / 3.28 | 5.08 / 5.07 | 3.98 / 3.98 |
| Repeat 601 | 17.49 / 17.49 | 18.76 / 18.76 | 16.30 / 16.30 |
| Catch up at 602 | 10.26 / 10.26 | 11.00 / 11.00 | 9.40 / 9.40 |
| Advance to 603 | 9.21 / 9.21 | 9.85 / 9.85 | 9.33 / 9.33 |
| Total through 603 | 1600.55 / 1597.02 | 1648.30 / 1645.62 | 1628.99 / 1626.54 |
| Imports and setup | 94.06% / 94.13% | 91.22% / 91.23% | 93.32% / 93.32% |

Imports and construction dominated on both clocks across all three
engines. This explains where the time went. It does not establish
why the gap changed between studies. Within rounds the median Tuldok
difference was +28.32 / +27.44 ms against PyTorch and −19.31 / −19.08 ms
against Accelerate. Host CPU pressure at measured launches ranged
from 16.81% to 40.02% over the preceding ten seconds. I/O pressure
ranged from 3.55% to 4.60%. Neither measure isolates this process.

At e68a7e90 on an Intel Core Ultra 9 275HX, all 21 resumes including
warmups matched every update from 601 through 1200, the final state
and the B33 trace digests. All rejected the damaged copy. The private
plume-restart-2026-12-30 archive retains the data, three saves, raw
traces and a separate check of every comparison. The public checks
below passed all 20 tests, including changes to phase clocks, order,
coverage and the warmup digest.

## Repeat

From the repository root, use Python 3.12.3, torch 2.14.0+cpu, NumPy
2.3.5, SafeTensors 0.8.0 and Accelerate 1.16.0. Set SOURCE to a
verified private copy of the B33 plume-world directory, including the
trainer and helpers. Set DEST to a new private directory outside the
checkout and inputs. Only load trusted training code and checkpoints.
Accelerate state can contain pickled objects.

```sh
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
mkdir -m 700 "$DEST"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  python "$plan/b67_save.py" "$SOURCE" "$DEST/checkpoints"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4 \
  python "$plan/b67_replay.py" "$SOURCE" "$DEST/checkpoints" "$DEST/replay"
python -m scripts.plume_restart_times "$DEST/replay/trials.jsonl"
```

To check the [published timings](b67-times.jsonl) without any model
files or training packages, run the following from the same checkout.

```sh
python -m scripts.plume_restart_times
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_plume_restart_times \
  test_tuldok_restarts test_decoder_staged_recovery test_decoder_restore_overlap
```
