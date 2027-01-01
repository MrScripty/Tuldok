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

## Additional protocol before parallel work

The first complete forward order missed the changed-decoder target.
A prototype with direct views also required more time on FP16 in
an exploratory check. Keep the existing conversions. Test a bounded
helper processing one full piece while the caller processes another,
only for large NumPy scans with at least two CPUs available. Retain
the existing file handling, limits and exact arithmetic order, including
for changed BF16 values and nonfinite inputs. Check refusal of a file
replacement, worker exceptions and unavailable workers. Require no
more than one outstanding task and under 128 MiB peak process RSS
on the billion-parameter checker.

Repeat both orders on CPUs 4 and 6. Include worker launch and join
in every call. Give both direct methods two threads on the same CPUs.
Use mapped PyTorch tensors as NumPy arrays with one task per tensor,
either measuring with einsum or computing float64 dot products in
blocks of 65,536 values. Include each file open and the per-layer
results. Direct methods can assume stable, finite FP32 files. Keep
one BLAS thread per task. Use the same M13 accuracy checks. Report
both the faster parallel control and the faster of the one-CPU
controls. Repeat the saved API check separately in each series.

Require the same 10% reduction against released Tuldok on the changed
decoder in both orders. A second gate applies to unchanged decoder
and image. Flag more than 10% slower in both orders on either task.
Check that the one-CPU and small scans avoid creating a pool.
Report each miss, including the 10% competitive target. These
exploratory comparisons use a shared desktop, with other activity
on the GPU. No device load is requested by the benchmark.
