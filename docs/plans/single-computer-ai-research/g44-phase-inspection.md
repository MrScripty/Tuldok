# G44 · Count live tensors behind short-lived mapping entries

## Reproduction and gates before implementation

[Continuous sampling](g40-qualified-meter.md) missed the paired
2 ms target on CUDA. Recheck the CPU decoder first. At 9b3439de
the fixed four-snapshot reader took 6.04 ms by median under load.
Profiling 50 reports found 132,000 tensor visits and 52,800 mapping
instance checks for 26,400 nested optimizer dictionaries. Profiles
include instrumentation overhead.

The traversal retains integer container IDs to avoid cycles. A mapping
can return a fresh dictionary each time it exposes an existing tensor.
Python may recycle an ID before the end of the walk. A CPU mapping
over 6, 64 and 256 disjoint live uint8 tensors of lengths 1 through N
reported seven bytes each time, with no skipped tensors. The independent
totals are 21, 2,080 and 32,896 bytes. Fix this silent undercount before
pursuing faster sampling.

Use the existing meter API and preserve attribution, traversal bounds,
cycle handling, optional categories and report format. Check inputs,
optimizer state, aliases, repeated samples and reference lifetime.
Exercise the case on CPU without relying on a specific reused ID.
Require exact counts and no retained containers between samples. Measure
the memory tradeoff for many distinct containers. Verify the full memory
suite including real managed trials in isolated CPU storage.

Use the [G40](g40-qualified-meter.md) reduced CPU settings and packed
input after checking the archive. Run current main's decoder code,
Python 3.12 and CPU PyTorch, CPU 6, one numerical thread, 5 GiB host
memory, no swap and CUDA hidden. Compare with the reader at 9b3439de
using [G31](g31_reader.py), three fresh processes, ten warmups and 100
alternating pairs each. Require identical ordinary reports. Investigate
a median slowdown above 5% in any process. Also run the four-phase
training probe with continuous logging in old, new, new, old order,
then both implementations at every fifth step. Use the original checks
for state and timing and retain all results. These are CPU checks.
The CUDA target requires separate candidate measurements.

## Follow-up after the first reader comparison

The first two ratios of medians were 0.9434 and 0.9432, and the
third was 1.0554. In that third process the new reader was quicker
in 83 of 100 matched pairs. Median paired ratios were 0.944 in
both orders. Preserve the original flag. To check the discrepancy,
record both elapsed and calling-thread CPU time over another three
fresh processes. Compare two separately loaded original readers as
a timing control alongside the proposed reader. Rotate all six
orders 20 times after two warmup rotations. Report both the ratio
of medians and the median paired ratio for each clock against both
originals. Verify all reports. Investigate further if the candidate
is over 5% slower on median paired CPU time in any process.

## Results on 1 January 2027

**Keep the accounting fix.** The revised walk holds a reference to
each visited container until its category is complete. It tests for
an ordinary dictionary before checking the general mapping interface
and decides once how to iterate each container. No live references
or IDs pass to the next sample. The regression covers changing the
live tensor set, alias priority between inputs and optimizer state,
and release of temporary wrappers.

All three examples now have the exact expected byte counts. In a
second [independent check](g44_oracle.py), 88 inputs, 32 activations
and 46 temporary tensors shared a 16 KiB buffer. Each lookup wrapped
one of those live tensors in a new dictionary, list or tuple.
Sets of occupied byte indices determined category totals independently
of storage pointers and the interval algorithm. The original reader
disagreed on all 100 draws and the revised reader on none. The rate
of ID reuse depends on Python's allocator.

For a list of 99,999 existing one-entry dictionaries, the original
second control peaked at 8,808,784 Python bytes and the new reader at
10,661,080. That is an extra 1.77 MiB. Both had 160 traced bytes live
after sampling. The first control also paid a small first-use cost.
These numbers exclude the inputs, tensors and native allocations.
Containers created during iteration can cost more because they now
live until the end of that category.

### Fixed model after one update

The original flag remains in the [measurements](g44-measurements.json).
In the three G31 processes the revised reader was faster on 97, 94
and 83 of 100 pairs. In the third process the separate elapsed medians
were 3.839 and 4.051 ms. Dividing two medians loses the pairing.
Neither statistic alone identifies the cause of this discrepancy.

The [follow-up](g44_reader.py) exercised all three reader positions
on the same post-update decoder. Each cell gives the revised reader
divided by the first and second original readers, respectively.
All ordinary reports agreed.

| Process | Ratio of elapsed medians | Median paired elapsed ratio | Ratio of thread CPU medians | Median paired thread CPU ratio |
| --- | --- | --- | --- | --- |
| 1 | 0.9353 / 0.9635 | 0.9421 / 0.9458 | 0.9353 / 0.9635 | 0.9420 / 0.9458 |
| 2 | 0.9544 / 0.9537 | 0.9537 / 0.9535 | 0.9544 / 0.9536 | 0.9537 / 0.9539 |
| 3 | 0.9463 / 0.9455 | 0.9447 / 0.9432 | 0.9470 / 0.9466 | 0.9443 / 0.9424 |

