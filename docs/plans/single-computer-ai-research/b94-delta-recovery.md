# B94 · Check an incomplete transfer against an independent inventory

## Decision before implementation

At 9b3439de a recipient with the original inventory digest can check
one benchmark or restore the whole transfer. Diagnosis itself cannot
require that digest. A rewritten inventory could describe the wrong
files and direct a recipient to recover the wrong runs.

Add an optional SHA-256 of products.json to whole-export diagnosis in
the CLI and v1. Check the exact bytes before interpreting them or
touching any run. Preserve the final inventory and membership recheck,
tree and upstream conditions, and existing unpinned reports. Reject
invalid, mismatched and repeated pins with no findings. Distinguish a
matched inventory with broken files from an inventory mismatch. Check
CLI, Python discovery and post-read changes on temporary copies.

The [B90 CLI trial](b90-cli.json) required over 202 MB of replacement
runs for a one-byte decoder change and a missing score. Test a bounded
alternative using stock rsync and the same two faults. Reassemble
the three trusted exports from the B90 inventory bytes and the R21
archive products. Require the separately recorded B90 pins and all
original validation input chains. Alter disposable copies only.
Keep file size and modification time unchanged to test quick checks.

On the same ext4 volume transfer each trusted source into a new private
directory using a damaged copy as rsync's alternate basis. Compare the
local whole-file default with forced delta transfer, both with content
checks. Include a quick-check negative control. Compare sender plus
receiver bytes reported by rsync, literal data and elapsed time through
pinned whole-export diagnosis. Include a direct rsync control without
Tuldok verification by timing the transfer phase separately. Compare
also with B90 patch sizes, which exclude protocol overhead. Check
the original validation chains independently and confirm neither
source changed. Require exact inventory bytes, all trees and all input
links. A changed inventory or remaining damage must block acceptance.

Use one warmup per mode then four alternating paired rounds per study
on a warm filesystem, CPUs 4, 6, 8 and 10, a 4 GiB memory cap, no swap
and CUDA hidden. Clear process digest caches between methods. Count
local processes only, without networking. Recommend delta transfer for
a project if it reduces median combined protocol bytes by at least
10% against the checksum whole-file control. Report slower cases.
Byte savings cannot establish a time advantage over direct tools.

## First results and follow-up decision

Checksummed delta mode reduced median protocol bytes 99.91% on
the decoder, 70.21% on images and only 1.02% on plume. The missing
plume validation product accounts for most of the request. It contains
24 ground truth fields that the recipient already holds inside the
intact validation dataset. The fit is damaged. Do not run it or
substitute another score.

Before measuring a second pass, make an optional rsync basis for
the missing plume validation score using the surviving dataset
identified by the original input link. Verify the inventory and
the dataset before opening arrays. Emit only the known reference
fields into a fresh directory outside the damaged copy. Test wrong
inventory, missing or changed dataset, unexpected split, refusal of
existing destinations and matching reference bytes. Check the final
export against the original pin and chains. No reconstructed field
may be accepted on name or shape alone.

Compare the ordinary checksum delta command with and without a
second copy destination, and repeat both with stock zstd compression.
Include producing the reference basis and pinned diagnosis on its
path. Give both controls the advantage of skipping preparation.
Run one warmup each and all 24 permutations on the same machine and
limits. Require 10% lower median protocol bytes than the smaller
control and report any local slowdown. Measure all steps including
preparation separately. Clear the digest cache before the final check.
This follow-up uses a known fault and does not establish performance
on other transfers.

## Decision before measuring a bandwidth limit

The best standard transfer sent 6,944,356 bytes, and the version
with local fields sent 4,623,910, a 33.4% reduction. Total local
time through diagnosis rose from 148.12 to 164.37 ms with compression.
Check whether this tradeoff reverses on a bandwidth budget.

Use rsync's own 12,207 KiB/s limit (about 100 Mbit/s) on the same
local copies. Repeat all four methods. Keep the previous endpoints,
warmups, CPU and memory limits and correctness checks. Report all timings, including
elapsed time through verification. Require 10% lower median time than the faster
of the two rate-limited stock methods. Also compare against a
specialized NumPy control that has the same scene layout, dataset
and run IDs in advance, and emits the same fields without checking
the receiver first. Give that control compression. Include it in
the same experiment with ten balanced orders, one warmup each. Treat the quicker
of the three controls as the competitive threshold. This check
excludes startup and does not simulate network latency. Keep the
unthrottled results in view.

## Results on 1 January 2027

**Use the independent digest when deciding what to repair.** In all
three quick-check trials rsync restored the missing score and silently
kept the changed fit. Diagnosis identified the changed tree. All 185
checksummed copies including warmups matched the original exports and
their validation chains. The studies used retained CPU runs. The
decoder model file was 202,264,728 bytes. The image fit included both
raw and moving-average weights. No model was trained during transfer.

