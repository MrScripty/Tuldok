# M14 · Does reusing read buffers speed up model diagnosis?

Compare the numerical differences for all G30 pairs under the M13
protocol. Keep original piece boundaries, file stamps, numerical
order and reports exactly. Try reusable read buffers for direct
NumPy streams on full pieces only. Compare against 00bbee81 using
read(), PyTorch and NumPy, including the faster memory-mapped block
comparison. Reuse M13's digest, coverage, nonfinite and direct
tolerance checks, warmup and timing design. Test baseline before
implementation. Hide CUDA, pin client to one CPU, use one math thread,
PostgreSQL 16 in an isolated cluster, 4 GiB client with no swap.

Require a 10% median time reduction on the full decoder compared to
the old Tuldok reader, repeated on a second run, and no other median
slowdown above 10% on both runs. Also check for a 10% time reduction
versus the fastest direct control separately. If the prototype misses
the internal threshold, keep the experiment and do not ship the
change. This compares warm reads from a single workstation.

## Measurements on 30 December 2026

Keep the production reader. The decoder median fell by 1.49% and
0.54% across the two paired series. The faster mapped control
remained ahead in the separate comparison. The proposal therefore
missed both thresholds. This test does not isolate which other
part of the pipeline dominates.

| G30 comparison | Original / buffers, ms | Repeat, ms | Buffers / fastest direct in mapped series, ms |
| --- | ---: | ---: | ---: |
| Decoder | 87.58 / 86.27 | 84.70 / 84.24 | 82.03 / 74.34 |
| Image EMA | 5.89 / 6.30 | 6.44 / 6.31 | 6.36 / 2.12 |
| Image raw | 6.24 / 6.13 | 5.91 / 5.53 | 5.85 / 2.31 |
| Image raw vs EMA | 10.93 / 11.06 | 10.66 / 10.23 | 10.55 / 7.04 |
| Plume | 1.52 / 1.49 | 3.86 / 3.78 | 2.93 / 0.11 |

The decoder comparison includes locating the products by run ID
and scanning 132 tensors with 50,563,072 values on each side.
Direct readers had resolved paths. The original reader took 86.84 ms
against 72.85 ms for mapped storage before the experiment. All model
digests held. Paired Tuldok reports matched exactly, including the
nonzero raw vs EMA comparison. The small plume panel has no full
piece. Its times illustrate variation between series.

## Reproduction

Use the [M13 setup and runner](m13-numerical-drift.md#repeat)
with the original reader from 00bbee81. Run `--mapped` first.
For the experiment allocate two independent bytearrays per NumPy
scan, one for each side. In `_reader` after the seek, for a full
262,144-value piece resize the corresponding buffer only if the
byte count changed, use `readinto`, reject a short read and return
the buffer until the paired reduction finishes. Keep the existing
`read` path for tails. Run the ordinary protocol twice and the
mapped protocol once. Each excludes one warmup per method. The
ordinary protocol uses 20 rounds, the mapped protocol 24.

[All observations](m14-timings.jsonl) record method order and
nanoseconds. In the baseline series `revised` means unmodified
00bbee81. In later series it means the prototype. The exact patch,
original reader, protocol, verification receipts and analysis remain
in `decoder-read-buffers-2026-12-30` under Tuldok Research.
