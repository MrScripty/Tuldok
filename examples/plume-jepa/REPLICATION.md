# Does the readout effect replicate on new data?

## Protocol for W19

The first study reused six trained pairs and measured a +7.08 percentage
point change on sharp plumes. Run a separate, fixed replication.
Keep the model, simulator, learning procedure and outcomes unchanged.
Replace the training corpus, calibration families, test families and
training seeds together. Analyze this run separately from the first.

Use paired seeds 203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281
and 293. Include every pair. No tuning or optional stopping. Use
consecutive family IDs starting at 6,000,000 for 96 training scenes,
7,000,000 for 32 calibration scenes and 8,000,000 for 64 test scenes.
Keep both futures of each scene together. Use ordinary initial plumes
for training and calibration. Test ordinary and half-width plumes with
identical actions. Verify distinct initial states and disjoint families.

Match initial backbones and the first 687 sampled batches in each pair.
Use the same estimated dense convolution work for both objectives,
including warmup. Train JEPA for 687 updates and direct density prediction
for 698, using width 16, batch size 8 and one CPU thread per trainer.
Freeze both backbones. Fit two affine readouts on the 32 calibration
families with ridge penalty 0.01 and a free intercept. Learn gradient
magnitude or learn density and apply the known gradient calculation.

Score relative L2 error per future. On sharp plumes measure the JEPA
minus direct gap for the density readout minus that gap for the magnitude
readout. Average both futures within each scene, then scenes within each
pair. Require a positive change over one percentage point and a paired
two-sided 95% t interval across the 12 seeds excluding zero. Report
whether the two mean rankings reverse separately. Treat the ordinary
panel and individual errors as descriptive. Assume independent, roughly
normal seed differences conditional on the new, fixed data. Do not pool
the two studies or claim that changing any one factor caused a difference.

Independently recalculate readouts, forecasts, all scores and the interval
within 1e-9 absolute and relative tolerance. Rebuild from a clean checkout
and empty storage and require identical tensors and forecasts. Save both
projects and the negative result if the criterion fails. A short wiring
check uses separate family IDs and seeds and carries no scientific claim.

## Replication result

The criterion passed. On sharp plumes the effect was **+9.21 percentage
points**, paired 95% interval **+5.44 to +12.98**. All 12 pairs moved
toward direct training when we supplied the gradient calculation.
Nine switched from a JEPA lead to a direct lead. These are alternate
ways of reading the same forecasts. Both models benefited from the
known calculation. A choice of readout can change a conclusion about
which learned features are more useful.

| Plumes | Readout target | Direct error | JEPA error | JEPA minus direct |
| --- | --- | ---: | ---: | ---: |
| Sharp | Gradient magnitude | 59.07% | 54.79% | −4.28 points |
| Sharp | Density | 30.54% | 35.48% | +4.93 points |
| Ordinary | Gradient magnitude | 49.52% | 45.94% | −3.58 points |
| Ordinary | Density | 21.32% | 27.31% | +5.99 points |

Each sharp-panel row below is one independent training pair.
Negative gaps favor JEPA. Differences are computed before rounding.

| Seed | Magnitude gap | Density gap | Change in points |
| ---: | ---: | ---: | ---: |
| 203 | −5.66 | −2.59 | +3.06 |
| 211 | −2.55 | +5.52 | +8.08 |
| 223 | −2.23 | +6.68 | +8.91 |
| 227 | −6.77 | −5.43 | +1.34 |
| 233 | −7.70 | +9.93 | +17.62 |
| 239 | −2.52 | +0.13 | +2.64 |
| 251 | +1.42 | +12.51 | +11.09 |
| 263 | −4.95 | +4.25 | +9.20 |
| 269 | −6.41 | +1.06 | +7.47 |
| 277 | −5.96 | +10.55 | +16.50 |
| 281 | −7.10 | +12.03 | +19.14 |
| 293 | −0.91 | +4.57 | +5.48 |

For a controlled follow-up on the two most different fits, see
[initial weights, sampled windows and batch order](../../docs/research/jepa-crossed-seeds.md).

## Run the study

Start at the Tuldok repository root. Use a [local project database](../../docs/research-projects.md),
Git with a commit identity, CPU PyTorch, NumPy and SafeTensors. The
recorded environment used Linux, Python 3.12.3, torch 2.14.0+cpu,
NumPy 2.3.5 and safetensors 0.8.0. Choose a new folder outside Git.
For a quick check add `--quick` to both readout script commands.
That profile uses eight updates per model and skips inference about
the research question.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
root="$HOME/plume-readouts"
python examples/plume-jepa/prepare_readouts.py "$root"
git -C "$root" init
git -C "$root" add project code
git -C "$root" commit -m 'Pair direct and JEPA readouts'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project map "$root/project" --json
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python examples/plume-jepa/verify_readouts.py "$root-outputs" > "$root-report.json"
```

Review the plan before approving it. Expect 49 runs in full or nine
in quick mode. Each subject writes raw predictions to `fields.npz`.
The `sharp` and `ordinary` metrics record the two methods separately.
For the planned comparison use `sharp_change`, the within-future
density error minus magnitude error. Averaging the two methods
answers a different question. The verifier recomputes predictions
using a separate NumPy least-squares solution and wrapped gradients.
It also checks the measured scores and reports the interval across
seed pairs. Keep the export and the committed project together.

## Trace a change on the map

Open **Map** and choose seed 203 (307 in the quick profile). The
direct objective is the control. Follow its design branch to JEPA.
They share the seed and paired sampling protocol. Each trains from
scratch with its own step budget. Building one does not train the
other. The comparison describes a planned contrast, not a finding.

For a crossed study, the tree shows one path through the factors.
For example, in `--crossed-seeds` the design parent of
`jepa-s227-w233-reverse` is `direct-s227-w233-reverse`. The other
comparisons let you hold JEPA fixed and restore the original batch
order or the seed's usual sampling stream. Look at `compared_with`
in the recipe file for all these controls. A comparison can point
to a different recipe from the single `derived_from` link.

The first-update labels use s for stream, w for backbone weights,
m for optimizer moments and h for head. These name donors inside
the training script. A design parent does not supply those tensors.
Consult the saved donor states to check what the fit actually used.

## Verification on December 28, 2026

Protocol 59278ff0 preceded training. The study used source 7fad088f
and generated project 5d24de0. With a separate checkout, empty storage
and a second PostgreSQL database, 24 weight files matched tensor for
tensor and all 178 arrays matched exactly. Each build's 18,432
measurements passed verification. The 256 initial fields had distinct
hashes and none recurred among 540 earlier fields. Reusing the earlier
data for seed 71 as a separate implementation check recovered all
17 shared tensors per model, including both fitted readouts.

The original uncertainty command with explicit pairs on `sharp_change`
and the integrated comparison on `sharp` with
`--pair-seeds test direct- jepa- --change method magnitude density`
both reproduced the estimate and interval within 1e-12. These flags
were tested together using the pending comparison and seed pairing
branches. The reproduction commands above work without those branches.
