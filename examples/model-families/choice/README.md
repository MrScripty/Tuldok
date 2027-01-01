# Can past trips predict which rule suits each controller?

**Yes, for 22 of 24 controllers on fresh validation starts.** These
are the same trained models as in Steering gate. We made a single
choice for each model based on its 2,048 earlier starts. We then
scored 2,048 new starts per model. The choice retained **62.24%**
of the benefit of always looking four commands ahead while using
**24.22%** of its extra network inputs.

## The decision

A vehicle can skip thrust once during a ten-command trip. At the
first opportunity where coasting would save immediate cost, predict
the next command too. If the result is uncertain, it may be worth
looking up to four commands ahead. Two rules disagree about when
to pay for that forecast.

- **Reverse** extends if the second command cancels or reverses the
  immediate saving from coasting.
- **Near** extends if the absolute two-command difference is at most
  0.00075, on either side of zero.
- **Chosen** uses the rule that gave the lower mean trip cost on the
  earlier validation starts, breaking ties toward near. The lookup
  requires the same saved weights. Eight models received reverse.

| Rule | Saving vs two steps, millionths per trip | Additional network inputs | Additional network calls |
| --- | ---: | ---: | ---: |
| Four steps | 194.50 | 340,704 | 1,036 |
| Reverse | 98.04 | 66,984 | 731 |
| Near | 100.15 | 71,196 | 688 |
| Chosen | 121.05 | 82,530 | 719 |

The chosen rule beat both fixed rules overall and on every
single-controller and single-panel omission. Only 9 of 735,471 ways
to give eight models reverse did at least as well, including our own
choice. This is a rank at a fixed number of labels. The chosen mix
spent more input rows than either fixed rule. We have no equal-work
or wall-time win here. The counts describe deployment of each rule,
excluding the research effort to score all alternatives.

## Why did the fixed rules switch places?

Reverse beat near on eight controllers on each set. Controllers 302
and 307 traded places. On the new starts reverse won more trips
on 14 controllers but saved more total cost on only eight. For
controller 321 it won eight more trips and still cost 89.26 millionths
more per trip. A count of wins weights a tiny advantage as heavily
as a large penalty.

| Trip outcome for reverse against near | Earlier | Fresh |
| --- | ---: | ---: |
| Wins | 1,569 | 1,707 |
| Losses | 1,536 | 1,770 |
| Average win | 0.002207 | 0.002104 |
| Average loss | 0.002003 | 0.002088 |
| Mean saving across all 49,152 trips, millionths | +7.85 | −2.11 |

Both frequency and size mattered. With fresh counts and the earlier
average win and loss, reverse would still lead by 4.51 millionths.
With the earlier counts and fresh sizes, it would lead by 1.92.
Only changing both flips the average. These substitutions explain
the arithmetic. They do not identify the training mechanism.

We also replayed both possible trajectories from the same state.
Only decisions on which one rule extended and the other stopped
could separate the two. On fresh starts reverse alone extended
3,592 times, saving 2.4492 total cost relative to two steps. Near
alone extended 3,990 times, saving 2.5528. Reverse gained most at the
third command (+0.6463 over near). Near's advantage at the first
and late commands outweighed it. The fixed-rule lead is sensitive
to the sampled starts. Leaving out the first panel flips it again.

## Repeat

Use a trusted [Steering gate](https://github.com/MrScripty/Tuldok/pull/734)
recovery at e1b4f77d with its CPU environment connected. Set
`root` to the workspace, `gate` to its selected gate scores and
`gate_pin` to the digest saved with that export. The calibration
script checks those scores twice, once through Tuldok's paired
comparison and once from individual readings. From Tuldok run

```bash
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
d=examples/model-families/choice
git -C "$root" switch -c study/steering-choice
python "$d/add.py" "$root" "$gate" "$gate_pin"
git -C "$root" add code/choice_eval.py code/choices.json project/benchmarks/choice.json
git -C "$root" commit -m 'Freeze one rule per controller from earlier starts'
```

Use that same commit in a second recovery. For each copy use an
empty output directory in `base`. Review the plan before building.

```bash
tu plan "$root/project" benchmarks/choice --save-review "$base/review.json"
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu select-products "$base/outputs" --benchmark choice --with-inputs --save-to "$base/scores"
pin=$(sha256sum "$base/scores/products.json" | cut -d' ' -f1)
python "$d/verify.py" "$base/scores" "$pin" "$root/code/choices.json" > "$base/report.json"
python "$d/compare.py" "$root/project" "$base/scores" "$pin" "$base/report.json" > "$base/paired.json"
python "$d/explain.py" "$gate" "$gate_pin" "$base/scores" "$pin"
```

Save both pins. Set `base2` to the second output directory and run

```bash
python "$d/verify.py" --repeat "$base/report.json" "$base2/report.json"
```

See the [protocol](../../../docs/plans/single-computer-ai-research/f26-steering-choice.md)
and [recorded results](../../../docs/plans/single-computer-ai-research/f26-results.json).
