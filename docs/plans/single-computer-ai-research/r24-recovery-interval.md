# R24 · How much logged time lies beyond a recovery point?

## Before implementation

At 99241cfb R15 reports the last logged step and its distance from each
interrupted checkpoint. Equal distances in different trainers can mean
very different amounts of time. Expose the interval from the metric row
at the checkpoint step through the last complete metric in the parent
attempt. Use only the trainer's elapsed clock in that attempt. Preserve
unknowns. Do not label this as lost compute, time since publication,
a count of updates or a forecast of restart cost.

Use one bounded tail read per preview for all options. Keep the progress
polling path independent of history length. Reject missing boundaries,
backwards timestamps or steps, duplicate steps and malformed records
in the observed interval. Ignore a partial last line. Preserve step
gaps when durations are unknown. Keep selection and approval independent
of hints. Recompute at staging and retain that observation for the child.

Cover CLI, Python, plans, training workspace, interrupted and resumed
runs and compatibility with earlier reports. Verify both S6 attempts
from restored copies and the CPU decoder using independent full log
reads. Keep the GPU hidden. No trainer starts in those restored projects.

## Results

Two steps beyond a decoder checkpoint covered more time on that
trainer's clock than 170 steps on a plume run. These clocks include
saving, waiting and any other pauses between the two metric records.
Neither interval measures time from publication of the checkpoint.

| Parent | Saved step | Last step | Start, s | End, s | Interval, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plume 84830634 | 2,500 | 2,583 | 46.589942 | 49.093174 | 2.503232 |
| Plume 84830634 | 2,000 | 2,583 | 35.543159 | 49.093174 | 13.550015 |
| Plume 9dbf8d65 | 3,500 | 3,670 | 18.885827 | 21.660125 | 2.774298 |
| Plume 9dbf8d65 | 3,000 | 3,670 | 7.452382 | 21.660125 | 14.207743 |
| Decoder 30f22404 | 24 | 26 | 40.046040 | 45.485841 | 5.439801 |

Using local copies restored to separate storage, compare each result
of `tu run FOLDER RUN --json` with `--verify-checkpoints --json` and
`v1.verify_checkpoints`. Independently parse all of training/metrics.jsonl
in each parent. Check unique, increasing steps and nondecreasing times.
Subtract the time at the exact checkpoint step from the final timestamp.
All five raw differences matched, including the rounded CLI rendering.
Run IDs, states and checkpoint file hashes stayed unchanged. The private
recovery-interval-2026-12-29 archive retains check.py, readings.json,
test output and browser captures. This checks existing observations on
CPU with CUDA hidden. It does not repeat the original GPU interruptions.

The reader shares one tail of at most 131,074 bytes across options.
Polling for new steps still decodes only the last complete record.
The staging test changes the log after review and checks the child's
record reflects the new interval. Earlier records without this field
still render. Chromium verified the selection, deferred approval,
reloaded plan and confirmed child at 390 and 1440 pixels.

Run from a checkout with the test database and browser configured.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH=.:tests
python -m unittest -v test_tuldok_project_training test_tuldok_project_continuation
node tests/test_project_author.cjs
node tests/browser_project_workspace_training.cjs --shots "$SHOTS"
```

The first suite run caught a stale exact-response expectation in the
training test. After including its independently known two seconds,
67 tests passed in the ordinary environment. Both disk exhaustion
cases passed separately on the [private R8 volume](plan.md#r8-linux-verification).
All 20 author tests and the browser journey passed. Without a checkout
virtual environment the browser test now resolves the absolute path
of the interpreter on PATH for the command approval check.
