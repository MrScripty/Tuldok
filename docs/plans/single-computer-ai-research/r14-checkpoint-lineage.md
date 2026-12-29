# R14 · Which checkpoint supplied a scored model?

## Protocol before implementation

At f1864f41 a case names the benchmark and fit producers, but the
lineage reader only visits successful product inputs. Test a fit that
stops twice and explicitly continues from step 2 and then step 6.
The case screen, CLI, Python comparison and historical run inspection
should identify both checkpoint selections, in order back from the
successful fit. Keep attempts separate from the successful input
graph. Ordinary fits must retain their previous response shape.
Use only recorded history. Do not reopen interrupted files or imply
that payloads are still available. Keep statistical independence
and effective work checks separate.

Exercise missing, inconsistent, unconfirmed and cyclic history, and
a finite depth limit. Never silently substitute a current producer.
Check candidate and baseline, older results after a new fit and an
interruption during a continuation. Confirm that reads leave the run
list unchanged. Use an isolated PostgreSQL 16 cluster, CPU-only
PyTorch, CUDA hidden and the real decoder trainer for a second check
outside the fixture. Retain commands, results and disclosure limits.

Scope the change to lineage presentation in the project reader,
CLI and workspace, with targeted tests and contract documentation.
Keep build, approval and checkpoint selection rules unchanged.
