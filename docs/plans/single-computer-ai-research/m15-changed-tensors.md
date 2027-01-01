# M15 · Compare two different trained decoders

## Protocol before implementation

[M14](m14-read-buffers.md) measured one large decoder with identical
weights. Compare the [R14](r14-checkpoint-lineage.md) local and full
attention decoders at seed 17 instead. Each has 132 stored FP32 tensors
and 50,563,072 stored values. Use [G30](g30-checkpoint-intervals.md)
to check unchanged weights and a changed raw versus EMA image model.
Keep trusted inputs private. Use one logical CPU (4), one math thread,
4 GiB without swap, hidden CUDA and warm filesystem. No training.

At 071d3992 the NumPy reader expands both changed sides into float64
buffers before subtracting, squaring and multiplying. Try retaining the
original views and converting within each arithmetic operation.
Respect the 262,144-value reduction boundaries. Require exact equality
of complete reports, including totals, coverage and nonfinite accounting.
Check BF16, FP16, FP32, mixed and integer encodings and overflow. Retain
short-read and file replacement checks. If the trial misses the gate,
preserve its evidence separately from the release.

Compare full numerical scans with both paths already resolved. Time
the original, the prototype and both mapped M13 controls. Check every
tensor against the independent M13 NumPy calculation using the same
1e-10 relative and 1e-12 absolute tolerance. Include the reads and
all reported reductions. Exclude imports and fixture checks. Warm
each method once and take all 24 method orders. Reverse both orders
and tasks in a second series. Require at least 10% lower median time
on the changed decoder compared to the previous Tuldok scan in both
series, with no slowdown above 10% on either other task. Report the
same 10% target against the fastest direct method separately. Test
the public saved API separately with full integrity checks, clearing
file digest state before each call. Measure sharded scale and peak
memory with the existing eight versus nine shard checker. Report
limited scope. Scan-only timing cannot establish a researcher win.

## Additional protocol before parallel work

The first complete forward order missed the changed-decoder target.
A prototype with direct views also required more time on FP16 in
an exploratory check. Keep the existing conversions. Test a bounded
helper processing one full piece while the caller processes another,
only for large NumPy scans with at least two CPUs available. Retain
the existing file handling, limits and exact arithmetic order, including
for changed BF16 values and nonfinite inputs. Check refusal of a file
replacement, worker exceptions and unavailable workers. Require no
more than one outstanding task and under 128 MiB peak process RSS
on the billion-parameter checker.

Repeat both orders on CPUs 4 and 6. Include worker launch and join
in every call. Give both direct methods two threads on the same CPUs.
Use mapped PyTorch tensors as NumPy arrays with one task per tensor,
either measuring with einsum or computing float64 dot products in
blocks of 65,536 values. Include each file open and the per-layer
results. Direct methods can assume stable, finite FP32 files. Keep
one BLAS thread per task. Use the same M13 accuracy checks. Report
both the faster parallel control and the faster of the one-CPU
controls. Repeat the saved API check separately in each series.

Require the same 10% reduction against released Tuldok on the changed
decoder in both orders. A second gate applies to unchanged decoder
and image. Flag more than 10% slower in both orders on either task.
Check that the one-CPU and small scans avoid creating a pool.
Report each miss, including the 10% competitive target. These
exploratory comparisons use a shared desktop, with other activity
on the GPU. No device load is requested by the benchmark.

## Results on January 1

**Keep the helper for large NumPy scans.** It cut changed-decoder
scan time by 14.3% and 21.9% against 071d3992. Both controls stayed
within the slowdown limit. The fastest mapped reader still took
about half as long on two CPUs. The public saved comparison, including
integrity checks, improved 7.4% in one order and regressed 1.5% in
the other. Neither the competitive target nor a consistent saving
for the complete task was demonstrated.

Median milliseconds on CPUs 4 and 6. Each cell gives forward then
reverse. The two mapped controls assume stable finite FP32 files
and omit the export checks.

| Task | Previous | With helper available | Mapped einsum | Mapped blocks |
| --- | ---: | ---: | ---: | ---: |
| Changed decoder | 365.9 / 378.0 | 313.6 / 295.3 | 224.7 / 236.5 | 152.5 / 158.6 |
| Same decoder | 112.5 / 111.4 | 113.0 / 106.9 | 86.6 / 68.2 | 69.7 / 60.8 |
| Raw vs EMA image | 10.0 / 12.5 | 9.8 / 12.0 | 9.7 / 12.1 | 6.4 / 8.1 |
| Saved changed decoder | 952.8 / 1177.8 | 882.8 / 1195.3 | — | — |

On CPU 4 alone the original changed-decoder scan took 411.9 / 424.2 ms
versus 560.3 / 510.7 for the faster direct method in each series.
The rejected views prototype took 464.1 / 435.9 ms. It reused the
two input views, forcing float64 in subtract, square and multiply.
It passed 845 mixed-type report checks and missed the speed target.
An earlier series stopped when the driver omitted the export's
project ID from the expected public result. We corrected the
expectation and repeated the series. The private archive retains
the discarded partial run and prototype patch.

[Raw measurements](m15-times.jsonl) contain four complete series.
Each includes three tasks with one warmup and 24 measured rounds
for four methods, plus one warmup and two measured rounds for the
two public calls. We cleared process digest state before every
call. All 1,224 results including warmups passed the protocol
checks. The image stayed serial in Tuldok. Repeated reads on
one shared machine provide no independent researcher trials.

## What differed in the models?

The local versus full attention decoder difference norm was 7.791765,
4.565% of the baseline norm, with cosine 0.998958. The largest layer
distance was 1.547991 in blocks.0.qkv.weight. The largest individual
change was 0.012048 in token.weight. The two runs also differed in
checkpoint cadence. These descriptive distances cannot isolate the
effect of attention or rank the models. G30's cadence pair gave
distance zero and its image pair gave 0.666935 over 1,399,568 values.

## Verification and replay

The [sharded checker](m15-billion.jsonl) covered all 77 tensors and
one billion BF16 values per side across eight versus nine shards.
Both changed scans returned exactly 19364.916731037083 in 10.72 and
9.90 seconds, peaking at 54.66 MiB RSS. Both identical scans returned
zero in 2.11 and 2.50 seconds, peaking at 46.03 MiB. This checks
synthetic weights. No billion-parameter model was trained.

The weights, saved products and offline evidence suites passed 91
tests with a private PostgreSQL 16 instance. Four helper tests cover
exact reports, replacement, fallback, worker errors and serial paths.
All 24 R14 and 106 G30 archived checksums passed after the runs.

Use the repository root, a private scratch directory, trusted R14
outputs and G30 backup folders. We used Python 3.12.3, NumPy 2.3.5,
PyTorch 2.14.0+cpu and SafeTensors 0.8.0. The [driver](m15_drift.py)
uses M13 and the adjacent G30 manifest. Match the resource limits
above and substitute two available CPUs as needed.

```bash
plan=docs/plans/single-computer-ai-research
git show 071d3992:tuldok_project/inside_weights.py > "$scratch/original.py"
export PYTHONPATH=. CUDA_VISIBLE_DEVICES='' MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for order in forward reverse; do
  taskset -c 4,6 python "$plan/m15_drift.py" "$R14/outputs" "$G30" "$scratch/original.py" "$order" --pair
done
for flag in '' '--identical'; do
  taskset -c 4,6 python scripts/check_weight_comparison.py --scan numpy --shards 8 \
    --parameters 1000000000 --dtype BF16 --runs 2 $flag
done
```
