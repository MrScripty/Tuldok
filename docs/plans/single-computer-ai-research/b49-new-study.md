# B49 · Does creating the index change the diagnosis result?

## Protocol before measurement

Use ddeaf61a and the three restored [B43](b43-shared-cases.md)
CPU studies. Start after opening the project. Give each reader the
project path, subject and metrics. Ask for the five worst cases on
each metric, their shared positions and the three current producers.
Verify all three product trees on each request. Require exact equality
with the original B43 answers and unchanged producer records. Do
no training. Use private copies, one CPU, a 5 GiB limit for readers,
no swap and no CUDA. Keep the PostgreSQL 16 server separate.

Compare the combined CLI against the B43 Python control both with
a prepared index and with no index. For the latter, fetch producer
records from the local database and write the index in the same
process that answers the question. Use a new path on every request.
Also measure index creation alone in a separate process. Do not
add that time to the single-process measurement. Give Python the
query code in advance. This measures the machine cost of starting
with a new study, excluding development, installation and human time.
The prepared index only applies while producers stay unchanged.

Use fresh CPython processes with warm file caches. Exclude one
warmup per route. Rotate the three answer routes through all six
orders per project and alternate setup alone first and last. Include
startup, answer extraction and sorting. Record all wall times.
Require a median at least 10% below the fastest applicable control
for an advantage on each task. Describe short trials without
inferring population effects.

## Result on 30 December 2026

Direct Python remained faster even when it created an index on
every request. The CLI took 13.1% longer on the decoder, 59.0%
longer on images and 30.4% longer on plumes than this fresh Python
route. No study met the speed target. The decoder had the most
variation. One fresh Python request took 773 ms, compared with a
maximum of 621 ms for the CLI.

| Median ms | Index creation alone | Python with new index | Python with ready index | Tuldok CLI |
| --- | ---: | ---: | ---: | ---: |
| Byte decoder | 162.85 | 543.40 | 451.32 | 614.55 |
| Character flow | 155.07 | 207.37 | 92.49 | 329.78 |
| Plume world | 156.83 | 215.29 | 98.59 | 280.71 |

All 63 answers including warmups matched B43. Each project retained
13 producer records with three current products. The [timings](b49-timing.csv)
also include 21 standalone setup calls. Round zero is the warmup.

Both routes use the same tree digest implementation. Python trusts
the current flags in the database and assumes complete, ungrouped
numeric results. It does not check for edits in the checkout or
supply prediction traces. The CLI does both. Compare those checks
and database startup separately before changing the reader. A stale
index can still name intact files from an obsolete run.

## Reproduction

Follow [B43 relocation](b43-shared-cases.md#reproduction) in a
disposable profile. Run from the repository root on Linux with the
CPU interpreter, local socket, product home and an unused output path.
The [runner](b49_replay.py) uses the original B43 query and ranking.
Keep the indexes and answers private. Compare each answer byte for
byte with the corresponding B43 answer for the same saved runs.

```bash
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD" PYTHONHASHSEED=0
unset PYTHONDONTWRITEBYTECODE
systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 taskset -c 4 \
  python docs/plans/single-computer-ai-research/b49_replay.py "$PROJECTS" "$OUT" > timings.csv
```
