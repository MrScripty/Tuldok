# S7 · Which source cells account for the loss or gain of mass?

## Protocol before inspecting source balances

The existing S3 viewer reports the first step with more than 1%
absolute mass drift and the largest density error. Those numbers
answer different questions. For scene 33, Turn, seed 17 of the CPU
pilot the largest local error was negative at step 9 even though
the total had increased. Find the source of the imbalance.

For one transition write the forecast as a matrix applied to the
previous forecast, holding that transition's learned weights fixed.
For each source cell multiply its density by its column sum minus
one. This gives the signed change attributable to that source.
Gather normalizes rows. Scatter normalizes columns. Trace the actual
five outgoing paths including periodic boundaries. Separate positive
and negative amounts, show the net and compare the cumulative sum
to the original mass trace. Use the command at the source during
that transition. Make the distinction from destination error visible.
A cell balance accounts for mass, without identifying which features
caused the network to choose those coefficients.

Use both seeds in the restored S6 quick pair on test and both
endpoints in the interrupted S6 validation comparison on one gather
fit. Recompute on CPU FP32 from the stored input to each transition.
Require maximum absolute disagreement below 0.00001 per destination,
0.000001 of initial mass per step and 0.00001 cumulatively. Keep
roundoff visible. Report positive and negative components for the
published S3 example using its original CPU pilot if available.
Check scatter separately. Keep the two futures of each family
together and draw no new inference about architecture selection.
Leave training and stored scores unchanged.

Check the budget with an independent explicit edge sum, including
the wrap directions. Test a known failure, shifted commands,
zero initial mass, damaged forecasts and tied cells. Verify browser
synchronization, step zero, both commands, keyboard recovery from
playback and the existing viewer with the option off. Record
incremental time and storage of the optional diagnostic separately.

## Results

**At step 9 the original Gather pilot gained mass while its most
imbalanced source supplied too little.** On scene 33, Turn, seed 17
the largest destination error was −0.54456 at (7, 11). The largest
source imbalance was −0.04559 at (6, 15) with command (−0.14176,
−0.18873). The two locations answer different questions. Across all
576 source cells, overuse added 2.41834% of the starting mass while
underuse removed 1.66062%. That transition gained 0.75771% and the
net change since the start reached +1.59560%.

![Source and error locations for the original test case](s7-balance.png)

The S6 quick run on the same scene, seed and command had **−0.46767%**
cumulative drift at step 9. It lost 0.07383% on that transition.
Preserve both run IDs. Reusing a seed does not identify a fit.

| Panel | Seed | First rule crossing 1% | Second rule crossing 1% |
| --- | ---: | ---: | ---: |
| Original pilot, test | 17 | Gather 24/24 | Scatter 0/24 |
| Original pilot, test | 29 | Gather 24/24 | Scatter 0/24 |
| S6 quick, test | 17 | Gather 22/24 | Scatter 0/24 |
| S6 quick, test | 29 | Gather 18/24 | Scatter 0/24 |
| S6 interrupted Gather, validation | 17 | Update 2,500 24/24 | Update 3,500 24/24 |

Each count describes two futures in each of 12 families. The first
eight steps within a family are shared. Each future contributes at
most one crossing. The last row compares two points along one
training trajectory. These descriptive counts add no independent
fits to earlier studies.

### Verification and cost

[Source identities, residuals and raw times](s7-balance.json). For
11,520 transitions a separate NumPy calculation indexed the source
of every incoming edge by modular coordinates. It used indexed
addition to total the transferred quantities, then subtracted the
previous field. Both methods used the same model logits. The largest
absolute cell discrepancy was 1.50e−8 or less. The maximum residual
as a fraction of starting mass was 1.92e−8 per transition and 8.04e−8
cumulatively. All source peak coordinates and commands matched.
Scatter's largest source imbalance across both pilots was under
0.00000042 density.

Four alternating pairs of CLI exports at seed 17 on S6 quick used CPU
4, one math thread, CUDA hidden and 4 GiB of memory without swap.
Median wall time rose from 1.854 s to 2.983 s. Files grew from
10,985,677 to 18,193,576 bytes. The host also ran separate checks on
other CPUs. Keep the diagnostic optional. This measures export cost,
not a speed advantage over other tools or an effect on training.

### Reproduce

Follow [the example](../../../examples/plume-world/README.md#account-for-gains-and-losses).
The desktop's retained original pilot passed its file inventory
checks. The comparison was rebuilt directly from its recorded fit,
simulator and evaluation files. Every previously exported scene,
array and destination peak matched before adding the new fields.
Both S6 private backups were verified and restored on an isolated
database. The test exports used CPU PyTorch 2.14.0. No training ran
on the restored projects.

The S6 checkpoint reader correctly refused the current trainer and
runtime at update 2,000. Use a clean temporary directory and export
the trusted trainer from the study revision. The example below uses
the S6 source version and the same PyTorch 2.10.0+cu128 distribution
with CUDA hidden. Compare train.py and transport.py with the original
project before loading any trusted saved state. Leave the check intact.

```sh
git archive 99241cfb examples/plume-world | tar -x -C "$EMPTY"
old="$EMPTY/examples/plume-world"
cmp "$old/code/train.py" "$STUDY/code/train.py"
cmp "$old/code/transport.py" "$STUDY/code/transport.py"
cp examples/plume-world/{diagnose.py,compare.py,endpoint_error.py,viewer.html} "$old/"
CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD" "$PINNED" "$old/diagnose.py" \
  "$STUDY" 9dbf8d65 "$OUT" --mass-budget
```

The resulting scores.json matched M11 byte for byte, including all
four checkpoint records. The private plume-mass-2026-12-30 archive
contains the original refusal, restore receipts, independent
calculation, viewer checks, field exports and timing log.

All 21 plume tests passed, including the managed pilot, direct
comparison, recovery and evaluator reuse. The first source unit test
used an arbitrary minimum effect for randomly initialized Gather. Its
observed peak of 0.000881 was below that minimum. Replaced that size
assumption with a nonzero check alongside the explicit numeric
edge oracle and the full mass identity. Ruff and Node syntax checks
passed. Six headless Chromium exports passed at widths of 375, 640,
960 and 1,440 pixels, including the ordinary export without the new
diagnostic. The five instrumented exports each checked 192 source
views at steps 1, 8, 9 and 48, plus step zero. The screenshot uses
the original CPU pilot at step 9 after the marker was painted.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_plume_world
node examples/plume-world/check_viewer.cjs "$EXPORT" "$SHOT" "$DRIFT_JSON"
node examples/plume-world/check_viewer.cjs "$OUT/comparison.html" "$VALIDATION_SHOT"
```
