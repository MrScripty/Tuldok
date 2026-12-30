# M12 · Did a different checkpoint schedule change any weights?

## Protocol before implementation

Repeat the [G30](g30-checkpoint-intervals.md) check on the original
fixed-seed CPU fits. Given the two run IDs and model file names, report
every tensor name whose stored elements differ and the total number
of compared parameters. Ignore serialization metadata and physical
tensor order. Require equal names, shapes and dtypes for a conclusive
match. Distinguish signed zeros, NaN encodings and adjacent int64
values. This tests stored bits. It cannot establish finite weights,
successful training or equivalent predictions.

Compare the two save schedules for decoder model, character flow raw
weights, character flow EMA and plume model. Include the changed
schedule's raw versus EMA weights as a positive control. Cross-check
all verdicts and all per-tensor counts independently. No sampling.
Synthetic regressions must cover a late difference, reordered shards,
missing, reshaped and unknown types, mutation, truncation, selection
and limits. Preserve numerical scans, checkout checks and separate
offline verification. Require a visible failure on an unreadable file.

Compare the live v1 reader on restored backups with direct SafeTensors
using PyTorch and NumPy. Give both direct readers the correct file
paths in advance. Include opening both files, enumerating all tensors,
comparing the raw bytes and collecting names and counts. Give the live
reader the project and full run IDs. Also report the local scan alone
with resolved product roots. Use a warmed Python process with one
call per method before measurement and all 24 method orders per task.
Use the same task files and filesystem cache. Retain outliers. Report
median elapsed time, paired wins and correctness. Require a 10% lower
median than the faster direct reader for a live advantage on a task.
Report scan-only results separately. This does not test human effort
or cold starts. Before the change, time the existing NumPy numerical
scan on these files and check whether it can answer an exact question.

Use Python 3.12, private PostgreSQL 16, hidden CUDA, one math thread,
one CPU for comparisons, 4 GiB client memory, no swap and trusted
local backup copies. Keep original research and checkpoints intact.

## Before a stronger comparison

The first 24 rounds put the decoder live median at 36.445 ms,
against 116.518 ms with PyTorch byte views and 251.215 ms with NumPy.
None of the smaller studies met the target. The live reader might
benefit from the direct readers comparing one byte at a time. Test
three direct alternatives on all five tasks before interpreting that
result. Keep the original study and its conclusions separate.

Use SafeTensors with PyTorch integer views at the original word width,
SafeTensors with PyTorch memory mapped tensors and zero-copy NumPy
views at the same width, and a direct Python reader comparing chunks
by name using the recorded offsets. The last reader only needs to
handle these known valid, unsharded FP32 files. Require exact shape,
dtype, counts and per-tensor agreement with the original byte oracle.
Keep the original live method and order design, including 24 balanced
rounds, 10% target, same paths, CPU, memory and warmup. Compare
against the fastest median in the second study. Record losses too.

## Additional scale check before measurement

Use the M5 writer with 77 synthetic BF16 tensors and a billion
elements on each side. Change the partition from eight to seven
shards. Require identical bytes across every tensor, then flip only
the final byte in the last shard and require exactly block.76.weight
to differ. Require full coverage, no unread values and peak process
RSS below 128 MiB. Run on CPU 4 with hidden CUDA in the same 4 GiB
scope. This checks memory and correctness on known input. It adds
no training or comparative speed evidence.

## Results on 30 December 2026

**Changing the save frequency preserved all four weight sets.**
The decoder had 132 tensors with 50,563,072 parameters. Each image
weight set had 24 tensors with 1,399,568 parameters and plume had six
tensors with 2,981 parameters. All 24 tensors differed between the raw
image model and its moving average. The G30 tensor digests agreed on
every input. The 1,000 calls below and five separate CLI calls all
gave the expected answers. These are the CPU study configurations.

