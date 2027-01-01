# R54 · Resume an interrupted fit from the mapped archive

## Protocol before recovery

At 7954f658, use the three [G30](g30-checkpoint-intervals.md)
interrupted backups whose digests are in the 1 January private Map.
Restore each with a new private PostgreSQL 16 database, product store,
checkout and settings file. Each already contains a successful child.
Check whether the old fit can be continued now without displacing that
child or its accepted evaluation. Use the original committed trainer
and same CPU environment. Never modify an archive or deserialize a
state from an untrusted source.

Choose the latest published slot for all three, then the earlier
retained slot for flow and plume. Review the identity and parent
commit before explicit approval. During the first fit in each project
edit a tracked file, stage it and commit another change in the restored
checkout after the first resumed trace row. Preserve all of these edits.
Check that every recovery is a distinct, confirmed continuation, the
prior product IDs remain current and the validation plan is reusable.

Check every trace row including repeated work against the uninterrupted
G30 run, requiring byte equality and its pre-existing trace digest.
Check all final named tensor hashes, including EMA where present.
Independently run the original evaluator with the new outputs. Require
all validation scores, worst cases and deterministic artifacts to match
the recorded control exactly. Report refused requests and all failures.
Time recovery, review, build and progress beyond the interrupted step.
Distinguish the sampled monitor from the actual first new trace entry.
Compare the amount of recomputation for both choices. These are
replays of one seed per project, without new inferential evidence.

Use Python 3.12, the original CPU PyTorch interpreter, hidden CUDA,
one numerical thread, at most four CPUs and 5 GiB per project with
no swap. Use private copies only. Require 10 GiB available on disk
before starting. Keep the trusted backups, reviews and new evidence.

Before evaluation, inspection of the original benchmark definitions
showed the decoder evaluator declares four OpenMP and MKL threads.
Run all trainers on one thread as planned. Use each original evaluator
environment (four threads for decoder, one each for flow and plume)
to preserve the control and keep the four-CPU ceiling.
