# G52 · Time to the last logged step

## Protocol

G51 exposed a large difference between pilot and observed duration.
Can a reader of a growing metrics file see that change early? Show a
rate over the most recent 24 logged intervals, one save period on G51.
Require at least four intervals. Divide elapsed time by the change in
step, including any stalls between observations. Use an explicit absolute
final step for a projection. Never extrapolate to process exit or infer
a target from a recipe. Keep the original pilot budget separate.

Replay G51 retrospectively on CPU. At steps 24, 48 and 72 of the long
fit compare projected seconds remaining with the observed seconds
through step 96. Compare against the same calculation using all available
intervals and the median of three pilots, using their steps 1 to 48.
The model and step spacing were already known. Do not tune the window
after comparing results. Report signed relative errors and whether
the first projection beats the pilot rate by ten percentage points.

Then build a new quick byte decoder with 768 total steps and saves
every 24 steps on CPU. Poll the growing log during training. Save the
first reading at or beyond each quarter before the next quarter starts.
Require three live forecasts, a correct final count and no remaining
time on completion. Check absolute relative error within 15% for each
reading against the last metric. Report failures as well as successes.
This shorter model tests the interface and a different workload.
It cannot validate general accuracy, GPU forecasts or a wall time limit.

Exercise incomplete records, damaged logs, resumed steps, changing
rates, irregular logging, missing targets and stopped runs. Check the
workspace while a run grows, including its existing in-place updates.

## First results and follow-up protocol

