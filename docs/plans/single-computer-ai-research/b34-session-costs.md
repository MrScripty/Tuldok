# B34 · Compare recovery cost across matched launch rounds

The [rate floor](b30-session-rates.md) in 172f13af accepts only
higher-is-better observations. The restart benchmark measures elapsed
seconds. Turning time into a reciprocal speed can change ratios of
medians with an even number of sessions. The paired mean interval
answers another question. Keep the original positive observations
and support a ceiling on the ratio of medians.

Before testing, fix the following requirements. Use the existing local
session comparison, input inventory and unit of analysis. Accept one
explicit pair of lower-is-better measurements, a positive ratio ceiling
and an expected session count. Preserve every rate check and unrequested
report. Separate strict improvement, inclusive threshold, and individual
misses. Withhold the median on an incomplete panel. An observed miss
still refutes an all-sessions claim. Reject reversed direction, mixed
criteria, missing labels and nonpositive or unrepresentable values.

Test the existing B12 restart records first. For each study and
engine compare Tuldok with both PyTorch and Accelerate independently.
Use the full new B33 measurements when available. Compare their
primary endpoint with a ceiling of 0.90 over all three paired rounds.
Passing both median checks is equivalent to clearing that threshold
against the faster baseline. Require independently calculated ratios
within 1e-12, exact decisions and consistent CLI and Python reads.
Retain original run IDs, response bytes, missing-round refusals and
a no-rebuild check in the local study. Keep these as measurements
of this machine. Three rounds cannot establish a general speedup.
