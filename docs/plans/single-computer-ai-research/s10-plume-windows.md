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
