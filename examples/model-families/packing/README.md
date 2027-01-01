# Can we keep four-step steering decisions with less computation?

**Yes. Predict only the starts facing a new decision, then batch both
possible futures together.** The same four-step policy took about 29%
less time. On all 24 fitted controllers, the ten commands, first offer,
first veto and final costs remained identical on every tested start.
Four steps still took 41–42% longer than two when both used batching.

A point mass has ten commands to brake near a target. At the first
extra opportunity to coast, the controller can either spend its one
veto or preserve it for later. The original simulator predicted two
possible futures for a whole batch if anyone faced that choice.
Only the starts facing the choice use those predictions.

## What changed

Each forecast step needs a proposed action on each path and a decision
on the remaining veto on one path. Each of those queries also evaluates
the opposite state to enforce reflection symmetry. We first restricted
the six queries to eligible rows. Then we stacked their inputs into a
single call. Ordinary decisions stayed unchanged. The 512 original
starts in each panel were timed separately from reflection checks.

| Method | Calls | Network input rows | First run ms | Reversed order ms |
| --- | ---: | ---: | ---: | ---: |
| Two steps, whole panel | 7,032 | 3,600,384 | 7.82 | 5.92 |
| Four steps, whole panel | 12,924 | 6,617,088 | 13.47 | 10.33 |
| Four steps, eligible rows | 12,924 | 2,493,096 | 10.93 | 7.80 |
| Two steps, eligible rows batched | 4,372 | 2,143,824 | 6.52 | 4.82 |
| Four steps, eligible rows batched | 5,354 | 2,493,096 | 9.35 | 6.95 |

Counts include all ten ordinary decisions across 96 panels of starts
paired with fits. Time is median elapsed milliseconds per ten-command
panel, first across 20 observations per fit and then across 24 fits.

The paired ratios show which change helped. With four steps,
selecting rows alone cut elapsed time by 22.4% in both runs. Combining
the six calls cut a further 9.4% and 9.0% at the same input row count.
The combined improvement was 29.0% and 29.3%. All 24 fits improved in
each comparison. These percentages use paired timings on the same
fit, panel and round, so they can differ from ratios of table entries.

## Is four worth the extra time?

Four steps saved 219.45 millionths of ten-command cost per start over
two on average. All 24 fits improved. That is the previously observed
benefit on these networks and starts. It remains available at lower
computational cost, but exceeds our 10% time premium even against
the original two-step method. For a tight latency budget, use the
batched two-step rule. If the extra savings matter more, the batched
four-step rule gave the same quality as the original four-step rule.

Repeated measurements confirm the direction of the comparison under
a different execution order. They share one CPU and the same 24 fits.
A single vehicle, another network size or a GPU may behave differently.
Changing batch shapes can also change floating point decisions near
a tie. Validate the actual commands before adopting the change elsewhere.

## Reproduce on CPU

For the offline timing analysis, run this from the Tuldok checkout
with Python 3.12 and assertions enabled.

```sh
python -S examples/model-families/packing/compare.py docs/plans/single-computer-ai-research/f21-times.json
```

The [protocol and results](../../../docs/plans/single-computer-ai-research/f21-steering-packing.md)
describe the acceptance thresholds and replay. To repeat inference,
use the CPU model family environment and the two trusted
[Steering depth exports](https://github.com/MrScripty/Tuldok/pull/719),
each containing 24 evaluations and their input models. Use the
separately retained SHA-256 pins for the respective products.json
inventories. On the reference Linux workstation run under the
protocol's memory and time limits.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH=. PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/packing
run_packing() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 6 timeout -k 5s 600s python "$d/measure.py" "$@"
}
run_packing "$scores" "$pin" forward > study.json
run_packing "$scores2" "$pin2" reverse > replay.json
python "$d/compare.py" study.json replay.json
```

The measurement script checks the two policies against saved commands
on every start. The comparison script checks the paired reports, work
counts and timing order. Replaying the timing files alone cannot
verify the contents of the model exports.
