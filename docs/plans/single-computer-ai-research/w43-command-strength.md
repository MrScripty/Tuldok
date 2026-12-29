# W43 · Does predicted position respond too little to the steering command?

In the [equal displacement study](https://github.com/MrScripty/Tuldok/pull/450)
JEPA gained more when forecasts moved further in the commanded direction.
A global shift can also compensate for shape or contrast errors. Measure
the uncorrected response as we vary steering on the same input.

## Before running

Freeze all original six and twelve pairs and their density readouts.
Use 128 new sharp families starting at 80000000. Check distinct starts
against the earlier training, calibration and motion panels. Keep the
actual history through step 8, then scale only the spatially uniform
steering component by 0, 1/4, 1/2, 3/4 and 1. Preserve the background
and opposing branches. Start each simulation from the same double
precision step-8 field. Recompute the step-16 truth each time. Show
the changed commands to both predictors, without modifying their
outputs. The full setting must reproduce the original simulator.
At zero the branches must agree. Intermediate amplitudes are new
interventions outside the original fixed-amplitude design.

On each periodic axis use the argument of the first circular moment
as the density center. Differences take the shortest signed path.
Compute half the center difference between opposite branches and
project it along the unit vector of the integrated full command.
Report displacement in grid cells. Also report the signed perpendicular
component. A positive along-axis lag means simulation minus prediction.

Use the same families throughout. Preselect those with first harmonic
magnitude at least 15% of absolute mass on **both** axes at step 8,
before seeing the outcomes. Require at least 64. Include all families
in a separate sensitivity analysis. Report concentration minima on the
selected set. No selective removal of weak predicted centers. If a
selected center has concentration below 0.000001 or is ambiguous at a
half-period, withhold the center conclusion. Signed readouts can
contain negatives. Repeat with negative predictions clipped to zero.

## Decision

Fit the through-zero displacement slope over all five strengths
within family, then average families equally within each seed.
Require positive lower 95% bounds for the JEPA slope deficit against
simulation and the extra deficit relative to direct in each cohort.
Require the same four tests at full amplitude, so unseen strengths
alone cannot decide the question. Report direct deficits, reversals
and each strength's means even on failure. For sensitivity repeat
the tests with clipped predictions and with unfiltered families.

Compare the full density response with the simulator's response
using the existing paired error probe on **all** families at each
nonzero strength. Report mean gain along the true pixel difference
and mean response error. Neither is a measure of center movement.

Use two-sided paired t intervals across the six or twelve trained
seeds, assuming independent approximately normal contrasts conditional
on the shared families. Reused fits and one simulator limit inference.
This experiment cannot isolate a cause during training.

Check known shifts, wrapping, ambiguity, uniform fields and direction
reversal. Rebuild the intervention and forecasts independently using
the original exports, check scores to 1e-8, compare a second project
byte for byte, verify earlier equal-shift IDs and retain both studies.
CPU only, one math thread, 0.15 wall hours and 0.1 GB outputs per step.