The table shows median rsync protocol bytes, including both directions,
and median milliseconds for the transfer alone and through pinned
diagnosis. A local transfer can send fewer bytes and still take longer.

| Study | Mode | Protocol bytes | Transfer ms | Through diagnosis ms |
| --- | --- | ---: | ---: | ---: |
| Decoder | Whole | 202,318,390 | 176.52 | 242.46 |
| Decoder | Delta | 175,022 | 226.73 | 287.84 |
| Image | Whole | 7,942,182 | 86.62 | 106.31 |
| Image | Delta | 2,366,210 | 86.18 | 105.97 |
| Plume | Whole | 8,111,968 | 94.22 | 125.21 |
| Plume | Delta | 8,029,523 | 95.17 | 125.42 |

The B90 whole-run patches were 202,275,334, 13,734,123 and 8,172,010
bytes respectively. Those transfers included whole affected runs
including intact files. They can work offline when the original is
unavailable to rsync. The new test requires both source directories.

### Plume validation

All 24 local reference files matched the originals byte for byte on
every attempt. A damaged dataset blocked preparation. A missing result
still required its predictions from the intact source. The smallest
ordinary transfer used zstd. Adding local fields saved 33.4% of those
bytes, exceeding the byte target. The [example](../../../examples/plume-world/README.md#reuse-validation-fields-when-recovering-a-transfer)
is useful when transfer size matters.

| Method | Protocol bytes | Local total ms | Limited preparation ms | Limited transfer ms | Limited total ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Delta | 8,029,523 | 125.90 | 0 | 723.70 | 763.98 |
| Delta and zstd | 6,944,356 | 148.12 | 0 | 561.79 | 602.56 |
| Verified fields | 5,370,323 | 154.98 | 35.58 | 519.19 | 594.55 |
| Verified fields and zstd | 4,623,910 | 164.37 | 34.69 | 437.41 | 510.90 |
| Direct fields and zstd | 4,623,910 | Unmeasured | 4.20 | 441.72 | 485.86 |

The rate-limited verified option took 15.2% less time than compressed
rsync with the damaged copy alone. It took 5.2% longer than direct
NumPy with the correct dataset and output IDs already supplied.
**The competitive time target remains open.** All rows include the
same final Tuldok check in the total. Preparation includes verifying
the remaining export on the Tuldok path. Only the NumPy control
and the stock transfers omit that check. Column medians are separate.
The local bandwidth cap does not exercise a network or remote host.
Independent checks after timing and CLI startup are excluded.

### Reproduce

Use trusted copies of the three [B90 exports](b90-cli.json) in
`$ARCHIVE/{byte-decoder,character-flow,plume-world}` with the original
products.json in each. They can be reconstructed from the exact B90
inventory bytes and each R21 backup's corresponding run **output**
directory under its run ID. Including parent run files such as logs
changed all three decoder digests in a setup check. The complete
export passed only after selecting the output directories. Use
Linux, Python 3.12 with the study dependencies, rsync 3.2.7 with
zstd and an empty output directory. Set TMPDIR to a private directory
on the same local filesystem. The recorded runs used ext4 and a
Core Ultra 9 275HX.

```bash
set -eu
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
measure_transfer() {
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 4,6,8,10 python "$@"
}
measure_transfer "$plan/b94_replay.py" "$ARCHIVE" "$OUT/results.json"
measure_transfer "$plan/b94_fields.py" "$ARCHIVE/plume-world" "$OUT/fields.json"
measure_transfer "$plan/b94_fields.py" "$ARCHIVE/plume-world" "$OUT/limited.json" --limited
```

The [measurements](b94-times.jsonl) include round zero warmups.
`checked_ns` includes the transfer and diagnosis. The plume follow-ups
add `prepare_ns` to give `total_ns`. Each method also records the
literal, matched, sent and received byte counts. The three quick-check
negative controls are excluded from these timings.

Both original archives passed their independent checksum lists
before and after. On isolated PostgreSQL 16 with CUDA hidden, 134
tests of product diagnosis, selection, layout, saved products, offline
evidence, Python v1 and CLI passed. All 29 plume and field preparation
tests also passed, including managed training and reuse. The guide's
shell commands passed on disposable copies of each applicable export.
The private archive is delta-recovery-2027-01-01.

### Integration with saved comparison recovery

The original protocol and private archive used B93. The merged
[comparison guide](b93-comparison-guide.md) independently used the
same number. The transfer study now uses B94. Its 185 measurements
and transfer replay script are byte-identical to those at 85236bf4.
The field control imports the renamed replay module.

After merging main at 46c5e9a6, all 194 tests of diagnosis, product
handling, plume, matrix studies and offline v1 passed at 29e9104b.
With the one-arm reader in PR 720 also present, the saved design and
pinned diagnosis commands both worked on the decoder, image and plume
exports. For each, the direct comparison matched, all nine product
trees verified and a deliberately wrong pin failed. The private
comparison-integration-2027-01-01 archive holds the checks.
