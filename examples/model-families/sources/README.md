# Why does the steering clock help only some policies?

A countdown helped eight of sixteen policy pairs in the earlier
experiment. A single seed controlled the initial weights, where
training episodes started and which actions the policy sampled.
We separated those settings, then trained with every combination
of four levels per setting. Every cell compares a countdown with
a constant zero in the same input. All 128 policies trained from
scratch.

**Changing any one of the three settings could reverse the winner.**
For example, start with level 101 for all three. The clock saved
0.01947 in mean cost on the final ten decisions. Change only the
initialization to 111 and the clock costs an extra 0.00449.
Changing only the starting-state stream to 116 instead costs an
extra 0.02381. Changing only action sampling to 116 costs an extra
0.00624. These are comparisons against the paired control in each cell.

| Only setting changed | Late winner reversed | Whole-episode winner reversed |
| --- | ---: | ---: |
| Initial weights | 38 of 96 | 38 of 96 |
| Training starts | 52 of 96 | 52 of 96 |
| Action sampling | 54 of 96 | 46 of 96 |

Each row holds two settings fixed in 16 ways and compares all six
pairs of levels for the third setting. The same fits occur in several
comparisons. The counts describe this grid.

| Mean cost on 512 common starts | Constant | Clock | Clock wins |
| --- | ---: | ---: | ---: |
| Final ten actions after a fixed handover | 0.029254 | 0.025768 | 34 of 64 |
| All twenty actions | 1.151242 | 1.154490 | 28 of 64 |

The clock lowered average late cost by about 12%. The small increase
in whole-episode cost leaves no evidence here for adopting it as a
general improvement. A useful next test would inspect the same
physical states with several amounts of time remaining and compare
the actions to the finite-horizon optimum.

## How to read the variation

The three individual settings accounted for 5.2%, 3.8% and 5.4%
of the variation in the clock's late cost difference. Combinations
accounted for 85.5%. That number looks large until we account for
the design. Of 63 independent contrasts in this grid, 54 describe
combinations. Randomly rearranging the same gaps gives an expected
85.7% for those terms. The experiment shows sensitivity to each
setting and leaves the mechanism behind the different decisions open.

## Reproduce on CPU

Use the [pilot setup](../README.md) with `prepare.py --pilot`, a
private Git study, CPU PyTorch and the CPU environment connected.
Run from the Tuldok checkout with `root` pointing to the study.
Use a new export directory. Review the 128 recipes and 128 evaluations
before accepting the build.

```bash
d=examples/model-families/sources
copy="$base/source-products"
python "$d/add.py" "$root"
git -C "$root" add code/sources.py code/source_eval.py project/benchmarks/sources.json 'project/recipes/grid-*.json'
git -C "$root" commit -m 'Cross three sources of training variation'
tu plan "$root/project" benchmarks/sources --save-review "$base/sources-review.json"
tu build "$root/project" --review "$base/sources-review.json" --recipe-jobs 3 --evaluation-jobs 3
tu products "$root/project" --save-to "$copy" --with-lineage
python "$d/verify.py" "$copy" > "$base/sources-results.json"
```

The verification script recomputes greedy actions, scores and
variation shares. Its output includes all run IDs and all twelve
omissions. The [protocol and checks](../../../docs/plans/single-computer-ai-research/f5-steering-sources.md)
describe the comparison against prior training and the clean replay.
