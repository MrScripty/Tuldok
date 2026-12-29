# W55 · Is the broad plume pattern wrong or merely too weak?

## Protocol before scoring

W54 located a reversal in the varying broad component of the forecasts.
A field can differ just because it is multiplied by a constant. Test
this explanation on fresh families with the original W17 and W19 models
at 65580968. Freeze all 36 fitted models and their affine readouts. Use
families 91000000–91000031 for scalar calibration and 92000000–92000063
for scoring, with the same two commands and original and half widths.
Use identical panels for the two cohorts. Check disjoint initial fields
against training, probe calibration and original testing. Compare paired
fits within each cohort. Shared test families and rebuilt exports add
no independent fits.

At step 8 predict step 16. For each field split off the real Fourier
projection on 0 < kx² + ky² ≤ 36 on the periodic 24 × 24 grid. Leave
the spatial mean and all fine detail with the recipient. Give it either
the donor's broad spatial pattern normalized to the recipient's own
broad L2 norm, or the donor's norm with the recipient's pattern.
Do this in both directions. Refuse a zero norm. On the learned route
mix gradient magnitude predictions. On the via-density route mix
density predictions before computing the centered gradient magnitude.
Also score density itself. Never mix true fields into predictions.

Score relative L2 per future. Average futures within family, families
within fit and fits within cohort. For the two sharp magnitude routes
expect JEPA to win learned and direct to win via density. Orient gains
toward each expected winner. Measure how much the loser improves by
taking a component from the winner and how much the winner degrades by
taking the loser's component. Require a positive original gap, and both
gains greater than half that gap in both cohorts and both routes, to
call that component sufficient by this test. Report per-seed variation,
failures and ordinary-width and density controls. Descriptive diagnostic
only. Normalized pattern includes relative positions and shape.

Separately fit one nonnegative multiplier per width, model and predicted
field on the calibration split by least squares on its broad projection,
without an intercept. Apply to the test broad projection only. Use the
same corrected density for both density scores. Ask if both sharp gaps
keep their sign and at least half their original size in both cohorts.
This tests one usable correction, not all possible calibrations.

Run separate forecasting and scoring steps in an isolated CPU project.
Verify all predictions on independent rebuilds. Recalculate projections
using real trigonometric functions, check scales and each error at 1e-9
absolute and relative tolerance. Keep per-family results, source IDs,
project bundles, outputs and a linked report. Test that an evaluator
edit reuses forecasts and note changes schedule no work.

## Sensitivity check after the first summary

The smaller learned comparison clears half the raw gap by less than
0.1 percentage point in one order. Without changing the primary
decision, remove each paired fit in turn from each sharp panel and
recalculate the pattern criterion. Report every omission that changes
the conclusion. These overlapping panels are a sensitivity diagnostic.

## Physical control prompted by the first family display

The first sharp case for seed 71 shows negative values on the learned
route. Before counting them, ask whether clipping learned magnitude
at zero alone removes half or more of JEPA's mean advantage in either
sharp cohort. Use the same 64 test families, both commands and every
paired seed. Do not alter the original forecasts, readout, density
route or component exchanges. Report the fraction of negative pixels
and mean relative L2 error before and after clipping in both widths.
Verify the change using the squared residual removed on negative
pixels. This check was motivated by an observed case and uses no new
data. It cannot tell us what nonnegative training would have learned.

## Reproduce

From the Tuldok root use Python 3.12 with the app requirements, CPU
PyTorch, SafeTensors and NumPy installed. Choose private storage and a
disposable PostgreSQL database. Set SIX and TWELVE to the W17 and W19
saved output directories, ROOT and OUT to new absolute paths, and CPU
to the absolute interpreter path. Inspect the generated code and plan
before confirming the build.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD"
example=examples/plume-jepa
"$CPU" "$example/prepare_pattern.py" "$ROOT" "$SIX" "$TWELVE"
git -C "$ROOT" init
git -C "$ROOT" add code project
git -C "$ROOT" commit -m "Capture frozen models for the pattern exchange"
"$CPU" -m tuldok_project connect "$ROOT/project" cpu "$CPU"
"$CPU" -m tuldok_project plan "$ROOT/project" steps/exchange
"$CPU" -m tuldok_project build "$ROOT/project" steps/exchange
"$CPU" -m tuldok_project products "$ROOT/project" --save-to "$OUT"
"$CPU" "$example/verify_pattern.py" "$OUT" "$SIX" "$TWELVE"
```

## Evidence on December 29, 2026

[Results and controls](../../research/jepa-pattern.md) and [all
summaries](../../research/jepa-pattern.csv). E7a44690 preceded the
analysis at b8b9ba97. The initial preparation stopped before prediction
because I expected 264 earlier families in W17. Its actual splits had
252. Preparation now checks each array of IDs against its generator.
The sensitivity rule at 7df995ca followed the first summary. The
nonnegativity check at dae09c73 followed the first plot.

Two independent fresh Git projects used the original and replay
exports of the same 36 models. Each used a private PostgreSQL 16
database, Python 3.12.3, PyTorch 2.14.0+cpu, one thread on core 8, a
3 GiB limit and no GPU. To make both original inventories discoverable
on the Map we added the -products.json suffix and rebuilt both projects.
The retained commits a4345774 and b96c2e3c used the corrected names.
The two final prediction runs each took 8.6 s. Scoring took 2.1 and
2.0 s respectively. Each subsequent plan required zero work.

All four builds produced byte-identical forecasts, errors, fit rows and
summary tables. With the same simulator and neural network, the verifier
reloaded the original weights, contracted the channels in NumPy and
used a 112-vector real sine and cosine basis, an independent scalar
solve and a wrapped-padding gradient. It reproduced all 110,592 errors
per build and the aggregate decisions. The clipping check agreed with
the independently computed change in squared residuals on both exports.

A new interpretation note scheduled no work. Adding sensitivity output
to the scoring script selected one step. It completed and retained
forecast run 5d5da21380fa4a3b8d57ad6e52f2d372. The private collection
jepa-pattern-2026-12-29 retains both study bundles, outputs, analysis
branch, verification logs and an offline viewer of the first test family.
These are repeated software checks on one workstation.
