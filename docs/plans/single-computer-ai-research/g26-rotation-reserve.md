# G26 · Can a checkpoint replacement exceed the disk limit?

At 21b0cba0 the launcher sampled all files under a run. The scheduled
forecast counted final retained output. A checkpoint writer publishes
a new state before retiring the previous one. A one-save pilot could
therefore give no disk warning before a longer run was stopped.

## Reproduction on December 29, 2026

A CPU script wrote a 2 MiB payload with CheckpointWriter, keeping
one state. On its second save it flushed the payload and waited 6.2 s
inside the callback. This exposed both files to the launcher's normal
five-second check. The limit applied only to a disposable run. No
filesystem was filled. At 3 MiB the launcher reported over-disk and
only step one was discoverable. At 5 MiB it succeeded and only step
two remained. Reopening each state matched the intended bytes.

At 41d50c40 the [budget](../../contracts/project-folder.md#checkpoints-that-rotate-or-skip-the-last-update)
allows one incoming item when a schedule will replace a retained item.
The warning uses the largest such mean size across serial phases.
It leaves the existing final-size and time forecasts intact.

In two fresh projects we saved a one-step pilot with a 3 MiB limit.
Before extending it to two steps the CLI and Python forecasts agreed
on 2,097,377 retained bytes and 4,194,529 including rotation. Only
the new check warned. The measured output tree during the second
write was 4,194,525 bytes. Both 3 MiB attempts stopped. Both 5 MiB
attempts completed. The service and Python returned the original
forecast after the command and limit changed. The interrupted state
passed a separate reader check in each project.

## Implications for the three studies

Replaying the [decoder](g10-decoder.json) schedule and applying the
same allowance to the [other two recorded forecasts](g23-forecasts.json)
gives the following scenarios in bytes. The decoder pilot kept one
state. The other pilots each kept two. The image and transport rows
use their preserved aggregate sizes and projected counts.

| Prior forecast | Scheduled final | Incoming item | Including reserve |
| --- | ---: | ---: | ---: |
| Decoder | 809,192,555 | 606,915,037 | 1,416,107,592 |
| Character flow | 1,000,191,219 | 397,791,645 | 1,397,982,864 |
| Plume transport | 2,016,178 | 231,890 | 2,248,068 |

The earlier runs did not measure peak disk space. Final outputs may
appear later. Metadata, temporary files and delayed deletion can also
raise usage. These calculations neither measure a peak nor guarantee
a fit. No GPU retraining was needed.

## Verification

Use a fresh PostgreSQL 16 cluster, CPU Python 3.12, one math thread,
CUDA hidden and the checkout and tests on PYTHONPATH. The browser
uses the checkout's .venv interpreter.

```sh
python -m unittest test_tuldok_project_work_budget test_tuldok_budget_calibration \
  test_tuldok_checkpoints test_tuldok_decoder_benchmark test_tuldok_checkpoint_training
node tests/browser_project_workspace_training.cjs --shots /private/path/shots
```

The private rotation-disk-budget-2026-12-29 archive contains the
launcher check, pilot projects, run records, forecasts, state files,
browser checks and offline audit. The browser compared CLI and Train
at widths 390 and 1440 and distinguished rotation pressure from a
final output that already exceeds the limit.

All 98 discovered tests passed. On the final run the combined process
ended with status 143 after the first 96 had passed. Its cause is
unknown. The two continuation tests passed separately. The saved
test names matched discovery exactly. The browser launcher initially
passed a relative interpreter where an absolute path was required.
Providing the CPU environment under .venv resolved that setup error.
