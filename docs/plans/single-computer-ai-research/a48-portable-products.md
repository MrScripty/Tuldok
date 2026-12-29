# A48 · Restore verified products after a Git transfer

## Checks before implementation

The adapter answer analysis in A46 lost ten empty sample directories
on clone. Tuldok includes those paths in the output identity. Requiring
a separate archive of every file is costly for checkpoints. Keep strict
verification. Make the missing directory information portable alongside
the export and reconstruct only a fresh, verified copy.

At b11f57a7 baseline a Git round trip for four saved studies. Use the
ten-model pilot, the full crossed JEPA study, character flow and decoder
adapters. Compare a fresh clone alone, a complete tar copy and a clone
with the proposed layout. Limit Git to one pack thread, no compression
or delta search, an 8 MiB big file threshold and no remote. Use one
CPU with a 3 GiB memory ceiling and hidden CUDA. Measure payload sizes,
elapsed time and peak resident memory. Treat local timings as descriptive.

Require byte-identical files including the inventory, all directories,
unchanged sources, full run digests and no missing or added runs.
Keep the extra transfer under 16 KiB per study and layout creation and
restoration under 256 MiB peak resident memory per command. Verify
recorded inputs too in a disposable integration with the lineage PR.
Check CLI and local Python without a database or training. Reject link
traversal, malformed or excessive layouts, replaced inventories, real
file loss, tampering, destination conflicts and interrupted publication.
Allow nested, Unicode and entirely empty trees. A damaged copy must
never acquire a valid inventory.

## December 29 results

At be900d8a, plain Git dropped 35 directories from 77 runs. All
four plain clones correctly failed strict verification. Both tar and
[layout-assisted transfers](../../contracts/project-folder.md#carry-saved-products-through-git)
restored all 333 files, including the four inventories. An independent
walk using SHA-256 for each regular file found the same paths, entry
types and contents. The source and restored inventories matched byte
for byte. All runs compared unchanged and both checkouts stayed clean.

| Study | Runs | Empty directories | Layout bytes | Create s | Restore s | Peak MiB | Tar write / extract / verify s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Model families | 20 | 10 | 668 | 0.29 | 0.30 | 38.9 | 0.00 / 0.00 / 0.21 |
| Crossed JEPA | 33 | 16 | 986 | 0.41 | 0.30 | 40.8 | 0.06 / 0.07 / 0.25 |
| Character flow | 13 | 4 | 350 | 0.42 | 0.38 | 42.9 | 0.08 / 2.16 / 0.31 |
| Decoder adapters | 11 | 5 | 403 | 0.63 | 1.05 | 43.1 | 0.80 / 1.20 / 0.90 |

Peak is the larger command RSS for layout creation or restoration.
Each includes verification. The layout adds only the missing structure
to files already committed. It saves a second payload in transit when
Git is already required. Restoration still writes a complete new copy.
For a standalone transfer, tar preserves the directories directly and
was faster for the two smaller exports. Times are single local readings
with filesystem caches and other work active. Git operations and transfer
time are excluded. No throughput or human usability claim follows.

Reproduce in a private local repository with a single export named
`products`. Commit it first, including ignored files after inspection.
Run `git clone --no-local send receive` and try
`tu verify-products receive/products`. For the archive control,
run `tar -cf full.tar -C send products`, extract to a fresh directory
and verify the export. In the sender run
`tu verify-products products --layout`, add the new file and commit.
Clone again and use `tu restore-products portable/products --save-to restored`.
Compare with `tu compare-products send/products restored --json`.
Measure each command with GNU time using `%e %M`.

In a disposable combination with the recorded inputs at 2c0c97f8,
the original A46 analysis also survived a clean clone using a 668-byte
layout. All ten evaluation links and four adapter links matched the
original database records. After copying the restored directory
structure to the disposable analysis checkout and verifying it again,
a fresh CPU build produced the identical comparison report. The next
plan had no work. The 78 affected CLI, saved product, index, comparison,
selection and Python tests passed, as did seven focused tests including
the final guidance at 91f2dbd2. The combined run passed 67 overlapping
tests. Private measurements, layouts, Git bundle, checks and commands
are in the git-products-2026-12-29 research archive. No new fits or
independent samples were added.
