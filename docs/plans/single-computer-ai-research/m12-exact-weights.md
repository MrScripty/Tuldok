# M12 · Did a different checkpoint schedule change any weights?

## Protocol before implementation

Repeat the [G30](g30-checkpoint-intervals.md) check on the original
fixed-seed CPU fits. Given the two run IDs and model file names, report
every tensor name whose stored elements differ and the total number
of compared parameters. Ignore serialization metadata and physical
tensor order. Require equal names, shapes and dtypes for a conclusive
match. Distinguish signed zeros, NaN encodings and adjacent int64
values. This tests stored bits. It cannot establish finite weights,
successful training or equivalent predictions.

Compare the two save schedules for decoder model, character flow raw
weights, character flow EMA and plume model. Include the changed
schedule's raw versus EMA weights as a positive control. Cross-check
all verdicts and all per-tensor counts independently. No sampling.
Synthetic regressions must cover a late difference, reordered shards,
missing, reshaped and unknown types, mutation, truncation, selection
and limits. Preserve numerical scans, checkout checks and separate
offline verification. Require a visible failure on an unreadable file.

Compare the live v1 reader on restored backups with direct SafeTensors
using PyTorch and NumPy. Give both direct readers the correct file
paths in advance. Include opening both files, enumerating all tensors,
comparing the raw bytes and collecting names and counts. Give the live
reader the project and full run IDs. Also report the local scan alone
with resolved product roots. Use a warmed Python process with one
call per method before measurement and all 24 method orders per task.
Use the same task files and filesystem cache. Retain outliers. Report
median elapsed time, paired wins and correctness. Require a 10% lower
median than the faster direct reader for a live advantage on a task.
Report scan-only results separately. This does not test human effort
or cold starts. Before the change, time the existing NumPy numerical
scan on these files and check whether it can answer an exact question.

Use Python 3.12, private PostgreSQL 16, hidden CUDA, one math thread,
one CPU for comparisons, 4 GiB client memory, no swap and trusted
local backup copies. Keep original research and checkpoints intact.

## Before a stronger comparison

The first 24 rounds put the decoder live median at 36.445 ms,
against 116.518 ms with PyTorch byte views and 251.215 ms with NumPy.
None of the smaller studies met the target. The live reader might
benefit from the direct readers comparing one byte at a time. Test
three direct alternatives on all five tasks before interpreting that
result. Keep the original study and its conclusions separate.

Use SafeTensors with PyTorch integer views at the original word width,
SafeTensors with PyTorch memory mapped tensors and zero-copy NumPy
views at the same width, and a direct Python reader comparing chunks
by name using the recorded offsets. The last reader only needs to
handle these known valid, unsharded FP32 files. Require exact shape,
dtype, counts and per-tensor agreement with the original byte oracle.
Keep the original live method and order design, including 24 balanced
rounds, 10% target, same paths, CPU, memory and warmup. Compare
against the fastest median in the second study. Record losses too.

## Additional scale check before measurement

Use the M5 writer with 77 synthetic BF16 tensors and a billion
elements on each side. Change the partition from eight to seven
shards. Require identical bytes across every tensor, then flip only
the final byte in the last shard and require exactly block.76.weight
to differ. Require full coverage, no unread values and peak process
RSS below 128 MiB. Run on CPU 4 with hidden CUDA in the same 4 GiB
scope. This checks memory and correctness on known input. It adds
no training or comparative speed evidence.
