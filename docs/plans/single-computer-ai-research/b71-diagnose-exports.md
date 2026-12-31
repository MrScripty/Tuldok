# B71 · Which results can I still trace after a damaged transfer?

## Protocol before implementation

At d726b8e3 the offline product and input checks stop on the first
failure. Determine every run that needs restoring and which downstream
results still have fully verified chains. Check every declared tree
once even when a different tree is absent. Separate output condition
from input history. Show direct impediments by exact run ID, including
references outside a partial copy. Never infer a replacement from
a name. Keep strict verification unchanged. Fail without a report on
invalid metadata or changes to the inventory or top-level membership
during inspection. Report gaps with a separate unsuccessful exit code.
Use trusted stationary copies. This is neither authentication nor a
repair operation.

On disposable copies of the B42 decoder, images and plume exports,
verify a clean transfer, then remove the second fit and flip one byte
in the first fit without changing size. Expect two damaged fits, two
intact evaluations with incomplete chains and five fully traceable
runs. Damage the shared dataset separately and expect zero complete
chains. Restore the original files and require clean verification.
Also test external inputs, unavailable history, special files, links,
changing membership and metadata, a cycle and CLI discovery.

For the two-fit fault compare a warm Python API call with direct Python
using the same digest and a graph walk, checking inventory and directory
membership twice. Use sequential and shared parallel hashing controls.
Include discovery through encoding sorted answers for every run.
Exclude creating the copies, interpreter startup and writing the readers.
Require identical answers, one warmup and all six orders four times per
project. Clear process digest caches before each call. Keep filesystem
caches warm. Use CPython 3.12 on Linux CPUs 4,6,8,10 with 4 GiB RAM,
no swap and hidden CUDA. A competitive win requires at least 10% lower
median time than the faster direct control. Report misses. This is an
automated diagnosis task on small CPU exports, not human usability.

## Results on 30 December 2026

At b0817bf9 the [offline report](../../contracts/project-folder.md#diagnose-an-incomplete-transfer)
separated the two faulty fits from their intact scores in all three
exports. Five runs in each still had complete chains. With a single
byte changed in the shared dataset, the other eight outputs matched
but all eight chains were incomplete. After restoration the original
strict checks passed and all three reports matched their clean versions.

Median milliseconds for the two-fit diagnosis follow. All 225 encoded
answers matched, including warmups. No study reached the 10% target.
The direct readers knew the inventory structure and assumed acyclic
inputs and safe trees. Both used Tuldok's hashing code. Wall times
include shared-host variation and other tests ran on separate CPUs.
The parallel control shared file reads across trees. The ordinary
control processed one tree at a time with default within-tree reads.

| Project | Python API | Direct | Direct parallel | Saving vs faster control |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 11.933 | 20.402 | 12.129 | 1.6% |
| Images | 24.631 | 36.204 | 24.261 | −1.5% |
| Plume | 37.707 | 57.963 | 38.086 | 1.0% |

### Replay

Supply ARCHIVE containing the three [B42](b42-saved-inputs.md) exports
under byte-decoder/lineage, character-flow/lineage and plume-world/lineage.
Use trusted complete copies with writable files in the temporary clones.
The [driver](b71_replay.py) creates disposable copies and requires a new
output file. The [raw arrays](b71-times.json) begin with the warmup,
then follow permutations in key order four times. The private
diagnose-exports-2026-12-30 archive holds logs and timings.

```sh
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4,6,8,10 \
  python "$plan/b71_replay.py" "$ARCHIVE" "$OUT"
```

The five focused tests exposed the absent reader before implementation.
All 100 tests in the following suites passed with private PostgreSQL 16
and temporary settings. The offline CLI tests remove the database URL.

```sh
PYTHONPATH="$PWD:$PWD/tests" python -m unittest -v test_tuldok_diagnose_products \
  test_tuldok_project_saved_products test_tuldok_select_products test_tuldok_product_layout \
  test_tuldok_project_offline_evidence_v1 test_tuldok_project_v1 test_tuldok_project_cli
```
