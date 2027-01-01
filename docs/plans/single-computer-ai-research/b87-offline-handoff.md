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
