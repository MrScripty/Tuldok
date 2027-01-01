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

## Results on 1 January 2027

**The median missed the duration criterion.** The three pilots cost
441.854 seconds in total. The longer run took 204.986 seconds, outside
the entire 279.661–291.859 second forecast range. Time errors below
are forecast minus observation, divided by observation.

| Predictor | Pilot cost (s) | Forecast (s) | Time error | Scheduled output error (bytes) |
| --- | ---: | ---: | ---: | ---: |
| First | 139.848 | 279.661 | +36.43% | −11,730 |
| Median of three | 441.854 | 286.037 | +39.54% | −11,736 |

Both storage estimates passed against 809,204,832 retained bytes.
The latest checkpoint was 606,915,037 bytes in each run. The long
fit wrote steps 24, 48 and 72, and retained 72. The four state files
matched their declared digests. There were five successful builds
including just one dataset run. All predictions were saved before
starting the long fit. Rechecking the first and the declared repeat
forecast gave the original predictions exactly.

**Identical pilot weight files failed.** The pilot traces, retained
checkpoint bytes, model tensor bytes and decoded SafeTensors headers
matched. Pilot A serialized the compatibility key before settings.
B and C put settings first. Whole-file digests correctly distinguished
these encodings. Preserve those digests for integrity. When testing
model equality, compare tensors and decoded metadata separately.

### What explains the timing miss?

The middle prediction came from B. It charged 29.475 seconds outside
the window against 7.853 observed. Its measured window contributed
another 59.428 seconds of excess. Combining this change locally with
#756, #757 and #758 on c911fcd1 reproduced the result. Compute accounted
for +59.827 seconds. Checkpoint time contributed −0.385 seconds,
data wait −0.017 and other gaps +0.003. All 38 integration checks passed.

As a follow-up after seeing the error, compare the same early intervals
from the logged timestamps. Subtract the measured save following the
first interval from the second. The intervals include logging and
ordinary gaps between steps. The measured window starts after step 2.

| Fit | Seconds per update, 3–24 | 25–48 | 3–48 |
| --- | ---: | ---: | ---: |
| A | 3.8354 | 1.9832 | 2.8690 |
| B | 2.2015 | 3.1701 | 2.7069 |
| C | 2.0375 | 3.8525 | 2.9844 |
| Longer | 2.1076 | 1.7397 | 1.9156 |

The longer fit was faster over the common prefix alone. Its later
intervals averaged 2.0134 and 2.4245 seconds. A stable throughput
assumption was poor here. Host contention and run order remain possible
explanations. The next useful check would compare predicted and
observed rates during a long fit, before the researcher commits the
remaining budget. Repeating pilots alone did not protect this decision.

### Software checks

At b1d1e357, the ordinary repeat check refused the longer observation
because the recorded settings differed. That behavior remains the
default. The [explicit setting](../../contracts/project-folder.md#measured-training-budgets)
matched all four counts. Tests rejected changes to the command, other
settings, value types and undeclared or repeated options. The new test
failed before implementation. The budget and interface tests passed
78 checks, and agent and workspace contracts passed 21. The first
browser run failed an earlier drawer refresh assertion before reaching
the budget controls. A fresh run on a different CPU mask at normal
priority passed the unchanged suite at 390 and 1440 pixels, including
the recipe setting check. Keep the first failure open as a timing risk.

Run `python3 -S docs/plans/single-computer-ai-research/g51_check.py`
to check the [saved observations](g51-observations.json) offline.
The checker uses raw counters to reconstruct time, interval rates and
the storage estimates. The private `decoder-length-2027-01-01` archive
retains the original predictions, project Git bundle, products, database
dump, checksum checks, logs and screenshots.

## Reproduction

Use an isolated PostgreSQL database and an empty local product home.
Run `examples/byte-decoder/prepare.py DEST --profile reference` with
Python 3.12.3, NumPy 2.3.5, SafeTensors 0.8.0 and PyTorch 2.14.0+cpu.
Use b1d1e357 for the trainer and ordinary CLI. In DEST under
`project/recipes`, copy decoder.json to decoder-b.json, decoder-c.json
and decoder-long.json. Keep the entire run block identical except for
`run.settings.steps` in decoder-long.json. Set that to 94. Initialize
Git and commit before connecting the interpreter. Keep products and
local settings outside Git.

Build each recipe by itself with `tu build project recipes/NAME --yes`
in the order decoder, decoder-b, decoder-c. Let A, B and C be their IDs.
Before building decoder-long save the following reports outside Git.
Use the implementation at d7984054 for the third command.

```sh
tu budget project A --units 24064 --json
tu budget project A B C --units 24064 --repeats --json
tu budget project A B C --units 24064 --repeats --step-setting steps --json
```

Build decoder-long once, then replace `--units 24064` with
`--actual LONG` in the three commands. Check results against the saved
reports. The command limits were 599.76 seconds and 1.6 GB per fit.
All four fits used logical CPUs 12, 14, 16 and 18 at nice 10 with
OMP, MKL and OpenBLAS threads set to one. The workstation was shared,
including overlapping tests on other CPUs. Workload and thermal changes
were uncontrolled. The larger step count also changes the cosine learning
rate schedule. No quality comparison follows from these timings.
