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
