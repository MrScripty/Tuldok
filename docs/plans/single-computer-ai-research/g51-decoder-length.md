# G51 · Check a longer committed decoder against three identical pilots

## Protocol before the first fit

The [G9 synthetic calibration](g9-calibration.json) used script arguments
for the length change. [G10](g10-decoder.json) measured one CPU decoder
pilot and a longer run. Test repeated pilots on a committed recipe where
the length is in the settings. The repeat check at b1d1e357 compares the
entire settings file even for the observation. Reproduce that refusal.
Preserve strict matching by default. Test a user-declared measured-step
field only if the original check cannot support this workflow.

Use the byte decoder reference profile at b1d1e357 on CPU with CUDA hidden,
one math thread, a four-core affinity mask and 6 GiB without swap. Keep
the original wall and disk limits. Prepare three identical recipes with
separate names and one with only steps changed from 46 to 94. Use the
same packed CPython corpus, seed 17, batch 2, context 128, two warmup
updates, one retained checkpoint and a save every 24 updates except the
last. Run the three pilots in order. Before starting the fourth fit
save both forecasts for 24,064 tokens. Preserve all runs on failure.

Compare the first pilot and the median on absolute relative time error
including startup and saving. Report the range and pilot cost. Call
the repeat estimate useful here if it reduces error by at least two
percentage points and finishes within 10% of the measured duration.
Check scheduled output within 2% for each estimate. This single pair
of forecasts cannot establish a general benefit or a GPU result.

Require a single data build, three identical pilot weight files,
one longer fit, unchanged saved predictions and exact schedule counts.
Independently recompute the times and check retained checkpoint bytes.
Refuse changed controls, settings that do not count the measured steps
and ambiguous settings. Test the unchanged ordinary repeat path too.
