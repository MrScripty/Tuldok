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
