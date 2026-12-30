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

## Results on 30 December 2026

The old reader held each completed storage table in a reference cycle.
With cyclic collection disabled, 100 of 100 census objects remained
alive after their meters were dropped. The revised reader released all
100 immediately on CPython. With collection enabled and an explicit
collection, both released every census. The regression test covers
both successful capture and refusal at the traversal limit.

The reader now sorts one range per storage in place. Disjoint ranges
can be summed directly. For overlapping ranges it measures the union
for each successive set of priority categories and takes differences
between neighboring totals. It collects all storage afresh at each phase.
The two readers agreed with independent ownership of every byte in
25,000 generated layouts, including nested and repeated spans, absent
categories and base addresses above 2^63. In the 100,000-range check,
peak traced Python allocation fell from 20,426,507 to 11,202,384 bytes
for disjoint ranges and from 20,426,499 to 11,202,376 for overlaps.
These peaks exclude input generation, tensor payloads and native memory.

The isolated median time for a four-phase report fell from 4.844 to
3.403 ms, 4.907 to 3.589 ms and 5.183 to 3.655 ms. All three cleared
the 10% target. All timed reports and warmups matched exactly.

### During training

[Raw pairs](g36-timings.json) are nanoseconds. The three reader arrays
compare original and revised. All other arrays compare bare and monitored
updates, with bare first on odd rows. Total change divides the sum of
monitored times by the sum of bare times and subtracts one. The last
three columns give median within-pair differences on sampled updates
only, in milliseconds. Each fifth-step schedule sampled ten timed
updates, five per order.

| Session | Bare median, ms | Monitored median, ms | Total change | Sampled | Bare first | Monitored first |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| before | 31.33 | 36.43 | +22.06% | 5.03 | 6.20 | 4.67 |
| after | 34.36 | 37.05 | +9.88% | 3.15 | 3.23 | 3.06 |
| reverse-new | 32.78 | 37.62 | +13.77% | 4.47 | 4.93 | 4.46 |
| reverse-old | 34.03 | 39.10 | +18.50% | 5.22 | 4.51 | 5.97 |
| fifth-old1 | 33.57 | 34.39 | +3.76% | 5.71 | 5.51 | 7.56 |
| fifth-new1 | 32.79 | 33.22 | +0.68% | 4.71 | 5.31 | 2.88 |
| fifth-new2 | 34.23 | 34.62 | +3.67% | 3.29 | 2.67 | 3.90 |
| fifth-old2 | 33.20 | 32.96 | +0.97% | 5.66 | 4.71 | 5.91 |

Both revised continuous trials cleared the 1.15 ratio of medians
(1.078 and 1.148) and missed the 2 ms target. Every periodic session
cleared 5%, including both original controls. The faster periodic
reader lost one of the two comparisons on total overhead. The bare
rates varied across sessions and other CPU tests shared the host.
Each row represents one training session. All eight matched their
bare controls on training state and random draws, and matched the
archived G35 CPU report. These trials used the reduced CPU shape.
The revised CUDA cost remains open.

## Repeat

Use the [G31 CPU preparation](g31-decoder-probes.md#reproduce).
Export the old memory module at 22c49ed6 and use a separate original
checkout at that revision. From a shared prepared directory containing
the five Python sources, decoder.json and train.bin, use absolute
paths for ROOT and OLD. Keep tuldok_log outside this directory so
PYTHONPATH selects the intended version. Allow one CPU, 5 GiB without
swap, Python 3.12.3 and torch 2.14.0+cpu.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$ROOT:$ROOT/tests" PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
module="$OLD/tuldok_log/memory.py"
taskset -c 6 python "$ROOT/$plan/g36_ranges.py" "$module"
for i in 1 2 3; do
  taskset -c 6 python "$ROOT/$plan/g31_reader.py" "$module" > "reader$i.json"
done
run_meter() {
  mkdir "$1" &&
    PYTHONPATH="$2" TULDOK_MEMORY_REPORT="$PWD/$1.json" taskset -c 6 \
      python probe_cost.py "$1" --device cpu --every "$3"
}
run_meter before "$OLD" 1
run_meter after "$ROOT" 1
run_meter reverse-new "$ROOT" 1
run_meter reverse-old "$OLD" 1
run_meter fifth-old1 "$OLD" 5
run_meter fifth-new1 "$ROOT" 5
run_meter fifth-new2 "$ROOT" 5
run_meter fifth-old2 "$OLD" 5
```

The 151 memory, logging, graph, work budget, decoder, GPU guard and
CUDA trial tests passed on CPU with a private PostgreSQL 16 database.
The storage-census-2026-12-30 archive retains the measurements,
profiles, complete reports and the larger byte oracle.
