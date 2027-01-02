# G48 · How much matched training can every pilot finish?

## Protocol before implementation

At 595e15ae an equal-FLOP plan maximizes per-run cost under the
requested FLOP ceiling. A pilot may exceed the available hours, the
launcher wall time, the scheduled checkpoint request or its estimated
disk allowance. The original target matters for verification. Preserve
it exactly. Also give the largest equal total at or below that target
that fits each pilot's projected constraints. Include warmup and at
least one timed update. Keep exact integers through matching and
decimal FLOP strings through JSON and display.

Use the existing projection model, including retention, one incoming
replacement and growing output. Distinguish a known shortfall from an
unknown measurement. Mark unmodeled disk explicitly. State that hours
are per launch. Never change a run, apply a new target or verify against
an alternative implicitly. Cover Python, CLI and workspace with the
existing budget operation.

Check the estimate against direct enumeration across update costs,
overheads, deadlines, offsets, final-save skips and disk thresholds.
Exercise incomplete measurements, no common update, a total above
the exact JavaScript integer range, and non-default checkpoint stops.
Run the managed CPU example and inspect both browser widths with the
CPU stand-in, CUDA hidden and private PostgreSQL. Include a smaller
estimate checked against new timed work when possible. Report actual
forecast errors separately from arithmetic. Host load is uncontrolled.
No GPU training, throughput or free-space claim.

### Managed check fixed before the three trials

Use [the toy CPU decoder](g48_decoder.py) with scheduled validation
every 40 timed steps and additive snapshots every 100. Measure
160, 120 and 320 steps at batch and context (8,96), (16,96) and
(8,48), with five warmup steps per arm. Start at six trillion
estimated training FLOPs and 12 seconds per run. Save both forecasts
before training the three alternatives. Require exact matched totals,
unchanged projections, report whether each duration fits and check
scheduled storage. This short forecast exercise has no speed threshold.
Use one thread per fit, a 4 GiB cap without swap, a 60-second
per-command stop and no reserved data.

The first window left 21.859 s outside timed training. The 12 s
forecast found no common match and launched no follow-up runs. At
4b0d82eb the driver treated this as an error after saving the report.
Keep the refusal and compare again using the same three pilots at
36 s per launch. This budget was chosen after seeing the refusal.
Save the new proposal and verify only against the newly chosen total.

## Results on 1 January 2027

The smallest positive common total was 6,417,285,120 FLOPs. At
[46c67c52](https://github.com/MrScripty/Tuldok/tree/46c67c52)
the same pilots explain the refusal. The base pilot needs 29 timed
steps after five warmups, estimated at 23.263 s including overhead.
The other two need 12 and 75, estimated at 9.027 and 4.384 s.
The 12 s budget rules out the base pilot alone.

At 36 s per launch, timed capacities were 256, 542 and 10,643 steps.
The largest shared total was **44,920,995,840 FLOPs** including warmup.
The new trials used the forecast saved at fb0b4b8a, with planner
221d0d6f. They shared the pilots' settings apart from run length.

| Batch × context | Timed steps | Forecast seconds | Actual seconds | Error vs actual | Output bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 × 96 | 233 | 34.576 | 20.826 | +66.0% | 556,275 |
| 16 × 96 | 114 | 13.896 | 6.482 | +114.4% | 370,850 |
| 8 × 48 | 555 | 5.820 | 4.739 | +22.8% | 1,112,550 |

All three fit and verified the chosen total. All scheduled output
predictions matched exactly. The time errors are too large to rely on
these single pilots for a tight deadline. The machine was shared and
the experiment did not control competing load. Repeat pilots under
the intended conditions before choosing a safety margin. The
[record](g48-matched.json) includes measured pilot windows, both
capacity estimates and observed totals. The [independent calculation](g48_check.py)
enumerates updates, validations and writes without Tuldok imports.

## Checks and replay

The first three tests reproduced the missing shared estimate. The
[arithmetic checks](../../../tests/test_tuldok_project_compute.py)
include 630 combinations checked by direct enumeration. For integer
disk thresholds the fixture uses a half-byte offset before truncating
decimal GB. Exactly 15 divided by a billion in binary floating point
had produced a 14-byte launcher limit in the first fixture.

The managed checks used Python 3.12 and CPU PyTorch 2.14.0 with
private PostgreSQL 16. The original four-module process terminated
with status 143 after 52 recorded passes. All 14 remaining tests
passed in a separate process, including the held-out duration check.
The added enumeration and final compute tests ran separately.
The workspace test at 390 and 1440 pixels checked a ceiling beyond
JavaScript's exact integer range, recalculation, an impossible match
and unchanged run IDs. The new control changes only a forecast.
The local matched-flops-2027-01-01 archive includes the six runs,
private database dump, before and after reports and browser checks.
Restoring the dump into a second private database reproduced both
capacity checks, the smaller forecast and its verification with the
same local project and product paths.

Run the first command from the repository root without a database.
For a new measurement use a disposable local project home and
database, the CPU environment and an unused directory. Review each
command. The optional follow-up applies only after a 12 s refusal.

```bash
plan=docs/plans/single-computer-ai-research
python "$plan/g48_check.py"
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
measure_decoder() {
    systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
        nice -n 10 taskset -c 2,4,6,10 python "$plan/g48_decoder.py" "$@"
}
measure_decoder "$WORK/measured"
# Only for an insufficient first plan
measure_decoder "$WORK/measured" --follow-up
```

Use the [budget contract](../../contracts/project-folder.md#match-estimated-training-flops)
to interpret missing disk checks and repeat verification against the
chosen ceiling. The CPU trials exercise the scheduling calculation.
They leave actual GPU forecasting and candidate integration open.
