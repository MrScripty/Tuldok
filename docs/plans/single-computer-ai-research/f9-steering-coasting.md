# F9 · Does coasting cause the late reading advantage?

## Protocol before evaluation

In the [first disagreement analysis](https://github.com/MrScripty/Tuldok/pull/664)
the saving concentrated on starts where the policy with a fixed late
reading coasted first. That grouping selects on the outcome and
includes all later decisions. Here we change the controller itself.

Reuse the [reflection study](https://github.com/MrScripty/Tuldok/pull/662)
at 23b26488, keeping all 64 fits and their simulator fixed. Use a
fresh CPU start panel with seed 717194, 512 handovers plus their
mirrors. Average the two costs in each pair. Keep the original
ten-step handover and ten-step closed loop. At every visited state
compute the reflected logits for both readings (zero and −10/19).
Separate the decision to coast from the direction with the higher
thrust score. Resolve ties as in the reflection study.

| Rule | When to coast | Which direction to thrust |
| --- | --- | --- |
| zero | Zero | Zero |
| late | Late | Late |
| gate | Late | Zero |
| direction | Zero | Late |
| veto | Either would coast | Zero |
| once | Zero, plus the first time only that late suppresses zero's thrust | Zero |

Recompute both policies at the current state even after their paths
diverge. The once rule returns to the zero policy on its own new
trajectory. Count all starts, including those without a change.

Compare cost saved by the clock-trained policy minus cost saved by
the constant-trained policy. Use paired training seeds 201–232 as
the 32 units conditional on this panel. Test in fixed order, stopping
at the first failure. Require a positive mean, more positive than
negative differences and a two-sided exact sign p below 0.05 among
non-ties. The null gives equal probability to either sign per
independent non-tied seed pair. The test addresses direction only.

1. Replace the zero gate with the late gate (zero to gate).
2. Prefer the late gate alone to the late direction alone (direction to gate).
3. Suppress thrust without adding it (zero to veto).
4. Suppress it at most once (zero to once).

Other contrasts are descriptive. Include raw means to distinguish
an improvement from harm to the control. These are interventions
on existing policies with known previous behavior. They cannot
establish effects on fresh training seeds, a training mechanism
or a general advantage for countdowns.

Restore the original and rebuilt projects separately. Use two workers
with one CPU math thread each, 4 GiB, no swap and CUDA hidden. Require
64 evaluations per copy, no training or pending builds, verified
backups, correct original fit IDs and exact reproduction of F8 zero
and late reflected actions on its old panel. Reconstruct all new
commands independently from saved weights. Check per-case costs
within 1e-5, paired seed changes within 1e-12, and exact agreement
of commands and scores across copies. Keep the new Git child in
the native Map and retain the project, evaluator and evidence.

## Results and verification on December 31

Protocol bfadf25d preceded the evaluations. Tuldok 50f79054 with
the protocol added built model-families revision 80617f15 from
23b26488. The [example and commands](../../../examples/model-families/coasting/)
explain each rule. [Results](f9-results.json) list paired differences
in training seed order 201 through 232.

| Predeclared contrast | Extra cost saved by clock | Positive | Negative | Ties | Two-sided sign p |
| --- | ---: | ---: | ---: | ---: | ---: |
| Zero to gate | +0.005613 | 24 | 5 | 3 | 0.000546 |
| Direction to gate | +0.005704 | 27 | 5 | 0 | 0.000113 |
| Zero to veto | +0.005630 | 21 | 2 | 9 | 0.000066 |
| Zero to once | +0.001339 | 21 | 2 | 9 | 0.000066 |

All four passed in order. The last two have identical sign counts
but different effect sizes. They are correlated interventions.

* Restored two backups in separate private PostgreSQL 16 databases.
  The parent plan required no work. Each new plan reused all 64
  fits and ran 64 evaluations with no outstanding builds afterwards.
  Each verified backup contains 320 products including 256 inherited
  ones.
* Checked 3,932,160 new actions per copy against the saved weights.
  All costs agreed within 1e-5. Both original-panel action arrays
  per policy matched F8. The independent rebuild matched all 64
  model files, all episode array hashes and all 196,608 new scores.
  Eight focused tests passed in the CPU environment.
* The [paired reader](https://github.com/MrScripty/Tuldok/pull/664)
  at f51ad2f2 reproduced all 128 differential savings and all four
  p-values exactly per copy. It used a smaller verified selection
  containing the 64 evaluations and their 64 training runs.
* The desktop library now contains 333 studies. Its new entry links
  to reflection as the Git parent and to timing for the original
  fit runs. All 64 scores led to the correct fit, commit and recipe
  in an isolated browser at 1440 and 390 pixels. Refresh found no
  further changes. This checks navigation only.

The full local evidence is in steering-coasting-2026-12-31 under
Tuldok Research on OrangeCream. The desktop project copy includes
the source bundle, complete export, focused selection and backup.
