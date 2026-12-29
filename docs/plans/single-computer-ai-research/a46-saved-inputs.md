# A46 · Follow recorded model inputs after export

At 9bc61516 a saved evaluation names a benchmark subject. Its output
inventory drops the exact recipe run and the inputs used by that run.
Rejoining by name can silently substitute a newer model.

Before implementation, check this on the ten-model A44 project at
3ac9d28 with a private clone, a fresh PostgreSQL 16 database and the
retained CPU interpreter. Export the same 20 products with and without
explicit input history. Compare all ten subject edges and four adapter
edges with independent database rows. Require no recomputation and
identical products. Move the copy and create the file index offline.
Follow both vision families from evaluation to model to base and back
in Chromium. Repeat with a partial selection. A missing or replaced
parent must show its recorded ID outside the selection. A design
relationship or matching name cannot stand in for a run ID.

Keep default v1 exports compatible. Opt in with products --save-to
DIRECTORY --with-lineage. Reject cycles, inconsistent references and
malformed inputs. Do not expose paths, settings, arbitrary run details
or unrelated history. Check adopted and working records, subset export,
CLI errors and damaged outputs. This is recorded input evidence under
a trusted inventory. Never infer model independence, checkpoint
continuation or the integrity of absent products.

## Results on 29 December 2026

Protocol ee40c02e and implementation 473e55f6. The initial three tests
failed against the original CLI and v1 reader. At the implementation
revision 109 tests passed on PostgreSQL 16 and Python 3.12.3, including
the older exports, selection, adoption, damaged trees, case readers and
lineage checks. The replacement fixture gave a new producer the same
name. The page showed the former run as outside the copy. The export
reads selected production records together without holding the lock
during the copy. No migration or live workstation database was used.

In a private clone of Small research experiments at 3ac9d28, connect
environments/cpu to the retained PyTorch 2.14 CPU environment. Build
benchmarks/sound, vision, control, int4 and lora with two recipe and
evaluation workers on cores 8 and 10, one math thread each under a
3 GiB limit with CUDA hidden. Export once normally and once using
[recorded inputs](../../contracts/project-folder.md#follow-inputs-in-a-saved-copy).
Move the latter, unset the project and database settings, verify and
generate its index. Select recipes/lora-s17 alone and repeat.

* All 20 product records including output digests matched exactly.
  A new plan for the five targets required zero steps.
* An independent SQL read and Python check of the 20 successful runs
  matched all ten evaluation inputs and four base-model inputs.
* Headless Chromium followed every evaluation to its model and back,
  and each adapter to the base of the same seed and back. The single
  adapter selection displayed its absent base without a link.

The private offline-ancestry-2026-12-29 archive contains the source
bundle, two exports, subset, SQL rows, independent checks, browser
driver, screenshots and logs. This checks portability of recorded
inputs. It does not measure human time or add history to earlier
archives. The selected v2 inventory is trusted separately from the
output bytes.

## Integration checks after map refresh landed

At b11f57a7 the scanner includes only v1 inventories in an analysis.
Combining it with 067d4092 leaves v2 inventories invisible, including
damaged input histories. The same project and commit short circuit
can keep a missed source disconnected after upgrading.

Before changing the reader, create an analysis from the retained small
study's v2 inventory. Read the ten subject results through recorded
producer IDs and trace the four adapter fits to their bases. Compare
the two adapter predictions by held-out scene within seed. Check
predicted labels and scores independently. Require the exact source
revision in the map, even after a prior scan with the old reader.
Keep the study ID, report, custom links and title. Verify preview,
idempotence, changed inventory, mixed versions, ambiguous projects,
broken lineage, safe failure and the existing library. Never infer
that an analysis used every product in a referenced inventory.
