# A39 · Preserve the experimental design of paired plume studies

## Checks before implementation

At f1864f41, generating the paired readout replication produces 24
separate roots. New studies reuse its recipe templates, sometimes
deleting both originals or changing all seeds. Check both quick and
full profiles for the replication, training width, crossed streams,
material, projection, conservation, command loss, head initialization
and first update generators. Declare each control in the generator.
Require one design root per backbone seed, a path to that root from
every variant and explicit comparisons for single-factor alternatives.
Allow no weights or run dependencies from design annotations.
Check the final projects for dangling references, cycles, duplicate
subjects and changes to run definitions, code or benchmark documents.

In a clean project, run the full W19 replication on CPU before adding
annotations. Keep its Git history, products and run IDs. Apply only
the new design metadata. Require no new work and a readable native
map. Rebuild the annotated project in a fresh storage area. Verify
both exports independently, compare all probe tensors and prediction
fields, and check consistency with the earlier W19 evidence.
Use the same 12 paired seeds, one math thread per job, CPU PyTorch
and an isolated PostgreSQL 16 database. Record any discrepancies.
These are replays of a published design, not new independent samples.
