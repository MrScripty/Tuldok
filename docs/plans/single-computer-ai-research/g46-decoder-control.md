# G46 · How much variation is visible with two unmonitored fits?

## Protocol before changing the probe

In the [storage study](https://github.com/MrScripty/Tuldok/pull/722),
one decoder session spent 867 additional milliseconds on updates where
neither path took a snapshot. Researchers need to distinguish a total
time difference from a measurement of the snapshot itself.

Keep the existing paired decoder experiment and ordinary report shape.
Offer one explicit control that runs both fits without any snapshots,
including during warmup. Preserve step order, RNG, synchronization,
state checks and workload. Require a distinct marker, empty sample
and timing lists and no published memory report. The cadence in a
control selects only the positions to compare. Never launch extra
training implicitly. Maintain support for historical monitored data.
Reject inconsistent or incomplete records. Report the contribution
of each group of steps and show both execution orders. No automatic
subtraction across sessions.

Test both cadences, failure cases, signed arithmetic and exact count
and timing identities on the CPU. Recompute the breakdown independently
for all four archived G40 records and eight G45 sessions. Include
malformed controls and records with no actual samples.

On the G40 CPU decoder inputs run monitored, bare, bare, monitored
at every fifth step and then repeat at every step. Pin one thread
to CPU 6 at reduced priority, 5 GiB RAM, no swap, CUDA hidden, no
concurrent trial from this study. Allow 120 seconds per process.
Use the logger at 9b3439de and identical inputs for all eight. Require
exact training checks, the G40 memory report on monitored runs and
no memory report for either control. For each bare pair flag absolute
total variation above 5% at fifth cadence, or absolute median paired
variation above 2 ms or a ratio outside [1/1.15, 1.15] at every step.
These are diagnostics of the experiment's resolution. They cannot
establish a speedup, estimate a population variance from two sessions
or qualify GPU performance. Keep all measurements and failures.

## What the control revealed on 1 January 2027

One of the two periodic controls exceeded 5% with **no snapshots at
all**. Both monitored periodic runs came in under 5%. On this shared
host, two low periodic totals give weak evidence for a reliable 5%
bound. Both continuous monitoring runs exceeded the 2 ms limit. The
corresponding controls stayed inside the median and ratio limits even
though their total times differed substantially between fits.

The [probe](../../../examples/byte-decoder/probe_cost.py) at 642ef311
ran the 1,803,648-parameter BF16 decoder, seed 17, batch two, context
32, one thread on PyTorch 2.14.0+cpu. Each row contains six warmups
and 50 timed update pairs. Columns show the second fit relative to
the first, with execution order alternating. The ratio divides the
two median times. Paired ms is the median of all 50 signed differences.
The last two columns partition the signed total by the requested
cadence, including for controls with no samples.

| Cadence | Second fit | Total change | Ratio | Paired ms | Scheduled sum ms | Other sum ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Fifth | Monitored A | +0.253% | 0.9890 | −0.860 | +38.300 | −32.849 |
| Fifth | Bare A | +11.195% | 1.0072 | +0.275 | +184.810 | +254.359 |
| Fifth | Bare B | +0.242% | 0.9979 | +0.026 | +5.695 | +0.240 |
| Fifth | Monitored B | +2.152% | 1.0375 | +0.058 | +35.696 | +2.294 |
| Every | Monitored A | +32.051% | 1.1323 | +7.237 | +1062.423 | — |
| Every | Bare A | −22.574% | 0.9938 | −0.312 | −1125.547 | — |
| Every | Bare B | −26.688% | 0.9548 | −1.283 | −867.359 | — |
| Every | Monitored B | +15.506% | 1.1912 | +5.784 | +330.139 | — |

For example, the first periodic run added 38.300 ms on the ten
sampled updates. The other 40 updates offset 32.849 ms. Inspecting
the largest absolute gap after seeing the totals also helps explain
the difference between medians and totals. In the last bare control,
step nine contributed −595.373 ms of the −867.359 ms total. All
updates remain in the table. These measurements cannot identify
what caused individual delays.

## Reproduce and verify

All 448 update pairs agreed on traces and RNG. All eight runs passed
the final model, gradient, optimizer and schedule comparisons. All
four monitored memory reports matched G40 by value and the prior CPU
probe byte for byte. No bare pair produced a memory file. The seven
decoder pilot tests passed, including refusal of controls claiming
samples and legacy monitored reports missing samples.

Use the [probe instructions](../../../examples/byte-decoder/README.md#how-much-time-does-a-memory-snapshot-add)
for the two modes. For this CPU replay, copy the G40 CPU recipe,
packed training data and the example's trainer, corpus, model, pilot
and probe into a private directory. Use this checkout as PYTHONPATH.
Set CUDA_VISIBLE_DEVICES to the empty string and all math thread
limits to one. In the order above, create a fresh output directory
per row, set TULDOK_MEMORY_REPORT to a fresh memory.json there and
run the following under the protocol limits. Add `--bare-pair` only
for controls. Use `--every 1` for the second group.

```bash
python probe_cost.py "$output" --device cpu --every 5
```

To inspect the [recorded sessions](g46-sessions.json) offline, run
`python -S docs/plans/single-computer-ai-research/g46_check.py`
from the checkout. The [checker](g46_check.py) also verifies two
G38 and four G40 records against direct column subtraction. During
verification a fresh copy in a separate directory read the eight
raw outputs and the G45 measurements, checking 14 earlier records
in total. It regenerated the recorded sessions byte for byte.
The private archive `decoder-timing-control-2027-01-01` under
Tuldok Research retains logs, machine load and individual outputs.
