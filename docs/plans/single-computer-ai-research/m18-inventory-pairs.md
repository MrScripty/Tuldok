# M18 · Check which inventories supplied a comparison

## Before implementation

At 8503b989, changing only a valid source commit in the second
products.json before reading left both the product comparison and
exact weight comparison reporting identical bytes with the new
attribution. That is consistent with trusting the supplied manifests.
A recipient with independent SHA-256 digests could not require those
exact inventories during these comparisons.

Extend both CLI and Python operations with the existing
`expect_inventory` convention and a companion digest for a second
directory. Allow unpinned comparisons as before. When a researcher
supplies an expected digest, require one per directory argument,
even when the arguments refer to the same copy. Validate both
before reading run contents. Recheck the digests at completion and
carry them through optional numerical scans in the correct order.
Preserve all tree checks, limits, result shapes and exit meanings.
Keep the trust boundary visible. Matching trusted inventory bytes
cannot authenticate a trainer, validate a scientific claim or check
the contents of runs outside the operation's scope.

Exercise the CLI with no database, Python and discovery. Test
missing, malformed, swapped and repeated digests, duplicate paths,
same run in separate directories, linked inputs and replacement
during a comparison. A wrong digest must produce no report.
Use the original R14 and handoff archive checksums and B93 independent
pins for all five M16 pairs. Compare complete answers against
the previous reader, including whole-tree comparison on the decoder
handoff. Alter only disposable fixtures. Run integration checks
with the revised weight scanner. No training or GPU use.

## Results on 1 January 2027

Both operations refused changed attribution with the original
digests. The unpinned fixture still reported equality of the files
with their current attribution. The pinned comparisons refused
digest changes even when the decoded JSON remained equal. One test
rewrites the manifest during the last product check. A separate
test supplies two different inventory digests and requests a
numerical scan from the whole-export comparison. Products take
before then after, while the nested weight scan takes after as
candidate and before as baseline.

All five exact reports agreed with 8503b989 and with the archived
[M16 fingerprints](m16-times.json). Each wrong expected digest
failed. This checks recorded product identity. Two copies of the
same training output cannot count as two independent fits.

| Pair | Values per model | Tensors with changed bytes |
| --- | ---: | ---: |
| Copied decoder | 50,563,072 | 0 |
| Local vs full attention | 50,563,072 | 132 |
| Decoder pilot | 370,176 | 28 |
| Image EMA pilot | 248,464 | 18 |
| Plume pilot | 485 | 6 |

The handoff CLI check reproduced the exact M16 weight fingerprint.
I initially expected one shared run in the whole-export check.
Inspection of the original inventories identified three. The
dataset, decoder and validation all had the same run identities
and content on each side. The complete Python product report agreed
with the prior reader. The [driver](m18_replay.py) checks all three
origins. The trial used CPU only and kept the original exports
unchanged. Logs and the combined test revision are retained in
the private weight-reductions-2027-01-01 archive under `pins`.

## Repeat

From the branch root with the M16 environment, set ARCHIVE to
the parent of the original study directories and PRIOR to a
separate Tuldok checkout at 8503b989. The expected digests come
from the original archive checksum lists and [B93](b93_replay.py).
Run the offline check first. For the managed regression suite
set TULDOK_DATABASE_URL to a private, disposable PostgreSQL 16
database.

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
env -u TULDOK_DATABASE_URL python "$plan/m18_replay.py" "$ARCHIVE" "$PRIOR"
python -m unittest test_tuldok_project_saved_products test_tuldok_product_diff \
  test_tuldok_project_offline_evidence_v1 test_tuldok_project_cli.EntryGuide \
  test_tuldok_project_cli.WithoutDatabase
```

All 64 tests above passed. In a separate local merge at 1e4dcaf8
the M17 reader and pending comparison changes passed 63 sharding,
parallel scan, offline copy, product difference and discovery tests.
The five exact reports and whole-export handoff matched again.
