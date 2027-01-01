# B92 · How quickly can a researcher identify damaged fits and affected scores?

## Protocol before implementation

Repeat [B71](b71-diagnose-exports.md) at b2ddf2f0. A batch shares
a read-ahead over up to 16 trees. The verification walk waits until
all speculative reads complete. Measure letting the caller verify
other runs while workers read large files. Keep the final walk,
identity checks, detection of changed membership and metadata, and
the distinction between a damaged fit and a result with missing
inputs. Do not change the report format or make any repair. Cap
queued work and avoid nested pools. Check unavailable workers,
single CPU, different file sizes, a late mutation, missing files,
malformed and cyclic history, exact answers and cleanup on failure.

Use the three B42 archives and the retained 896-run Steering lookahead
export. Work on disposable copies. In each remove the second fit and
change one byte of the first. Include the original B71 separate
and shared direct controls, the prior API and the candidate. Time
from discovery through encoding the same sorted report. Check all
four methods including a warmup in each project and all 24 orders,
then repeat reversing projects and orders. Compare the first and
last six permutations on steering if a full pass exceeds 15 minutes.
Use warm filesystem caches, clear process file digests each call,
and exclude setup and interpreter startup. Keep the shared-host
timings and report misses. Check each reference dataset separately
for downstream damage and require exact recovery after repair.
Compare one CPU separately, with one warmup and six alternating
pairs against main. Use CPUs 4, 6, 8, 10 on Linux, Python 3.12,
hidden CUDA, 4 GiB RAM and no swap.

A speed win requires at least 10% less median time in both passes.
Apply this independently against main and the fastest direct control
per project. Require complete agreement, a win over main on at least
one project and no slowdown above 10% on any for shipping. If the
change misses, keep the prototype and evidence separately. These are
small reference exports and a larger real archive. Do not infer
human time or final reference-scale acceptance.

## Decision

**Keep the current reader.** The prototype saved 12.35% and 22.59%
on the 896-run steering study, but cost 31.49% more time in the first
image pass. No project beat its faster direct control by 10% in both
passes. This misses the shipping rule and the competitive target.
The large swings across passes on a shared host warrant caution even
for steering. The single-core results suggest some savings can come
from skipping speculative work entirely.

Median milliseconds on four logical CPUs, excluding warmup, rounded
to three decimals. The two direct readers use the same digest code
and assume a known layout and valid acyclic graph.

| Pass | Project | b2ddf2f0 | Prototype | Direct serial | Direct parallel |
| --- | --- | ---: | ---: | ---: | ---: |
| Forward | Decoder | 82.627 | 78.201 | 125.319 | 79.836 |
| Forward | Image | 49.049 | 64.495 | 75.127 | 70.265 |
| Forward | Plume | 46.567 | 42.619 | 73.005 | 45.013 |
| Forward | Steering | 397.390 | 348.325 | 339.221 | 317.124 |
| Reverse | Steering | 771.859 | 597.506 | 512.343 | 567.572 |
| Reverse | Plume | 47.429 | 47.532 | 77.722 | 48.917 |
| Reverse | Image | 30.428 | 26.348 | 44.240 | 29.386 |
| Reverse | Decoder | 23.539 | 22.143 | 33.672 | 23.530 |

On CPU 4 alone the corresponding main and prototype medians were
26.048 and 24.038 ms for decoder, 51.766 and 50.767 for image,
77.880 and 69.886 for plume and 420.702 and 312.127 for steering.

## What was checked

The [experimental patch](b92-prototype.patch) schedules up to 256
large files per batch, using up to three helpers. The caller visits
trees with less pending work first. One CPU uses the ordinary walk.
The new overlap test failed on the baseline. All 16 diagnosis and
integrity tests passed on the prototype, including late mutation,
worker startup failure and cleanup after an interrupted walk.

All 904 timed answers including warmups matched. Each of the three
nine-run pilots lost two fit outputs and blocked two intact scores.
The [steering archive](https://github.com/MrScripty/Tuldok/pull/707)
lost two fit outputs and blocked 24 intact scores. Damaging the shared
dataset separately in each pilot blocked the other eight runs. All
repairs restored the original reports and verified inventories. The
source files passed checksum checks before and after testing. Each
project's answer and inventory hashes matched across all three passes.

## Repeat on disposable copies

The [raw measurements](b92-times.jsonl) record nanoseconds in execution
order per method, beginning with one warmup. The [driver](b92_replay.py)
uses Python 3.12.3 on a Core Ultra 9 275HX. Each four-CPU pass completed
all 24 permutations. The single-CPU pass used twelve pairs in six
alternating blocks. Repeating the exact inputs requires the retained
B42 parent directory and F18 study outputs with the recorded inventory
hashes. Use a fresh isolated checkout of b2ddf2f0 with the project
dependencies and a writable temporary directory. Set EVIDENCE to the
absolute directory containing this note, B42 to the directory containing
the three pilot folders and F18 to the 896-run export.

```bash
set -eu
scratch=$(mktemp -d)
cp tuldok_project/saved_products.py "$scratch/original.py"
git apply "$EVIDENCE/b92-prototype.patch"
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest test_tuldok_diagnose_products test_tuldok_project_integrity
for mode in forward reverse single
do
    cpus=4,6,8,10
    if test "$mode" = single; then cpus=4; fi
    systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
        nice -n 10 taskset -c "$cpus" python "$EVIDENCE/b92_replay.py" \
        "$scratch/original.py" "$B42" "$F18" "$scratch/$mode.jsonl" "$mode"
done
```

The patch restored the tested file hashes on a clean copy of the
three baseline files. The production package remains unchanged.
