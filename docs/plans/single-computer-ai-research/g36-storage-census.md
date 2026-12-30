# G36 · Reduce the cost and lifetime of storage accounting

## Protocol before implementation

The [GPU decoder comparison](https://github.com/MrScripty/Tuldok/pull/585)
flagged continuous monitoring. On 22c49ed6 the CPU rehearsal's
four-phase report took a median 4.86 ms on one fixed post-update
decoder. Profiling 50 reports counted 132,000 tensor visits. Of
744 ms under cProfile, 320 ms were in the tensor reader including
its callees and 86 ms in interval attribution. The recursive visitor
closes over its own function and the entire census. Check whether
disabling cyclic GC retains completed storage tables, including after
a failed traversal. Do not retain tensors, pointers or identities
between snapshots.

Use the G35 CPU decoder fixture after verifying its archive checksums.
Use one CPU, Python 3.12, CPU PyTorch, 5 GiB host memory, no swap and
CUDA hidden. Keep the same public API, every phase, all device and
storage checks, category priority, alias handling, missing values,
traversal limits and live changes. Require exact agreement against the
old reader, a separate byte oracle and the G35 training report.

Compare the original and changed readers with the [G31 reader
test](g31_reader.py) in three fresh processes, ten warmup and 100 timed
pairs each. Reverse reader order every pair. Target at least 10% lower
median report time in each process. Measure Python allocation peaks on
100,000 ranges, disjoint and overlapping. Run every-update monitoring
during actual training with the same six warmup and 50 timed pairs as
G35. Compare to bare steps and report the G35 flags. Distinguish CPU
results from CUDA evidence. Leave GPU work out of this experiment.

## Follow-up before testing every fifth update

The first two pairs of CPU training sessions showed lower total
overhead for the revised reader in both orders. Both revised sessions
still exceeded 2 ms per pair on the median. Check the fifth-step
schedule separately in original, revised, revised, original order.
Use the same controls and require four identical published reports.
Apply the G35 threshold of 5% extra total time per session. Report
every session, including both orders within the sampled subset.