The old numerical reader also found the expected changed names on
these files. Its second call on the decoder took 620 ms. That reader
calculates more quantities but can return zero distance for distinct
integers such as 2⁶⁰ and 2⁶⁰ + 1. Use [exact comparison](../../contracts/project-folder.md#check-whether-a-replay-changed-any-tensor-bytes)
when the question is whether every stored bit survived.

### First comparison

Elapsed milliseconds by median, excluding warmup. The direct readers
used unsigned byte views. The scan column excludes project lookup.

| Files | PyTorch | NumPy | Scan | Live Tuldok |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 116.518 | 251.215 | 33.017 | 36.445 |
| Image EMA | 3.676 | 1.264 | 1.084 | 4.413 |
| Image raw | 3.527 | 1.296 | 1.205 | 4.503 |
| Raw vs EMA | 0.759 | 1.209 | 1.033 | 4.041 |
| Plume | 0.245 | 0.119 | 0.239 | 2.990 |

Live Tuldok beat the faster direct control in 24 of 24 decoder
rounds and zero of 24 for every other comparison.

### Stronger controls

The two word readers compare int32 views of FP32 storage. The NumPy
reader uses a view of PyTorch's mapped tensor. The chunk reader trusts
the known layouts and implements no general model safety policy.

| Files | PyTorch words | NumPy words | Python chunks | Live Tuldok |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 44.353 | 27.842 | 33.034 | 36.734 |
| Image EMA | 1.544 | 1.098 | 0.718 | 3.983 |
| Image raw | 1.626 | 1.197 | 0.907 | 4.199 |
| Raw vs EMA | 0.680 | 1.217 | 0.734 | 3.784 |
| Plume | 0.246 | 0.277 | 0.070 | 1.964 |

**No competitive win.** Live Tuldok lost all 24 rounds against
the fastest median control in each task. Even on the decoder the
median was 31.9% longer. In a separate exploratory decoder scan,
neither reusing two buffers nor switching from 256 KiB to 32, 64,
128, 512 or 1,024 KiB blocks improved the median. Repeat work
should measure the cost of locating runs and checking provenance
with the same guarantees on every path.

### Repeat

We restored the three verified G30 backups with their original names
under ROOT in an isolated PostgreSQL 16 profile. Keep the absolute
TULDOK_PROJECT_HOME for that profile. Use the repository on PYTHONPATH,
Python 3.12.3, CPU PyTorch 2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0.
Use a single CPU in a 4 GiB scope. The numeric control ran at b2aa2521,
the live reader at 26e4d02a, the extra controls at 2363ea90 and the
scale check at d176c9c6. These commands use the same protocol on the
current reader. The synthetic check needs 4 GB of temporary disk.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
p=docs/plans/single-computer-ai-research
taskset -c 4 python "$p/m12_compare.py" "$ROOT" --numeric
taskset -c 4 python "$p/m12_compare.py" "$ROOT" > "$DEST/first.jsonl"
taskset -c 4 python "$p/m12_direct.py" "$ROOT" > "$DEST/repeat.jsonl"
python "$p/m12_summary.py" "$DEST/first.jsonl" "$DEST/repeat.jsonl" > "$DEST/times.csv"
python "$p/m12_summary.py"
taskset -c 4 python "$p/m12_scale.py"
python -m unittest test_tuldok_project_weights test_tuldok_project_saved_products test_tuldok_project_cli.EntryGuide
```

Running the summary without arguments reads the [published seconds](m12-times.csv).
The first four columns after round and the second four are separate
experiments. Each uses the corresponding column order for warmup and
then every permutation in Python iteration order. The private
weight-identity-2026-12-30 archive retains all original launch records
and CLI answers. No GPU ran for M12.

At a billion BF16 values per side the initial eight versus seven
shards matched. After the last-byte edit only block.76.weight
differed. Both reads covered all 77 tensors with a peak of 26,064 KiB.
They took 0.413 and 0.401 seconds on newly generated, cached files.

All 69 focused checks passed. A temporary tree combining this reader
with 14 open branches passed 89 tests, including the CLI size limit,
offline selection and checkpoint recovery. The private archive records
the exact integration revisions. These checks do not replace full CI.
