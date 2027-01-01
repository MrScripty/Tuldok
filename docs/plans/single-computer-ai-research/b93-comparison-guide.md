# B93 · Recover a validation comparison from the saved design

## Decision before implementation

At de3bdd45 the offline seed reader requires a benchmark, metric,
seed key and ordered arm labels. The B42 exports include a design in
the Git tree at evaluation time. The three original designs expanded
to byte-identical recipes and validation definitions in a preliminary
check. The study recipient should not have to infer assignments from
names or know whether window, scatter and gated use numeric labels.

Add a saved matrix route to the seed CLI and Python interface. Given
the project, export and repository-relative design name, use the
evaluation commit and historical templates to recover the validation
metric, control, candidate names, seeds and subjects. Require an
unambiguous validation panel or an explicit benchmark. Recreate
the generated definitions and match every byte. Verify all input
trees and fit links, including earlier fit revisions. Keep explicit
selection for ordinary comparisons. Refuse drift, partial coverage,
unexpected assignments, ambiguous metadata and missing lineage.
Never read current edits as the historical design, execute project
code, open a database, inspect final results or claim compute
compliance, independence or a scientific pass.

## Comparison before timing

Start each method with the same B42 project path, saved directory,
trusted inventory digest and design filename. Identify the primary
validation question. Return the ordered run IDs and fit IDs, direction,
mean candidate score minus control score in the metric's units,
effect per seed, number of cases worse and five worst affected cases.
Require exact identities, order and counts, absolute numerical
agreement within 1e-12 and zero changed source files.

Compare with the ordinary explicit Tuldok reader after resolving the
labels from Git, and direct Python using the same historical lookup
and full output and input verification. Include lookup, reduction and
answer encoding. Also measure a prepared Python reader with labels
already supplied, separately. Use trusted stable archives, clear
process digest caches, keep filesystem caches warm and omit imports
and writing the readers. Rotate all 24 method orders after one warmup
per method. Reverse study and method order in a separate pass. Run on
CPUs 4, 6, 8 and 10, one numerical thread, 4 GiB and no swap with
CUDA hidden. A speed advantage requires 10% lower median time than
the fastest applicable control on both passes. Report misses. Count
manual fields separately. These are automated CPU pilot tasks, not
evidence of human performance or full candidate acceptance.

## Follow-up after the first run

All 600 answers agreed with direct reduction. In the first order the
new reader took 45.7, 66.3 and 118.6 ms by median for decoder, image
and plume. Separate Git processes read the saved panel and each
template. In the reverse order the decoder measurements coincided
with heavy CPU contention and reached 743.3 ms. Keep that series.
Batch the bounded historical templates and panel, prefetch the
generated recipes and repeat both orders with the original gates.
Compare access counts independently of latency. The new run cannot
isolate the effect of batching on a shared host.

## Findings on 1 January 2027

The [saved matrix reader](../../contracts/script-v1.md#recover-a-saved-matrix-comparison)
recovered the primary question on all three [B42](b42-saved-inputs.md)
CPU pilots. Given the same project, export and pin, one design path
replaced six explicit CLI values on each pilot. Those values were
the benchmark, metric, setting name, two ordered labels and label
type. The explicit timed control looked them up automatically.
This measures required arguments. We did not time a researcher.

| Candidate minus control | Metric | Mean | Cases worse on average | Worse on both seeds |
| --- | --- | ---: | ---: | ---: |
| Decoder local minus full | nll | −0.000186365 | 14 of 32 | 2 |
| Image gate minus add | energy | +0.000037947 | 10 of 10 | 6 |
| Plume scatter minus gather | endpoint | −0.024484034 | 0 of 12 | 0 |

Lower was better on each metric. The decoder mean hides opposite
effects on seeds 17 and 29. These are descriptive validation
comparisons with two seeds each. They cannot select a winner for
the full GPU studies.

## Timings and decision

**The competitive timing target was missed on all three pilots.**
Each pair of numbers gives forward and reverse medians in ms.
The integrated run includes the shared reading budget from
[PR 704](https://github.com/MrScripty/Tuldok/pull/704).

| Pilot | First matrix | Batched matrix | Integrated matrix | Integrated explicit | Python with lookup | Prepared Python |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 45.7 / 743.3 | 24.3 / 64.2 | 33.9 / 40.9 | 26.1 / 31.9 | 19.8 / 20.5 | 15.9 / 17.2 |
| Image | 66.3 / 54.0 | 42.4 / 117.6 | 44.9 / 69.0 | 40.8 / 56.8 | 33.0 / 47.3 | 31.0 / 42.2 |
| Plume | 118.6 / 112.7 | 64.2 / 90.4 | 71.1 / 90.7 | 66.1 / 82.9 | 57.8 / 71.6 | 58.4 / 75.4 |

The [raw series](b93-times.jsonl) retains all four methods on every
version, including the warmup at index zero. The first prototype
used 15 Git calls per pilot. Batching reduced that to seven in both
later runs. System load varied between and within series. The
measured differences cannot isolate batching from contention.

All 1,800 encoded answers matched the direct reduction byte for byte,
including 72 warmups. Python shared Tuldok's tree hashing code and
independently reduced the measurements. It assumed the known pilot
layout, a complete two-arm panel with one changing field and one
reading per case. It trusted the labels. The matrix route also
reconstructed the panel and recipes from the Git templates, checked
schema and assignment, and applied bounded reads. None of the timings
include writing a reader or locating an archive. Keep the design
route for recovering intent. It saves manual choices and adds
validation at a measurable cost.

## Recheck

Use a trusted copy of case-regressions-2026-12-29 with a lineage
directory under each project and separate Git clones named
byte-decoder, character-flow and plume-world. The [replay](b93_replay.py)
pins the three inventories. On the Core Ultra 9 275HX, run from the
repository root in the CPU environment under the limits above.

```sh
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \\
  nice -n 10 taskset -c 4,6,8,10 python \\
  docs/plans/single-computer-ai-research/b93_replay.py "$archive" "$clones"
```

On separate disposable copies, changing a byte of a score, training
output or validation dataset produced nine refusals. Restoring each
file recovered the exact original report. The Python driver for
PostgreSQL was unavailable during these checks. CLI JSON agreed
with both automatic and explicit benchmark selection on all three
studies. Twelve incompatible CLI selections failed without emitting
a report. The original 865 archive checksums passed and the three
Git clones remained clean.

The protocol at c6ec508c used the provisional number B92. That
number went to a separate diagnosis study on main. The first
prototype is retained in the private comparison-guide-2027-01-01
archive. The batched reader is at 7588a544. At 74ec6b68, 75 matrix,
offline and CLI tests and 124 related tests passed on the integrated
reader. The three-arm regression reverses seed order and checks
that requesting one ranked case still charges the complete panel.
