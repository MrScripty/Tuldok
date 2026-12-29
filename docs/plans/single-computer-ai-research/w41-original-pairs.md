# W41 follow-up · Does the motion correction transfer to the original pairs?

On the W33 models, the mean sharp squared error gap fell by 0.007119
when we moved forecasts along the command. Both groups benefited.
The primary test missed because the initial gap was uncertain. Test
the same intervention on the original W17 six and W19 twelve trained
pairs without tuning any parameters on either cohort.

Freeze one multiplier per training objective. Average the twelve
sharp along-command coefficients from steps/motion with equal weight,
giving 41/192 direct and 7/24 JEPA. Use the saved step as input.
Shift raw density by this fraction of the prediction's known steering
displacement before computing front strength. Shift the directly
learned magnitude by the same amount. Compare zero, correct,
perpendicular and reversed steering at matched nonzero lengths.

Use both futures for 128 fresh sharp families beginning at 78000000.
Follow the original scoring convention, taking the square root per
field before averaging the two futures within family, then families
within seed. Report cohorts separately with 95% two-sided paired t
intervals on the fixed panel, subject to W41's assumptions. These
cohorts were studied before and share the new test panel.

Primary transfer criterion in each cohort for **each** objective
is lower mean density error with correct steering than with zero,
rotated and reversed steering. Require a positive lower endpoint
for each improvement. Report JEPA minus direct for every score in
both raw and corrected arms. For the original readout question,
define the swing as that difference for derived fronts minus that
for learned fronts. Check whether the corrected swing persists
(positive lower endpoint and point estimate above .01) and whether
the swing shrank (positive lower endpoint for raw minus corrected).
Report both checks even if the density criterion fails. Keep every
seed. A contrast between these two readouts cannot establish the
mechanism during training.

Rebuild with independently retained states, require original
steps/motion IDs to remain active and check all test scores against
an independent reconstruction of both ridge readouts and shifts.
Use the W41 numerical tolerances and resource ceilings per step.
