# M16 · Verify both runs in an offline weight comparison

## Decision before modifying the reader

At e8746edb each of the two calls to capture in compare_saved_weights
checks each run in turn. Individual trees can already hash multiple
files concurrently. Compare sharing the existing read-ahead across
the selected pair with the original implementation. Retain complete
product verification before and after the scan. Keep the selection,
response, supported engines and public interface unchanged. Never
deduplicate the same run ID across directories. Reject link roots
before speculative traversal, missing or changed outputs, and changed
metadata. Do not read unrelated payloads.

Start with a trusted stationary export, two recipe references and
the same SafeTensors filename. Resolve both runs, verify both complete
trees, compare every tensor by stored bits, recheck trees and report
the two origins, per-tensor element counts and exact equality. Use
the 50,563,072 parameter decoder from checkpoint-lineage (decoder
versus local) and decoder-restore-overlap (before versus after).
The latter has the same run ID in two different directories. Include
[B42](b42-saved-inputs.md) CPU pilots for attention span, character
flow EMA and plume transport, comparing the two arms at seed 17.

Against both versions run the M12 direct word and byte-chunk readers
with the same shared tree digest and both checks. Give direct readers
the trusted layout and unique references. Check every answer against
an independent SafeTensors PyTorch byte comparison. Compare complete
Tuldok reports as well. Time from selection through collecting answers.
Exclude imports, writing clients, oracle generation and serialization.

Use a warm Python 3.12 process and filesystem, reset process digest
caches before every call, CPUs 4,6,8,10, one math thread, 4 GiB, no
swap and hidden CUDA. Take a baseline before editing. Then warm up
once per method and run two cycles of ten balanced orders, reversing
project and method order for a second series. Keep all observations.
Require 20% lower median wall time for the identical decoder handoff
and at most 10% regression on other projects in both orders. Separately
require 10% lower median than the fastest direct control in both
series for a competitive win per task. These CPU tests cannot establish
human productivity, GPU performance or independent replication.
