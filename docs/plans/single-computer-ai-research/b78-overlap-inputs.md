# B78 · Can checking the dataset overlap reading the scores?

## Protocol before implementation

[The linked comparison](b76-linked-documents.md) missed the B72
competitive target on all three pilots. Each pilot has one large
dataset file (18, 44 or 64 MB). Reading it after historical discovery
and the evaluation trees leaves a single long read at the end.
Earlier private trials sharing only evaluation reads saved about
2 ms on plume and missed the direct reader.

Try a bounded, optional head start on one large dataset file for a
verified seed comparison. Use only dependencies selected by the
checked inventory. Keep checking the inventory against its pin and
verifying each whole tree after capturing the scores, including any
file changed during comparison. Never use speculative success as a
verification result. Do not read unrelated runs or execute project
code. Keep ordinary descriptive requests on their existing path.

Use [B72](b72-verified-seeds.md) and its trusted B42 pilot exports.
Start each request with an empty digest cache on a warm filesystem.
Compare the combined verified Python request at 50f79054 and on
the candidate, the faster B76 direct method for each study, and
a direct Python control that schedules the dataset concurrently
with historical Git discovery and the other trees. The controls
can assume these fixed layouts, settings and trustworthy paths.
Keep two CPUs (4 and 6), 4 GiB, no swap and CUDA hidden.

Use one warmup per method and all 24 permutations, then repeat with
project and order lists reversed. Record times and answer hashes.
Require unchanged full API reports and matching compact answers.
Check refusal of a corrupted dataset, fit and evaluation in private
copies and recovery on repair. Confirm both retained F8 comparisons
still match exactly. Only time clean copies. Report setup separately.
Require at least 10% lower median than the previous API per pilot
in both series and separately compare to the fastest direct method.
Report misses. This measures software time for one diagnosis and
cannot establish a human time saving.

## Decision on December 31

Keep the existing reader. The worker saved 2.5–13.8% against Tuldok
but cleared the 10% threshold in only one of six cells. The concurrent
Python reader was fastest in all six. Its dataset worker completed
the whole dataset walk while the foreground thread checked history,
fits and scores. The prototype warmed one large file, joined the
worker and then verified the input trees. The Python reader assumes
one known dataset and fixed, trustworthy input layouts. These
measurements cannot isolate how much each difference contributed.

Median milliseconds after warmup from [the raw series](b78-results.jsonl)
follow. Direct uses B76's faster control per study (parallel on decoder).
The workstation had heavy competing CPU work during the experiment.
Compare methods within a row. Timing across dates is unreliable.

| Pilot and order | Previous | Prototype | Direct | Concurrent | Saved vs previous |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 49.847 | 47.688 | 38.378 | 37.303 | 4.3% |
| Images | 77.261 | 73.962 | 69.201 | 67.942 | 4.3% |
| Plume | 109.321 | 101.762 | 93.966 | 92.222 | 6.9% |
| Plume reversed | 106.222 | 91.539 | 93.230 | 78.307 | 13.8% |
| Images reversed | 82.023 | 80.002 | 73.974 | 66.055 | 2.5% |
| Decoder reversed | 48.971 | 45.009 | 37.612 | 35.155 | 8.1% |

All 600 timed answers including warmups matched the B76 answer hashes.
The full reports matched across API revisions. All 72 damage attempts
were refused and repair restored each answer. Both 64-evaluation
steering reflection comparisons matched their prior CLI JSON byte
for byte. The B42 source checksum list passed before and after.

The private prototype at f7401169 considered up to 64 top-level
entries of the first selected dataset. It could warm one regular
file from 8 through 128 MiB. A hint never decided the verification
result. All 74 targeted tests passed, including 14 with private PostgreSQL 16.
Tests covered replacement after a read, unavailable
threads, checking the pin before launching work and reading once.
A future test should account for concurrent direct verification from
the outset. Competing with serial reads alone would overstate gains.

The [follow-up](b82-input-prefetch.md) checked two workers, a shared
queue and nested checkpoints. It includes separate measurements for
historical lookup, score reads, queue completion and input verification.

## Reproduction

Use CPython 3.12 with Tuldok dependencies. The private archive
`overlap-inputs-2026-12-31` holds the checked trial bundle, test logs
and original timing files. Use a clean clone with 50f79054 available,
set TRIAL to the archive path, ARCHIVE to B42 and WORK to a new
private directory. The [driver](b78_replay.py) checks trusted pilot
copies only. Running it against the released code alone compares
the original reader with itself.

```bash
git bundle verify "$TRIAL/experiment.bundle"
git fetch --no-tags "$TRIAL/experiment.bundle" refs/heads/trial/b78-dataset-worker
git worktree add --detach "$WORK/test" f7401169
mkdir "$WORK/before"
git archive 50f79054 tuldok_project | tar x -C "$WORK/before"
cd "$WORK/test"
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
unset TULDOK_DATABASE_URL
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 nice -n 10 taskset -c 4,6 \
  python "$plan/b78_replay.py" "$WORK/before" "$ARCHIVE" "$WORK/results.jsonl"
```
