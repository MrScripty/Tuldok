# G35 · Can the new checkpoint interval finish under the same limits?

At bdbe1884 the [interval comparison](g30-checkpoint-intervals.md)
showed the cost of saving more often. Capacity still referred to the
original schedule. The new [budget report](../../contracts/project-folder.md#compare-checkpoint-intervals-before-training)
checks each schedule against the requested time, the original wall
limit, any checkpoint request before timeout and the disk limit
including replacement space.

## Checks specified before implementation

Recover the three G30 pilot projects into fresh storage. Verify the
backup identities, keep the old projections unchanged and require zero
changes to run history. Check new capacities by counting updates in
order under short deadlines. Compare estimated feasibility with the
recorded durations. Compare the replay limits to both ordinary
cancellations and the [interrupted writes](r28-interrupted-save.md).
Use CPU evidence only. Exercise deadlines and disk ceilings separately
and together, including when the pilot supplied no storage measurement.
Check Python, CLI, the agent service and the browser at 390 and 1440
pixels.

## Results on 30 December 2026

All three backups verified. The following is a retrospective check.
For each project round the pilot duration up to a whole second and
use that as the time budget. Count timed updates after two warmup
steps. Each row shows the original interval followed by the more
frequent saves from G30.

| Pilot | Budget | Save every | Target updates | Capacity in updates | Observed seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decoder | 76 s | 24 → 8 | 46 | 46 → 43 | 75.84 → 81.13 |
| Character flow | 28 s | 800 → 250 | 1,598 | 1,600 → 1,585 | 27.90 → 29.22 |
| Plume | 22 s | 600 → 200 | 1,198 | 1,246 → 1,239 | 21.22 → 18.55 |

The shorter intervals missed the decoder and image deadlines and
fit the plume deadline, as predicted. The three original durations
also fit by construction. One recorded run per interval cannot
establish reliability. Plume ran faster with more saves despite
the predicted overhead.

The maximum replay estimates of 8, 250 and 200 updates covered the
3, 64 and 87 repeated in G30. At the R28 intervals of 12, 400 and
300, the estimated capacities were 44, 1,596 and 1,243 timed updates
respectively. In all three interrupted writes the trainer repeated
exactly one full interval. R28 intentionally cancelled during the
second save. No stopping time was inferred from the capacity.

All nine short-budget capacities agreed with enumeration. Each
original forecast field matched G30. Each project still had the
same five runs. The browser's 65-token example exceeded the disk
limit at two and four updates between saves, with room for 12 and
28 tokens. At 20 updates between saves it fit 156 tokens but had
no periodic save at the requested length. The entire 18-update
fit including warmup would be exposed to loss.

## Reproduction

Use the [G30](g30-checkpoint-intervals.md) tuldok backups and the
three larger [R28](r28-interrupted-save.md) reports. Verify all input
digests and compare backup receipts to the separate recovery log.
Recover each pilot into a new path with private project storage
and a disposable PostgreSQL 16 instance. Use the G30 pilot ID,
pilot_units and the two shorter intervals from the table and replay
check. For the decoder, with RUN and PROJECT set to the recovered
pilot ID and project directory, run

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
python -m tuldok_project budget "$PROJECT" "$RUN" --units 11776 \
  --checkpoint-every 8 --checkpoint-every 12 --hours 0.021111111111111112 --json
```

Repeat at eight hours. Compare with Python using the same arguments
and with the original G30 fields. Count timed updates one by one,
starting with the pilot time outside its measured window. Add one
share of the non-save time per update and the average save time each
time a global boundary is passed. Do not add a save on the final
update. Check fixed and growing output, retained files and an incoming
replacement at each length. Stop at the last length within the limits.
Compare the run lists before and after.

The [interval tests](../../../tests/test_checkpoint_intervals.py)
independently enumerate 128 combinations of interval, deadline, disk
and retention, including a saved checkpoint request margin. Run the
following on separate disposable test storage.

```sh
python -m unittest test_checkpoint_intervals test_tuldok_project_work_budget \
  test_tuldok_budget_calibration test_tuldok_project_service test_tuldok_project_v1 \
  test_tuldok_project_training test_tuldok_checkpoint_stop
node tests/browser_project_workspace_training.cjs --shots "$SHOTS"
```

All 147 Python tests passed. The CLI and agent service returned the
same comparison as Python. After adding an explicit warning for zero
periodic saves, the six focused tests passed again. The private
checkpoint-capacity-2026-12-30 archive holds the recovery receipts,
checks, forecasts and browser captures.
Both browser passes verified the interval capacities at both widths.
The final pass checked the zero-save warning and its absence on the
pilot, with no script errors or failed requests.
