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
