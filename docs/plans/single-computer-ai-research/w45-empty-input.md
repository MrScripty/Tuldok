# W45 · Does the steering command create a response in empty space?

[W44](https://github.com/MrScripty/Tuldok/pull/453) found that
amplifying or attenuating field differences with an optimal scalar
had opposite effects on the relative gap at fronts and in the
background. Intervene on the observed material, keeping the command
sequence fixed. In the simulator empty space stays empty.

## Fixed before running

Use the same six and twelve pairs of frozen fits, original linear
density readouts and step 8 to 16 commands. Start with the fresh
128 sharp families at 82000000. Report the earlier 81000000 sharp
families and ordinary-width versions of the fresh families separately.
No fitting, choices or exclusions. Check all initial fields against
the study training and calibration sets. Keep both futures together.

Run each fit on real and entirely zero step-8 frames. Hold commands
and batch order fixed. Let P and Z be predicted half differences
from real and zero frames and T the simulated half difference.
Report the energy in Z, and errors for P, P − Z, P − roll(Z) and
P − next(Z), without further scaling. Roll by 12 cells along both
periodic axes, preserving command identity and mean while displacing
local structure. Next uses the following family's empty response with
wraparound, preserving the set of responses. Keep the real forecast
midpoint unchanged. The true zero trajectory must stay exactly zero.

Use the W44 definitions for the front, core and background at the
50% gradient cut. Divide every regional energy by the mean squared
norm of the two true **real** futures in that family. The subtraction
improvement equals twice the normalized inner product of P − T with Z,
less the energy in Z. A nonzero Z alone cannot explain a real error.
Check that identity. Keep corrections that increase error visible.

On fresh sharp families ask whether the matched subtraction reduces
JEPA background error versus **all three** alternatives and whether it
reduces the JEPA minus direct background gap versus raw forecasts.
Require positive lower endpoints on all four effects in each cohort.
Also report arm changes and full-field gaps so background improvement
cannot hide a penalty elsewhere. Use two-sided 95% paired t intervals
over equally weighted seed means conditional on this panel. Assume
independent approximately normal seed contrasts. Other comparisons
are descriptive. The zero frame is out of distribution and subtraction
can remove useful signal. This cannot identify a training cause.

Use Tuldok CPU builds with CUDA hidden, one math thread, 0.15 wall
hours and 0.1 GB output per step. Reproduce from both W17 and W19
pairs of original exports. Verify masks, predictions, control pairing,
scores and earlier raw gaps independently to 1e-8. Require identical
per-family tables. Retain both project histories, evidence and misses.