### Instrumented training

All six sessions completed six warmups and 50 timed update pairs
on the 1,803,648-parameter decoder. Each compared identical loss
and gradient traces, RNG, scheduler, model parameters, gradients
and AdamW state. All four-phase reports matched the G40 CPU
reference and each other. The [checker](g44_check.py) applies the
G40 thresholds to the saved observations.

| Reader and cadence | Total time change | Ratio of medians | Median paired ms, all | Median paired ms, sampled | Median logging thread ms, sampled |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original 1, every | +0.65% | 1.1655 | 3.99 | 3.99 | 5.91 |
| Revised 1, every | +9.80% | 1.1182 | 6.96 | 6.96 | 5.46 |
| Revised 2, every | +33.26% | 1.1223 | 6.46 | 6.46 | 6.56 |
| Original 2, every | −4.58% | 1.1438 | 8.32 | 8.32 | 7.58 |
| Original, every fifth | +8.06% | 1.0239 | 0.27 | 10.37 | 7.58 |
| Revised, every fifth | +12.79% | 1.0687 | 3.18 | 6.37 | 7.14 |

All continuous sessions exceeded 2 ms and both periodic sessions
exceeded 5% extra total time. Even the original reader showed a
negative total change with an 8.32 ms median penalty. Other work
shared this host and total times varied widely. The isolated reader
result cannot establish a training speedup. Keep both training
targets open. No CUDA workload ran in this check.

### Repeat

Run the [G36 commands](g36-storage-census.md) with the baseline at
9b3439de, CPU PyTorch 2.14.0, Python 3.12.3 and the G40 reduced
fixture on the Core Ultra 9 275HX. The current training file differs
from G40 in a post-save stop check outside the measured path.
Use old, new, new, old at cadence one and old, new at cadence five.
From the prepared CPU folder, use the following additional checks
with the same CPU affinity, memory limits and hidden CUDA devices.

```sh
plan="$ROOT/docs/plans/single-computer-ai-research"
PYTHONPATH="$OLD" python "$plan/g44_oracle.py"  # expect discrepancies
PYTHONPATH="$ROOT" python "$plan/g44_oracle.py"
for i in 1 2 3
do
  PYTHONPATH="$ROOT" taskset -c 6 python "$plan/g44_reader.py" \
    "$OLD/tuldok_log/memory.py" > "controls$i.json"
done
python "$plan/g44_check.py"
```

### Test history

At 9da08e33 all 18 memory tests passed, including the managed CPU
trials. All 144 related tests passed across reruns. The first run
on CPUs 12, 14, 16 and 18 at reduced priority hit the 60-second
limit in the 1,600-step forecast example. The example passed on
CPUs 0, 2, 4 and 6 at normal priority with the original limit.
In another test a short CPU job received a monitor sample when
the fixture expected none.

On the broader rerun 141 tests passed. All three other cases
were in the simulated GPU guard. Another worktree was concurrently
testing the same account reservation. Two observed admission
conflicts and one stopped before the training PID appeared. All
65 guard tests passed when run separately. The private archive
phase-inspection-2027-01-01 keeps the original failures, timing
profiles, oracle results and rerun logs. The test fixtures are
addressed separately from this storage change.

## Decoder source qualification

The first CI run at aca46d93 refused the bundled memory helper.
The CPU inspection trials above did not qualify the full decoder
against its pinned training and checkpoint comparison. The
[updated inventory](g44-sources.json) differs from the
[prior inventory](r58-sources.json) only in the memory helper.

Eight [new profiles](g44-decoder.json) at aca46d93 matched R58 in
standard and recomputed training. Direct PyTorch and Tuldok each ran
both modes twice in opposite orders. Each fit had 50,563,072 parameters,
48 updates and a save at update 24. Dataset, trace, weights, artifacts,
evaluation, ranking and the checkpoint fingerprint for each mode matched.
The two modes keep distinct continuation keys. Seven profiles recorded
host CPU pressure. Use these observations only for correctness.

On the reference CPU environment with a disposable local database,
repeat outside the Tuldok checkout with a new destination.

```sh
CUDA_VISIBLE_DEVICES='' python -m scripts.benchmark_decoder_recompute \
  /path/to/new-output --core 8 --verify-only
```

The lightweight source test failed before this qualification and
passed afterward without PyTorch. The CPU environment passed 43
decoder tests and 83 related memory, checkpoint and diagnostic tests.
The private memory-qualification-2027-01-01 archive keeps the original
report, independent checks of the generated project and test logs.
