# B64 · How long until the decoder makes progress after staging?

## Questions and decision rules

At 2a10bdf3 the restart comparisons exclude copying a checkpoint into
private storage. The [first allocation trial](https://github.com/MrScripty/Tuldok/pull/606)
also omits Accelerate. Test whether the empty decoder still gains 10%
on **median time through update 27 including staging**, compared with
ordinary Tuldok. To claim a competitive improvement require 10% less
time than the fastest median of four controls. Keep the two decisions
separate. Report restoration, first repeat, catch-up and first new
update with and without staging, all rounds, CPU and I/O pressure
and peak trainer RSS.

Use the trusted [B48](b48-restore-overlap.md) 50.56M CPU decoder
at update 24, including the generated source files and reference
trace, on CPUs 4 and 6 with one math thread, CUDA hidden and
Accelerate 1.16.0. Retain the checkpoint identity checks. Convert
the same state to Accelerate format once outside timing. Verify
the model, optimizer, scheduler, RNG, key and step across conversion
and at update 27. Compare steps 25–27 exactly against the original
uninterrupted trace. Stop on any difference, peak trainer RSS above
3 GiB, or a child timeout of 600 seconds. Use a 4 GiB scope without
swap and a fresh Python process per launch with shared bytecode.

Use ordinary and empty allocation on **each** of managed, direct
PyTorch and Accelerate. Materialize the empty model on CPU from meta
before constructing AdamW. Keep strict loading, RNG restoration and
the original trainer for all methods. For managed launches start
the clock before receipt inspection, stage a separate verified
checkpoint with the production copy routine and resume from that
copy using overlapped setup. The two external readers use verified
manifests in place. Supply the same selected source to everyone.
Exclude discovery, admission, full project launch, later publication
and post-timing fingerprinting. This measures a specific recovery task
and cannot establish an end-to-end researcher advantage by itself.

Warm each method once. Use the Williams order 0 1 5 2 4 3 and its
five rotations by method number. Keep every observation on this
shared workstation, including busy starts. Use no pressure filter
for this comparison. Keep it separate from the quiet-start repeat.
Require a timed pass on all six methods in each of the six rounds.
