# W62 · Do the trained-model differences follow scenes or seeds?

## Fix the contrast before training

[W61](https://github.com/MrScripty/Tuldok/pull/548) attributed
1.19 percentage points of the difference in sharp density gains from
restricting the teacher to the fitted cohort. That switch changed
both the 96 training families and the seeds for initialization and
sampling. Separate them while keeping the original 1.19-point target.

Branch both [W60](https://github.com/MrScripty/Tuldok/pull/546)
projects. Train each of the six seeds on the twelve-pair training set
and each of the twelve seeds on the six-pair training set. Keep the
exact 687 common updates and the 11 additional direct updates. Check
the same initial backbones, the same window indices and all other
settings. The scenes include actions and their assignment to indices.
Keep the original calibration and test families in each project.
Recompute W61's complete panel exchange on the 72 new fits.

The primary response is sharp density field error for ordinary JEPA
minus center-only JEPA, in percentage points, averaged over futures,
families and paired fits. At each calibration and evaluation pairing,
start at six seeds with first training data and finish at twelve seeds
with second data. Average both orders of switching seeds and training
data. Weight these effects by 1/3 for each matching calibration and test
pair and 1/6 for each mixed pair, the original W61 fit switch weights.
The two contributions must add to the original fitted-cohort term.
This preserves the original convention for interactions with calibration
and evaluation. It is a nested attribution.

Call one factor dominant only if it accounts for more than half of
the positive fitted-cohort term and all eight of its conditional changes
are positive. Require both conditions after dropping any one seed from
both of its training assignments. Report signed changes and exceptions.
Give the direct vs JEPA density and edge rankings separately. Retain
the radial arm as a descriptive check. Neither cohort size nor the
separate role of initialization vs sampling is identified here.

Start with a separate four-family pilot. Use CPU-only deterministic
training, one math thread per worker, at most six workers across both
projects and at most 4 GiB per project. Repeat from clean bundles in
fresh databases. Require matching training arrays, held panels, tensor
values, traces of sampled indices and all evaluation scores across
replays. Recheck both supplied panels against W60. Independently
recompute the exchanged scores to absolute tolerance 1e-8. No model
selection or new independent test data.

## Outcome

The [results and limitations](../../research/jepa-training-scenes.md)
show a large average seed-group effect, sensitive to one of the six
seeds. Neither switch cleared the full decision rule. See the
[16 cells per outcome](../../research/jepa-training-cells.csv),
[factor estimates](../../research/jepa-training-effects.csv) and
[per-seed sharp density contrasts](../../research/jepa-training-seeds.csv).
The latter are descriptive after inspecting the omissions.

Branch the trusted W60 project bundles at d61d794 and 343206e and
use the W61 analysis bundle at 7a02b05. These are study Git revisions.
Use full product exports from the same studies. From the Tuldok root,
with an isolated database, CPU PyTorch, SafeTensors and NumPy, set the
three bundle paths, three export paths and an empty work directory.
Set CPU to the absolute path of the CPU Python interpreter.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/tests"
ex=examples/plume-jepa
tu() { "$CPU" -m tuldok_project "$@"; }
"$CPU" -m unittest test_training_scene_effects
"$CPU" "$ex/swap_training.py" "$SIX_BUNDLE" "$WORK/six"
"$CPU" "$ex/swap_training.py" "$TWELVE_BUNDLE" "$WORK/twelve"
for group in six twelve; do
  root="$WORK/$group"
  git -C "$root" add code project
  git -C "$root" commit -m 'Change the training scenes'
  tu connect "$root/project" python "$CPU"
  tu build "$root/project" benchmarks/test --recipe-jobs 3 --evaluation-jobs 3 --yes
  tu products "$root/project" --save-to "$root-outputs" --with-lineage
  "$CPU" "$ex/verify_training_swap.py" "$group" "$SIX" "$TWELVE" "$root-outputs"
done
root="$WORK/analysis"
"$CPU" "$ex/prepare_training_effects.py" "$root" "$EXCHANGE_BUNDLE" "$EXCHANGE" \
  "$WORK/six-outputs" "$WORK/twelve-outputs"
git -C "$root" add code project
git -C "$root" commit -m 'Separate training families from paired seeds'
tu connect "$root/project" cpu "$CPU"
tu build "$root/project" steps/effects steps/training --yes
tu products "$root/project" --save-to "$root-outputs" --with-lineage
```

Read **steps/training** for the nested comparison. The inherited
steps/effects describes the swapped fits alone. The analysis uses
verified inputs copied into Git, including model states. Keep it private.

The pilot ran 17 commands. Each full pass ran 49 and 97 commands,
then three analysis steps. Replayed both training branches from their
Git bundles and prepared the second analysis from those new exports.
Compared the initialization, configuration and window hashes against
W60. Input panels, fitted tensors, fields and per-case scores matched
the clean replay. Rechecked 294,912 scores per pass via the independent
augmented least squares in W61 revision 6033afad. Enumerating the
12 orders with adjacent seed and scene switches verified all 48 effects
and 864 paired omissions. The score arrays and tables were byte-identical.
Every repeat plan scheduled zero launches.

The twelve-pair replay's outer shell returned 143. All 97 products,
the final plan and both backup receipts were present. An additional
offline verification matched the recorded digest and all three receipts
agreed. The full replay comparison succeeded without relaunching the fit.

The private jepa-scenes-2026-12-30 archive retains the exact commands,
checks, database-independent backups and browser observations. The
desktop Map identified the two training parents by Git revision and
the three inputs of the analysis through their source inventories.
The two training links were also labeled by hand. The local explorer
checked all 128 settings at 390 and 1440 pixels.
