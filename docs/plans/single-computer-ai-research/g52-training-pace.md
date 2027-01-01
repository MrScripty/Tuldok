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
