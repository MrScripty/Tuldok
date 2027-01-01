# G49 · Where did a training-time forecast go wrong?

## Protocol

The [scheduled decoder exercise](https://github.com/MrScripty/Tuldok/pull/756)
overpredicted elapsed time by 23–114%. For its first verified run,
10.232 of 13.750 excess seconds fell outside the measured window.
At 8b35e07e an actual check separates the window from that overhead.
A compute verification shows only the overall time error in the CLI.
Can the existing reports also explain the rest of the difference?

Use the same observations and forecasting rules. Give the signed
differences for data waits, compute, unassigned time inside the window
and each named phase, with the estimated and observed seconds.
Scale non-phase durations by work units. Scale phase time by completed
occurrences including skipped terminal boundaries. For repeats use
the same median ranks and tie weights as total time. Preserve current
target checks, refusal of mismatched controls and older response readers.
Do not infer contention, GPU kernel time or causation from the split.

Require agreement within 1e-9 seconds on all three scheduled CPU
verifications, twelve single or repeated forecasts from [G9](g9-calibration.json)
and the three costed forecasts from [G7](g7-verified.json).
Report actual coverage by archive. Compare against direct calculations
including residual time, exact rank weights and both signs of error.
Require existing output fields to compare equal. Include unequal work
per step for uncounted logs, collisions between phase and category
names, a phase omitted at the target boundary and an even median with
ties. Check CLI, Python and both workspace widths with CPU-only trials,
CUDA hidden and a disposable PostgreSQL cluster. No new fit is required
to diagnose the three existing forecasts.
