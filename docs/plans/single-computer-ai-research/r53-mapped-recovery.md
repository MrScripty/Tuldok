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

## Results on 1 January 2027

All 95 linked archives restored from their Map digests on `83ee92f3`
with the protocol at `910e2149`. All 43,857 original run files matched.
The [snapshot table](r53-recovery.csv) gives one-based positions in
the frozen Map. The SHA-256 of that index is
`2f9ca58bc1d0e472bb58e1f431761f60f14c3f64dc9ab243d6df11243ee43790`.
The rows include overlapping snapshots.

| Measure | Result |
| --- | ---: |
| Recorded runs / distinct project and run pairs | 5,719 / 3,312 |
| Restored products | 5,700 |
| Cancelled / failed runs restored | 16 / 3 |
| Continuations | 16 |
| Interrupted saves in receipts | 25 |
| All published saves / distinct project, run and manifest triples | 1,029 / 322 |
| Studies with interrupted saves / any published saves | 16 / 40 |

Twelve archives across ten studies lacked a recorded active branch.
Recovery warned on all twelve. Check the branch before editing. Each
checkout matched the expected commit and had a clean status with no
remote. The remaining 259 Map entries include designs and reports.
This exercise makes no claim about recovery for them.

### Reproduction

Use Python 3.12.3 and PostgreSQL 16. In the private
mapped-recovery-2027-01-01 collection, locate.py joins each receipt to
map.json by digest, validates all fields and records local paths.
verify.py checks the private socket, cluster directory and invisible
CUDA before working. Adapt its temporary directory and port guards
only for a fresh isolated cluster. Never restore an untrusted dump.
Each worker uses its own empty database and paths per snapshot.
For each entry it runs the following commands with the isolated
TULDOK_DATABASE_URL, TULDOK_PROJECT_HOME and TULDOK_SETTINGS.

```sh
python -m tuldok_project verify-backup "$COPY" --expect "$DIGEST" --checkpoints --json
python -m tuldok_project recover-project "$COPY" "$NEW_CHECKOUT" --expect "$DIGEST" --json
```

After a single pilot, three workers used two logical CPUs each under
4 GiB per worker without swap. Per-copy elapsed times were 2.410 to
22.306 seconds with median 5.721 including setup, independent file
hashing and cleanup. The database comparison included attempts with
no accepted product. Each restored checkpoint manifest name and state
digest matched separately hashed bytes and the verified inventory.
The original trees were rechecked. summarize.py produced the table and
a private **Training histories 2027-01-01.txt** beside the older list
in the desktop research folder. Its 95 path and digest pairs matched
the frozen lookup. Retain the older list for unlinked revisions.
