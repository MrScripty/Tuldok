# B88 · Does either arm benefit from the change?

[Steering schedule](https://github.com/MrScripty/Tuldok/pull/695)
needed per-arm effects for five comparisons. The between-arm gain
in the existing reader answers which controller improved more. A
positive gain can also mean both worsened. Reconstructing effects
from separately rounded levels can lose small paired changes.

At 7d2b4389 add a descriptive by-arm mode to the existing paired
change selection. Keep the between-arm report and add both individual
improvements, by-seed values, direction counts and range after
dropping one seed. Use the existing alignment, unit and direction
checks, subtract before averaging and keep earlier response shapes
and independence assumptions unchanged. No new commands or tests of
significance. Require parity for Python, discovery, CLI and JSON.

Check both steering schedule exports against their independent
verifiers. For all ten effects compare means, 320 by-seed values and
leave-one-out bounds to 1e-12, signs and ties exactly. Require no
extra result reads or verifications over describe. Measure compact
response cost. Check unequal group counts, lower-is-better and
higher-is-better conventions, cancellation in rounded levels, multiple
pairs, refusal behavior and compatibility with the pending subset
and budget changes.
