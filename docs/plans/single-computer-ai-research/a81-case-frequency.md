# A81 · How often did it improve, and by how much?

## Before changing the report

At 411b3ae5 the single-arm before/after report ranks cases by the
average over fits and counts fits by their average over cases. A
researcher cannot read how often each fit improved without going
back to the case data. Steering choice needed a separate script
to find the six controllers where frequency and cost favor
opposite rules.

Return strict improved, worsened and tied case counts per fitted
seed, with gain and loss sizes over the corresponding seed and
case pairs. Orient both metric directions consistently and give
each case one vote after averaging the paired groups. Keep ties
visible and exclude them from conditional means. Do not treat
case counts as independent measurements. Preserve existing
outputs and bounds. Require CLI and Python parity, no new flag,
file read or verification pass and bounded extra memory.

Check both copies each of Steering gate and Steering choice
against raw readings, including the old and fresh average win
and loss sizes, all per-fit counts and the six disagreements.
Check the candidate against a verified read plus independent
counting on ungrouped raw scores using the original revision.
Warm both paths then use six alternating pairs, reversing the
starting order on replay. Measure elapsed and process CPU
nanoseconds and encoded response sizes. Require at least 10%
lower median elapsed time on both copies for any speed claim
on a project. This compares local workflows on a shared CPU.
