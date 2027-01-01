# R46 · Which update actually appeared first in the resumed log?

## Protocol before implementation

In [R45](https://github.com/MrScripty/Tuldok/pull/638) the launcher
observed steps 609, 758 and 265 on its first qualifying polls. The
resumed traces began at 601, 753 and 255. Polling is useful for
elapsed time since staging but can skip the first logged step.

Keep the sampled observations unchanged. Record the first complete
metric strictly beyond the selected checkpoint and, separately, beyond
the parent's last known logged step. Preserve the trainer clock for
each. Never use it to date an update relative to staging. A sparse
metric cannot establish the first optimizer update. Only record
evidence from a bounded, ordered log prefix. A missing, ambiguous or
unsafe prefix must leave the unsupported answer unknown without
invalidating a confirmed restoration.

Check six retained continuations, the three R45 projects and the three
[R21](r21-measured-stop.md) reference models. Independently parse the
complete child logs and update traces. Require the same first step on
both thresholds for each dense log and identical trainer timestamps
to the original metrics. Check the older stored reports separately
without rewriting them. Repeat one CPU plume stop and continuation
through the CLI on a new project and require exact trace, weights,
validation and reuse against direct execution. Verify the JSON,
human-readable run report and workspace. Use one CPU thread per fit,
CUDA hidden, a private database and at most 4 GiB for the study.

## Measurements on 30 December 2026

The full metrics and update traces agreed with the bounded reader
at all 14 boundaries. Six of the seven launcher polls first saw a
later step than the first child metric. The largest gap was 36 steps.
See the [logged and sampled readings](r46-readings.json).

| CPU fit | Saved step | Last parent step | First metric past save | First poll past save | First metric past parent | First poll past parent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R21 decoder | 27 | 27 | 28 | 28 | 28 | 28 |
| R21 character flow | 932 | 932 | 933 | 948 | 933 | 948 |
| R21 plume | 739 | 739 | 740 | 776 | 740 | 776 |
| R45 ordinary interrupt | 600 | 750 | 601 | 609 | 751 | 762 |
| R45 interrupt after save | 752 | 752 | 753 | 758 | 753 | 758 |
| R45 early interrupt | 254 | 254 | 255 | 265 | 255 | 265 |
| Fresh plume | 738 | 738 | 739 | 746 | 739 | 746 |

The first six pairs of metric readings are retrospective. Separate
recoveries of those six project backups verified the original sampled
observations and the absence of the new fields. All outputs remained
in private storage. The new run recorded both readings at confirmation.
Step 739 appeared at 0.017219 seconds on the trainer log clock. The
launcher observed 746 at 2.033 seconds from staging. The two clocks
have different origins. Neither measures the exact time from staging
to the first new optimizer update.

The fresh 1,200-update fit matched the direct CPU trace, weight
tensors and 72 validation observations. Its three exported products
verified. Recovery into a new PostgreSQL database and empty product
store preserved the entire restoration report and left zero builds
or blocked steps for validation. Search **Plume · Recovery observations**
in the private Map for the follow-up.

## Repeat the comparison

Use Python 3.12 with CPU PyTorch and a private PostgreSQL database
configured through TULDOK_DATABASE_URL. Choose an unused output
directory outside Git. R21 contains the byte-decoder, character-flow
and plume-world directories from the measured stops. R45 is the study
directory passed to r45_interrupt.py. Only use trusted local data.
The comparison script reads those complete historical JSON logs. The
production reader has separate byte and record limits.

```sh
export CUDA_VISIBLE_DEVICES="" PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 4 python -m scripts.check_measured_stop plume-world "$OUT"
python docs/plans/single-computer-ai-research/r46_observations.py "$R21" "$R45" "$OUT"
```

Check the new child ID in the output against `tu run` in the generated
project with TULDOK_PROJECT_HOME set to its tuldok/products directory.
Repeat with `--json`. For the older runs, recover each original archive
in separate storage and query its recorded child by ID. The new
[contract](../../contracts/project-folder.md) explains sparse logs,
limits, clock origins and missing values.

## Verification

The CPU continuation, checkpoint stop and launcher suites passed 131
tests, including two run separately in a private 8 MiB volume. The
final CLI check passed seven tests including the entry guide. The
workspace passed 20 presentation checks. On a temporary checkout
combining the recovery changes with PRs #625, #632, #637 and #638,
nine targeted checks passed along with the presentation tests.

The initial browser journey passed. An intermediate run timed out
waiting for outstanding requests after reloading during an unrelated
pending checkpoint stop. The drawer already showed the pending state.
There were no reported script or HTTP errors. The cause remains
unconfirmed. A phone screenshot also showed that the report needed
its own scrolling area. The final browser run passed including that
reload, with the full report expanded and checked for overflow at
390 and 1440 pixels. Use a disposable database for these checks.

```sh
python -m unittest test_tuldok_project_continuation test_tuldok_checkpoint_stop test_tuldok_project_launcher
node tests/test_project_author.cjs
node tests/browser_project_workspace_training.cjs
```
