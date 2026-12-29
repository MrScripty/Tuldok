# Can a learned gradient readout recover the density advantage?

## W22 protocol

The plume readout replication found lower error for JEPA when predicting
front strength with a scalar linear probe. Direct training led when an
affine density prediction was followed by a fixed spatial derivative and
a magnitude calculation. Two possible explanations are the nonnegative
output constraint and the use of neighbouring pixels. Test the following
four readouts on a new evaluation panel. This study is conditional on
the same frozen training pairs. It adds no new training seeds.

1. Reuse the fitted scalar magnitude probe.
2. Clamp that output to zero from below, with no new parameters.
3. Learn separate affine probes for the two signed components of the
   density gradient. Calculate the Euclidean norm of their predictions.
4. Reuse the density probe and apply the fixed gradient and norm.

For the third readout use both futures of all 32 ordinary calibration
families from the original replication. Use the same ridge penalty
0.01, an unpenalized intercept and double precision. All four readouts
use the same frozen predicted features per fit. No tuning. Use central
differences one grid cell each way with periodic boundaries.

Keep all 12 paired seeds from the replication. Use 96 new test families
starting at ID 12,000,000 with both continuing and turning commands,
ordinary and half-width plumes, and a horizon of eight. Check distinct
initial field hashes and family IDs against the parent study. For the
quick wiring check use four families from 13,000,000 and the two quick
seed pairs. Exclude those results from the conclusions.

Measure relative L2 error on front magnitude. First pair readouts,
objectives and futures within a family. Average futures and then families
equally, then average seed pairs equally. The primary quantity is the
JEPA minus direct error gap with signed component probes on half-width
plumes. Declare a direct advantage only if the paired two-sided 95%
Student interval over all 12 seeds lies above zero. Below zero favors
JEPA. Otherwise keep the result open. This interval assumes independent
normally distributed seed differences on the fixed panel. Its target
excludes variation from drawing new training data or new test panels.
Report all four methods and both widths regardless of the result.
The other comparisons are exploratory. Two component probes have twice
the coefficients of one scalar probe. Their target and receptive field
also differ from the density method, limiting causal attribution.

Use CPU only. Reuse the stored fits and calibration data through
Tuldok adoption. Require zero backbone training, no new work on a
repeat plan, a replay from the separately rebuilt parent and a second
database, and equal forecasts on both full builds. Recompute readout
coefficients, fields, errors and interval independently within 1e-9
absolute and relative tolerance. Keep the projects and receipts.
Measure local effort and resource use. Do not infer researcher speed
or verified training lineage from adopted files.

## Findings on December 28, 2026

**JEPA led by 21.23 percentage points on the primary test.** On sharp
plumes the signed probes gave JEPA lower error in every training pair.
The 95% interval for JEPA minus direct was −23.42 to −19.03 points.
All other rows are exploratory. Errors below are percentages. A
negative gap favors JEPA. Differences use unrounded values.

| Plumes | Readout | Direct | JEPA | Gap in points |
| --- | --- | ---: | ---: | ---: |
| Sharp | Magnitude | 59.30 | 55.09 | −4.21 |
| Sharp | Clipped magnitude | 59.14 | 54.36 | −4.78 |
| Sharp | Signed components | 66.84 | 45.61 | −21.23 |
| Sharp | Density then gradient | 30.86 | 35.67 | +4.80 |
| Ordinary | Magnitude | 48.94 | 45.42 | −3.51 |
| Ordinary | Clipped magnitude | 48.90 | 45.38 | −3.53 |
| Ordinary | Signed components | 54.39 | 33.64 | −20.75 |
| Ordinary | Density then gradient | 20.94 | 26.77 | +5.83 |

The signed probes made the gap **larger** in JEPA's favor. Clipping
alone barely changed it. Both signed probes and the density approach
use a Euclidean norm. Only the latter explicitly combines neighboring
predicted pixels at readout. It produced the lowest error for each
backbone on both widths, and direct training led under that choice.
For these models the ease of decoding local derivatives and the best
achievable forecast with a known spatial calculation gave different
answers. Changing the target, number of outputs and access to neighbors
together prevents attributing the reversal to any one cause.

## Reproduce from a retained replication

Use a **new clone** of the [readout replication project](https://github.com/MrScripty/Tuldok/pull/405)
and the matching trusted export from that study. The original example
generates a Git project containing `code/fit_readouts.py` and
`project/benchmarks/test.json`. The full profile uses 24 trained
models. A quick project uses four. Keep the replication intact.
Set `parent` to that project's repository or bundle, `saved` to its
output directory and `root` to an unused path. Use the same CPU
environment (Python 3.12, PyTorch, NumPy, SafeTensors), a fresh
[database and project home](../../docs/research-projects.md) and Git
with a commit identity. The new clone retains the parent's project ID.

From the Tuldok repository root run

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example=examples/plume-jepa
git clone "$parent" "$root"
python "$example/prepare_components.py" "$root"
git -C "$root" add code/component_probe.py project/datasets/fronts.json project/benchmarks/fronts.json
git -C "$root" commit -m 'Test signed gradient readouts'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python "$example/prepare_components.py" "$root" --products "$saved" > "$root-preview.json"
```

Check the preview against the original inventory. Expect the parent
dataset and all models. Keep both receipts private. After reviewing
the selection, copy the inputs and check the plan.

```bash
python "$example/prepare_components.py" "$root" --products "$saved" --apply > "$root-adoption.json"
python -m tuldok_project plan "$root/project" benchmarks/fronts
```

Expect only `datasets/fronts` and `benchmarks/fronts` to build.
If training appears, check the imports before proceeding. The
benchmark fits the two small readouts on the calibration panel and
writes their coefficients, forecasts and observations. For quick
inputs add `--quick` to the verifier.

```bash
python -m tuldok_project build "$root/project" benchmarks/fronts --evaluation-jobs 3
python -m tuldok_project plan "$root/project" benchmarks/fronts
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python "$example/verify_components.py" "$root-outputs" > "$root-report.json"
```

The verifier reuses the model forward pass and checks coefficients
with an augmented NumPy least-squares system, periodic derivatives
with padding, saved predictions, individual errors and the recorded
pairing information. It computes the primary interval using Tuldok's
paired critical value. Keep the original project and training records.
Saved inputs establish what was copied. They cannot prove how the
parent trained its models.

## Evidence

Protocol 8f7e068f preceded evaluation. The two full studies at b800dcf2
used separate clones, databases and local storage with matching
project trees. Each copied 52 files from a different parent rebuild.
Three CPU evaluation workers completed each full build in about
19 seconds excluding import, verification and export. Each included
25 new runs, reused 25 products and scheduled zero steps afterward.
The quick build took 4.57 seconds. These measurements describe this
machine and workload only.

Verifier ca780c27 checked 36,864 observations on each full build.
The two exports reproduced 374 arrays exactly. A second check
reconstructed the interval directly from the measured errors using
numerical integration of the Student density, agreeing within 1e-9.
The private `jepa-components-2026-12-28` archive contains projects,
weights, predictions, receipts and checks. Replaying the same
training seeds adds no independent observations.
