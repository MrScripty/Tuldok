# Where does a mismatched starting teacher hurt JEPA?

**Most of the extra density error appeared when the model could
use the steering command to distinguish the two futures.** Matching
the starting teacher to the student helped much less on edge strength.

Take one plume and give it two futures. One continues on course.
The other turns. If we average the model's two forecast representations
before predicting density, both futures get the same prediction.
Letting each future use its own representation reduced error by
**15.37 percentage points** for matched starts and **4.88 points**
for mismatched starts. That difference of 10.49 points accounts
for most of the 17.53-point penalty seen with the full teacher.

## What changed?

The [starting teacher study](https://github.com/MrScripty/Tuldok/pull/582)
crossed six student seeds with six teacher seeds. One teacher used
a neighborhood of the future field. The other used the center cell.
We froze all 72 networks. For each feature source we fitted a linear
readout on the same 32 ordinary calibration families. We then scored
the original 64 test families, weighting their two futures equally.

The table shows mean relative density error on sharp plumes. Lower
is better. **Context** uses the starting frame alone. **Zero** runs
the predictor with commands erased. **Pooled** gives both futures
the average of their forecast features. **Forecast** uses the
features for the actual command sequence.

| Teacher | Start | Context | Zero | Pooled | Forecast |
| --- | --- | ---: | ---: | ---: | ---: |
| Full | Matched | 54.44% | 53.43% | 44.37% | 29.00% |
| Full | Mismatched | 55.31% | 56.85% | 51.41% | 46.53% |
| Center only | Matched | 55.01% | 55.28% | 45.03% | 29.56% |
| Center only | Mismatched | 55.33% | 58.00% | 52.49% | 47.03% |

The two controls ask different questions. Zero removes all commands
and may put the predictor outside its training distribution. Pooled
keeps information shared between the two forecasts while removing
their difference. It needs both commands. We used it to diagnose
the model, so its score assumes access to the alternative future's
instructions.

## Why was density affected more than edge strength?

For the same sharp test plumes, compare the improvement from pooled
to separate forecasts. Each value below is a reduction in error in
percentage points. Differences use unrounded values.

| Teacher | Target | Matched | Mismatched | Benefit lost |
| --- | --- | ---: | ---: | ---: |
| Full | Density | 15.37 | 4.88 | 10.49 |
| Full | Learned edge strength | 3.15 | 2.50 | 0.65 |
| Center only | Density | 15.46 | 5.45 | 10.01 |
| Center only | Learned edge strength | 3.54 | 2.42 | 1.12 |

The matched model had much more to gain from telling the futures
apart on density. The mismatch cost it most of that gain. The
difference between targets explains 9.84 of 14.42 extra penalty
points with the full teacher and 8.89 of 13.56 with the center
teacher. Both exceeded half even after dropping any one seed from
both sides of the grid. The zero-command comparison reached the
same decision. See the [criteria and all checks](../plans/single-computer-ai-research/w68-command-access.md).

This locates a difference in what a linear readout can extract after
training. The starting frame alone is a poor forecast for both groups.
Similar errors there cannot show that their encoders learned identical
representations. Separate probes may also compensate for some changes.
The [timeline study](jepa-command-timeline.md) follows this difference during training.

These fits share a training stream, test scenes and matching controls.
They compare starting states within JEPA. The [original six versus
twelve comparison](jepa-case-overlap.md) involved a different question,
including direct training. It remains open how far this explanation
transfers to that comparison.
