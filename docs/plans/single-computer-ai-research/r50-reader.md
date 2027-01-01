# R50 · Check a long restart history without repeating parser setup

## Before profiling or changing the reader

[R49](https://github.com/MrScripty/Tuldok/pull/661) showed about
19 ms of client CPU time for a 1,200-update plume history. A direct
byte comparison on trusted logs was much faster. A wrong step, a
duplicate field or a nonfinite loss shared by two identical logs must
still invalidate a result. Keep the current evidence requirements.

At 7271bb7a profile [R48](r48-restart-traces.md) with the original
100,000 updates, 10,000 repeats and one changed offset. Try reusing
the strict JSON decoder within a check, validating measurement names
once per field set and accounting for bytes without seeking per row.
Keep parsing every control record and every different attempt record.
Retain the byte limits, file identity checks and exact reports, including
all digests, field types, tolerances and first discrepancies. No shared
parser state across checks. Cover invalid matching logs, malformed
later measurements and growth.

Recover the four R48 backups in private PostgreSQL 16 storage. Require
CLI and Python agreement with the retained reports and correct detection
of each of the twelve injected changes on disposable copies. Separately
compare elapsed and process CPU time through the Python fit check,
starting with a known project, fit ID, final step and control file.
Include finding the attempts, checking the chain and reading every log.
Exclude interpreter startup, recovery, preparation and output encoding.
Compare with the previous reader in the same process. Alternate order
for twelve pairs after warming both paths once per study. Repeat twice
in total, reversing study order on the second pass. Keep busy readings.

Time the large R48 file comparison alone in fresh processes, six pairs
alternating order after warming both readers. Keep the R48 RSS bound
and compare complete reports. Require 10% less median wall time at
scale and 10% less median client CPU time on both plume studies on
both passes. Flag repeated wall slowdowns above 10% on any study.
Use CPython 3.12, one CPU, a 4 GiB client limit, no swap and CUDA
hidden. This checks an internal improvement. No competitive claim
can follow from these two versions of the same reader.

## Results on 31 December 2026

**The long check took 35.3% less time.** Both plume studies cleared
the client CPU target on each pass. Every answer agreed. The 48-step
decoder saved only 0.09–0.21 ms of client work. Project and connection
costs remain in these times.

On an Intel Core Ultra 9 275HX with CPython 3.12.3 and PostgreSQL 16,
each entry gives the original and revised median in milliseconds.
Each column covers the same 12 pairs on CPU 4 per study and pass.
CPU excludes database work. Timings come from one shared host.

| Study | Wall 1 | Wall 2 | CPU 1 | CPU 2 |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 5.36 → 6.54 | 2.48 → 2.24 | 2.17 → 2.08 | 2.01 → 1.80 |
| Image | 31.36 → 20.69 | 16.85 → 11.51 | 14.87 → 10.18 | 15.95 → 10.48 |
| Plume | 26.02 → 19.29 | 13.89 → 9.78 | 12.84 → 8.70 | 12.69 → 8.42 |
| Plume with 150 repeated updates | 25.56 → 18.69 | 20.90 → 11.68 | 12.16 → 8.07 | 12.35 → 8.20 |

Decoder wall time rose 22.1% on the first pass and fell 9.5% on
the second. No repeated slowdown exceeded 10%. Concurrent tests
could affect elapsed time. Treat these as host observations.

The original profile counted 100,003 JSON decoder initializations and
210,003 file position queries. The [reader](../../../tuldok_project/restart_trace.py)
at 77ca3e05 uses one strict object reader per comparison and counts
consumed bytes. It still checks the final position and both file
identities. It requires each new row to have exactly the field names
validated on the first control row. Byte-identical attempt rows share
the control validation at that step as before. These measurements
cannot separate the effects of the three changes.

* All 208 live reports including warmups reproduced the R48 reports.
  The CLI and Python agreed on the four restored histories. The check
  identified all twelve injected changes to samples, rates and losses.
* All 14 scale reports found the changed offset at update 99,999 and
  counted the 10,000 superseded updates. The files totaled 38,468,138
  bytes. Original times ranged from 1.038 to 1.245 s with median
  1.082 s. Revised times ranged from 0.671 to 0.737 s with median
  0.700 s. Peak RSS stayed at or below 36,076 KiB including both
  imported readers. No increase in the previous peak was detectable.
  This bound allows allocations below that peak.

### Cost outside history review

The initial change at 5f1033d2 also met the restart thresholds
(1.131 to 0.750 s at scale and 28.4–32.4% lower plume CPU time).
But an extra options dictionary raised ordinary one-document CPU
time from 29.36 to 33.29 ms for 4,048 individual control rows.
The final version preserves the original json.loads call on this
path. In 12 alternating pairs after warmup it took 20.59 against
20.49 ms for the prior reader. With number preservation it took
51.40 against 52.53 ms. Compare within pairs only. The host load
changed. The final and original readers agreed on decoded values or
error classes for 20,240 inputs in both modes. These included each
control row, truncation, trailing data, an attempted duplicate key
and a seeded byte substitution. The streaming reader agreed in
ordinary mode. Keep the [strict regression cases](../../../tests/test_restart_trace.py)
for matching invalid rows, late schema changes and file growth.

### Starting with the score

We also tested the combined tree c18a3517 with the [score
lookup](https://github.com/MrScripty/Tuldok/pull/661) at 4e5cc332.
All four score checks agreed with their fit histories and identified
a changed first resumed loss. The first fault harness stopped at its
private directory check. We corrected the expected scratch path and
repeated the full check. Replaying R49 twice on CPU 8 while running
tests still favored the specialized direct reader. For example, the
plume score call took 13.39 and 13.20 ms against 1.44 and 1.40 ms
by median. The direct reader trusts the prechecked log structure.
Keep both this competitive gap and researcher time open.

### Reproduction

Use the [runner](r50_reader.py) from the repository root with a
trusted checkout. Set ROOT to the private recovery directory with
each project at STUDY/project and the original STUDY-control.jsonl
alongside the study directories. Use the R48 evidence.json and the
database and project home from those recoveries. Set WORK to a new
private directory outside the checkout. Use the client limits above
with nice level 10. The runner imports the two trusted prior modules.

```sh
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
p=docs/plans/single-computer-ai-research
mkdir "$WORK/prior"
for name in documents restart_trace
do
  git show 7271bb7a:tuldok_project/$name.py >"$WORK/prior/$name.py"
done
taskset -c 4 python "$p/r50_reader.py" "$WORK/prior" "$ROOT" "$R48/evidence.json"
taskset -c 4 python "$p/r48_scale.py" "$WORK/scale" create
for pair in 0 1 2 3 4 5 6
do
  order='original revised'
  if [ $((pair % 2)) -eq 1 ]; then order='revised original'; fi
  for method in $order
  do
    taskset -c 4 python "$p/r50_reader.py" "$WORK/prior" "$WORK/scale" "$method"
  done
done
```

The [timings](r50-times.jsonl) keep fit arrays in pair order and
all scale checks. Index or pair zero is warmup. Integration records
use the R49 layout and exclude run identities. Full private results
and logs are in restart-reader-2026-12-31 under Tuldok Research.

### Regression checks

The broader CPU suite passed 271 tests. The two disk tests skipped in
that run passed separately with a private 8 MiB tmpfs. That suite began
before the final adjustment to single-document parsing. After that
adjustment all 190 tests in the following focused run passed. Ruff
passed on the changed reader, documents module, tests and timing runner.

```sh
python -m unittest test_restart_trace test_tuldok_project_check \
  test_tuldok_project_results test_tuldok_project_saved_comparison \
  test_tuldok_project_saved_products test_tuldok_project_offline_evidence_v1
```
