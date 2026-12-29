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
