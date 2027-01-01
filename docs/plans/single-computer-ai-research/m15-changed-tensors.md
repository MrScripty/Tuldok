# M15 · Compare two different trained decoders

## Protocol before implementation

[M14](m14-read-buffers.md) measured one large decoder with identical
weights. Compare the [R14](r14-checkpoint-lineage.md) local and full
attention decoders at seed 17 instead. Each has 132 stored FP32 tensors
and 50,563,072 stored values. Use [G30](g30-checkpoint-intervals.md)
to check unchanged weights and a changed raw versus EMA image model.
Keep trusted inputs private. Use one logical CPU (4), one math thread,
4 GiB without swap, hidden CUDA and warm filesystem. No training.

At 071d3992 the NumPy reader expands both changed sides into float64
buffers before subtracting, squaring and multiplying. Try retaining the
original views and converting within each arithmetic operation.
Respect the 262,144-value reduction boundaries. Require exact equality
of complete reports, including totals, coverage and nonfinite accounting.
Check BF16, FP16, FP32, mixed and integer encodings and overflow. Retain
short-read and file replacement checks. If the trial misses the gate,
preserve its evidence separately from the release.

Compare full numerical scans with both paths already resolved. Time
the original, the prototype and both mapped M13 controls. Check every
tensor against the independent M13 NumPy calculation using the same
1e-10 relative and 1e-12 absolute tolerance. Include the reads and
all reported reductions. Exclude imports and fixture checks. Warm
each method once and take all 24 method orders. Reverse both orders
and tasks in a second series. Require at least 10% lower median time
on the changed decoder compared to the previous Tuldok scan in both
series, with no slowdown above 10% on either other task. Report the
same 10% target against the fastest direct method separately. Test
the public saved API separately with full integrity checks, clearing
file digest state before each call. Measure sharded scale and peak
memory with the existing eight versus nine shard checker. Report
limited scope. Scan-only timing cannot establish a researcher win.
