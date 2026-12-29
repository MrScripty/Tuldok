# W54 · Which spatial scales carry the change of winner?

The [original readout comparison](../../research/jepa-case-overlap.md)
found a reversal on many of the same plume families. Direct training
often wins on gradient magnitude calculated from density. JEPA often
wins when the readout learns magnitude directly. A spatial derivative
can amplify some errors. Does detail finer than four pixels determine
the difference? Test this retrospectively before inspecting band scores.

## Intervention and decision

Keep the six W17 and twelve W19 pairs separate. Use the frozen fields
from each fit on each of its original 64 families and two futures.
Split each 24 × 24 prediction into a broad component with radial spatial
frequency at most 6 cycles per grid and its complement. The boundary
has wavelength four pixels, where the axial centered difference has
maximum gain. Use the periodic grid and include the mean in the broad
component. Do not tune the boundary or change the truth.

For each pair take both combinations of one model's broad prediction
and the other's fine detail. Swap **before** computing gradient magnitude
on the density route. On the learned route swap the scalar predictions
themselves. Compute relative L2 error per future and weight futures,
families and fits equally. Report density itself separately.

On sharp plumes orient gains from the worse original model towards the
better one expected from previous results, JEPA for learned magnitude,
direct for the density route. Require both original gains to be positive
in each cohort. Call a band sufficient for most of the reversal only
if it delivers **more than half** of each original mean gain in both
cohorts both when swapped first and when swapped second. Evaluate broad
and fine by the same rule. Report interaction and individual fit counts,
including adverse changes. Ordinary plumes are a descriptive check.
Keep the per-future cells for reanalysis. No population or training
mechanism claim. A mixed field need not be realizable by either model.

## Verification

Use CPU with one math thread and CUDA hidden. Verify saved inventories,
seed identities, family order, targets and reconstructed endpoint fields.
Repeat from the separate rebuilds. Require matching decisions and
per-future errors within absolute and relative tolerance 1e-9. Check
the split with a direct trigonometric projection, relative scores with
a separate implementation, and the unmodified contrasts against the
previous family counts. Retain an analysis project linked to both source
studies in the collection. No training or evaluation of new candidates.
