# B63 · Can a decoder skip random initialization when resuming?

## Decision before measurement

Use the [B48](b48-restore-overlap.md) trusted step 24 restart directory
on 23f45fec. Keep the original source files, checkpoint bytes and identity
checks. Compare ordinary decoder construction with construction on the
PyTorch meta device followed by to_empty on CPU. Test both Tuldok with
overlapped verification and direct PyTorch with manifest verification.
Only the replay harness will change construction. Keep strict state loading,
AdamW, cosine schedule and deterministic settings. Never train from the
empty model without loading the saved state.

Use CPUs 4 and 6 with one math thread, CUDA hidden, a shared bytecode
cache and fresh interpreters. Warm each method once. Then balance order
and preceding method across four rounds using ABDC, BCAD, CDBA, DACB.
A and B are ordinary and empty Tuldok. C and D are ordinary and empty
direct PyTorch. Keep every time. Record host pressure before launch.
Stop at a trace mismatch on any of steps 25–27, disagreement in the
step 27 model, optimizer, scheduler, cursor or RNG fingerprints, peak
trainer RSS above 3 GiB, or a process timeout of 600 seconds. Limit
the whole group to 4 GiB with swap disabled.

Require at least 10% lower median launch-to-restore time than ordinary
Tuldok to pursue this change. Separately require 10% less median time
through step 27 than the faster direct method to claim a competitive
gain on this task. Report step 25 and peak memory as well. These clocks
exclude staging, post-training state checks and project selection.
This is a shared-host CPU screening experiment. A changed trainer would
require fresh qualification before adoption.
