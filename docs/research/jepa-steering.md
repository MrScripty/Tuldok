# Does steering explain the JEPA reversal?

Removing the uniform steering command left the same winners in both
groups of models. JEPA predicted front strength better when a trained
readout predicted it directly. Direct training predicted density better
and also won when we calculated front strength from that density.
The reversal can occur without the command.

The numbers below are differences in mean relative error in percentage
points on sharp plumes. Each row names the method with lower error in
all four columns. The neutral future keeps the background flow.

| Prediction | Winner | Six pairs | Six neutral | Twelve pairs | Twelve neutral |
| --- | --- | ---: | ---: | ---: | ---: |
| Learned gradient magnitude | JEPA | 2.88 | 5.26 | 4.34 | 6.61 |
| Magnitude from predicted density | Direct | 5.05 | 4.56 | 4.55 | 4.94 |
| Density | Direct | 4.92 | 3.38 | 4.07 | 3.86 |

## What changed when we exchanged predictions?

We split each forecast into the model's neutral forecast and the change
it predicted under steering. Putting JEPA's change on the direct model's
background **increased** twelve-pair learned magnitude error by 2.89
points. Putting that same change on JEPA's background **reduced** error
by 4.99 points compared with using the direct model's change there.
The two contributions depend on each other. Neither alone consistently
explained over half the gap in both replacement orders.

We also used the midpoint of the two commanded forecasts as the
background. This avoids feeding the models an unfamiliar neutral input.
For magnitude calculated from density, the response then explained
over half the sharp-field gap in both orders, even after dropping any
one fit pair. For learned magnitude it cleared the threshold in five
of six omissions in the first cohort and zero of twelve in the second.
Ordinary-width fields gave the same winners in all four columns.
The [full table](jepa-steering.csv) includes both widths, both splits,
replacement order, interactions and omission counts. Values are fractions.

These are interventions on frozen forecasts. They cannot isolate the
effect of the training objective, data or architecture. Both groups
saw the same 64 new families. The replay adds no training pairs.

## Reproduction

The [protocol](../plans/single-computer-ai-research/w57-steering.md)
was committed at 38c3e1dd. Use a trusted W55 checkout containing the
36 fitted probes, and the original W17 and W19 product exports. Use
Python 3.12 with CPU PyTorch and the Tuldok CLI. Set ROOT to an unused
absolute directory and OUT to a fresh export destination. Run from the
repository with one math thread, CUDA hidden and a 4 GiB memory limit.

```bash
export PYTHONPATH="$PWD:$PWD/examples/plume-world/code"
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/prepare_steering.py "$W55" "$ROOT"
git -C "$ROOT" init -b steering
git -C "$ROOT" fetch "$W55" HEAD:refs/heads/pattern
git -C "$ROOT" reset --soft pattern
git -C "$ROOT" add -A
git -C "$ROOT" commit -m "Exchange steering responses"
tu connect "$ROOT/project" cpu "$(command -v python)"
tu build "$ROOT/project" steps/exchange --yes
tu products "$ROOT/project" --save-to "$OUT"
tu plan "$ROOT/project" steps/exchange --json
python examples/plume-jepa/verify_steering.py "$OUT" "$W17" "$W19"
```

The study (07c7ed4230) and replay (ef5ad7c379) branched from their own
W55 projects. Both planned zero further builds. Forecasts, errors and
both CSV files matched byte for byte. A separate implementation checked
124,416 errors, 216 fit rows and 24 summaries in each export.
