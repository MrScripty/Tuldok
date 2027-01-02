# R66 · Can two incomplete copies recover one fit?

## Before implementation

At c4d75f76 recovery selects one whole source per run. Reproduce a
failure with two copies of a trained run. Remove model weights from
the first and checkpoint state from the other. Neither tree alone
can pass verification. A researcher may have all the original files
locally but no remaining access to the training computer.

Add an explicit missing-file recovery option to restore-products
and select-products and their Python equivalents. Retain the original
whole-run default and require a peer and the independently recorded
SHA-256 of the first inventory. Resolve the same run identities,
metadata and input graph as ordinary recovery. For selected trees,
keep regular files from the first copy and fill absent files or
directories from the second. Refuse links, special files and file
versus directory conflicts. No overwrite, deletion, checkpoint
deserialization or search through alternative combinations. Refuse
publication unless all reconstructed tree hashes match and both
inventories and memberships remain stable. Test wrong pins, races,
missing inputs, mixed nested directories and unchanged defaults.

## Evidence and controls

Use the three trusted B42 validation exports. For one fit behind a
score per project, remove a SafeTensors file from the primary and
a checkpoint state from the peer. Require exact inventory bytes,
all output SHA-256 values, directory lists and all saved input traces
after whole recovery. Also select just the score with inputs and
require the exact independent intact selection. Reproduce the same
complementary fault on the R14 decoder with 50,563,072 parameters.
Count bytes and calls spent verifying source trees before copying
and restoring. The two checkpoint states alone are over 1.2 GB.
Keep a separate failure where one required file is missing from both.

Compare whole recovery against direct Python and rsync. Give all
methods the same pin, trusted layout and private stable inputs.
Direct Python copies the union using the existing bounded Tuldok
file workers. Let rsync use two local passes with --ignore-existing.
Both controls verify each complete reconstructed tree with Tuldok's
tree hash before publishing the original inventory. No source
rehashing requirement. Report the ordinary recovery refusal before
implementation. On each pilot include one warmup per method then
all six orders in each direction. Clear process digest caches before
each call and exclude setup, independent verification and deletion
from timing. Require a 10% lower median elapsed time than the faster
control in both orders for a competitive win. Keep functional recovery
if it is correct even when that comparison fails. Use one correctness
pass per method for the larger decoder to limit writes. Use Linux,
Python 3.12, four logical CPUs, one math thread, 4 GiB without swap,
CUDA hidden and a warm local filesystem. No GPU timing claim.

## Result on 2 January 2027

All four intact exports could be reconstructed. The speed target
against the faster control was missed on all three pilots.

At c4d75f76 each attempted recovery failed at the affected fit.
The new default retained those refusals. With explicit file recovery,
each of the three nine-run exports matched its original inventory
bytes, file hashes, directory list and all saved input traces.
Each of the six score selections with inputs matched a separate
selection from an intact original. Removing the weights from both
sources prevented publication in all seven configurations.

The five-run R14 export contains 1,636,648,912 bytes. The peer
lacked a 606,915,037-byte checkpoint state. The original lacked
202,264,736 bytes of model weights. Neither checkpoint state needed
copying from the peer. All three implementations reproduced the full
export. R14 has no saved input graph. A separate instrumented Tuldok
call per configuration recorded one tree hash per destination run
and no source tree hashes. Every output still needs a full read.

### Whole recovery time

Median elapsed milliseconds after warmup, six observations per cell.
Reverse changes the order of the pilots and permutations. It keeps
the same source priority. Each control uses the same Tuldok tree hash
as recovery. The Python control also uses Tuldok's copy workers.
These prepared controls assume trusted, stable regular files and
identical inventories. They cover less input validation than recovery.

| Study | Order | Tuldok | Prepared Python | Two rsync passes with verification |
|---|---|---:|---:|---:|
| Byte decoder | Forward | 89.84 | 100.24 | 360.44 |
| Byte decoder | Reverse | 102.20 | 111.98 | 296.71 |
| Character flow | Forward | 181.03 | 185.58 | 597.94 |
| Character flow | Reverse | 217.91 | 193.66 | 486.73 |
| Plume world | Forward | 150.50 | 183.62 | 522.13 |
| Plume world | Reverse | 131.59 | 142.97 | 334.32 |

Tuldok beat rsync in both orders for each pilot. Only the forward
byte decoder and plume runs cleared 10% against prepared Python.
Character flow reversed its ranking. Other workloads shared the
host. Keep the result specific to these runs. The
[observations in nanoseconds](r66-times.jsonl) include 18 warmups
and 108 timed pilot copies. Exclude the three single R14 checks
from speed comparisons.

### Replay

Point ARCHIVE at the private parent of case-regressions-2026-12-29
and checkpoint-lineage-2026-12-29. Verify both SHA256SUMS first.
Use a clean checkout, a fresh private scratch directory WORK with
room for four decoder copies and the CPU environment above with
rsync on PATH. Run from the repository root.

```sh
plan=docs/plans/single-computer-ai-research
export PYTHONPATH="$PWD:$PWD/tests:$PWD/$plan" CUDA_VISIBLE_DEVICES=''
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export TMPDIR="$WORK" TULDOK_PROJECT_HOME="$WORK/home" TULDOK_SETTINGS="$WORK/settings.json"
unset TULDOK_DATABASE_URL
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 2,4,6,10 python "$plan/r66_replay.py" "$ARCHIVE"
```

The measurements used e51c646f. The B98 replay exposed a compatibility
break in the ordinary single-source copy callback. Restoring its
original argument shape fixed that replay. File recovery still uses
the separate multi-source path. On 7914adaf the real CLI also
recovered all four exports offline with a second copy containing
only its inventory and the missing weights. Omitting the trusted
digest failed before creating a destination. All original 993
manifest entries passed verification again after the checks.
