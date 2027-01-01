# B93 · Check an incomplete transfer against an independent inventory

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
warmups, CPU and memory limits and correctness checks. Report all timings, including elapsed time
through verification. Require 10% lower median time than the faster
of the two rate-limited stock methods. Also compare against a
specialized NumPy control that has the same scene layout, dataset
and run IDs in advance, and emits the same fields without checking
the receiver first. Give that control compression. Include it in
the same experiment with ten balanced orders, one warmup each. Treat the quicker
of the three controls as the competitive threshold. This check
excludes startup and does not simulate network latency. Keep the
unthrottled results in view.
