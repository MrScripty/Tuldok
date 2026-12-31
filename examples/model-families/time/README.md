# Does a clock improve steering?

A policy has twenty chances to move a point mass toward the origin.
Should the same position and velocity lead to a different action when
only a few steps remain? We gave one policy a countdown and another
a constant zero in the same input. The two policies in each pair
started from identical weights. All 32 learned from scratch.

**The clock helped eight seeds and hurt eight.** A few large gains
lowered the average cost over the last ten decisions by 12.0%. The
two-sided sign test gave p = 1.0 across 16 pairs. The clock failed
our prespecified test for improvement. This result leaves room for
effects in either direction.

| Mean cost on 512 fixed starts | Constant | Clock |
| --- | ---: | ---: |
| Last ten actions from identical handovers | 0.028749 | 0.025294 |
| Same handovers with the third input set to zero | 0.028749 | 0.028774 |
| All twenty actions from the start | 1.151973 | 1.152558 |

Lower is better. In the first two rows, a fixed controller took the
first ten actions. That puts every policy in exactly the same states.
In the last row, each policy took all twenty actions itself. Only six
clock policies beat their paired controls over the whole episode.

Removing the countdown from trained clock policies raised late cost
in 11 of 16 fits. Some policies used the signal profitably. Masking
also changes the inputs they encounter. This result alone cannot
explain why costs vary across training seeds. A useful next test
would vary initialization and sampling seeds separately.

## Run the study

Use the [pilot setup](../README.md) with `prepare.py --pilot`, a
private Git repository, the CPU-only environment connected and
`root` pointing to that repository. Run from the Tuldok checkout.
Choose a new directory for the export. Only run trusted code.

```bash
d=examples/model-families/time
dest="$base/clock-products"
python "$d/add.py" "$root"
git -C "$root" add code/clock_policy.py code/clock_eval.py project/benchmarks/clock.json \
  'project/recipes/clock-s*.json' 'project/recipes/constant-s*.json'
git -C "$root" commit -m 'Test time remaining on 16 paired seeds'
tu plan "$root/project" benchmarks/clock --save-review "$base/clock-review.json"
tu build "$root/project" --review "$base/clock-review.json" --recipe-jobs 2 --evaluation-jobs 2
tu products "$root/project" --save-to "$dest" --with-lineage
python "$d/verify.py" "$root/project" "$dest"
```

The [protocol and checks](../../../docs/plans/single-computer-ai-research/f4-steering-time.md)
link each seed to its run IDs. In the retained Research library, search
for **clock improve steering**. The study branches from the earlier
steering evaluation. Each evaluation links to its own policy.
