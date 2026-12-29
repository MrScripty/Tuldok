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

## Results on December 29, 2026

At f1864f41 all 406 recipes across the 18 generated profiles
were roots. The regression test failed for each generator. At
91c029e5 the same profiles have 96 seed groups, 310 design edges and
486 control comparisons. Each study orders its factors explicitly.
The primary branch restores the last changed factor. The other
comparisons let a reader hold it fixed and change something else.
An objective change includes the matched compute schedule.
No control supplies another model's weights.

| Study | Full recipes / edges | Quick recipes / edges |
| --- | ---: | ---: |
| Replication | 24 / 12 | 4 / 2 |
| Training width | 48 / 36 | 8 / 6 |
| Crossed streams | 16 / 14 | 16 / 14 |
| Material | 96 / 84 | 16 / 14 |
| Projection | 24 / 12 | 4 / 2 |
| Conservation | 24 / 12 | 4 / 2 |
| Command loss | 36 / 24 | 6 / 4 |
| Head initialization | 8 / 6 | 8 / 6 |
| First update | 32 / 30 | 32 / 30 |

All projects passed folder checks. Run dictionaries matched exactly.
Code, environment, data and benchmark files matched byte for byte.
All 42 tests passed across test_tuldok_jepa, test_tuldok_initial_head,
test_tuldok_first_update, test_tuldok_scale, test_tuldok_physical_constraints,
test_tuldok_command_loss, test_tuldok_plume_material and
test_tuldok_jepa_components. Use unittest with tests on PYTHONPATH.

### Clean replay and reuse

Follow the [full replication](../../../examples/plume-jepa/REPLICATION.md#run-the-study)
at each revision, using Python 3.12.3, CPU PyTorch 2.14.0, NumPy
2.3.5, SafeTensors 0.8.0 and PostgreSQL 16.15. The retained project
commit bc43c668c produced 49 current runs. Annotating the existing
project in f6fc7f4ef kept its ID. The map went from zero to twelve
design edges. The plan for benchmarks/test reported zero builds.
Requesting that target executed nothing and preserved all 49 run IDs.

Clone study.bundle into an empty directory, choose a fresh project
home and database, connect the same interpreter and repeat the build.
Both builds used CPUs 8, 10, 12 and 14 with four recipe and evaluation
workers, 4 GiB per scope, swap disabled and CUDA hidden. The clean
checkout produced 49 distinct new runs, all at f6fc7f4ef. Both exports
passed verify-products and verify_readouts.py. The latter independently
reconstructs predictions from saved probe weights.

Against both the earlier W19 archive and the new checkout we compared
432 tensor arrays and 168 arrays from the prediction files including
IDs. Dtypes, shapes and bytes matched. All 18,432 values matched in
the 24 result documents. A whole-document check against W19 initially
failed on the production date. We checked December 28 versus 29
explicitly and compared every remaining field. The two December 29
builds also matched in date. The verified reports were identical.
These repeats add no independent evidence about the relative merits
of the objectives or the cause of the reversal.

### Retained collection

The private jepa-designs-2026-12-29 archive contains the project bundle,
replay products, comparison scripts, generator checks, map snapshots
and browser evidence. We cloned 17 matching historical projects,
committed only design information in each copy, then cloned all
17 new bundles again to verify the parent and annotated files.
The 402 recipes acquired 308 links. We kept the quick conservation
project unchanged because its command differed. The newly trained
replay has a separate entry because its recipe key order and project
identity differ from the historical annotated copy.

Chromium read the 75 original entries, 17 design views and one replay
at 1440 and 390 pixels. The driver traced the reverse-order JEPA
variant through three controls, selected a paired branch, checked
the measured-step label and followed all twelve imported weights.
The offline view checked the counts and local report links. The A38
audit previously flagged the separate replay's hashes. With its
own map entry the audit covered all 61 distinct research sets and
excluded the same four examples and software fixtures. These are
automated checks. Independent researcher evaluation remains open.
