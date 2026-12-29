# Why does a discarded training head change the JEPA comparison?

**Both parts of the direct model's initialization mattered.** Changing
the starting backbone reduced error by 5.30–8.27 percentage points.
Changing only the training head reduced it by 2.49–5.24 points.
The [planned test](../plans/single-computer-ai-research/w49-initial-head.md)
required a reduction greater than 5.4 points in every switch of a
factor. Neither passed. The backbone missed once, the head all four
times. These are two selected seeds in one plume simulator.

The [previous study](https://github.com/MrScripty/Tuldok/pull/465)
found that switching all initial weights together made a large
difference. This experiment separates two layers of that explanation.

* During training, the direct model uses 16 weights and one bias to
  turn features into density. The training error passes through this
  head to update the backbone.
* After training, we freeze the backbone and set the training head
  aside. We fit new linear readouts on a fixed calibration panel.
  One learns gradient magnitude. The other learns density, then we
  calculate gradient magnitude from neighboring density predictions.

Both routes score **gradient magnitude**. We averaged relative L2
errors over the two futures within each family, then over 64 families.
Only the direct model was retrained. We kept the JEPA forecasts fixed.

## What changed on sharp plumes?

Each row shows the direct model's mean errors in percent. Lower is
better. A flip means JEPA won on learned magnitude and direct won via
density on the same family. Each of the last two columns holds the
JEPA initialization fixed and uses the row's sampling stream.

| Stream | Backbone | Head | Learned | Via density | Flips vs JEPA 227 | Flips vs JEPA 233 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 227 | 227 | 227 | 60.13 | 35.89 | 5 | 15 |
| 227 | 227 | 233 | 59.65 | 30.66 | 23 | 42 |
| 227 | 233 | 227 | 58.92 | 28.14 | 34 | 51 |
| 227 | 233 | 233 | 56.61 | 25.35 | 40 | 41 |
| 233 | 227 | 227 | 59.25 | 34.73 | 2 | 19 |
| 233 | 227 | 233 | 60.31 | 30.21 | 30 | 51 |
| 233 | 233 | 227 | 58.23 | 26.46 | 48 | 58 |
| 233 | 233 | 233 | 58.86 | 23.97 | 53 | 63 |

At stream 227, switching the head from 227 to 233 helped by 5.24
points on backbone 227 and 2.79 on backbone 233. At stream 233
it helped by 4.51 and 2.49. The head benefit shrank by 2.45 and
2.02 points when the backbone changed. The backbone effects at heads
227 and 233 were 7.75 and 5.30 points on stream 227 and 8.27 and
6.25 on stream 233. All are differences of unrounded scores.

The number of flips can change dramatically with the same JEPA
predictions. On stream 233 against JEPA 227 it rose from 2 to 53.
How often JEPA appears stronger on one readout and weaker on another
depends partly on how its **comparison model** was trained.

## When did the head start helping?

At step zero the score was identical across heads at fixed backbone.
After eight updates the head that eventually won was **worse in all
four comparisons**. By update 64 it led in all four, and kept that
lead at 256 and 698. An early ranking at eight updates would have
discarded the eventual winner every time here. The [individual results](jepa-initial-head.csv)
include every snapshot, first-step loss and gradient norm, both widths
and flip counts. No test result was used to stop or select a run.

In an **exploratory** check we compared the first parameter changes
in the context encoder and predictor. We always held starting backbone
weights fixed. With identical batches but different heads the cosine
similarities ranged from −0.047 to 0.170. With the same head but a
different sampling stream they ranged from 0.607 to 0.715. A value
near zero means the two changes point in nearly perpendicular directions.

This shows a path by which the training head can affect frozen features
even after removal. It does not establish that the first update alone
caused the final differences. One could swap the head back after one
update and separately control the optimizer moments. The findings
cannot establish how frequently this happens on unselected seeds.

## Repeat the diagnostic

Use the [replication environment](../../examples/plume-jepa/REPLICATION.md#run-the-study).
Set W48 to the matching jepa-crossed-seeds-2026-12-29 archive.
From the repository root with a fresh project destination run

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
root="$HOME/plume-head"
python examples/plume-jepa/prepare_head.py "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Cross training heads with backbones and streams'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test --save-review "$root-review.json"
python -m tuldok_project build "$root/project" --review "$root-review.json" --recipe-jobs 2 --evaluation-jobs 2
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python examples/plume-jepa/verify_head.py "$root-outputs" "$W48/study/outputs"
python -m tuldok_project compare-saved-weights "$root-outputs" \
  recipes/direct-b227-h233-w227 snapshots.safetensors \
  recipes/direct-b227-h227-w227 snapshots.safetensors --engine numpy --json
```

For a wiring run add `--quick` to the two example scripts, use the
quick W48 outputs and replace seeds 227 and 233 by 307 and 311.
For replay use a fresh clone and storage, then pass `--study` with
the first W49 export to the verifier. Snapshots are diagnostic
weights only. They omit optimizer and sampler state.

## Evidence on December 29, 2026

Protocol 2a79eead preceded generator 7c226504 and study c0ccddf9.
The quick run and two full builds each recorded 17 successes and
then planned zero launches. The full build took 66 seconds and its
replay 63. Each of 12 one-factor weight comparisons covered all
84 tensors across six snapshots. The initial changes matched the
assigned components. Independent AdamW first-step arithmetic used
the same gradient calculation and agreed within 1e-7. A second
linear solve checked predictions and scores at 1e-9 absolute and
relative tolerance. All four unchanged controls matched W48 exactly.
The clean replay reproduced snapshots, final tensors, forecasts and
decisions. A second calculation from saved tensors matched the
exploratory cosines within 1e-12. The private jepa-head-initialization-2026-12-29
collection retains the project bundles, outputs, reports and checks.
