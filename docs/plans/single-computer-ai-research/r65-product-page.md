# R65 · Can a local product index describe a superseded transfer?

## Checks before changing verification

At b82347c1 the plain verifier reads the inventory before checking
all run outputs. The local HTML index uses that result while writing
a private page, then publishes a link. Test changing the project
identity or adding an unexpected directory during the final output
walk, and again during page generation. Use disposable copies.
Keep every run and output unchanged. Require verification to reject
changes visible at its last check and the index to leave no page,
temporary files or changes to the saved products. Preserve existing
pages and refuse a new link if another writer wins publication.

Verify an ordinary transfer and its page against the old release
on the three B42 exports and the complete local versus full
attention decoder export. Require byte-identical pages and matching
run IDs. Check real command exit status and standard output under
injected changes. Keep the layout and recovery paths unchanged.
Use CPU only and no database for the commands. The transfer must
still be held stable by its owner. A last check cannot prevent a
write after that check.

## Results on January 2

**The old CLI accepted all 24 changes. The revised CLI refused
all 24.** On each export we changed the project ID or added an
unexpected top-level directory as the last tree check finished.
We tried both ordinary verification and verification with an
index. We repeated both faults after rendering the private page,
before publication. The [replay](r65_replay.py) ran the real
command in a separate process for each case. The injected hook
ran after the original file checks or renderer finished.

All revised fault runs returned exit 1 with empty standard output,
an error on standard error and no side page or staging directory.
Restoring the metadata recovered the original inventory in each
case. On unchanged copies all four pages matched b82347c1 byte
for byte. The three nine-run pilots and the five-run decoder
export retained all 32 run IDs. The [page hashes](r65-pages.jsonl)
apply to the copied directory name `export`, which appears in the
page's links.

The verifier checks directory membership on each pass and reuses
parsed metadata only when the manifest bytes match. The index
checks the inventory once more after rendering. It retains exclusive
publication and still walks each output tree once. These checks
do not prevent later edits or detect every transient change. They
cannot authenticate a writer. Protect the original inventory digest
separately.

All 91 tests across saved products, index, layout, diagnosis, run
links and Map inputs and results passed with private PostgreSQL 16.
All 11 index tests passed after adding a concurrent publisher case.
The first check against a partial Python archive could not import
`source_groups`. Restoring the root Python modules alongside the
package resolved the setup error. No results came from that attempt.

### Repeat

Use Python 3.12 on Linux, a trusted checkout of b82347c1 in PRIOR
and the parent of the B42 and R14 archive directories in ARCHIVE.
Set TMPDIR to private scratch space with at least 3 GiB available.
The old implementation will intentionally accept the injected
changes inside disposable copies. Run from the revised checkout.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 8,12 python "$plan/r65_replay.py" "$ARCHIVE" "$PRIOR" >"$TMPDIR/pages.jsonl"
cmp "$plan/r65-pages.jsonl" "$TMPDIR/pages.jsonl"
```