The original [protocol](https://github.com/MrScripty/Tuldok/commit/7ef6febf)
preceded the measurements. [Reader and workspace](https://github.com/MrScripty/Tuldok/commit/2bb84908)
used the last 24 intervals. G51 logs predate the target field. Replay
added only the known target to scratch metadata and supplied timestamps
through the stated step. The table gives seconds from each reading to
the final metric. Errors are relative to the actual remaining duration.

| G51 step | Actual | Recent | From first reading | Median pilot rate |
| ---: | ---: | ---: | ---: | ---: |
| 24 | 150.77 | 151.48 (+0.47%) | 151.48 (+0.47%) | 210.00 (+39.29%) |
| 48 | 108.36 | 84.82 (−21.72%) | 92.73 (−14.42%) | 140.00 (+29.20%) |
| 72 | 59.11 | 49.24 (−16.69%) | 47.34 (−19.92%) | 70.00 (+18.42%) |

The first reading cleared the ten point improvement. The later slowdown
made both live estimates optimistic. The pilot column holds the rate
fixed at 2.917 seconds per step and uses the known remaining count.
The original whole-job estimates in G51 have a different endpoint.

| Fresh CPU step | Actual | Recent | From first reading |
| ---: | ---: | ---: | ---: |
| 192 | 20.79 | 16.77 (−19.35%) | 17.21 (−17.20%) |
| 384 | 14.08 | 12.60 (−10.56%) | 12.45 (−11.60%) |
| 576 | 6.64 | 5.58 (−16.04%) | 6.63 (−0.16%) |

**Only one of three recent estimates met the 15% threshold.** A separate
inspect client captured all three as the managed decoder trained. The
full-history column was calculated afterwards. The fresh trainer logged
step 768 at 26.539 seconds. Projection stopped at that step, even before
process exit. Neither comparison identifies the cause of rate changes.

### Second fit, declared before launch

Expose both estimates when the windows differ. Neither provides a bound.
Check both readings on another fresh copy of the same 768-step recipe
and use the same thresholds, without changing the window or selecting a
winner. Require an identical final model by tensor content, exact traces,
both estimates captured during training and independent reconstruction
from the step clocks. Recheck the browser when the windows diverge.

### Results from the second fit

Both forecasts met the threshold at all three readings on this fit.
The first fit still fails the original test. A researcher can use the
difference between windows to check for shifts in rate. Agreement
between windows gives no guarantee of future speed.

| Second CPU step | Actual | Recent | From first reading |
| ---: | ---: | ---: | ---: |
| 192 | 19.40 | 17.89 (−7.76%) | 18.47 (−4.80%) |
| 384 | 12.71 | 11.91 (−6.27%) | 12.85 (+1.15%) |
| 576 | 6.37 | 6.44 (+1.09%) | 6.40 (+0.36%) |

The fits used the same committed project at `5ff0f3f9`, one CPU math
thread, CUDA hidden and 6 GiB per job. Other work ran on the host.
The 370,176-parameter BF16 model used seed 17 and 256 tokens per
step. Both fits produced byte-identical training traces, final weights
and step 744 state. Their receipts identify different runs. Each
recorded 31 saves. Time measured in compute fell from 24.822 to
23.833 seconds while time saving changed from 1.392 to 1.388 seconds.
Compute accounts for most of the change in logged duration from
26.539 to 25.572 seconds. These observations cannot identify the
underlying cause or establish GPU forecasting accuracy.

## Reproduce the comparison

Run `python docs/plans/single-computer-ai-research/g52_check.py`
with assertions enabled. The [readings](g52-readings.json) contain
the first and last metric clocks, the start of each recent window and
the forecasts recorded at its end. The last two fits used separate
databases. The client polled the existing `training` operation with
inspect access every 80 ms plus request time to sample these short
fits. The workspace keeps its ordinary refresh period.

To repeat on new work, prepare the [quick decoder](../../../examples/byte-decoder/README.md)
with `steps` set to 766 and `save_every` to 24 in the recipe before
committing. Two warmup updates bring the target to 768. Build
`recipes/decoder` in fresh storage. Capture `last_step`, `last_time`
and `pace` at each quarter. Subtract each reading's `last_time` from
that of the last step to obtain the observed remaining time.

The local archive `training-pace-2027-01-01` retains both projects,
the Git bundle, products, database dumps, observer and replay scripts.
Both databases restored separately and returned the completed runs.
Replaying the original logs up to each of the nine readings matched
all captured projections. Only the historical G51 replay needed a
target supplied in scratch metadata.

## Restart check on the image generator

The CPU character-flow recovery exercise produced a failed run with
metrics through step 10, a checkpoint at 8 and a child with metrics
9 through 16. Replay of that child's first five lines used only steps
9–13 to project the final three steps. It gave 10.423 ms remaining.
This is a check of the clock and the absolute target. The run was too
short to use for an interactive accuracy claim. The projection cleared
at step 16 and the failed parent gave none. The workspace uses its
millisecond and microsecond formatter for short projections so a small
positive duration no longer rounds to zero seconds.

## Full decoder continuation protocol

The G52 decoder now passes an absolute target to the logger. This
edits the trainer source, which participates in the checkpoint key.
Test 20e99204 on CPU with one math thread, CUDA hidden, 5 GiB per
training job and no swap. Run the [R39 stop during a save](r39-stop-during-save.md)
at step 24. Require restoration of that step, no gap and exact agreement
with 48 direct PyTorch updates on data, training trace, weights,
validation and case ranking. Both resumed and uninterrupted runs must
use the new trainer. This does not test migration of earlier states.

An exploratory read of a combined G50 and G52 run showed a projection
starting from the first child step. Check the G52 branch separately
through the service. Poll with inspect access every 0.5 s plus request
time. Take the first reading at or after each of steps 30, 36 and 42
before the next boundary. Require a cancelled parent with no remaining
time, a child whose estimates use only intervals starting at step 25,
an absolute target of 48 and no time left on completion. Compare each
estimate with the actual remaining time to step 48 on the child clock.
Retain the 15% error threshold for all three readings and report misses.
This is one interrupted run under shared CPU load.

Separately repeat the eight 50,563,072-parameter CPU comparisons with
and without activation recomputation. Require exact L4 scientific
outputs, including the prediction traces, and matching checkpoints
within each mode across direct and managed runs. The trainer key
must change relative to L4 in both modes. These are correctness
checks only.

### Full decoder result

**The last forecast missed the 15% target.** The service read 23
intervals from the resumed attempt by the end. It used the absolute
step target and cleared the remaining time on both terminal attempts.
The projected time at step 42 was short by 3.645 seconds.

| Child step | Measured to step 48, s | Estimated, s | Relative error |
| ---: | ---: | ---: | ---: |
| 30 | 44.379 | 42.827 | −3.50% |
| 36 | 31.104 | 27.460 | −11.71% |
| 42 | 17.375 | 13.730 | −20.98% |

At step 42 the average interval since step 25 was 2.288 s. The final
six averaged 2.896 s. All 23 intervals fit inside the recent window,
so the longer average would supply no new information. The earlier
exploratory run erred in the opposite direction. A single observed
rate is a poor basis for a hard deadline when the rate changes. The
readings cannot establish the cause of either change.

[The saved continuation](g52-continuation.json) records a request
during the 606,915,037-byte step 24 write. The process exited 2.396 s
after the request. From launching the approved continuation to observing
the first new trace line took 8.779 s. The child started at step 25.
The concatenated traces, data, final weights, validation and case
ordering matched uninterrupted direct PyTorch. No logged step was lost.

The follow-up [protocol](https://github.com/MrScripty/Tuldok/commit/cbe4242e)
preceded the separate run. Use the R39 command with core 12 for this
check. Read the child's logged times at the stated boundaries with the
training operation. Run the existing G52 check above to recalculate
the table from the saved readings. Local evidence in
`paired-clocks-2027-01-01/stoppace` includes the project, checkpoint,
uninterrupted control and backup. The sibling files `observepace.py`
and `observedpace.jsonl` contain the client and its readings.

## Reference decoder qualification

The trainer and bundled logger changed relative to L4. The source
key changed both checkpoint digests as expected. Within each mode,
both managed and both direct runs reproduced the same state. The
standard checkpoint also matched the stop and resume control above.
The linked evidence uses 20e99204.

[Eight CPU runs](g52-decoder.json) on the [generated sources](g52-sources.json)
used 50,563,072 parameters, 48 updates and a save at step 24.
Both standard training and activation recomputation preserved
the data, update trace, final weights, 32 validation observations,
case order, prediction trace and saved activation storage relative
to L4. Peak trainer RSS reached 1,230,388 KiB. Host pressure flags
appeared in 7 of eight runs. These timings do not measure
competitive throughput or GPU performance.

Use the B1 CPU package versions, a fresh disposable database and a
new destination outside Git. From the repository root run

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 4 python scripts/benchmark_decoder_recompute.py "$DEST" --core 4 --verify-only
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_decoder_benchmark
```

### Combined logging checks

The [combined source inventory](g50-g52-sources.json) includes the
[overhead timer](g50-overhead-times.md) and the absolute step target.
All [eight further CPU fits](g50-g52-decoder.json) matched both G52
checkpoint digests in their respective modes. Repeat the command
above with core 6 in both places. Peak trainer RSS reached 1,235,440
KiB. All eight runs recorded host pressure.

A separate stop during the step 24 write also produced the G52
standard checkpoint and continued without a logged gap. In both
restart studies the continued and uninterrupted predictions matched
L4 byte for byte. Restoring each backup into a fresh database and
product home recovered all four runs, including the cancelled parent,
and all 19 output files with matching hashes. Neither plan scheduled
a build. In the local Map search for **Time left after restart** and
open **Compared studies**. The two independently generated projects
both link to the earlier R39 experiment.
