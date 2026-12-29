# W48 · What changed between fits 227 and 233?

In the [W47 comparison](https://github.com/MrScripty/Tuldok/pull/464),
JEPA won on learned gradient magnitude and direct won on magnitude
calculated from density in 5 versus 63 sharp families. These extremes
were selected after looking at W19. Diagnose those particular fits.
Do not infer a population effect or count family votes as new models.

## Freeze before training

Use the full [replication](../../../examples/plume-jepa/REPLICATION.md)
and its fixed training, ordinary calibration and ordinary and sharp
test panels. Cross initial weights (227, 233) with sampling streams
(227, 233, each using the historical seed plus one), in original and
reversed batch order. Fit both objectives in all eight cells. The
initialization includes the direct model's supervised head. The stream
samples with replacement so changing it can also change window counts.
For the order intervention reverse the 687 common batches as units,
including warmup. Keep the final 11 direct-only batches in place.
Both models see identical windows through update 687 in every cell.
No change to learning rate, optimizer, calibration or training work.

Score both original readouts. Average the two future relative errors
within a family. Count families where the JEPA minus direct error is
strictly negative on learned magnitude AND strictly positive on
magnitude calculated from density. Ties fail. This count out of 64
on sharp scenes is primary. Report both mean gaps and individual arm
errors to distinguish which score and objective moved. Show ordinary
scenes separately.

For the original order, call a factor sufficient to reproduce most
of the observed difference if switching 227 to 233 increases the
count by **at least 30 families at both settings of the other factor**
(more than half of 58). Test initialization and stream separately.
Report all four simple effects and their difference of differences.
Check whether the same criterion holds in reverse order and report
all four within-cell order changes. A switch of at least 30 families
in either direction with fixed weights at initialization and identical
batches demonstrates that order alone can have a large effect in
that cell. Absence does not rule out other permutations. No tests
of significance. This is a controlled diagnostic on selected seeds.

## Reproducibility and limits

First run a separate quick profile with seeds 307 and 311 and eight
updates. Use one CPU thread per training process, hidden CUDA, a 3 GiB
memory limit for the build, at most 0.1666 hours and 0.25 GB per step.
Allow two hours and 8 GB overall. Keep the project and outputs. Check
the initial, ordered and sorted batch hashes, both original diagonal
fits against W19 for each objective, family IDs and all scores against
a separate readout calculation to 1e-9. Repeat from a clean checkout
with fresh storage. Require identical tensors, forecasts and decisions.
Keep failed checks visible and exclude quick and replay runs from
the scientific counts. Verify a repeated plan schedules no work.
