# R51 · Verify selected saves from successive restarts

## Protocol before implementation

At 6675b8f7, checking a score with `--verify-restores` hashes each
selected checkpoint in series. The [recent review](r43-multiple-saves.md)
can overlap reads from one attempt, but it cannot check a restoration
chain spanning several attempts. Test at most two readers for at
least two selected states of 64 MiB or more on multiple allowed CPUs.
Keep small and single-state reads on the caller. Charge in selection
order before concurrent reads. Never exceed the shared byte budget
or substitute a different save. Preserve order, each error, final
replacement checks and the fallback on a constrained host.

Use the trusted [B48](b48-restore-overlap.md) decoder state at 24.
In three fresh CPU processes, restore 24, 25 and 26 respectively,
advance one update each and save at 25 and 26 under distinct run
IDs. Require exact B48 trace rows through 27, including batch, rate,
loss and gradient. Verify the two selected receipts in child-to-parent
order and the link to 24. Test same-size corruption of either or both
states on disposable copies, a replacement during the other digest,
duplicate selections, refusal to open an over-budget state for hashing,
locks, partial reads, worker failure and thread unavailability.

Measure the selected-file verification stage, from two identified
outputs through the ordered result. Compare 6675b8f7, the candidate
and direct Python with both paths and identities supplied. Give the
control parallel SHA-256 reads on two CPUs. Also test one CPU, plus
one selected plume save at 739 as a small control, 100 calls per
sample there. Warm each method once then use all six permutations
twice with warm filesystem caches. Require identical results on
every clean call. Report median wall and CPU times, range, paired
wins, and process peak RSS. Seek at least 10% less median wall time
on the two-CPU decoder against each baseline separately. Flag other
regressions above 10%. Require peak reader RSS below 64 MiB. Keep
every reading. This excludes run discovery, training, user time and
staging and cannot establish an end-to-end recovery advantage.

Use CPython 3.12 on Linux CPU 4 or 4 and 6, one math thread, 4 GiB,
no swap and CUDA hidden. Keep the trainer package unchanged. Check
the project-facing CLI and Python reports with isolated storage.
