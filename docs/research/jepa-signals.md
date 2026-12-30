# What does front strength add beyond local density?

**The calibration data can change which model wins, even with every
network and test case held fixed.** This happened when we combined two
predictions at one cell. It helps explain why a local comparison can be
fragile. It does not explain the whole [original reversal](jepa-readouts.md).

A cell can be dense inside a plume or at a steep front. Does the learned
front estimate tell us anything useful beyond how dense the model thinks
that cell is? We gave a new predictor the density forecast at one cell.
It could fit a curve with up to three powers of density. Then we allowed
it to use the model's existing estimate of front strength as well. Both
fits used 32 calibration families. We scored the same 64 other sharp
plumes in every row, averaging the two futures within each family.

## What changed on sharp plumes?

The table shows the **reduction in relative error** from adding the
learned estimate, in percentage points. A negative number means the
extra prediction hurt. The last column compares the two resulting
predictors. All figures are means over paired fits.

| Calibration | Pairs | Gain for direct | Gain for JEPA | Lower combined error |
| --- | ---: | ---: | ---: | --- |
| Ordinary | 6 | −0.46 | −2.06 | Direct by 2.50 |
| Ordinary | 12 | −1.04 | −1.91 | Direct by 0.69 |
| Sharp | 6 | +1.18 | +3.90 | JEPA by 2.11 |
| Sharp | 12 | +0.88 | +2.97 | JEPA by 2.42 |

The [primary test](../plans/single-computer-ai-research/w58-density-signals.md)
**failed in both cohorts**. With ordinary calibration, adding the learned
estimate helped just two of six and two of twelve JEPA models. With sharp
calibration, it helped every model in both arms. The winner in each row
held after omitting any one fit pair. These are checks on the same fits.
The [individual fit rows](jepa-signals-fits.csv) show how much they varied.

Two controls narrow the explanation.

* With a straight line in place of the curve, adding the estimate helped
  on average even under ordinary calibration. JEPA won the combined
  comparison by 1.34 and 3.74 points. The penalty from using ordinary
  examples depends on the function we fit.
* The original learned estimate alone favored JEPA by 1.62 and 3.71
  points. A simple change of offset and scale using ordinary calibration
  kept that advantage at 2.00 and 3.98 points. Combining signals changed
  what the predictor used.

Direct training still won when we calculated front strength from nearby
density predictions. In the twelve-pair cohort it averaged **30.58%**
error, compared with **46.98%** for the sharp-calibrated local JEPA
combination. For these fields, use neighboring cells when available.

This is an exploratory reuse of the [pattern study](jepa-pattern.md).
The two calibration panels share family IDs and differ in plume width.
Only the fitted local rule changed within each comparison. We have
evidence for a calibration effect on this rule. We cannot infer how
training produced the original advantage or exclude other functions
of local density. The [complete results](jepa-signals.csv) include
ordinary test fields, the linear control and the omission counts.
Errors and gains in the files are fractions. Gaps are direct minus JEPA.

## Reproduction

The protocol was committed at dcff5566 before scoring. Use a trusted
W55 checkout and its original product export. Set ROOT and OUT to
unused absolute paths. Use Python 3.12, CPU PyTorch, Tuldok and one
math thread in a 4 GiB scope. Run from the repository.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/prepare_signals.py "$W55" "$ROOT"
git -C "$ROOT" init -b signals
git -C "$ROOT" fetch "$W55" HEAD:refs/heads/pattern
git -C "$ROOT" reset --soft pattern
git -C "$ROOT" add -A
git -C "$ROOT" commit -m "Measure the extra local signal"
python -m tuldok_project connect "$ROOT/project" cpu "$(command -v python)"
python -m tuldok_project build "$ROOT/project" steps/signals --yes
python -m tuldok_project products "$ROOT/project" --save-to "$OUT"
python -m tuldok_project plan "$ROOT/project" steps/signals --json
python examples/plume-jepa/verify_signals.py "$OUT" "$W55_OUT"
python -m unittest -v test_jepa_density_signals test_jepa_pattern_strength
```

The study at d73b2468dd and replay at 1df2800a1c used separate W55
parents, a434577467 and b96c2e3c0f. Both planned zero further builds.
Both forecast archives, error archives and CSV pairs matched byte for
byte. The QR calculation from each earlier export verified all 138,240
errors, 108 fit rows and 12 summaries per project. All seven tests passed.

Both private project backups verified against their recorded digests.
These copies share a disk with the source projects. In the installed
research library, search for **front strength add**. The Git parent
leads to the pattern study. The two inventory links identify earlier
sources. The six-pair inventory resolves to a project only. This study
has no new trained models. Signed browser checks in an isolated copy of
Small research experiments visited all 37 entries without models at
390 and 1440 pixels. Refreshing the full collection preserved all 130
entries and the rendered map byte for byte.
