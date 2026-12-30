# Does rotating the plume change the winner?

**Neither of the two ordinary plumes recovered the usual ranking in
any orientation** when we averaged both commands and all twelve
pairs. Changing the plume width produced a much larger change.
With the same scene IDs and velocity commands but half the initial
width, both families showed the usual ranking in all eight views.

We chose these families because they were exceptional in the
[earlier subset analysis](https://github.com/MrScripty/Tuldok/pull/615).
The contrast with half-width plumes is exploratory. It points to a
follow-up on plume scale. It doesn't establish a general explanation
for the original six versus twelve results.

## What did we change?

We took 24 frozen networks from the [twelve-pair replication](../../examples/plume-jepa/REPLICATION.md).
For every family we transformed the density field, the velocity
commands and the correct answer together. We used the original,
three quarter-turn multiples and four reflections. Each view
represents the same transport problem in a different orientation.
The networks and their fitted readouts stayed fixed.

We measured two ways of forecasting the strength of a plume front.
The learned readout estimates gradient magnitude. The derived
readout predicts density and then calculates gradient magnitude.
The usual reversal means that JEPA wins the first comparison and
direct training wins the second. All gaps below are JEPA minus
direct in percentage points of relative error. Positive favors
direct training.

| Ordinary family | Learned gap across eight views | Derived gap across eight views | Changed views with reversal |
| --- | ---: | ---: | ---: |
| 8000030 | +1.67 to +3.15 | +3.03 to +4.13 | 0 of 7 |
| 8000043 | +6.34 to +11.22 | +3.00 to +5.96 | 0 of 7 |

The [planned criterion](../plans/single-computer-ai-research/w71-orientation.md)
required at least four of seven changed views for each family.
Orientation alone failed that test. On family 8000030 the continue
command by itself did show the reversal in three views. The turn
command never did. For 8000043 neither command produced it in any
view. The [selected cases](jepa-orientation-cases.csv) include each
command and the counts over all 924 ways to keep six paired fits.
Only 8000030 ever showed the reversal on ordinary plumes in any
such subset, reaching 119 of 924 when we swapped the grid axes.

## What held across all 64 families?

| Families meeting each criterion | Ordinary | Sharp |
| --- | ---: | ---: |
| Reversal in every orientation at twelve pairs | 50 | 43 |
| Reversal in some orientations at twelve pairs | 9 | 16 |
| No reversal at twelve pairs | 5 | 5 |
| Reversal in every six-pair subset at original orientation | 39 | 17 |
| Reversal in every six-pair subset across all orientations | 22 | 2 |

The average ranking across families held in every view on both
panels. The [panel scores](jepa-orientation.csv) show the margins.
Rotating the same inputs creates dependent measurements. The
transformed commands may also differ from typical training examples.
The test isolates sensitivity to the joint transformation. It cannot
separate the contribution of the learned representation from that
of its fitted readout.

## What did the failed run catch?

On the first reflection the physics check failed. I had shifted
the velocity one cell because the simulator computes flux through
cell faces. Its velocities actually belong to cells. Removing that
shift restored the physical equivalence without changing the
tolerance. This matters because a model comparison with the wrong
velocity field would change the task itself.

In the retained collection, open **Map → Research library** and
search **Does rotating the plume**. Follow **Earlier Git revisions**
to the failed offset or **Earlier sources** to the fitted models
and the subset analysis. The interactive report shows all 64
families at either width and permits selecting either command.
