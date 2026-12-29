# Does the JEPA ranking flip on the same plumes?

**Often in the averages, less reliably in individual fits.** In the
[six-pair study](jepa-readouts.md) the average winner changed on 47
of 64 sharp plume families. Only 17 of those 47 also showed the
change in a strict majority of paired fits. In the twelve-pair
replication the counts were 57 and 35. The [planned criterion](../plans/single-computer-ai-research/w47-case-overlap.md)
required more than 32 families meeting both checks in **each**
cohort. It missed in the first.

Each pair is one JEPA and one direct model trained with a matched
seed. Each family supplies two possible futures. We averaged the two
relative errors within each family before comparing models. A flip
here means JEPA had lower error on the first score and direct had
lower error on the second. We checked three comparisons.

* **Original** scores gradient magnitude twice. First a readout
  learns magnitude directly. Then another learns density and we
  calculate the gradient magnitude from neighboring predictions.
* **Spatial** holds the signed gradient targets and the number of
  readout coefficients fixed. The input changes from center features
  to aligned differences of neighboring features. Both predictions
  are converted to magnitude. See the [intervention](jepa-spatial-access.md).
* **Two targets** compares learned magnitude with error in density
  itself. Only this comparison changes what we score.

## How consistent was the change?

Each count is out of 64. Mean compares the two average errors over
paired fits for each score. Majority requires the same paired fits
to meet both directions together, at least four of six or seven of
twelve. Both is the intersection of the two checks. All requires
every fit to show the flip. Range gives the smallest and largest
number of flipping families for any one fit.

| Plumes | Pairs | Comparison | Mean | Majority | Both | All | Range |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Sharp | 6 | Original | 47 | 18 | **17** | 1 | 13–57 |
| Sharp | 12 | Original | 57 | 35 | **35** | 0 | 5–63 |
| Sharp | 6 | Spatial | 64 | 49 | 49 | 16 | 26–63 |
| Sharp | 12 | Spatial | 64 | 62 | 62 | 1 | 7–64 |
| Sharp | 6 | Two targets | 48 | 26 | 25 | 1 | 15–57 |
| Sharp | 12 | Two targets | 57 | 37 | 37 | 0 | 1–63 |
| Ordinary | 6 | Original | 62 | 50 | 50 | 14 | 30–54 |
| Ordinary | 12 | Original | 54 | 49 | 49 | 8 | 20–57 |
| Ordinary | 6 | Spatial | 63 | 61 | 61 | 20 | 31–64 |
| Ordinary | 12 | Spatial | 64 | 64 | 64 | 10 | 17–64 |
| Ordinary | 6 | Two targets | 62 | 48 | 48 | 11 | 23–54 |
| Ordinary | 12 | Two targets | 54 | 50 | 49 | 1 | 13–57 |

No family mean tied or flipped in the opposite direction. JEPA won
both scores once in the six-pair sharp original comparison and once
in the six-pair ordinary spatial comparison. For all remaining
families outside the Mean column, direct won both scores.
[Counts for every paired fit](jepa-case-overlap.csv) preserve seed
identity across widths and comparisons.

## What does this explain?

The mean spatial reversal on **every sharp family** in both cohorts
rules out a few unusual scenes as its sole source on these panels.
Giving the readout an appropriate spatial difference changes which
frozen representation it can use most effectively. This works even
without changing the supervision. It does not explain how training
produced those representations.

Variation between fits is substantial. On the same sharp scenes,
the original comparison flipped for 5 families at seed 227 and 63
at seed 233. These are descriptive counts on reused panels. A fit
contributes to many families and a family to many fits. The two
cohorts also used different panels. These numbers cannot isolate a
seed effect from training data order or calibration, or establish
a general weakness of JEPA.

A useful next experiment would cross initialization and training
example order on a common panel, retaining both readouts and fixing
calibration. This would test whether the susceptible fits track the
initial weights or the sequence of examples. The present evidence
does not select either explanation.

## Reproduce and interpret the evidence

Protocol 77f563aa preceded this count. From the repository root,
set W23 to the retained jepa-spatial-access-2026-12-28 directory.

```sh
python examples/plume-jepa/case_overlap.py "$W23" > overlap.json
```

The [reader](../../examples/plume-jepa/case_overlap.py) checks the
original study and replay hashes before loading one shared family
axis per panel. The per-family arrays follow ids and the per-fit
counts follow seeds. Negative gaps favor JEPA. An independent scalar
calculation from the replay matched all 768 family comparisons, 108
fit counts, 40 arm means and 20 rounded sharp scores. Both readers
share the original predictions. The private jepa-case-overlap-2026-12-29
folder contains both sets of inputs, calculations and checks.

For a Tuldok handoff, the name density alone is ambiguous. In W23
the key density scores gradient magnitude. The key density_itself
scores the field. A comparison needs the scored quantity, readout
and aggregation order alongside the family IDs. Verifying that a
file was reproduced cannot decide which question its numbers answer.
