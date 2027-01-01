# Does the veto transfer to another steering policy?

**Yes on this panel, especially on the constant controller's paths.**
After fixing the vehicle's path, proposed thrust and who would take
over, we changed which policy could veto one thrust. On average the
countdown policy picked more useful occasions to skip. The biggest
difference came from which starts saw a skip at all.

## What did we change?

The [previous experiment](https://github.com/MrScripty/Tuldok/pull/677)
found that the benefit followed the controller supplying the history
and the decision. Those two roles can be separated.

* A controller trained with a constant reading or a countdown proposes
  each command with its clock set to zero.
* On that same state, either network sees a fixed late reading. The
  first time it chooses to coast on a proposed thrust, we compare
  delivering and omitting that thrust.
* From the next step the same responder drives both vehicles. A run
  without a veto contributes zero saving. The two mirrored starts
  count as one case.

For each history and responder below, positive means the countdown
veto saved more cost than the constant veto. Each average gives equal
weight to 32 pairs of training seeds. Each seed uses 512 starts.

| Original history | Responder | Extra saving | Pairs better / worse / tied |
| --- | --- | ---: | ---: |
| Constant | Constant | +0.001105 | 17 / 7 / 8 |
| Constant | Countdown | +0.001481 | 18 / 6 / 8 |
| Countdown | Constant | +0.000099 | 13 / 12 / 7 |
| Countdown | Countdown | +0.000222 | 14 / 11 / 7 |

All four means met the [declared transfer criterion](../../../docs/plans/single-computer-ai-research/f12-steering-veto.md).
The third changed sign when one seed pair was left out. The policies
and starting states have been studied before. These numbers describe
this panel and cannot predict the result of new training.

## Why did the mean change?

On constant histories, the countdown veto alone skipped a thrust on
5,948 of 16,384 seed and start combinations. With the constant responder,
these additional skips contributed +0.001012 to the +0.001105 difference.
Only 290 combinations had two different skip times. These timing
differences contributed +0.000017 in total.

On countdown histories, the constant veto also found useful opportunities
that its counterpart missed. With the constant responder, starts unique
to each rule contributed +0.000667 and −0.000521 respectively. Differences
in timing cost another 0.000047. That left little net advantage.

These are contributions to a fixed overall average. They do not tell us
whether a random rule skipping just as often would perform equally well.
A next test could hold the number of skips fixed and randomize which
eligible starts receive them.

## Reproduce from the retained study

Use the trusted **Steering swap** project at `2b35b2ba` with its saved
fits and complete export. The setup command imports the project's
Python simulator. Use the CPU-only model family environment, run from
the Tuldok checkout and set `root` to a clean recovered checkout,
`parent` to the swap outputs and `base` to an empty directory.

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=examples/model-families/veto
git -C "$root" switch -c study/steering-veto
python "$d/add.py" "$root" "$parent"
git -C "$root" add code/veto_eval.py code/vetoes.json project/benchmarks/veto.json
git -C "$root" commit -m 'Test both late vetoes on the same steering histories'
tu plan "$root/project" benchmarks/veto --save-review "$base/review.json"
```

Check for 64 evaluations, every fit reused and zero GPU work.

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

The verifier reads all eight metrics in one pinned comparison. It
requests exactly 262,144 readings (64 evaluations × 512 cases × 8
outcomes), checks each fit and replays both branches of every
decision. The [earlier two-call check](../../../docs/plans/single-computer-ai-research/b91-joint-outcomes.md)
gave the same four descriptive changes. The joint report also uses
one primary outcome for all case overlap counts.
For the retained **Steering veto** copy, clone the bundle and use the
last command directly with its full outputs. The scores subset alone
omits the previous evaluations. To compare the two independent copies
run `python "$d/verify.py" --repeat first.json second.json` with the
two verified reports. Copying one study twice will fail the run ID check.
