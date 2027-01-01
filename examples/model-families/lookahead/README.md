# Does one more steering prediction prevent costly coasts?

A controller has ten commands to slow a moving point near a target.
It pays for position error, speed and thrust. The original controller
can veto one thrust. A simple extension also vetoes a thrust when
coasting would cost less on the next step. **Lookahead** simulates
one more command before accepting that extra veto. If it declines,
the original veto is still available.

## What happened on the fresh starts?

**The extra prediction helped on these controllers.** Among 32
countdown fits, the one-step rule made ten worse than the original.
Lookahead made three worse. All three were already losing with the
one-step rule. Lookahead also beat rejecting the same share of vetoes
at random on average in each of the four panels.

We kept the same trained controllers and changed the starting states.
Each arm saw 2,048 starts and their reflections. The sign counts below
are over fits. Savings are in millionths of a unit of ten-step cost.
Each row subtracts the second policy's saving from the first.

| Countdown comparison | Mean saving | Better / tied / worse | Range dropping one fit |
| --- | ---: | ---: | ---: |
| Cheap vs intact | 891.8 | 22 / 0 / 10 | 772.0 to 925.7 |
| Lookahead vs intact | 992.5 | 25 / 4 / 3 | 863.4 to 1,026.4 |
| Lookahead vs cheap | 100.7 | 30 / 0 / 2 | 91.4 to 109.3 |
| Lookahead vs matched | 173.5 | 26 / 4 / 2 | 156.2 to 179.5 |

The gains over cheap were 134.4, 108.5, 88.6 and 71.5 by panel.
The corresponding gains over matched were 196.5, 166.6, 179.8 and
151.2. Magnitudes varied by panel. The initial states were drawn
from the same simulator setup. These results do not establish
robustness to different dynamics or newly trained controllers.

The constant-clock control also improved. Lookahead gained 89.9
against cheap and 167.8 against matched. The count below intact fell
from ten to three with no new losses. The remaining losses were fits
202, 207 and 208. Its largest decline against cheap was 190.0 on
fit 219. The full results include all four panels for both arms.

## Why did it help, and when did it fail?

The two-step rule blocked 5,598 of 27,393 possible extra countdown
vetoes. Of the blocked vetoes, 3,219 would have hurt over the full
trip and 2,379 would have helped. The average cost avoided on a bad
veto was 0.00395, compared with 0.00256 forgone on a useful one.
Across all starts and fits, that saved 193.8 millionths and gave up
93.1. Rejecting opportunities at random at the same rate within
each panel and fit did worse. Which thrust was vetoed mattered.

Two fits lost ground against cheap, 202 and 228. Both still beat
intact. The following exploratory check separates savings during
the first two commands from the rest of the trip. Each entry sums
the cost the controller would have saved by accepting the rejected
vetoes. Units here are raw simulator costs across the indicated cases.

| Countdown fit | Blocked | First two commands | Later commands | Full trip |
| --- | ---: | ---: | ---: | ---: |
| All 32 | 5,598 | −7.763 | +1.161 | −6.602 |
| 202 | 276 | −0.435 | +0.526 | +0.092 |
| 228 | 515 | −0.755 | +1.094 | +0.339 |

On fit 228, 335 rejected vetoes would have helped. Later corrections
more than recovered the initial cost. That happened in aggregate both
for thrust toward the target (+0.225) and away (+0.114). The loss
against cheap was 165.6 millionths per start, the largest of the 32.

There was also an opposite failure. Fits 208, 214 and 224 remained
below intact. On 224 the 176 accepted extra vetoes saved 0.293 over
the first two commands but lost 0.411 later. Of 41 accepted vetoes
of thrust toward the target, 39 hurt. The two-command window misses
some later consequences in either direction.

## Cost of the decision

For each training arm the cheap policy used 5,120 batched network
calls across all four panels. Lookahead added 3,234 calls for countdown
fits and 4,260 for constant fits. The implementation predicts both
branches on a full batch whenever at least one new offer needs another
step. Each policy decision also evaluates reflected inputs. That increased
the call count by 63% and 83% respectively. The comparison assumes
known simulator dynamics. It gives no evidence of lower wall time.

See the [protocol](../../../docs/plans/single-computer-ai-research/f18-steering-lookahead.md)
and [per-fit changes](../../../docs/plans/single-computer-ai-research/f18-results.json).

## Reproduce on CPU

Start with a trusted recovery of **Steering online** at 7d9d9d05
including the 64 original fits. Set `root` to the recovered checkout
and `base` to a new empty directory. Use the CPU model family environment
and run these commands from the Tuldok checkout.

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
d=examples/model-families/lookahead
git -C "$root" switch -c study/steering-lookahead
python "$d/add.py" "$root"
git -C "$root" add code/lookahead_eval.py project/benchmarks/lookahead.json
git -C "$root" commit -m 'Test one more steering prediction on four fresh panels'
tu plan "$root/project" benchmarks/lookahead --save-review "$base/review.json"
```

Check that the plan reuses all 64 fits with zero GPU steps. Then run

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
python "$d/feedback.py" "$base/outputs" "$base/report.json" > "$base/feedback.json"
```

The verifier needs the full export to check that the previous study
used the same fits. Compare two independent recoveries with
`python "$d/verify.py" --repeat first.json second.json`. Replaying
the two saved exports checks reproducibility. The number of independent
training seeds stays at 32 per arm.

## Check all four outcomes together

With [per-arm changes](https://github.com/MrScripty/Tuldok/pull/696)
and the [expanded reading limit](https://github.com/MrScripty/Tuldok/pull/704)
available, use the 128-product selection. Set `pin` to the trusted
SHA-256 of its products.json. These options were tested together
on a temporary combined checkout.

```sh
tu select-products "$base/outputs" --benchmark lookahead --with-inputs --save-to "$base/scores"
tu compare-saved-seeds "$root/project" "$base/scores" benchmarks/lookahead \
  --arms signal constant clock --metrics intact cheap lookahead matched \
  --verify-inputs --expect-inventory "$pin" --reading-limit 524288 --limit 1 \
  --paired-change by-arm --pair intact cheap --pair intact lookahead \
  --pair cheap lookahead --pair matched lookahead --json > "$base/by-arm.json"
python "$d/verify.py" --paired "$base/report.json" "$base/by-arm.json"
```

The reading budget covers 64 evaluations × 2,048 starts × four
outcomes. The display limit of one affects only the case ranking.
