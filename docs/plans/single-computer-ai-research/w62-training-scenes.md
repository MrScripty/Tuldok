# W62 · Do the trained-model differences follow scenes or seeds?

## Fix the contrast before training

[W61](https://github.com/MrScripty/Tuldok/pull/548) attributed
1.19 percentage points of the difference in sharp density gains from
restricting the teacher to the fitted cohort. That switch changed
both the 96 training families and the seeds for initialization and
sampling. Separate them while keeping the original 1.19-point target.

Branch both [W60](https://github.com/MrScripty/Tuldok/pull/546)
projects. Train each of the six seeds on the twelve-pair training set
and each of the twelve seeds on the six-pair training set. Keep the
exact 687 common updates and the 11 additional direct updates. Check
the same initial backbones, the same window indices and all other
settings. The scenes include actions and their assignment to indices.
Keep the original calibration and test families in each project.
Recompute W61's complete panel exchange on the 72 new fits.

The primary response is sharp density field error for ordinary JEPA
minus center-only JEPA, in percentage points, averaged over futures,
families and paired fits. At each calibration and evaluation pairing,
start at six seeds with first training data and finish at twelve seeds
with second data. Average both orders of switching seeds and training
data. Weight these effects by 1/3 for each matching calibration and test
pair and 1/6 for each mixed pair, the original W61 fit switch weights.
The two contributions must add to the original fitted-cohort term.
This preserves the original convention for interactions with calibration
and evaluation. It is a nested attribution.

Call one factor dominant only if it accounts for more than half of
the positive fitted-cohort term and all eight of its conditional changes
are positive. Require both conditions after dropping any one seed from
both of its training assignments. Report signed changes and exceptions.
Give the direct vs JEPA density and edge rankings separately. Retain
the radial arm as a descriptive check. Neither cohort size nor the
separate role of initialization vs sampling is identified here.

Start with a separate four-family pilot. Use CPU-only deterministic
training, one math thread per worker, at most six workers across both
projects and at most 4 GiB per project. Repeat from clean bundles in
fresh databases. Require matching training arrays, held panels, tensor
values, traces of sampled indices and all evaluation scores across
replays. Recheck both supplied panels against W60. Independently
recompute the exchanged scores to absolute tolerance 1e-8. No model
selection or new independent test data.
