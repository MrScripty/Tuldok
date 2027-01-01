# R52 · Does a score still have the same restoration evidence?

On 31 December 2026 the [score check](r49-score-trace.md) at
`46340f63` reported an exact match even when a restoring attempt's
`continuation.json` disappeared during comparison. The reader validated
each confirmation once before scanning the traces. It checked the
trace files themselves again at the end.

## Reproduction and correction

Recover the four [R48 histories](r48-restart-traces.md) from verified
backups into separate project folders in private storage. Start with
the original validation run ID and the independent control log. First
require the full earlier report, with the original score assignment.
At the midpoint of the control read, move the restoring attempt's
confirmation aside. In four separate trials put an empty JSON object,
an identical copy, nothing or a symbolic link in its place. Restore
the original after each trial, require the clean verdict again and
check that the run list did not change. Use disposable copies only.

All 16 interventions returned `exact` on the original reader. At
`d9b638d4` all 16 returned the `stale` error without a verdict. The
reader now remembers the validated bytes and file identity, then
reopens each confirmation by name after reading the traces. Each
confirmation stays within 4 KiB. The private snapshots stay out of
the report. Missing or invalid evidence identifies the restoring run.
The [regressions](../../../tests/test_restart_trace.py) cover an edit
with the same size and modification time, growth after opening,
replacement, deletion and links. A three-attempt CLI check broke
the middle confirmation and required the affected run in the error,
exit 1 and no JSON output.

| Recovered study | Updates | Repeated | First changed loss located |
| --- | ---: | ---: | ---: |
| Byte decoder | 48 | 0 | 28 |
| Character flow | 1,600 | 0 | 933 |
| Plume | 1,200 | 0 | 740 |
| Plume with ordinary interrupt | 1,200 | 150 | 601 |

The last column is a separate change to the first resumed loss after
restoring the confirmation. Each case still produced a difference at
the expected step. All clean results agreed across CLI and Python.

## External process check

We also launched the CLI without test hooks. A Linux file watcher
waited for the first read to close before moving the confirmation
and putting an empty object in its place. The old CLI returned
`exact` in all four histories. The revised CLI refused three and
returned `exact` for the short decoder. The integrated CLI refused
all four. This first watcher did not record when the second read
occurred, so the decoder result alone cannot locate the change.

Three further decoder rounds on each revision recorded open, close
and move events on the original file. On the revised and integrated
readers, all four moves before a second open produced exit 1 with
no JSON and the fit ID in the error. Both moves after the second
close returned the original match. The old reader opened the file
once and returned the original match three times. Every restored
control repeated exactly. The check detects observed changes and
does not lock out future edits. Keep the evidence stationary. This
still cannot establish what an arbitrary trainer loaded.

## Verification

Use the CPU interpreter and isolated PostgreSQL profile from R48.
The broad suite passed 176 checks, plus two disk-full tests separately
on a private 8 MiB volume. That suite started before the final growth
guard. All nine final trace tests passed. A temporary integration
tree `f8b5e863` started at `eda696a5` with `1bc7b095`, `0636a8c3`,
`d074928b`, `bef5c905`, `17d2525f` and `d9b638d4` added in order.
It passed 111 tests and repeated the 16 controlled interventions and
the four changed-loss checks. No training ran.

```sh
PYTHONPATH=.:tests python -m unittest test_restart_trace \
  test_tuldok_project_continuation test_checkpoint_audit \
  test_checkpoint_review test_tuldok_project_cli.EntryGuide \
  test_tuldok_checkpoint_stop test_tuldok_project_check
```

Private scripts, recovery receipts, event order, logs and revision
lists are in `confirmation-race-2026-12-31` under Tuldok Research.
