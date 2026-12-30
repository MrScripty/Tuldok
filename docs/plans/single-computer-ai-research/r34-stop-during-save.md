# R34 · Stop during a scheduled checkpoint

At 08999d2b the three reference trainers check for a stop after
an update, before starting a scheduled save. A request during that
write can trigger an extra optimizer step and another save. If the
next step is terminal, training can finish without acknowledging
the request. This matters when time to save is limited.

## Protocol before the change

Register a request while the trainer is actually serializing state.
Require exit 75 with a matching receipt for that same scheduled step,
a single write, no final model, no extra updates, and a resumable
checkpoint with the original measured prefix. Preserve requests
during warmup and between saves. Resume from the exact identity and
compare every trace byte and final tensor with direct CPU training.
Exercise all three quick examples. Repeat the stop in a committed
project through the launcher and verify the final product and reuse.

Qualify the new generated reference decoder on CPU with L2 verification
only. Require all eight fits, both engines and both activation modes.
Compare data, training, weights, scores, ranking and saved activation
storage with the previous record. Only source-bound checkpoint digests
may differ. Check the full generated inventory. Hide CUDA, use a
private PostgreSQL 16 socket, one math thread per trainer, CPU 8 for
qualification and 4 GiB without swap per scope. This measures the
work avoided at a particular boundary. It cannot establish competitive
restart performance or a guaranteed deadline.
