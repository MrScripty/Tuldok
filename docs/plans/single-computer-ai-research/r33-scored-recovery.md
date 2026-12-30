# R33 · How much work preceded this benchmark score?

## Before implementation

On 2a10bdf3 a researcher can follow the recorded parents of a scored
fit. To see how much work each stop put at risk and when the child
first logged a later step, the researcher has to open each run in
Train or look it up separately. Retrieve that evidence with the
existing comparison and lineage reads. Use the child's confirmed
restoration report for each selection. Add no per-run queries, log
reads, checkpoint reads, writes or recalculation of timings.

Check a two-stop comparison against the original run details.
Distinguish a logged step gap from actual repeated work and a first
observed log from the exact moment a trainer advanced. Do not invent
times for missing, contradictory or unconfirmed measurements. Keep
zero observations, earlier reports, missing payloads, truncation,
separate baseline lineage and the original identities. Test CLI, Python
and workspace views. Compare with the retained B48 decoder recovery.
Use an isolated PostgreSQL 16 cluster and CPU-only readers.

## Results on 30 December 2026

Before the change, the two-stop test failed on the missing recovery
object. After the change, comparisons and run histories returned the
same two observations including zero values. A replaced current fit
preserved the older history. A missing receipt omitted its observations.
Tests also cover changed parentage, truncation, impossible step gaps,
invalid durations and observations earlier than staging completion.

The [B48](b48-restore-overlap.md) handoff restored four runs, three
products and one checkpoint without warnings. The restored decoder’s
lineage and case reader both returned the original five observations.
The parent last logged step 26 after saving at step 24. Its intervening
metric times spanned 3.077 seconds. Staging took 0.4299 seconds. The
launcher observed step 27 at 7.459 seconds including staging. This
reuses recorded measurements. No new trainer ran for that comparison.

All 50 continuation tests passed with Python 3.12.3 and PostgreSQL 16.
Run with the repository and tests on PYTHONPATH, TULDOK_DATABASE_URL
pointing to a disposable instance and CUDA hidden. The ordinary suite
skips two disk tests. Repeat those two in the
[private 8 MiB mount](plan.md#r8-linux-verification).

```sh
python -m unittest test_tuldok_project_continuation
node tests/test_workspace_approval_summary.cjs
```

The workspace test exercised baseline navigation with truncated history.
An isolated Chromium component check rendered the restored case lineage
at 390 and 1440 pixels. Both showed step 27 and its elapsed time without
horizontal overflow. The private decoder-cpu-recovery-2026-12-30
archive retains logs, the reader, run and case JSON and screenshots
in r33. This check used the source panel separately from the full app.

## Follow-up before measuring command cost

The restored B48 project also contains a scored validation run. Supply
only that score ID and project path. Compare the CLI at 2a10bdf3 with
f2ded0c0. Find the fit through the score's recorded lineage. Retrieve
the selected parent and five recovery fields. On the earlier version
read the fit separately after finding its ID. Check all values against
the archived receipt independently and require the same identities and
unchanged runs on every read.

Use Python 3.12, CPU 14, a 4 GiB scope, no swap and the same recovered
database and files. Warm each method once and alternate order for
12 pairs. Include process startup, reading and extracting the answer.
Count commands and stdout bytes. Require one fewer invocation and a
10% lower median time to call this an improvement on the earlier CLI.
Keep all pairs and check both orders. This compares two Tuldok versions
on a single saved project. It cannot qualify a competitive advantage.

### Lookup results

The [26 requests including warmups](r33-lookup.json) returned the
same parent, checkpoint, revision, timing and step information.
All four run IDs, commits and states remained unchanged after each
lookup. One early attempt stopped during warmup because the audit
used the confirmation field parent_commit instead of the lineage
field commit. After correcting the comparison we restarted with
both warmups. Block zero contains the excluded pair.

| CLI workflow | Commands | Stdout bytes | Median ms | Range ms |
| --- | ---: | ---: | ---: | ---: |
| Read score, then fit | 2 | 16,409 | 917 | 835–996 |
| Read score with recovery | 1 | 7,845 | 462 | 439–550 |

The new path finished first in all twelve pairs. The median fell
49.6% overall, 49.9% with the older version first and 49.6% with
the new version first. The first reply itself grew by 376 bytes.
The saving comes from avoiding the second command when the question
concerns the fit that produced this score.

To repeat, recover the trusted B48 backup into a new local profile.
Run each checkout with its root on PYTHONPATH and the same Python,
settings, database and project home. Start the clock before calling
`python -m tuldok_project run "$PROJECT" "$SCORE" --lineage --json`.
Select the recipes/decoder row in lineage.runs. For the old version
also call `python -m tuldok_project run "$PROJECT" "$FIT" --json`
with that row's run ID. Extract the five observations from restoration
or from checkpoint_history.selections[0].recovery in the new path.
Stop the clock before checking the answer or listing runs. Alternate
the starting version beginning with the new one for warmup and the
old one for pair one. The private lookup.py retains the full check.
