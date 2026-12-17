# Collecting an approved build

The [protocol](../plan.md#work-during-an-approved-prerequisite) at
9f2c38f5 compared one ordinary process, the worker at bbeda4fa and the
same worker with the new request reader. All six attempts completed.
A single Lab collection went from 46 project openings to one. Each
managed job had one request and one run despite reconnecting twice.
There was no new evidence about agent productivity or human preference.

| Study and route | Prepare | Connect CPU | Wall | Child CPU | Approval | Run | Test overlap | Opens | End to result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Digit ordinary | 0.04 | — | 0.37 | 0.48 | — | 0.22 | 0.22 | — | — |
| Digit polling | 2.42 | 2.33 | 4.66 | 1.40 | 0.57 | 0.64 | 0.37 | 2 | 1.79 |
| Digit wait | 1.93 | 1.68 | 2.95 | 1.24 | 0.62 | 0.36 | 0.32 | 1 | 0.05 |
| Lab ordinary | 1.25 | — | 86.97 | 158.59 | — | 86.97 | 0.72 | — | — |
| Lab polling | 2.80 | — | 102.28 | 175.18 | 0.72 | 92.78 | 0.77 | 46 | 0.47 |
| Lab wait | 3.53 | — | 95.08 | 162.46 | 0.72 | 86.74 | 0.72 | 1 | 0.08 |

Times in seconds. Prepare covers prepare.sh only. Archive placement,
test checkout and validation are outside the clock. Wall includes tests,
worker setup, approval command, reconnects, collection, product lookup
and shutdown where applicable. Child CPU excludes the coordinator and
database. Managed run time uses run timestamps. Ordinary uses child
lifetime. End to result includes any work after the run before the
client saw completion. Opens count only the collecting client's detail
reads. The listener also opens one database connection and checks one
row. This does not count a service's initial attachment or worker reads.

All six Lab tests and seven digit tests passed on every corresponding
attempt. Total test times in row order were 0.37, 0.37, 0.32, 0.72,
0.77 and 0.72 seconds. Only part of the first ordinary test interval
overlapped the archive copy. The Lab test work occupied less than a
second of each long compile. Build variability, other local tests
during the candidate and a fixed order preclude conclusions about
elapsed speed. The ordinary process remained simpler to launch. No
agent worked through an entire coding task in this diagnostic.

| Trial | Request | Run |
| --- | --- | --- |
| Digit polling | 0b943becd42b37be8fedb4a81870c62b | 144500d8c19b40b2a2b2ec484488d323 |
| Digit wait | a4dfb89d58537378623efb2d4020159b | 30b4a29e549342a59efd3b1410838e81 |
| Lab polling | 82b68df79c4165dfe08043feb85e03cf | 0212a9bc9d714ec69dfda3aa8844ca9e |
| Lab wait | e208f7067a9164431e823307a569eb86 | 5a90d1b0d20240d9a8d48b984061a254 |

## Repeat locally

Use trusted private copies of digit a71863e and Lab snapshot 2ef6603ae.
Read the commands and inputs first. The [harness](../prerequisite.py)
automatically approves that single reviewed prerequisite as local owner.
Use [prepare.sh](../prepare.sh) with fresh absolute directories, installed
CPU tools and a different private profile per attempt. Use standalone for
native and tuldok for poll and watch. Set APP to the indicated revision
and HARNESS to the candidate's docs/plans/finding directory. Source each
generated env.sh in a separate shell. Keep the offline Cargo wrapper
first on PATH for Lab. Install the supplied archive for digits in
$HOME/.local/share/digits.csv.gz. For managed digits run
`timed connect tu connect project cpu "$CPU"`. From the prepared clone

```sh
git worktree add --detach "$D/edit" HEAD
PYTHONPATH="$APP" "$TU_PYTHON" -B "$HARNESS/prerequisite.py" "$task" "$route"
product=$(cat "$D/prerequisite")
```

The test fixture observes the worker's first run callback. It counts
client opens with a spy. Agent actions use the public Python interface.
Check the generated private product against the earlier validation replay.

```sh
# Digit
cmp "$DATA" "$product"
"$CPU" -B digits.py "$product" "$D/baseline.csv" --baseline
"$CPU" -B digits.py "$product" "$D/validation.csv" --diagnose 1095
sha256sum "$D/baseline.csv" "$D/validation.csv"
# Lab
export SURROGATE_SHEAR_PROBE="$product"
"$CPU" -B -m scripts.shear_wave_native --split train --output "$D/bank"
"$CPU" -B -m surrogate.experiments.equal_duration validation "$D/bank" "$D/validation.json"
sha256sum "$D/validation.json"
```

All matched the registered bytes and the [previous replay](recipient-launch.md).

| File | SHA256 |
| --- | --- |
| baseline.csv | 99fec5c97e27511cec04229c854b1ffc7d020db6b07c6d8ed750463bd0d41418 |
| validation.csv | abb1fea824247e8805c96d9e00ddbdcf3799a7da890434c6c1e8a9de01d89db5 |
| validation.json | dce8ad5a07b0c96b77dfa06842cf17d1690dc4d558d9f9c7633a7b66e981bf92 |

The first shell preflight applied a Lab-only Cargo check to digits and
stopped before launching anything. Restricted that check to Lab and
included fresh-profile checks in the retained harness. No scientific
command was retried. No new frozen evaluations. The validation gaps
narrowed in both Lab cases and still missed the spatial tolerance.

## Regressions

The first three new tests failed before implementation. The broader
131-test run found a multi-sentence operation description and a test
that passed a prefix without a wait limit. Corrected both, added the
ownership and wake checks and exercised an inspect-only HTTP reader.
All 133 checks passed in the repeat across requests, service, CLI,
HTTP, Python v1 and the agent registry. Both recorded requests also
returned their original successful runs through the plain CLI.
