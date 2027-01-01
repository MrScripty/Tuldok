# R53 · Can we recover every backup shown in the current Map?

## Before recovery

The 1 January desktop Map has 337 studies. Of 298 with revisions, 78
list 95 different private backups. The receipt count is positive for
16 studies. A path search under the private research archive located
one matching header for every listed digest. None of these observations
proves the run history or the existence of a usable checkpoint.

Repeat [R31](r31-library-recovery.md) for all 95 entries with their
separately recorded Map digests. Check complete payloads and include
[R34](r34-retained-checkpoints.md) output checkpoints. Recover every
trusted archive on CPU using PostgreSQL 16 with a new empty database,
checkout and product store per backup. Use a local private socket.
Never run the archived trainers. Independently compare file hashes and
relative names in each original run tree and its restored copy. Confirm
all database run IDs and output locations, the project and Git revision,
branch where available, and the original payload again after recovery.
Check every published state and manifest in restored storage. Count
interrupted and all published checkpoints separately. Preserve warnings
and failures. Track repeated run IDs across snapshots.

The goal is exact matches for every linked archive. Preserve a private
lookup by study, branch, revision and digest without disclosing local
locations in Git. Test the lookup against the frozen Map. Leave sources,
desktop settings and original history lists untouched. This cannot
prove an external dependency survives or that the trainer can resume.
