# B100 · Recover a selected evaluation when neither transfer is complete

## Protocol before implementation

At 32d65dc3 selection needs all declared run directories, even
when requesting one score. Recovery with a second transfer requires
all original runs. A recipient investigating a single regression may
have the score and a separate copy of its damaged fit but no way to
fetch unrelated fits. Test the actual validation chains in the three
[B42 pilot exports](b42-saved-inputs.md).

Start from the original inventory with a separately recorded SHA-256.
Change one byte in the first evaluation's fit and remove an unrelated
fit from a disposable copy. Supply the first fit alone in the patch.
The original score and its dataset must be retained unchanged.
Require ordinary whole recovery and ordinary selection to fail.
With both sources and explicit recovery, selecting that evaluation
with inputs must reproduce a clean selection byte for byte. Read no
unselected trees. Refuse missing inputs, changed metadata, wrong pins,
changed membership, invalid selectors, links and broken replacements
without publishing. Keep the original inventory pin separate from
the new subset's digest. Include CLI and Python, offline only.

For the same fault also supply both fits. Compare direct selected
recovery with full Tuldok recovery then selection, and two direct
Python readers. Both controls know the trusted layout. They must
resolve inputs, choose sources, copy and verify all selected trees
and publish the same subset. Use serial copying and the mixed file
workers from [B98](b98-small-outputs.md). Time from the two transfers,
inventory pin and score ID to publication in a persistent process.
Exclude fixture setup, extra independent checks and deletion. Clear
process digests between methods. Run a warmup then all 24 orders per
project, reversing study order for a second pass. Record all timings.
Require the exact selected inventory, output digests and saved-input
trace. Seek at least 10% less median time than two stages, and
separately than the faster direct control, in both passes per project.
Report bytes written. Compare the same subset against direct clients.
Full recovery also delivers extra outputs.

Use Python 3.12, CPUs 4,6,8,10, one math thread, 4 GiB without swap,
warm local storage and hidden CUDA. Touch only disposable copies.
These timings cannot establish GPU continuation or researcher time.

## Results on 1 January 2027

**All three pilots recovered the selected chain with the first fit
alone in the patch.** The original export still lacked the second fit.
Both ordinary selection and whole recovery refused. At 0a0dc34b the
[CLI procedure](../../contracts/project-folder.md#recover-only-the-evaluation-you-need)
produced the same score, fit and dataset as a clean selection. Each
subset has a new inventory digest. Recovery now checks the original
pin before attempting to decode the inventory, including for whole
transfers. On 32d65dc3 a damaged inventory could instead produce a
JSON error before any comparison to the trusted digest.

For timing we supplied both fits to allow full recovery. The table
gives median milliseconds excluding warmups. Two stages means
recover the full export, then select the score with inputs. Mixed
uses three file workers and the caller. Positive percentages mean
time saved by selected recovery.

| Study | Order | Selected | Two stages | Serial Python | Mixed Python | vs two stages | vs fastest Python |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | Forward | 16.31 | 35.95 | 23.73 | 15.71 | 54.63% | −3.81% |
| Decoder | Reverse | 17.36 | 41.44 | 25.14 | 16.86 | 58.10% | −2.99% |
| Images | Forward | 35.00 | 74.84 | 47.81 | 34.63 | 53.23% | −1.07% |
| Images | Reverse | 47.47 | 104.35 | 65.78 | 49.59 | 54.50% | 4.27% |
| Plume | Forward | 49.07 | 102.11 | 62.57 | 49.46 | 51.94% | 0.78% |
| Plume | Reverse | 65.29 | 139.38 | 83.60 | 66.13 | 53.16% | 1.28% |

The selected copies wrote 24,236,157, 65,430,199 and 88,247,702
logical bytes respectively. Two stages wrote the same subset plus
42,156,325, 90,427,472 and 112,409,884 bytes for the original export.
The direct readers also wrote just the subset. They used Tuldok's
tree hash, assumed trusted regular files and knew the schema.
**No pilot cleared the competitive target.** The next comparison
should include identifying which score and upstream run to request.
The score ID here was supplied to every method.

All 600 timed copies including warmups passed inventory, independent
file SHA-256, directory and saved-input checks. Both input transfers
retained their bytes. The [raw timings](b100-times.json) use one
array per method, warmup first. The remaining elements follow all
permutations of the method names in their recorded key order.
Other CPU work ran on this host. Compare within each pass.

## Larger weights and replay

On [R21 outputs](r21-measured-stop.md) the
[second check](b100_weights.py) recreated the original inventories
from [B90](b90-cli.json). With the score missing and the largest
fit file damaged, a one-fit patch recovered each fit and its inputs,
including the 202,264,728-byte decoder file. Each output file
matched an independent hash of the retained run. The
[receipts](b100-weights.jsonl) record the pins and selected runs.
This checks saved weights and their provenance. It does not measure
the time to resume training.

Run on trusted private archives with space for disposable copies
and a configured local project home. No database is needed.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD" PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
for order in forward reverse
do
    systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
      nice -n 10 taskset -c 4,6,8,10 python "$plan/b100_replay.py" "$B42" "$order" > "$order.jsonl"
done
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2 python "$plan/b100_weights.py" "$R21" "$B90"
```

The private transfer-speed-2027-01-01 archive includes the logs and
full order records. B42 checksums passed before and after. The
13-module suite passed 182 tests against private PostgreSQL 16.
The final 49 selection and layout tests overlap that set and include
two additional checks for v1 exports and incompatible CLI options.
The documented shell workflow reproduced all three traces.
