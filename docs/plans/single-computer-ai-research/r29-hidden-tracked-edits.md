# R29 · Can Git hide a change to a training input?

## Reproduction and decision

On 30 December 2026 at 9fc1c37e, use disposable copies of the three
[B38 studies](b38-evaluator-cost.md) as in [B43](b43-shared-cases.md).
For each copy, change one byte of the evaluator, trainer or dataset
source with either assume-unchanged or skip-worktree set on that path.
Confirm Git status is clean. Require the changed path in the checkout
comparison, rejection by the clean-run check, no current rankings on
any requested metric, and identical answers after each repair. Keep
the actual index byte-for-byte intact.

Use Python 3.12, Git 2.43, PostgreSQL 16, one CPU, a 5 GiB client
limit, swap disabled and CUDA hidden. Compare warmed checks for clean
code before and after on the same copies. Flag any median increase over
10% for returning the five worst cases per metric through the Python
API. Check the cost of comparing a 20,000-file tree separately.

## Results

All 18 edits initially left the old case rankings visible and passed
the clean-run check. With the [snapshot change](../../../tuldok_project/snapshot.py)
all 18 were detected, the rankings were withheld, and the clean-run
check refused the changed path. All repairs restored the original
answers. In the build fixture the initial dirty fit was refused before
any run started. After a successful fit a new edit made it stale.
Reverting the edit restored it without another fit.

The first implementation inspected index entries on every read.
The image and plume case queries slowed by 21.1% and 12.5%. The
updated reader remembers whether extra checks are needed for a selected
scope on an ordinary index. It keys this decision by file identity,
size, modification time and change time. It always checks flagged
working files again. A linked worktree uses a fresh listing. A private
index allows Git to check the files without the flags or cached stat
data. Scratch work and explicit continuation from an original commit
retain their existing rules.

| Clean task | Original median ms | Updated median ms |
| --- | ---: | ---: |
| Decoder rankings | 16.86 | 16.51 |
| Character flow rankings | 20.64 | 20.34 |
| Plume rankings | 19.82 | 19.02 |
| Compare 20,000 files to the current commit | 24.10 | 23.99 |

Each row uses two persistent workers. Discard the first call per worker
and alternate their order over 32 pairs. Full answers agreed. The
small timing differences on a shared workstation do not establish a
speedup. The public comparison uses `snapshot.changed_since` with
the current commit. A separate internal check asking for only
`WorkTree.changed` on a new object took about 4.7 ms instead of 2.4 ms
on the small projects because it now locates the index first.

In another check on 20,000 four-byte files, the median of nine warm
comparisons was 28 ms without flags, 51 ms with one assumed-unchanged
path and 485 ms with all paths assumed unchanged. A change to the last
flagged path was found in both cases. This cost matters for very large
sparse or flagged checkouts. The check covers the two index flags and
continues to rely on Git's file comparisons and repository settings.

The private tracked-inputs-2026-12-30 archive retains the before and
after probes, raw timings and extra checks for sparse and split indexes,
SHA-256 repositories, executable mode, links, staged changes and a file
name containing a newline. The initial timing harness could not encode
a frozen set. It was repaired before recording the comparison.

## Regression checks

Run against a disposable database with the CPU environment.

```sh
CUDA_VISIBLE_DEVICES='' PYTHONPATH=.:tests python -m unittest \
  test_tuldok_project_snapshot test_tuldok_project_builds \
  test_tuldok_project_case_inspection test_tuldok_project_continuation
```

195 tests passed in the main check. The two disk exhaustion tests
were skipped there and passed separately on a private 8 MiB volume
using the [R8 procedure](plan.md#r8-linux-verification).
