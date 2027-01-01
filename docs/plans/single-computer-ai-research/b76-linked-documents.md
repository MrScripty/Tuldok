# B76 · Historical reads in saved comparisons

## Protocol before implementation

At `00bbee81` a small linked comparison with inline settings launches
six Git processes. The project location and exact commit are resolved
separately. The manifest and benchmark use two more processes and the
recipes another two. Test combining these operations for complete
linked panels. Read the original commit, verify every regular mode,
size and blob identity, validate settings and match the declarations
even if an export supplies incorrect links. Keep unlinked comparisons
and external settings working. Bound any speculative read to the
existing 64-document and 1 MiB group limits. Retain no data across
requests.

Replay the three B42 lineage exports on CPU with CUDA hidden and no
database. Use NLL, energy and endpoint respectively, one metric per
request and up to 200 regressions. Compare the original and revised
Python APIs with the B58 direct Python reader given prepared labels
and metric direction. Verify all selected evaluation trees and
encode the same answers. Verify the complete Tuldok reports against
each other as well. Clear process file digests before each timing.
Use a warmup and four repetitions of all six method orders, then
repeat with study and method order reversed. Run on cores 4 and 6
under a 4 GiB memory ceiling with no swap. Exclude clone, setup and
import costs. Require at least 20% lower median time than the prior
API per project in both series. Report the distinct threshold of 10%
less time than direct Python separately.

Check exact Git call counts in a separate pass. Verify that missing,
linked, oversized and changed definitions and non-commit objects
cannot provide scores. Check each implementation on both retained
96-evaluation steering exports. Repeat B72 on an isolated integration
with the pending verified input reader. Keep competitive claims open
where the stronger control still wins.

## Timing clarification before repeating

The first forward and reverse series shared CPU affinity with the
test suite. Keep both. Repeat the same two series after the suite
and local integration tests finish to distinguish competition for
CPU time. Report all four, with the same thresholds. The additional
runs cannot erase an earlier miss.

## Results on December 30

Revision `f299cc97` used three Git processes for all three linked
pilots, down from six. One process located the project and verified
the exact commit. One looked up regular files and their sizes. One
read the bodies by object ID. Recipe names in the export are hints.
The committed benchmark determines the required paths. A hint can
only satisfy the next request with the same paths and byte limits.
An absent, nonregular or oversized hint defers the recipe read.

All 900 encoded answers including warmups agreed with the direct
reader. The full API reports also matched. The following medians
in milliseconds come from the [first series](b76-results.jsonl)
and [repeat](b76-repeat.jsonl). Shared means the local tests also
had access to those cores. Without tests still includes other host
activity. Reverse changes both project and method order.

| Project | Load and order | Original | Revised | Prepared Python | Saved vs original |
| --- | --- | ---: | ---: | ---: | ---: |
| Decoder | Shared | 21.028 | 12.389 | 1.276 | 41.1% |
| Decoder | Shared reverse | 23.351 | 13.673 | 1.356 | 41.4% |
| Decoder | Without tests | 16.329 | 9.556 | 0.893 | 41.5% |
| Decoder | Without tests reverse | 16.464 | 9.590 | 0.853 | 41.7% |
| Images | Shared | 29.412 | 20.306 | 7.805 | 31.0% |
| Images | Shared reverse | 30.660 | 21.214 | 7.965 | 30.8% |
| Images | Without tests | 21.021 | 14.341 | 5.151 | 31.8% |
| Images | Without tests reverse | 14.661 | 11.289 | 4.971 | 23.0% |
| Plume | Shared | 57.785 | 47.698 | 36.476 | 17.5% |
| Plume | Shared reverse | 57.633 | 50.966 | 36.807 | 11.6% |
| Plume | Without tests | 41.696 | 34.337 | 24.482 | 17.6% |
| Plume | Without tests reverse | 33.076 | 27.894 | 21.530 | 15.7% |

The decoder and images met the internal 20% target in every series.
Plume missed it in all four. **No project beat prepared Python.**
That control starts with the correct labels and direction and omits
historical checks. All methods verify the selected output trees.

On the [external settings studies](b60-historical-settings.md) calls
fell from eight to five and all three reports matched. The two
96-evaluation steering exports used seven calls each instead of
eight. They exceeded the group size and kept the separate recipe
read. Both reports matched the original CLI output as parsed JSON.

### Integration checks

The isolated merge of `00bbee81`, `94d3c64e`, `4897f3e8`, `e81d3bcb`,
`a93804f0` and `f299cc97` produced tree `7a31786c`. Both steering
reports with verified inputs matched byte for byte. The [B72
replay](https://github.com/MrScripty/Tuldok/blob/94d3c64e52e7add05157a612f595796efc7b6d94/docs/plans/single-computer-ai-research/b72_replay.py)
also looked up the historical settings and verified every recorded
fit and dataset. All 300 answers matched, including the prior answer
digests. All 24 checks of damaged copies refused and recovered after
repair. The [timings](b76-b72.jsonl) in milliseconds show the
remaining cost against the faster direct control.

| Project | Separate calls | Combined | Direct | Direct parallel |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 30.054 | 29.263 | 26.621 | 22.625 |
| Images | 60.488 | 61.010 | 57.391 | 57.651 |
| Plume | 65.301 | 59.794 | 54.747 | 55.133 |

No verified comparison cleared the competitive threshold. The
direct controls rely on trusted regular files, one revision and
inline settings. A useful next check is whether sharing reads across
the four evaluation trees helps plume. Each contains 53 files and
about 8 MB. Preserve the single capture of each requested result.

### Reproduction

Use Python 3.12 with the current repository on PYTHONPATH. Supply
the private [B42 archive](b42-saved-inputs.md) as ARCHIVE and an
empty private work directory as WORK. The [driver](b76_replay.py)
clones the trusted bundles in temporary storage. Use a new output
filename for each invocation.

```bash
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
unset TULDOK_DATABASE_URL
plan=docs/plans/single-computer-ai-research
mkdir "$WORK/before"
git archive 00bbee81 tuldok_project | tar x -C "$WORK/before"
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 nice -n 10 taskset -c 4,6 \
  python "$plan/b76_replay.py" "$WORK/before" "$ARCHIVE" "$WORK/results.jsonl"
```

The four initial tests reproduced excess calls or missing support.
The revised branch passed 191 tests with private PostgreSQL 16. The
integration added benchmark origins and integrity to these suites
and passed 219. B42 source checksums passed before and after.

```bash
PYTHONPATH=.:tests python -m unittest test_tuldok_project_snapshot \
  test_tuldok_saved_conditions test_tuldok_saved_switches test_tuldok_project_saved_cases \
  test_tuldok_project_saved_products test_tuldok_project_offline_evidence_v1 \
  test_tuldok_project_saved_evidence_cli test_tuldok_project_saved_comparison
```
