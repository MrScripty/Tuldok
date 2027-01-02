# S10 · When does plume feedback affect the checkpoint comparison?

## Before measuring

[S9](s9-plume-routing.md) found that guiding the routing network
for the last 40 steps narrowed the gap between two checkpoints
more than guiding the first eight. The windows had different
lengths. Compare steps 1–8, 9–16, 17–24, 25–32, 33–40 and 41–48
separately on the same S6 Gather trajectory. Use the original
validation split, 12 families and both commands. No new training,
test access, choice of checkpoint or generalization claim.

Start each intervention from the free forecast immediately before
the window. For exactly eight commands, let the true previous field
choose the routing weights. Transport the prediction throughout.
Return to ordinary feedback for the rest of the 48 steps. Keep
the final relative L2 error for each family, command and checkpoint.
The primary question is whether guiding the first eight steps
after the command fork reduces the late disadvantage more than
guiding the preceding eight. Measure the late minus early error
at updates 3,500 and 2,500. Subtract the gap for steps 9–16 from
the gap for steps 1–8. Report both commands, the family mean,
counts by sign and the range after omitting one family at a time.
Call the direction stable only if both command means and all
omissions share its strict sign. Describe all six windows, absolute
errors and checkpoint gaps. The interventions can interact. They
are neither additive effects nor independent replicates. Later
windows also have less time for subsequent corrections.

## Verification

Restore the original private backup on PostgreSQL 16 and repeat
S9 with its original trainer and CPU inference using PyTorch
2.10.0+cu128. Hide CUDA. Use one math thread, CPU 4 and 4 GiB
without swap. Keep the original scores, viewer and ordinary feedback
report byte-identical in their existing modes. Verify the selected
checkpoint IDs, validation arrays and unchanged run list. Check
all window endpoints against a separate direct rollout with explicit
periodic indexing within 1e-5 and report arithmetic within 1e-12.
Exercise the guidance boundaries, a density-insensitive model,
a late change in the reference, pairing and invalid inputs.

Share earlier free forecasts and teacher weights. Reuse the S9
prefix for steps 1–8. The five extra windows need 32 + 24 + 16 + 8
+ 0 network evaluations per selected checkpoint. Check the calls
against that count. Report elapsed times for full commands as a
cost observation only. No competitive speed claim from counting
calls or comparing commands with different outputs.

## Result on January 2

**The evidence does not single out the command fork.** Guiding
steps 9–16 reduced the late disadvantage by 0.071 percentage
points more than guiding steps 1–8. The difference was +0.153
for Continue and −0.010 for Turn. All 12 family omissions kept
the mean positive (+0.042 to +0.083), but six individual families
favored each direction. The predeclared stability check failed.

[Paired endpoints and family omissions](s10-routing.json) give
fractions. The table shows mean step 48 relative errors in percent
and late minus early differences in percentage points. Every row
uses the same initial fields. Each window is a separate intervention.

| Guided steps | Update 2,500 | Update 3,500 | Mean gap | Continue gap | Turn gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 64.200% | 64.988% | +0.788 | +0.910 | +0.665 |
| 1–8 | 63.903% | 64.622% | +0.719 | +0.877 | +0.562 |
| 9–16 | 64.215% | 64.863% | +0.648 | +0.724 | +0.572 |
| 17–24 | 64.631% | 65.181% | +0.550 | +0.716 | +0.385 |
| 25–32 | 64.696% | 65.374% | +0.678 | +0.864 | +0.492 |
| 33–40 | 64.229% | 65.024% | +0.794 | +0.892 | +0.697 |
| 41–48 | 63.537% | 64.290% | +0.753 | +0.853 | +0.654 |

The smallest gap, at steps 17–24, arose because the early error
**rose** by 0.430 points and the late error rose by 0.193. The
last eight steps gave the lowest absolute errors for both models,
saving 0.664 and 0.698 points respectively. The late model still
lost under every equal window on each command. Guiding the entire
suffix in S9 reversed the Turn ranking slightly. None of these
shorter interventions reproduced that reversal by itself.

The intervention changes which field informs routing. It cannot
show whether the effect arose within the window or during the
remaining rollout. Next compare the same intervened field after
release under two paths. Let one choose its own subsequent routing
and apply the original free forecast's recorded weights to the
other. This would isolate subsequent routing changes while
propagating the same density difference. Keep these oracle checks
separate from forecasts that can actually run without future data.

## Checks and reproduction

At 2e30d7d9 the private S6 restore matched the S9 scores, viewer
and ordinary feedback measurements byte for byte. The backup
digest was `675b1c9767de3f805ff3af6ff45be5f259767abeb2f34469cc242fb8e1215375`.
It predates active branch recording. The restored checkout used
main at d5d9077f. The study had three runs and four checkpoints.
The original trainer and transport source matched the restored
project. The run list stayed byte-identical.

At 635b7422 the ordinary feedback files still matched. Asking for
six windows preserved the ordinary scores and viewer. Both new
window runs gave identical reports. The independent calculation
matched all 480 errors exactly, including 288 window values.
It shares the trusted checkpoint reader and pointwise network,
builds neighbors by explicit indices and runs every policy from
the initial field. It checks the report arithmetic separately.

The 168 network calls during guidance on a selected checkpoint
include 48 teacher calls, 40 prefix continuations and 80 extra
continuations. Across all four checkpoints, including free forecasts
and ordinary teacher calls on the other two, the command uses 624
calls. One final run took 13.98 seconds elapsed and 825,656 KiB peak
RSS. An earlier run took 21.00 seconds. Ordinary feedback took
12.77 seconds on the final code. The independent replay took 27.76
seconds. Shared host load varied. These observations establish
neither a speed advantage nor a GPU result.

Follow the [S7 restore procedure](s7-plume-mass.md#reproduce) with
the current example's diagnostic files and the original compatible
trainer. Use an empty destination and the private project settings.
Run from the repository root with assertions enabled on Linux.

```sh
export PYTHONPATH="$old:$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
function plume_check() {
    systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
        nice -n 10 taskset -c 4 "$PINNED" "$@"
}
plume_check "$old/diagnose.py" "$STUDY" 9dbf8d65 "$OUT" --feedback-windows
plume_check "$plan/s9_check.py" "$STUDY" "$OUT/routing.json" --windows
cmp "$OUT/routing.json" "$plan/s10-routing.json"
```

All 28 CPU plume tests passed on the final implementation with
a separate PostgreSQL database. This includes the managed quick
project, direct comparison, recovery, reuse and controlled changes
to the guidance inputs. Ruff passed. The private working records
and generated viewer are under plume-windows-2027-01-02 in the
local research archive.
