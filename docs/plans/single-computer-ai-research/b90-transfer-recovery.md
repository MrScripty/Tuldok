# B90 · Recover the original study from two incomplete transfers

## Protocol before implementation

A recipient can diagnose a broken export. Test whether they can
reassemble it offline from another transfer that lacks most of the
study. Keep the originals unchanged. Never train, substitute by name
or publish a partial inventory. Start with the private copies, an
independently kept SHA-256 of the original products.json and a new
destination. Preserve its exact bytes, including all run IDs and
recorded input edges. This covers exported outputs only.

Repeat the [B71 fault](b71-diagnose-exports.md) on disposable copies
of all three B42 projects. Corrupt one byte in the first fit without
changing its size and omit the second fit. Give the recipient a
second transfer containing only the two fits and its own inventory.
No full healthy copy is available to the recovery procedure. Check
the restored inventory, every tree and all four evaluation chains
against the original. Repeat with damage to the shared dataset,
a missing replacement and a second damaged copy. Test mismatched
metadata, changed inventory, links, duplicate options, destination
overlap, failure during copying and recovery of an older v1 export.

Measure from two directories and a trusted digest through a verified
new export. Compare direct Python with sequential and shared parallel
hashing over the same trees. The controls know the nine-run layout
and may trust ordinary files. Include selecting sources, copying and
hashing the destination before publishing the original inventory.
Each method must reproduce the original export. Exclude fixture
preparation, independent post-checks and cleanup. Clear Tuldok's
digest cache before each method. Use a warm filesystem, one persistent
CPU Python process restricted to four logical CPUs, 4 GiB and no swap.
Warm each method once, then run all six orders twice per project.
Report every timing. Require at least 10% less median time than the
faster direct control per project for an advantage. Count unavoidable
transfer bytes separately from computation. This scripted test
cannot measure human recovery time.

## First results and follow-up protocol

All 117 copies including warmups passed the tree and four-root
input checks. All nine unusable transfers failed. Adding the intact
shared dataset restored all three projects. The [first timings](b90-initial.json)
missed the competitive threshold on every project. The shared
parallel control took 34.99, 59.24 and 78.25 ms by median versus
38.98, 76.07 and 85.00 ms for Tuldok, respectively for the decoder,
image and plume projects.

Before another measurement, try scheduling independent whole runs
together. Start datasets first. Limit active workers to the lesser
of four and available CPUs. Recheck destination content before
publication. Compare with a direct concurrent copy-and-verify control
using the same priority and worker count, plus both earlier controls.
Keep the same correctness and speed criteria, one warmup and each
of the 24 orders once for four methods. Repeat in reverse project
order. Keep both results. Do not attribute between-session differences
to the scheduler alone. Recheck with the pending parallel export
changes separately if practical.

## Matched copy schedule

For the shared production implementation use the same bounded
file workers as ordinary product export. Compare this in both
orders using the same 24 permutations, with two refinements for
the direct worker control. Let the worker decide between available
trees concurrently with copying other runs, and use copyfile without
copying file metadata. The export digest covers names, types and
content. Keep the same thresholds. Count the whole-run experiment
separately. Prefer reusing the export code unless both orders show
a consistent loss of at least 10% on some project.

## Decision on 1 January 2027

Use the shared export workers. This [offline recovery](../../contracts/project-folder.md#recover-an-incomplete-transfer)
reuses the existing transfer and final verification path. It checks
the first source only where a choice is needed, while earlier copies
can still be in flight. No project consistently lost 10% against
the experimental whole-run implementation across the two sessions.
Host load varied, so that comparison is indicative only.

[Follow-up measurements](b90-measurements.jsonl) in milliseconds
on an Intel Core Ultra 9 275HX using CPUs 4, 6, 8 and 10, Python 3.12
and warm filesystem caches. Each pair shows forward and reverse
project order. The direct columns use the final matched controls.

| Project | Tuldok | Sequential | Parallel hashes | Concurrent copies |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 20.63 / 25.06 | 37.71 / 46.53 | 28.31 / 34.22 | 18.81 / 23.92 |
| Character flow | 40.23 / 47.89 | 65.73 / 77.81 | 52.13 / 63.82 | 41.48 / 51.40 |
| Plume | 66.35 / 77.88 | 88.31 / 98.86 | 72.53 / 84.02 | 58.17 / 68.86 |

**No project cleared the competitive threshold.** Images saved
3.01% and 6.85%. Decoder took 9.68% and 4.74% longer. Plume took
14.05% and 13.10% longer. The experimental whole-run decoder
appeared to save 14.47% and 14.31% against the earlier controls.
That advantage did not hold with the production implementation
and revised controls. The experiments changed both, so they cannot
attribute the difference to either change alone.

The original two-fit patches, including the inventory, needed
11,939,434 of 42,156,325 bytes for decoder, 12,023,058 of 90,427,472
for images and 67,964 of 112,409,884 for plume. Every method had
these same files. The recipient still needs room for a full output
copy. All 1,317 timed recoveries including warmups across five
batches reproduced the expected inventories, trees and evaluation
chains. Every batch refused the three failure cases on each project
and recovered after adding the shared dataset to the patch.

### Separate CLI check

Recover the pinned [R21 projects](r21-measured-stop.md) and export
current products with lineage. Save the digest of products.json.
Use [the two recorded run IDs](b90-cli.json) for each patch. Remove
the validation run from a disposable copy and flip the first byte
of its largest fit file. With the project database setting removed,
diagnose, restore, then diagnose both copies again. All three restored
exports reproduced the validation input report and the original
inventory bytes. The decoder fault was in a 202,264,728-byte file.
Both inputs retained their previous contents or diagnosis. This
checks output recovery. It does not recover the private run database
or establish checkpoint continuation.

### Repeat

Use the [B71 archives and environment](b71-diagnose-exports.md#replay).
The [runner](b90_replay.py) only alters temporary copies. Run the
first comparison at a3a7adc6 without an order argument. On the
updated tree use the following commands.

```sh
for order in forward reverse
do
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4,6,8,10 \
    python "$plan/b90_replay.py" "$ARCHIVE" "$OUT-$order.json" "$order"
done
```

The private transfer-recovery-2027-01-01 archive also retains the
experimental whole-run implementation, its driver, CLI checks and
test logs. Each batch verified the original archive checksums before
and after. All 93 tests passed across product diagnosis, layout,
selection, saved products, offline evidence and CLI entry checks.
