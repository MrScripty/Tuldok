# B69 · Where did a paired forecast first get worse?

## Protocol before implementation

At 9f268e7e, inspecting one case with a baseline gives two separate
prediction tables. Finding the first observed regression, the largest
decline and any improvement means aligning them by hand. Add this to
the existing inspection on both current and pinned results. Share the
answer across the workspace, CLI and Python. Keep operation schemas,
stored measurements, assessment decisions and training unchanged.

Use only the two already verified traces of the same case and full
group. Match recorded integer steps and require the same recorded
target. Withhold differences across missing observations, target
mismatches, missing values or non-finite arithmetic. Count exclusions.
Respect direction, report neutral comparisons without choosing a
winner, and take the earliest step on ties. Never interpolate, infer
extra independent observations or silently compare unstepped traces.
Keep the two complete traces and producing runs available.

Restore the retained S6 CPU quick project in private storage. Update
only its validation evaluator to emit the S3 prediction series.
Require zero new fits and identical final metric values. Compare
Gather against Scatter and reverse the roles at both seeds across
all validation scenes and all six metrics. Compute expected answers
from the two saved prediction files independently. Check missing
early responses, ties, identity and evidence refusal. Confirm that
inspection schedules no work. Test uneven sampling and mismatched
targets separately. Exercise the workspace at 390 and 1440 pixels,
including a change of selection. Check that the browser and CLI
read the same answer without another inspection request. These
measurements cannot establish an independent researcher advantage.
