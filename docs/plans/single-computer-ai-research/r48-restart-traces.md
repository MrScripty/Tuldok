# R48 · At which training update did a restart diverge?

## Decision before implementation

At 03526335 the three reference trainers write step, loss, gradient
norm, learning rate and batch identities or offsets to trace.jsonl.
The recovery benchmark notices a changed prefix or suffix. It cannot
locate the first difference or attribute it to a particular attempt
in a long chain. A successful restoration receipt alone cannot show
that the next samples or updates agreed.

Add one CLI and Python check starting from a completed run, an
uninterrupted control trace and an explicit final step. Follow the
recorded checkpoint selections and compare every row including work
discarded after the last good save. Report the first difference by
step and field, separate replayed work from the retained trajectory,
and preserve source digests. Check the complete input before reporting
a result. Reject gaps, partial lines, non-finite values, invalid chains,
unconfirmed restores, file replacement and missing evidence. Allow only
explicit field-specific numerical tolerances. Keep step numbers, sample
IDs, integer offsets and arrays exact. Never deserialize model state,
run a trainer or infer why the first differing observation changed.

Use two levels of verification. Test controlled faults including a
three-attempt chain and interrupted work already superseded by a
different attempt. Then recover the three trusted R21 CPU projects
into clean local storage and the ordinary R45 interruption with
repeated work. Recheck their receipts and compare against the original
direct PyTorch controls. Require agreement on every step, exact
attempt and checkpoint identities, no new fits, and detection of
separate first-resumed sample, schedule and loss changes. Change
disposable copies only. Cross-check with a separate direct reader.
Bound each client to 4 GiB on two CPUs with CUDA hidden and no swap.
Treat these as correctness checks. Timing a known trace would exclude
finding the control and cannot establish a researcher speed advantage.

## Additional scale check before measurement

Stream a synthetic log for 100,000 updates with a restore at 50,000,
a parent ending at 60,000 and a single changed offset at 99,999.
Use a separate CPU process and prebuilt traces totaling over 24 MiB.
Require 10,000 repeated updates, the exact changed field, step and
attempt, and less than 16 MiB additional Linux peak RSS over the
process high water mark immediately before comparison. Record the
absolute peak as well. This exercises the streaming reader in isolation.
