# B87 · Prepare an independent, verified copy of a benchmark

## Protocol before optimization

The retained steering studies require a shareable copy of evaluations
and their input trees. At `6c3a5ddc`, `select-products --benchmark
NAME --with-inputs` copies and verifies each run serially. Measure
from a named benchmark in a trusted complete offline export through
a usable new private directory with independent files, exact producer
links and a verified destination. No project database. Keep both
inventory reads and publish the manifest last. No hard links to the
source. Keep handling of hidden and empty entries, link and special
file refusals, short copies and incomplete transfers.

Use B42 CPU lineage exports for decoder, character images and plume.
Include discovery of the input closure, copying, destination hashing
and writing the inventory. Compare the previous and revised Python
APIs, direct Python using shutil.copytree and the same tree digests,
and a four-worker direct version with large datasets scheduled first.
Allow both direct readers to assume a trusted, stationary, well-formed
export. Require byte-identical inventories, digests and distinct
source and destination files. Recheck independently outside timing.
Measure setup and report the range. These timings exclude writing
the clients, starting Python, removal of the test copy and manual
decisions. They do not measure cold storage, crash durability, GPU
throughput or human performance.

Take a baseline before modifying the implementation. Use the same
ext4 filesystem for inputs and outputs, warm filesystem caches, cleared
process digest caches, four CPUs (4, 6, 8, 10), 4 GiB without swap,
one numerical thread, CUDA hidden. Run one warmup per method and
two cycles of four balanced orders per study. Keep all observations.
Repeat with reversed project order and method order. Require at least
20% lower median elapsed time versus the old API and separately
10% lower versus the fastest direct median in both series for
each project. Report misses and any narrower improvements.

## First measurements and follow-up decision

At `9563dcbb` the decoder cleared both targets in both orders.
Images missed the direct target. Plume missed both on the reverse
series. A full queue waits for the oldest submission even if another
worker has finished. This can prevent new work while a large dataset
is being checked. Reproduce the stall with two workers, a held first
transfer and a third transfer that could use the second slot.

Switch to collecting completed work first and repeat the same two
series on the resulting revision. Preserve the original targets
and observations. As a sensitivity check add a direct file-level
control with the same maximum of three workers, scheduling the
largest files first and checking destination bytes in those workers.
Include that control when judging the follow-up. Use two cycles of
a balanced ten-order design for five methods. This is a separate
comparison. Differences between series on a shared machine cannot
isolate the scheduling change.

## Results on 1 January 2027

All three workloads met the 20% improvement target over the previous
API in both follow-up orders. **None met the 10% target against the
fastest direct implementation.** A file-level Python client on
trusted data beat Tuldok in five of six follow-up comparisons. The
initial decoder lead depended on the choice of control.

Medians in milliseconds. Range covers every measured revised API
call. Savings use 100 × (1 − revised median / comparison median).
Run workers copy one whole run each. File workers schedule the
largest files first and hash the copies before the final tree walk.
All controls share Tuldok's tree digest. The specialized clients
assume valid stable inputs. This isolates transfer performance and
says little about research effort or the cost of writing a client.

### Follow-up at `ac992990` with 20 measured rounds

| Order | Study | Old | Revised | Range | Serial | Run workers | File workers | Saved vs old | Saved vs best direct |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| forward | byte-decoder | 64.57 | 34.00 | 25.19–56.02 | 52.90 | 45.38 | 35.07 | +47.3% | +3.1% |
| forward | character-flow | 115.24 | 68.00 | 46.14–131.21 | 92.79 | 74.10 | 59.23 | +41.0% | -14.8% |
| forward | plume-world | 159.73 | 110.06 | 82.91–271.34 | 139.66 | 122.32 | 98.84 | +31.1% | -11.3% |
| reverse | plume-world | 195.72 | 154.85 | 122.17–529.13 | 204.08 | 167.59 | 129.86 | +20.9% | -19.2% |
| reverse | character-flow | 181.69 | 118.80 | 60.08–209.83 | 142.16 | 125.04 | 102.24 | +34.6% | -16.2% |
| reverse | byte-decoder | 156.34 | 103.12 | 52.97–290.21 | 197.17 | 107.79 | 95.11 | +34.0% | -8.4% |

### Initial comparison at `9563dcbb` with eight measured rounds

| Order | Study | Old | Revised | Range | Serial | Run workers | File workers | Saved vs old | Saved vs best direct |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| forward | byte-decoder | 92.54 | 41.23 | 32.97–131.45 | 65.94 | 56.86 | — | +55.4% | +27.5% |
| forward | character-flow | 231.94 | 160.69 | 70.69–268.59 | 191.88 | 161.14 | — | +30.7% | +0.3% |
| forward | plume-world | 188.39 | 133.16 | 115.84–277.0 | 161.90 | 147.27 | — | +29.3% | +9.6% |
| reverse | plume-world | 169.44 | 161.22 | 120.48–264.85 | 197.62 | 117.38 | — | +4.9% | -37.3% |
| reverse | character-flow | 112.84 | 79.13 | 71.85–143.11 | 98.27 | 76.37 | — | +29.9% | -3.6% |
| reverse | byte-decoder | 71.68 | 40.42 | 36.02–71.48 | 55.20 | 54.16 | — | +43.6% | +25.4% |

## Reproduction

[All 864 observations](b87-times.json) include the initial two
passes before implementation, warmups and both comparisons.
Within observations, each series records setup_ns and arrays of
nanoseconds by study and method under ns. Omit index zero for medians.
Loading the previous module and preparing the clients took 11.80,
8.84, 12.80, 8.42 and 9.44 ms respectively in chronological order.
The host was shared and the ranges were wide. The observations do
not establish a causal effect of changing the queue discipline.

Use Python 3.12.3 on the Core Ultra 9 275HX with the trusted private
[B42](b42-saved-inputs.md) archive as ARCHIVE and a new WORK folder
on the same filesystem. The driver expects a lineage directory below
each study. Run the follow-up at `ac992990`. For the first comparison
use forward and reverse at `9563dcbb`, and for before use `c0349a1f`.

```bash
mkdir -p "$WORK/before" "$WORK/tmp"
git archive 6c3a5ddc tuldok_project | tar -x -C "$WORK/before"
export PYTHONPATH="$PWD:$PWD/tests" TMPDIR="$WORK/tmp" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
for series in follow-forward follow-reverse
do
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 4,6,8,10 python "$plan/b87_replay.py" \
    "$WORK/before" "$ARCHIVE" "$WORK/$series.jsonl" "$series"
done
```

Every timed copy passed the separate verification after clearing the
digest cache. Copying the nine decoder runs from ext4 to tmpfs also
passed. Selecting the lottery benchmark with inputs from 576 saved
products recovered all 64 evaluations and 64 fits across eight groups.
Its inventory matched the retained score export byte for byte.
All 155 isolated tests passed across selection, product layout,
integrity, backup, replay, adoption, diagnosis and offline readers.
The private offline-handoff-2027-01-01 archive retains scripts, logs
and the exact test module lists in names0 through names3.
