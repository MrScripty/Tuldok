# M20 · Can two independent reads speed up a decoder comparison?

## Decision before changing the reader

Start from ce7fb01f. The prior three-helper trial in PR 775
missed its adoption rule. The caller spent more time in reads
as calculation workers were added. Test one helper that reads
and reduces a full piece while the caller does the same for its
neighbor. Use positional reads into separate reusable buffers.
Keep at most two pieces of each model for these pairs. Leave
tails, small scans, single CPU and other engines serial. Check
short reads, exceptions on either thread, descriptor lifetimes,
file replacement, failed helper startup, mixed precision, nonfinite
values and exact equality with the prior report. No mapping of
untrusted files or new runtime dependency.

Use the unchanged m19_replay.py from PR 775 with the M15 inputs
and four direct controls. Verify both source archives before
and after. Use the original M13 tolerances of 1e-10 relative or
1e-12 absolute, compare all tensors and totals and require both
producer records for saved comparisons. Run both orders once,
even under host pressure. Record pressure for context. Clear
digest caches between answers. Use CPU PyTorch 2.14.0, NumPy
2.3.5, Python 3.12.3, SafeTensors 0.8.0, one math thread, no CUDA,
four CPUs (2, 4, 6, 10) and 4 GiB without swap. Exclude imports,
fixture setup and correctness checks. Warm up once before two
sets of six balanced rotations, reversing for the second process.

Keep the change only with at least 10% less median elapsed time
on the changed decoder scan in each order, at most 30% more median
process CPU there and no other task over 10% slower in both orders.
Require at least 10% less median elapsed time than the fastest
direct method on the complete saved task in both orders to claim
a competitive win. Before adoption repeat the M17 precision,
150M and billion-value checks under 128 MiB peak RSS.

## Pair result and second protocol

The [pair trial](m20-pair.patch) saved 5.74% and 8.65% on the
changed decoder. It missed the adoption rule. Its complete saved
comparison was 16.15% and 8.24% slower than the fastest direct
reader. Keep both observations. With these 132 tensor shapes the
trial submits 80 pieces and waits after each pair. Most of the
work could instead proceed independently.

Try a single submission for the first half of the total values,
rounded to a piece boundary within the crossing tensor. Each thread
opens its own streams. Preserve all file checks, merge in file order
and keep the serial path for small scans and unavailable helpers.
Use the original read and reduction code. Check that a single large
tensor can still use the helper, including a split with a short tail.
Both workers must finish before returning a result or a refusal.
Use the same driver, environment and every original threshold against
ce7fb01f. Run two fresh series regardless of the first result.
This trial changes scheduling and buffering together. Attribute any
difference to the combined change only.

## One submission per comparison

**Keep the two halves.** The changed decoder scan took 11.81%
and 17.13% less time than the original reader. It won all 24
measured rounds. Median process CPU time fell 0.53% in the
first order and rose 6.71% in the second. The unchanged decoder
saved 31.05% and 30.00%. The image scan is below the helper
threshold. Its median moved up 2.17% and down 3.89%.

**The complete saved comparison still missed the competitive
target.** With run selection, origin records and both tree checks
it took 1.89% and 0.38% longer than the fastest direct approach.
Against the prior Tuldok API the savings were 8.97% and 0.57%.
The second series won just five of twelve saved comparisons.
Do not extrapolate the scan improvement to a research session.
Measure the cost of verifying the two trees separately before
making another change to the computation.

Each cell gives median wall milliseconds in forward / reverse
order. The direct column uses the lowest median of four controls
within each series. Compare columns within a row. Host speed varied
substantially between series. The [measurements](m20-times.jsonl)
retain warmups, the individual elapsed and process CPU nanoseconds
and every direct method.

