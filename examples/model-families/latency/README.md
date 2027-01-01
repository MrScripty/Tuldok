# Do fewer steering forecasts actually save time?

**A little.** On this CPU, extending the closest quarter of decisions
saved 7.6% and 7.0% of elapsed time against extending every decision.
The target was 10%. The policy avoided 76% of the extra network rows
but only 21% of the extra calls. A call still requires gathering states,
simulating the two possible next commands and updating the controller.

We replayed ten-command steering episodes with 24 already trained
controllers. They can skip thrust once. The short rule looks ahead
two commands at the first extra opportunity to coast. Deep looks
ahead up to four. Close extends only the quarter with the smallest
absolute difference in two-step cost, rounded down separately at
each tick. Rank sorts the same gaps but discards its choices.

| Policy | Network calls | Input rows | Mean cost saved per start × 1,000,000 | First pass ms | Reversed order ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short | 4,392 | 2,139,534 | 0 | 3.91 | 3.37 |
| Rank only | 4,392 | 2,139,534 | 0 | 4.03 | 3.47 |
| Close | 5,202 | 2,222,340 | 99.29 | 5.51 | 4.36 |
| Deep | 5,416 | 2,480,574 | 201.43 | 5.84 | 5.13 |

Counts cover one replay of the 96 fit and panel combinations. Times
are per panel of 512 starts, first taking the median per fit and then
across fits. We computed speedups from paired timings before taking
medians. Dividing the separate time columns gives a different statistic.
The first pass included long elapsed times up to 62 ms. We kept them.

## What consumed the time?

Ranking and discarding the choices cost 1.8–2.4% over short. Following
through with the selected forecasts added 27% over rank. Across all
timed panels, close consumed 74–78% of the additional elapsed time
of deep and delivered 49.29% of its mean gain. For a stream of panels,
choosing deep for 49.29% of panels at random and short otherwise would
match that gain in expectation on this sample. Close took 9.3–11.1%
longer than the estimated average for this mixture. We have no timing
for a live dispatcher and no guarantee for a particular panel.

## A follow-up prompted by the timing differences

Five controllers avoided no calls. Removing thousands of their input
rows barely helped. Controller 305 avoided 14 calls while saving just
252 rows and ran about 15% faster. We tried skipping forecasts only
when fewer than four starts needed them at the same tick. This removes
the same calls as close but extends everyone in each remaining batch.

That rule kept 99.28% of the extra rows and 99.41% of the mean gain
of deep. It saved 6.3% and 6.0% of elapsed time compared with deep.
It took only 1.8% and 1.1% longer than close. It improved cost over
close on 20 of 24 fits. Against deep it improved two, tied 14 and lost
eight. This supports a cost of processing small batches on this
24-hidden-unit network. The comparison also changes selection and
simulation work. It cannot separate the cost of a neural call alone.

All of these results use the same validation panels. The batch rule
was chosen after seeing the timings. Repeat on new starts before
adopting it. A larger model or a different device may change the tradeoff.

## Recompute from the retained times

From the Tuldok checkout with Python 3.12, run

```bash
d=examples/model-families/latency
p=docs/plans/single-computer-ai-research
python3 -S "$d/compare.py" "$p/f23-times.json"
python3 -S "$d/compare.py" "$p/f23-times.json" "$p/f23-groups.json"
```

The [protocol](../../../docs/plans/single-computer-ai-research/f23-steering-latency.md)
distinguishes the original comparison from the follow-up. Each pair
contains a forward and reverse session. Times are wall and thread
nanoseconds. Keep JSON key order when copying a timed round. The order
records the schedule. Both reports can be calculated without PyTorch,
a database or access to any private project.

## Repeat the timings

Use the [Steering margin](https://github.com/MrScripty/Tuldok/pull/725)
project at a5594a87 and two verified evaluation exports from that study.
The Steering latency bundle at f6c1a0cb contains the same project code.
Only run trusted code. Use the model family CPU environment with the
checkout and the trusted project's code on the Python path. Set root to
the project repository and study and replay to the two inventory
directories. Use separately retained inventory digests for pin and pin2.

```bash
export PYTHONPATH="$PWD:$root/code" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/latency
taskset -c 6 python "$d/measure.py" "$study" "$pin" forward > forward.json
taskset -c 6 python "$d/measure.py" "$replay" "$pin2" reverse > reverse.json
python -S "$d/compare.py" forward.json reverse.json
```

Repeat with `--groups` after the order and fresh file names for the
follow-up. To compare all four reports, assemble each pair in order
as a JSON array, for example with `jq -s . forward.json reverse.json`.
Pass the two array files to compare.py in primary then follow-up order.
The recorded runs used logical CPU 6. Choose an available core for a
new timing session. Retain new times separately from this study.
