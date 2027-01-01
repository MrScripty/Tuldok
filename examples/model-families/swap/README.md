# Which controller benefits from skipping thrust?

**The choice of when to skip carried the advantage.** Both controllers
saved cost on the countdown controller's histories. Neither saved cost
on average on the constant controller's histories. The countdown
controller itself had no consistent advantage in responding after a skip.

The [previous study](https://github.com/MrScripty/Tuldok/pull/673)
found that immediate feedback mattered. We wanted to know whether
countdown training made the controller unusually good at recovering
from an omission or put it in situations where skipping was helpful.

## Swap the controller after the decision

We replayed each original episode up to its first omission. From
exactly the same state, we either delivered the proposed thrust or
skipped it. Starting at the next step, one controller steered both
paths. Then we repeated the comparison with the other controller.
Each saw zero on the clock. On starts without an omission we kept
the original path in both branches.

Each entry below is the **cost saved** by skipping one thrust.
Positive is useful. Each cell averages the same 32 pairs of training
seeds and 512 mirrored pairs of starts.

| Controller choosing the omission | Constant responder | Countdown responder |
| --- | ---: | ---: |
| Constant | −0.00002374 | −0.00000526 |
| Countdown | +0.00168000 | +0.00130478 |

Read across the second row. After the countdown controller picked
the occasion, the constant responder saved more on average. Its
mean cost fell from 0.022577 to 0.020897. For the countdown responder
it fell from 0.023975 to 0.022670. The advantage varied across
seeds. The constant responder saved more on 11 pairs, less on 10
and the same on 11. Removing any single pair kept its mean saving
larger. Small and large effects count equally in the sign totals.

Read down either column. Changing who supplied the history changed
the sign of the average benefit. Countdown histories included 7,949
omissions among 16,384 starts, compared with 2,189 for constant.
Frequency alone cannot reverse the sign. Even among affected starts,
the constant responder saved 0.003463 on countdown histories and
lost 0.000178 on constant histories. These histories can differ in
the command, time remaining and state reached. This experiment
cannot tell which of those differences mattered most.

The [protocol and decomposition](../../../docs/plans/single-computer-ai-research/f11-steering-swap.md)
give the two possible orders for changing controller roles. This is
a diagnosis on previously examined policies and starts. There is
no claim about which policy will win after retraining.

## Reproduce on CPU

Use a clean checkout of the completed feedback study with its fits
and a trusted export of its evaluations and inputs. Set `root` to
the checkout, `parent` to that export and `base` to an empty output
directory. Use the Tuldok checkout and the model family CPU environment.

```sh
d=examples/model-families/swap
git -C "$root" switch -c study/steering-swap
PYTHONPATH=. python "$d/add.py" "$root" "$parent"
git -C "$root" add code/scenarios.json code/swap_eval.py project/benchmarks/swap.json
git -C "$root" commit -m 'Cross original steering histories with both feedback policies'
tu plan "$root/project" benchmarks/swap --save-review "$base/review.json"
```

Check for exactly 64 evaluations, all fits reused and no GPU steps.

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2
tu products "$root/project" --save-to "$base/outputs" --with-lineage
tu compare-saved-seeds "$root/project" "$base/outputs" swap \
  --metrics clock_deliver clock_omit constant_deliver constant_omit \
  --arms signal constant clock --limit 1 --verify-inputs
PYTHONPATH=. python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
```

The command compares responders on each cost separately. The verifier
computes the paired savings and their decomposition. It needs the
sibling `coasting/verify.py` and the full export, including feedback.
Repeat with the separately rebuilt parent. Check both reports with
`PYTHONPATH=. python "$d/verify.py" --repeat "$base/report.json" "$rebuild/report.json"`.
