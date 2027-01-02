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
