# B39 · Check the staging change on the qualified reader

At 53cbd9f7 combining B39 with ca736234 repeat all eight L2 fits
using CPU 8 and a 3 GiB ceiling. Keep CPU 4 separate for the same
qualification without B39. These are verification-only runs under
host load. Require exact standard and recomputation fingerprints,
activation counts and validation rankings against R21 as well as
the separately qualified R23. Check interruption and retention of
other edits after successful comparison. Do not upgrade the component
speed results to a whole-workflow advantage.

All [eight fresh fits](b39-decoder.json) at 50,563,072 parameters
completed 48 updates in each of the two engines and both training
modes, twice per combination. The only differences from R23 in the
report were core selection, generated project hash and trial-specific
observations. Both restart payload digests, the scientific results and
32-case validation rankings matched R21 and R23. The generated code
inventory reverts exactly to R23 by replacing only the checkpoint
module digest. The corresponding [component measurements](b39-staging.md)
use a separate checkout and include a missed plume control.

Repeat the [R23 protocol](r23-decoder-reader.md) with CPU 8 for the
fits and CPUs 8 and 10 for the recovery. Use a fresh directory and a
separate database. The timing samples under host load provide no
evidence for a speed comparison.
