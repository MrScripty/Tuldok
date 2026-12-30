# G29 · How many complete steps fit before a pilot limit?

## Before implementation

At f23af26c a researcher can see independent estimates for a requested
duration, the pilot wall limit and output at a chosen target. When
checkpoint replacement would exceed the disk limit they must keep
trying smaller targets. Give one estimate for the largest complete
timed step count within all three constraints. Keep every existing
estimate and saved limit. Apply the same serial replacement allowance
as [G26](g26-rotation-reserve.md). Use recorded observations only.

Check both retained G26 trials from the one-step pilots. Require a
one-step capacity at 3 MiB and at least two steps at 5 MiB. Compare
these predictions with the recorded exit states and last readable
saves. Check the G10 decoder and G23 image pilot against a separate
step-by-step calculation on CPU. Use exact integer boundaries, a
one-byte shortfall, rotating saves, skipped final writes, growing
output, missing measurements and limits beyond the JSON count range.
Require exact step and unit agreement. Compare the browser download
with the CLI at both widths and verify the displayed capacity.
No additional training on the desktop GPU or deliberate drive filling.
