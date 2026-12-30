# G29 · How many complete steps fit before a pilot limit?

## Before implementation

At f23af26c a researcher can see independent estimates for a requested
duration, the pilot wall limit and output at a chosen target. When
checkpoint replacement would exceed the disk limit they must keep
trying smaller targets. Give one estimate for the largest complete
timed step count within all three constraints. Keep every existing
estimate and saved limit. Apply the same serial replacement allowance
as [G26](g26-rotation-reserve.md). Use recorded observations only.

Check both retained G26 trials from the one-step pilots. Require a
one-step capacity at 3 MiB and at least two steps at 5 MiB. Compare
these predictions with the recorded exit states and last readable
saves. Check the G10 decoder and G23 image pilot against a separate
step-by-step calculation on CPU. Use exact integer boundaries, a
one-byte shortfall, rotating saves, skipped final writes, growing
output, missing measurements and limits beyond the JSON count range.
Require exact step and unit agreement. Compare the browser download
with the CLI at both widths and verify the displayed capacity.
No additional training on the desktop GPU or deliberate drive filling.

## Results on December 30, 2026

Both G26 pilots gave one timed step at 3 MiB. The two stopped runs
each preserved a readable first save. At 5 MiB both forecasts allowed
a second step, and the two completed runs each preserved that save.
All four payloads matched the original bytes. These short runs cannot
establish the accuracy of a longer time forecast.

The independent check advanced one step at a time and charged a
checkpoint on the previous boundary only when another step followed.
All 12 combinations matched exactly on steps, units, bytes and limit.
Each row below used the duration first as the requested time, then as
the pilot wall limit with a longer request. Disk ceilings are simulated.

| Pilot | Seconds | Disk bytes | Timed steps | Units | Binding constraint |
| --- | ---: | ---: | ---: | ---: | --- |
| Decoder | 120 | 1,416,107,591 | 46 | 11,776 tokens | Disk |
| Decoder | 120 | 1,416,107,592 | 139 | 35,584 tokens | Time |
| Decoder | 120 | 1,416,107,593 | 139 | 35,584 tokens | Time |
| Image | 240 | 1,393,101,083 | 2,998 | 767,488 images | Disk |
| Image | 240 | 1,393,101,084 | 2,999 | 767,744 images | Disk |
| Image | 240 | 1,400,008,923 | 27,052 | 6,925,312 images | Time |

Use the [decoder window](g10-decoder.json) and the
[image observations](g23-forecasts.json) at batch 256. Reconstruct
the image window from 2,998 measured steps after two warmup steps,
the combined trace and metrics lengths, and the two retained saves
every 1,000 steps. Both schedules skip the last write. Use non-save
time as an upper bound on image compute when searching. The time
forecast still uses every measured nanosecond. G23 underestimated
the full image duration by 12.84%. Leave a margin before launching.
The [estimate](../../contracts/project-folder.md#periodic-validation-and-snapshots)
does not measure current free space or reserve storage.

With CUDA hidden, CPython 3.12.3 and a disposable PostgreSQL 16
database, 126 tests passed across the work budget, v1, CLI and
service modules. Another 30 passed across observations and the two
compute and calibration modules, including repeated observations.
Chromium at 390 and 1440 pixels showed three timed steps for each
of two batch sizes, giving 12 and 36 tokens. Both downloaded forecasts
matched the CLI. The private storage-capacity-2026-12-30 archive
retains check.py, readings, logs and browser captures.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m unittest -v test_tuldok_project_{work_budget,v1,cli,service,compute} test_tuldok_budget_calibration
node tests/browser_project_workspace_training.cjs --shots "$SHOTS"
```
