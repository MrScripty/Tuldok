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
