# R56 · How much does checking for leftover processes cost?

## Protocol before implementation

A CPU profile of 15 warm validation-to-checkpoint checks on a
restored plume project spent 212 of 306 ms checking for leftover
processes. The profile included a proposed confirmation check.
Isolate the process scan on merged main d7ec7b7c. Preserve exact
run membership, ownership, exit handling, sorted results and run ID
validation. Never cache a process list or alter cancellation, reaping
or signaling. Exercise nonmembers, disappearing processes, zombies,
identity changes and actual child processes.

Use [R44](r44-score-checkpoints.md) with the three recovered R21
projects and original answers. Compare the previous and updated
readers and direct Python, one warmup each and two passes through
all six orders. Include opening, lookup and hashing. Use one logical
CPU, warm filesystem caches, 4 GiB and no swap. Require all answers
to agree and a 10% median reduction for both smaller projects,
without a 10% slowdown on the decoder. Report the same 10% target
against the direct reader separately. Check live process membership
with a fresh process before and after this measurement.
