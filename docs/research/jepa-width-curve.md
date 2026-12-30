# Can we change the winner without narrowing a plume?

**Yes. Lowering the total amount while keeping the ordinary spatial
proportions restored the usual ranking on all 17 new exceptions.**
Halving width restored it on 16. Our prediction that narrowing would
work on more of these plumes than lowering mass alone failed.

The two readouts estimate the same physical quantity at step 16.
One learns gradient magnitude from the frozen representation.
The other predicts density and then computes its gradient magnitude.
The usual split is a JEPA win on learned magnitude and a direct
training win on the second route. The second score still
measures the gradient. Density accuracy is a separate question.

## How the result changes with selection

We tested 256 new plumes with the same 12 pairs of trained networks.
For 17 families the usual split never occurred in any six of those
pairs at ordinary width. We selected them by the
[declared rule](../plans/single-computer-ai-research/w72-width-curve.md)
before comparing interventions. Each entry counts families showing
the split, using all twelve pairs and averaging both commands.

| Intervention | All 256 | Selected 17 |
| --- | ---: | ---: |
| Half width | 211 | 16 |
| 0.625 | 232 | 13 |
| 0.75 | 235 | 6 |
| 0.875 | 228 | 0 |
| Ordinary width | 215 | 0 |
| 1.125 | 197 | 0 |
| 1.25 | 179 | 0 |
| Ordinary shape at half-width mass | 256 | 17 |
| Half-width shape at ordinary mass | 252 | 15 |

The half-width result on the selected families does not extend to
the whole panel. The count actually fell from 215 to 211 overall.
Only 11 of the 17 showed nondecreasing six-pair support at every step
from ordinary to half width. On 14 the half-width split held on both
commands separately. At low mass it held on both commands for all 17
and on 254 of 256 overall.

The two original exceptions, 8000030 and 8000043, both recovered
the split at half width and under both mass interventions. They
motivated this study and are excluded from the fresh counts.

## Why a larger lead deserves scrutiny

We kept commands, models and calibration fixed. At step 8 we changed
the total amount of material uniformly across the observed field,
then simulated each future again. The average relative errors on
the learned route tell us what happened when we reduced the mass
of ordinary fields.

| Input | Direct training | JEPA | JEPA lead in percentage points |
| --- | ---: | ---: | ---: |
| Ordinary | 49.78% | 46.92% | 2.87 |
| Ordinary at low mass | 86.25% | 64.37% | 21.88 |

Relative error increased more for direct training. It increased
for every direct family and 254 JEPA families after averaging seeds
and commands. A wider margin here accompanies worse average relative
accuracy for both. The mean target norm fell from 1.811 to
0.537, faster than the residual norm fell.

As a follow-up we removed that denominator. For each future we
multiplied its relative error by the true gradient norm and divided
by 24 to obtain root mean squared error across the 576 cells.
Mean absolute-scale RMSE on learned magnitude fell from 0.03679 to
0.01800 for direct training and from 0.03440 to 0.01361 for JEPA.
Using RMSE gave the split on 217 ordinary families and **all 256**
at low mass. A smaller denominator helps explain the size of the
reported gap. It cannot by itself explain the unanimous low-mass
ranking. The absolute-scale check was exploratory.

The reverse intervention raised peak density beyond the maximum
across the two unmodified fresh panels on 228 families. Treat it as
a stress test. Both changing amount at fixed shape and changing shape
at fixed amount can affect predictions. This study tests frozen models
on the simulator. It cannot isolate the cause of differences between
the original six training pairs and the later twelve, or identify
which part of the network changed the response.

In **Map → Research library** search **Does width or mass**. Earlier
sources links the twelve-pair replication and the orientation study.
Earlier Git revisions shows the rejected run with swapped control
labels. The local interactive report lets you choose a family and
either future. Try 183000235, the selected exception that retained
its unusual ranking at half width.