| Strategy | Task | Prior | Candidate | Fastest direct |
| --- | --- | ---: | ---: | ---: |
| Pair | Changed decoder | 207.67 / 161.01 | 195.75 / 147.08 | 136.23 / 115.08 |
| Pair | Unchanged decoder | 108.88 / 144.92 | 100.14 / 136.08 | 65.61 / 64.74 |
| Pair | Image raw vs EMA | 12.72 / 8.03 | 13.11 / 8.28 | 12.27 / 5.50 |
| Pair | Saved decoder | 479.71 / 501.16 | 492.33 / 486.89 | 423.89 / 449.83 |
| Halves | Changed decoder | 287.19 / 130.93 | 253.28 / 108.51 | 103.80 / 99.64 |
| Halves | Unchanged decoder | 79.37 / 78.90 | 54.73 / 55.23 | 44.65 / 41.84 |
| Halves | Image raw vs EMA | 6.00 / 6.48 | 6.14 / 6.22 | 4.11 / 4.33 |
| Halves | Saved decoder | 468.70 / 416.87 | 426.65 / 414.51 | 418.73 / 412.94 |

The single handoff keeps reduction order even if it lands inside
a tensor. The helper and caller each open their own checked streams.
A failed submission leaves the caller to read all values. A failure
after submission rejects the comparison. Both threads finish before
the outer input check. Holding per-tensor sums until the merge uses
more memory for models with many small tensors. At the limit of
10,000 tensors a separate BF16 check with one large tensor of
8,000,004 values and 9,999 four-value tensors used 60.12 MiB
peak RSS versus 55.65 MiB previously. Comparing zeros to ones
gave exactly the square root of 8,040,000. The complete JSON
reports matched byte for byte.

## Verification

Both implementations passed the same 183 selected tests, with
different scheduling tests in each version. Both matched all
1,274 M17 type checks. All 1,248 timed answers including warmups
matched the independent checks. The Tuldok reports matched the
original exactly. All 1,721 entries across the two input archives
passed verification before and after the trials.

All [synthetic scans](m20-scale.jsonl) covered 77 tensors and
returned the exact expected distance with no unread values.
Both versions compared 20,029,440 values in each of BF16, FP16
and FP32, and 150 million FP32 values, on four versus five shards.
Peak RSS was below 49 MiB. On eight versus nine shards the adopted
reader compared a billion BF16 values per side twice each for
changed and identical tensors, with peak RSS below 46 MiB.
These are synthetic memory checks. The real decoder pairs
had 50,563,072 values per side.

## Repeat

Use the [M17 inputs and packages](m17-weight-reductions.md#repeat)
and an empty private TMPDIR with at least 16 GiB free. Set ARCHIVE
to the parent of both input archives. Run from the candidate checkout.
The [M19 driver](https://github.com/MrScripty/Tuldok/blob/e6aaef7bccf7e640d35de538db85ada54b714f26/docs/plans/single-computer-ai-research/m19_replay.py)
was taken from its pinned commit. Use the M16 test selection with a
private PostgreSQL 16 database for both implementations.

```sh
set -eu
plan=docs/plans/single-computer-ai-research
export PYTHONPATH="$PWD:$PWD/tests:$PWD/$plan" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
measure() {
  systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
    nice -n 10 taskset -c 2,4,6,10 python "$@"
}
prior="$TMPDIR/prior.py"
driver="$TMPDIR/m19_replay.py"
git show ce7fb01f:tuldok_project/inside_weights.py > "$prior"
git show e6aaef7bccf7e640d35de538db85ada54b714f26:"$plan/m19_replay.py" > "$driver"
for order in forward reverse
do
  measure "$driver" "$ARCHIVE" "$prior" "$order"
done
measure "$plan/m17_types.py" "$prior"
scan() {
  measure scripts/check_weight_comparison.py --scan numpy "$@"
}
for dtype in BF16 F16 F32
do
  scan --dtype "$dtype" --parameters 20029440 --shards 4
done
scan --dtype F32 --parameters 150000000 --shards 4
scan --dtype BF16 --parameters 1000000000 --shards 8 --runs 2
scan --dtype BF16 --parameters 1000000000 --shards 8 --runs 2 --identical
```

For the first trial use a separate disposable checkout of ce7fb01f
and set PYTHONPATH relative to that checkout. Run the driver in
baseline mode before applying m20-pair.patch with git apply, then
repeat the forward and reverse commands. The private
`decoder-pieces-2027-01-02` archive retains the initial trial and
the halves subdirectory retains the candidate logs and the 10,000
tensor check. No GPU or human workflow was timed.
