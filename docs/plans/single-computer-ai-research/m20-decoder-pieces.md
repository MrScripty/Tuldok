# M20 · Can two independent reads speed up a decoder comparison?

## Decision before changing the reader

Start from ce7fb01f. The prior three-helper trial in PR 775
missed its adoption rule. The caller spent more time in reads
as calculation workers were added. Test one helper that reads
and reduces a full piece while the caller does the same for its
neighbor. Use positional reads into separate reusable buffers.
Keep at most two pieces of each model for these pairs. Leave
tails, small scans, single CPU and other engines serial. Check
short reads, exceptions on either thread, descriptor lifetimes,
file replacement, failed helper startup, mixed precision, nonfinite
values and exact equality with the prior report. No mapping of
untrusted files or new runtime dependency.

Use the unchanged m19_replay.py from PR 775 with the M15 inputs
and four direct controls. Verify both source archives before
and after. Use the original M13 tolerances of 1e-10 relative or
1e-12 absolute, compare all tensors and totals and require both
producer records for saved comparisons. Run both orders once,
even under host pressure. Record pressure for context. Clear
digest caches between answers. Use CPU PyTorch 2.14.0, NumPy
2.3.5, Python 3.12.3, SafeTensors 0.8.0, one math thread, no CUDA,
four CPUs (2, 4, 6, 10) and 4 GiB without swap. Exclude imports,
fixture setup and correctness checks. Warm up once before two
sets of six balanced rotations, reversing for the second process.

Keep the change only with at least 10% less median elapsed time
on the changed decoder scan in each order, at most 30% more median
process CPU there and no other task over 10% slower in both orders.
Require at least 10% less median elapsed time than the fastest
direct method on the complete saved task in both orders to claim
a competitive win. Before adoption repeat the M17 precision,
150M and billion-value checks under 128 MiB peak RSS.

## Pair result and second protocol

The [pair trial](m20-pair.patch) saved 5.74% and 8.65% on the
changed decoder. It missed the adoption rule. Its complete saved
comparison was 16.15% and 8.24% slower than the fastest direct
reader. Keep both observations. With these 132 tensor shapes the
trial submits 80 pieces and waits after each pair. Most of the
work could instead proceed independently.

Try a single submission for the first half of the total values,
rounded to a piece boundary within the crossing tensor. Each thread
opens its own streams. Preserve all file checks, merge in file order
and keep the serial path for small scans and unavailable helpers.
Use the original read and reduction code. Check that a single large
tensor can still use the helper, including a split with a short tail.
Both workers must finish before returning a result or a refusal.
Use the same driver, environment and every original threshold against
ce7fb01f. Run two fresh series regardless of the first result.
This trial changes scheduling and buffering together. Attribute any
difference to the combined change only.
