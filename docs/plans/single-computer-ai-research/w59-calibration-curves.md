# W59 · Which calibration change flips the local plume comparison?

## Decision rule before scoring

This is a retrospective explanation of W58, whose endpoints are known.
Use the same frozen forecasts from both W58 projects. For each fit and
width use only the 32 calibration families to predict true front strength
T (centered gradient magnitude of true density). D is predicted density.
M is the learned prediction of front strength. Write the joint least
squares rule as

    A(D) + w × (M − B(D))

A predicts T from D alone. B predicts M from D alone. Fit each by least
squares with an intercept and powers of D through degree three. Fit w
by regressing the remaining T error on the remaining M error with no
intercept. This is a change of coordinates for the joint regression
when the predictors have full rank. It gives the slope a specific
meaning. It measures the contribution of M beyond this density curve.

Fit once on ordinary plumes and once on sharp plumes. Exchange A, B and
w independently between the two fits, within each model. Evaluate all
eight combinations on the same 64 sharp test families. Keep each
network, prediction and target fixed. Check the original joint
predictions by an independent solve. Include a degree-one control
and repeat on ordinary test families. The same family IDs are used at
both widths. Replays and widths add no new fits or independent families.

For each route take relative L2 error per future, average the two futures,
then families, then fit pairs within each cohort. Gap is direct error
minus JEPA error. A positive gap favors JEPA. Require the all-ordinary
gap to be negative and the all-sharp gap positive in the primary test.
Call one component sufficient to flip that ranking if replacing it
alone gives a positive gap in both cohorts. Call it necessary among
these exchanges if replacing both other components still gives a
negative gap in both cohorts. Require both tests to survive every
single-pair omission to call a component a robust explanation here.
Report ties, interactions, failures and all hybrid routes. No inference
about why training produced the frozen forecasts follows.

Use separate study and replay Tuldok projects with the matching W58
Git parents, CPU PyTorch, hidden CUDA, one math thread and a 4 GiB
ceiling. Require identical forecasts to W58, agreement on original
joint errors where available, and all hybrid errors checked by an
independent solve to absolute and relative tolerance 1e-8. Require
equal outputs across replays, zero pending builds and preserved
ancestry in the native Map. Separately recover W58 and add the scorer
on a new branch. Check that only the new score needs a build.

## Results on 30 December 2026

The [results and replay instructions](../../research/jepa-curves.md)
report all four controls with matched curves. The
[full table](../../research/jepa-curves.csv) includes exchanging the
curves separately. The weight alone switched the winner in both cohorts.
The two curves alone also switched the twelve-pair mean. The joint
criterion for a robust explanation failed. Keep the distinction between
explaining a fitted rule and explaining the cause of learned features.

Protocol 1e6bc81a preceded scoring. The code at 6676859c used CPython
3.12.3 on CPU 4. Projects 735c9dd479 and 0d5d43ef61 descend from
d73b2468dd and 1df2800a1c respectively. Both first plans required
prediction and scoring. Both repeat plans required zero builds.
The forecasts matched each W58 parent exactly. Each independent QR
solve checked all 147,456 errors, 576 fit rows and 64 summaries.
All seven calibration and pattern tests passed. The unit tests compare
predictions to a direct pseudoinverse on known and held-out inputs.

### Recovery and retention

The first recovery at 1f1da191 refused the parent backup. That reader
requires an exact receipt field set without the active branch. The
W58 receipt includes the branch. We left the archive intact and used
the [branch-aware reader](https://github.com/MrScripty/Tuldok/pull/535)
at dc6c9c31 with the original expected digest. It recovered both
products on signals. Adding the scorer on curves at 2d78ae97b6 reused
the original prediction run 2f565401b4774044b3d5674a58cafbb2. Only
scoring ran, in 1.8 seconds. A second plan needed zero builds. Its
independent verification passed. All three projects produced identical
forecast and error archives, summary and fit CSVs and verifier weights.
All three private backup receipts verified on the writing revision.

In the retained library search for **calibration change**. The native
Map shows the earlier density study, with a Git parent and an explicit
follow-up, plus the two inventory sources. The six-pair inventory
identifies a project only. The analysis added no trained model.
The signed browser test visited all 38 analyses without models at
1440 and 390 pixels. The offline guide exercised 64 choices at each
width. A new scan of all 82 repositories preserved the 137-entry
collection and the offline map byte for byte. Keep the original
W58 backups and the private jepa-curves-2026-12-30 archive, including
the failures, product trees, Git bundles and browser evidence. The
private copies share one physical disk.
