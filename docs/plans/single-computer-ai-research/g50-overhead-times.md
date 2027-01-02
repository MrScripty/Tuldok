# G50 · Where did the time outside training go?

## Protocol before implementation

[G49](https://github.com/MrScripty/Tuldok/pull/757) found that time
outside the measured window contributed the largest forecast error
in all three scheduled decoder runs. The old observations cannot
identify a cause. Measure fresh trials before targeting an optimization.

Offer an opt-in timer for up to eight disjoint sections before and
after training. Preserve all existing window formats, cost and
checkpoint semantics. Expose each duration, total outside time and
unassigned time on the run and budget. Reject overlaps and overclaims
beyond the existing half-millisecond launch rounding tolerance. Show
any rounding deficit explicitly. Never lose a product over telemetry.

On the CPU decoder, measure framework imports, setup, five warmup
updates and final weight writing. Run the three batch and context
pairs 8×96, 16×96 and 8×48 in forward then reverse order with 120
measured steps, scheduled validation and snapshots and counted FLOPs.
Use the first run to forecast its repeat. Reconcile all six command
totals from integer counters and explain the signed change by component.
Keep unassigned time separate, including shutdown. Verify exact weights,
snapshot and counts against uninstrumented runs at 8×96 before and
after the six trials. Report all times regardless of direction.

Use Python 3.12 CPU PyTorch on the shared workstation, one math thread,
four logical CPUs, 4 GiB with swap disabled and a 90 second command
limit. These observations can explain these runs only. They cannot
establish GPU behavior, timing overhead at scale or a speed gain.

## Results on 1 January 2027

**Framework imports were the largest individual source of variation
outside training in all three pairs.** The first command was slower
than its repeat in every pair. The table shows first minus repeat in
milliseconds, with independently rounded cells.

| Batch × context | Total | Training window | Imports | Setup | Warmup | Final save | Unassigned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 × 96 | +261 | −88.85 | +285.92 | −46.75 | −7.55 | −0.03 | +118.25 |
| 16 × 96 | +1196 | +539.69 | +326.97 | +174.31 | +17.55 | +0.85 | +136.64 |
| 8 × 48 | +85 | −57.63 | +291.71 | −114.46 | −0.02 | −0.01 | −34.59 |

In the last pair the import difference alone was over three times
the total error. Setup, training and the unassigned balance largely
offset it. Absolute import time ranged from 0.916 to 1.415 seconds.
Final writes of these small weights took under 2 ms each. Between
0.539 and 0.767 seconds remained unassigned per profiled command.
This includes interpreter activity before and after the timed code.

These are same-length forecasts from three individual pilots. The
[observations](g50-observations.json) retain both runs and the checks.
All three forecasts overestimated the repeat. Run order and other work
on the host could explain the pattern. The two uninstrumented controls
also fell from 4.790 to 3.622 seconds. The timing differences cannot
estimate profiler cost, explain G49 retrospectively or predict long
GPU jobs. Before making startup changes, compare forecasts from single
and repeated pilots against independent longer runs with order varied.

## Reproduction and checks

Protocol dd93ef1e preceded implementation and measurements at 2405af93.
The control script came from 8b35e07e. Python 3.12 and CPU PyTorch
2.14.0 ran with CUDA hidden. The budget regression suite shared the
host during part of the observation period on different logical CPUs.
The pre-change tests reproduced three missing capabilities. All 62
budget, compute and calibration tests and 85 related logging, memory
and checkpoint tests passed. No GPU training ran.

The checker reconciled all eight command totals and three forecast
errors to the nanosecond after converting the launcher's millisecond
readings. Raw private reports agreed with the recorded windows and
section times. All 16 output file hashes were verified against disk.
Each pair had identical snapshots, final weights and training counts.
Both controls also matched both 8×96 profiled fits. The private
`overhead-times-2027-01-01` archive retains the runs, database dump,
test logs and browser captures.

From the checkout, use the CPU environment with the repository on
`PYTHONPATH`. Check the retained observations without training. The
second command needs a disposable configured project profile, the
control commit in Git history and a new destination. Review each
command before confirming it.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
python "$plan/g50_decoder.py" "$plan/g50-observations.json" --check
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 12,14,16,18 python "$plan/g50_decoder.py" /path/to/new-directory
```

On an isolated combination of da4e68b6, b1d1e357, c3ca3a7f and
0cd95e16, all 37 compute and observation checks passed. The CLI showed
both profiles alongside the wide pair's 0.540 s window error and
0.656 s outside error. The timed snapshot and validation remain
part of the window in both readings.

Chromium with GPU disabled displayed the pilot and observed sections
and unassigned time at 390 and 1440 pixels. Both widths passed the
overflow checks. The training browser suite also verified checkpoint
restoration and requested stop and continuation without a logged gap.

## Reference decoder qualification

The bundled logger and work meter changed relative to L4. Both
checkpoint digests stayed identical to L4. The earlier G50 tree at
d9581304 also passed eight comparisons with the prior evaluator.
The linked evidence uses 01782d44, which includes L4's per-case
prediction traces.

[Eight CPU runs](g50-decoder.json) on the [generated sources](g50-sources.json)
used 50,563,072 parameters, 48 updates and a save at step 24.
Both standard training and activation recomputation preserved
the data, update trace, final weights, 32 validation observations,
case order, prediction trace and saved activation storage relative
to L4. Peak trainer RSS reached 1,233,396 KiB. Host pressure flags
appeared in 7 of eight runs. These timings do not measure
competitive throughput or GPU performance.

Use the B1 CPU package versions, a fresh disposable database and a
new destination outside Git. From the repository root run

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 10 python scripts/benchmark_decoder_recompute.py "$DEST" --core 10 --verify-only
PYTHONPATH="$PWD:$PWD/tests" python -m unittest test_tuldok_decoder_benchmark
```
