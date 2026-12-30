# Does a gate help a small conditional image generator?

Compare two velocity fields trained to move Gaussian noise toward
handwritten Japanese characters from [Kuzushiji-MNIST](https://github.com/rois-codh/kmnist).
Both take a class label, a time and an image. Each residual block computes
a shift from the time and class. The additive arm applies it to normalized
features. The gated arm first scales those features by `1 + tanh(shift)`.
They share parameter counts and dense matrix work. The gate costs extra
elementwise operations.

![Fixed test draws with matched noise, followed by integration paths](../../docs/plans/single-computer-ai-research/i1-comparison.png)

The CPU pilot learned a class signal. It still produced blurry strokes,
often with the same structure across several requested classes. The gate
lost on validation. The test difference changed sign across training
seeds. See the [measurements](../../docs/plans/single-computer-ai-research/i1-pilot.json)
before drawing conclusions about the architecture.

## Pick a profile

| Profile | Blocks × width | Batch | Updates per fit | Seeds | Training |
| --- | --- | ---: | ---: | --- | --- |
| quick | 2 × 96 | 32 | 16 | 17, 29 | CPU FP32 |
| pilot | 3 × 256 | 64 | 1,600 | 17, 29 | CPU FP32 |
| [cuda-pilot](#short-cuda-study) | 8 × 768 | 256 | 2,048 | 17, 29 | CUDA BF16 |
| [study](#full-cuda-study) | 8 × 768 | 256 | 20,000 | 17, 29, 43, 59 | CUDA BF16 |

Use quick to test the workflow. Use pilot to measure learning. All profiles
evaluate in CPU FP32 with one thread. CUDA profiles require separate
capacity testing and approval on a shared desktop. This walkthrough uses
the CPU pilot as its starting point.

For `study`, follow the [CUDA build check](../byte-decoder/README.md#longer-study).
Preparation accepts CUDA builds with or without a `+cu` package suffix.

Start in the Tuldok checkout on Linux with Bash, Git configured for
local commits and a [local project database](../../docs/research-projects.md).
Use a trusted interpreter with Tuldok's requirements and CPU-only PyTorch.
The pilot used CPython 3.12.3, torch 2.14.0+cpu, NumPy 2.3.5, Pillow 12.3.0
and safetensors 0.8.0. Allow 3 GiB of free scratch space for the pilot in
addition to the environment and database.

Use the `safetensors[torch]` extra with your chosen PyTorch build.
Preparation checks the training writer without querying a GPU. If
the import fails, install the missing dependency in that interpreter,
then rerun preparation. SafeTensors 0.7.0 needs `packaging` for this
writer. Existing projects keep their original package pins.

## Short CUDA study

The short study uses the full 24.86M parameter model with one checkpoint
at update 1,024 and a 120 second wall limit per trainer. In the
[first additive run](../../docs/plans/single-computer-ai-research/i3-control.json),
training took 23.55 seconds and peaked at 1,060 MiB of sampled job memory.
The [samples](../../docs/plans/single-computer-ai-research/i3-control-samples.png)
still look noisy and repeat shapes across labels. These measurements
describe one GPU and seed. Allow at least 4 GiB for study products.

The [two-seed comparison](../../docs/plans/single-computer-ai-research/plan.md#i3-matched-results)
favored additive conditioning on energy distance. Gating improved
nearest-bank label agreement. Inspect the
[paired test draws and trajectories](../../docs/plans/single-computer-ai-research/i3-paired.png)
before interpreting either score. Two seeds cannot establish a winner.

To adapt the CPU instructions below, use a fresh project and a CUDA
PyTorch interpreter with BF16 support. Install `nvidia-ml-py` in the
Tuldok environment for monitoring. Replace the empty device mask with
the selected GPU and set the guard before connecting Python. For
example, on the single 24 GB reference GPU we used

```bash
export CUDA_VISIBLE_DEVICES=0
export TULDOK_GPU_RESERVE_MIB=8192 TULDOK_GPU_LIMIT_MIB=6144
# On versions supporting small background clients
export TULDOK_GPU_BACKGROUND_MIB=128
```

Use `--profile cuda-pilot`. Skip the CPU-only `direct.py` command and
omit `--direct` from verification. After saving the matrix, plan and
build just `recipes/chars-add-s17`. Inspect the run and available
memory before committing to the other three fits. A sampled limit
cannot prevent spikes between readings. Stop on monitor errors and
investigate the run before launching further work.

## Full CUDA study

On the 24 GB reference GPU, the gate reduced energy distance for all
four training seeds on validation. On test, two seeds improved and two
got worse. Both interval methods included zero on test. Inspect the
[four paired results](../../docs/plans/single-computer-ai-research/plan.md#i4-measurements)
and [fixed test draws](../../docs/plans/single-computer-ai-research/i4-paired.png)
before choosing an architecture. The samples come from models trained on
[KMNIST](ATTRIBUTION.md).

Allow about 9 GiB for one set of products on this configuration, plus
space for staging, data, the environment and any replay. Eight fits
took about 27 minutes of training commands on one RTX 5090 Laptop GPU.
Evaluation, review and verification take additional time.

Use a fresh folder and the same verified archives. Start with the
short CUDA study to check memory and time on your machine. The full
study runs eight fits of 20,000 updates each, with a checkpoint every
1,000 updates except the last. Each attempt keeps its last two saves.
In the [preparation steps](#prepare-local-inputs), keep the GPU visible
and replace the preparation command with the following to allow
[reviewed continuations](#recover-an-interrupted-fit).

```bash
python "$example/prepare.py" "$root" "$base/data" --profile study \
  --effective-updates --fit-seconds 420
```

The example deadline applies to each attempt on the reference host.
Adjust it to your measured speed. Preview and save the matrix. Check
for eight fits at 756,264,468,480,000 estimated dense FLOPs each.
Build one recipe at a time, starting with `recipes/chars-add-s17`.
The other recipe names use the same pattern with `add` or `gate` and
seeds 17, 29, 43 and 59. Keep failed directories. If a fit stops,
review the selected checkpoint before running another command.

When all eight models are ready, plan validation. Expect zero GPU steps
and one benchmark with eight evaluations. Inspect the paired differences
on validation, freeze the predeclared gated candidate, then plan the
final panel. All eight fits should be reused. Skip `direct.py` and
omit `--direct` from verification. For a fresh replay, follow the
[replay instructions](#freeze-the-comparison-and-inspect-failures)
from a clean clone. Connect Python and build the saved definitions
without creating another matrix. Allow space for both copies of the
products.

## Forecast one full fit

For a [checked forecast](../../docs/plans/single-computer-ai-research/plan.md#g23-results),
prepare a separate `study` project with the GPU limits above. The
`cuda-pilot` profile changes the save interval. Before expanding any
matrix, set `run.settings.steps` in `project/recipes/flow.json`
to 2998. Keep `save_every` at 1000. Commit, connect Python and
run the following using the helper in this guide. Replace PILOT
with the training run ID. The target counts images after two warmups.

```bash
character_project plan recipes/flow
character_project build recipes/flow
character_project budget PILOT --hours 8 --units 5119488 --json
```

Review time, sampled GPU memory and free disk. The scheduled output
estimate covers logs and the last two checkpoints at completion.
Allow extra space for the pilot, staging and a third save during
rotation. To check it, restore only `steps` to 19998, commit and
repeat plan and build. Expect reuse of the data. Repeat the budget
command with `--actual FULL` using the new run ID. Preserve the
original code and logging library when resuming older studies.

## Prepare local inputs

Read the [attribution and redistribution terms](ATTRIBUTION.md). The first
command that accesses the network is `fetch.py`. Skip it if you already
have the four original NumPy archives. Preparation checks their SHA-256
digests, copies the archives and attribution into the new Git project,
and pins the interpreter and package versions. Everything after fetching
can run offline.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
studies="$HOME/Documents/Tuldok Research"
mkdir -p "$studies"
base="$(mktemp -d "$studies/character-flow.XXXXXXXX")"
printf 'Study folder  %s\n' "$base"
root="$base/study"
example="$PWD/examples/character-flow"
python "$example/fetch.py" "$base/data"
python "$example/prepare.py" "$root" "$base/data" --profile pilot
git -C "$root" init
git -C "$root" add code project design.json
git -C "$root" commit -m 'Pin character images, attribution and flow design'
function character_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
function character_matrix() { character_project matrix "$root/design.json" "$@"; }
character_project check
character_project connect python "$(python -c 'import sys; print(sys.executable)')"
character_matrix
```

The split shuffles each label deterministically with NumPy seed 4815.
It sets aside 500 validation images per class and keeps the original
10,000 test records separate. Training draws with replacement from
55,000 images. Duplicate pixels anywhere stop preparation of the
dataset. Exact equality cannot exclude near copies or common authors
or books. Record IDs are local to the original train or test archive.

## Compare the fits

Review the design and substitute the printed review ID. The direct
PyTorch comparison trains the additive model at seed 17 outside the
runner with the same code, one thread and an ordinary torch checkpoint.
Review the managed plan before confirming the build. Expect one dataset,
four fits, four evaluations and zero GPU steps.

```bash
character_matrix --save REVIEW_ID
git -C "$root" add project
git -C "$root" diff --cached --stat
git -C "$root" commit -m 'Pair additive and gated conditioning'
python "$example/direct.py" "$root" "$base/direct"
character_project plan benchmarks/chars-validation
character_project build benchmarks/chars-validation
character_matrix --report
character_project status
```

The model predicts velocity along a straight line from noise to a
training image scaled to [-1, 1]. Training uses AdamW, a cosine learning
rate, gradient clipping and an exponential moving average (EMA) after
every update. Both warmup updates count toward the budget. Read
`fit.json` for checkpoint sizes, timed images, measured duration and
training work. The dense count covers forward and backward matrix
multiplications. Its scope excludes the optimizer, EMA, nonlinearities,
I/O and evaluation.

Both arms advance identical Gaussian draws with 32 Euler steps using
their EMA weights. Validation uses draw seed 419 and test uses 821.
Within a panel, each of 64 draws is reused for each class and fit.
Each class uses the first 64 real images from its shuffled split.

- Lower energy distance is better. Clip samples to [0, 1] after rescaling
  and average 2×2 blocks. For each class compute twice the mean cross-set
  RMS pixel distance minus the two within-set mean distances, including
  self pairs. Average across the ten classes. This is a finite-panel
  comparison sensitive to stroke location.
- Inspect within-class spread, velocity prediction MSE and agreement
  with the requested label under nearest-neighbor lookup against 200
  training images per class. Compare against real held-out images and
  Gaussian noise. This classifier is imperfect and shares the pooled
  pixel representation. It cannot establish perceptual quality.
- The pilot learning check requires lower mean energy than noise and
  agreement above 10%. Workflow verification also runs on untrained or
  poor models. Read `learning_check` in the verification JSON separately.
  Two independent training seeds give very limited uncertainty evidence.
  Image draws and label cases share the same fitted model.

## Freeze the comparison and inspect failures

Keep the single predeclared candidate even if it lost on validation.
Save the validation rows and use the new review ID for the test panel.
Only four evaluations should run. Repeating either build should do no work.

```bash
character_project save
git -C "$root" add project/results
git -C "$root" commit -m 'Record validation'
character_matrix --finalist gate
character_matrix --finalist gate --save NEW_REVIEW_ID
git -C "$root" add project
git -C "$root" commit -m 'Test the predeclared pair'
character_project plan benchmarks/chars-final
character_project build benchmarks/chars-final
character_matrix --finalist gate --report
python "$example/verify.py" "$root" --direct "$base/direct/fit" > "$base/check.json"
python "$example/compare.py" "$root" "$base/paired.png"
character_project products --json
```

To [keep the trained outputs](../../docs/research-projects.md#keep-trained-outputs)
with the study, allow space for a second copy of every output, including
private data and checkpoints. Keep the whole `$base` directory. Use a
fresh destination for each later copy.

```bash
character_project products --save-to "$base/outputs"
python -m tuldok_project verify-products "$base/outputs"
```

The verifier checks the number of updates and compares the batch index
digests and learning rates across both arms at every retained step.
The per-fit `schedule_sha256` covers those two fields in update order.
It cannot establish that unlogged noise draws matched. The verifier
also checks split membership against the source, replays every
integration step, checks the saved trajectory points, and recomputes
all seven per-class measurements with a tolerance of 1e-6. Its direct
check requires identical training traces, raw and EMA tensor bytes,
observations, per-class values and PNGs. To test fresh storage, clone
the project into a separate configured installation, connect Python
and build validation then final. Pass `--replay-of /path/to/check.json`
to the verifier to require new runs and compare every fit and panel.
Bitwise checks assume matching hardware, libraries and thread settings.

Find the recipe output directory in the products listing. Each evaluation
saves all 640 endpoints and five states of the first draw per label in
`observations.npz`, a grid of the first eight draws per class in
`samples.png` and the first draw at quarter intervals in `trajectory.png`.
The paired figure uses the first four draws and every third label for
the trajectories. Generate a new row of samples with a chosen label
or omit the label for all ten.

```bash
python "$example/sample.py" /path/to/ema.safetensors "$base/new" --seed 757 --label 8
```

## Can I sample faster with the same weights?

The [CPU pilot](../../docs/plans/single-computer-ai-research/plan.md#i2-results)
found a useful preview setting. Four explicit midpoint steps used eight
model calls and took about 29% of the sampling time of 32 Euler steps.
The increase in mean energy distance was 0.00022. Eight Euler steps
were slightly faster but increased the distance by 0.00164. The images
remain blurry and often look alike across requested labels. These
metrics cannot establish perceptual quality.

![First two fixed draws for each label with Euler 32, Euler 8 and midpoint 4](../../docs/plans/single-computer-ai-research/i2-samplers.png)

For standalone sampling, add `--method midpoint4` or `--method euler8`
to the command above. The default remains `euler32`. Midpoint estimates
the velocity at the start of each quarter, uses it to predict the
halfway position, then advances from the start with the velocity there.

To compare all three methods on a completed character-flow project,
use the same environment and shell functions as above. The following
adds one evaluator and two benchmarks. Start with a clean project
and review the new files before committing. Each plan should reuse
the dataset and every fit. The CPU pilot adds 12 evaluations per panel.

```bash
python "$example/samplers/add.py" "$root"
git -C "$root" add code/solver.py project/benchmarks/sampling-{validation,final}.json
git -C "$root" diff --cached
git -C "$root" commit -m 'Compare three samplers on the same EMA weights'
character_project plan benchmarks/sampling-validation
character_project build benchmarks/sampling-validation
character_project plan benchmarks/sampling-final
character_project build benchmarks/sampling-final
python "$example/samplers/report.py" "$root" --grid "$base/samplers.png" > "$base/samplers.json"
character_project cases sampling-final --metric energy --rank regression \
  --subject chars-add-s17-euler8 --baseline chars-add-s17-euler32
```

The report replays every path and independently checks class scores.
Validation repeats the original draws. The final panel uses seed 2821
and the next 64 test images per class. In `test`, check each fit's
`methods` and `vs_euler32`. Both alternatives must be judged across
all fits. Each method has its own grid, trajectories and timing JSON.
Three timings cover the solver alone after warmup. Starting Python,
loading weights and scoring add to elapsed workflow time. The same
fit appears under three names, so the comparisons measure sensitivity
to the solver on these weights.

## Recover an interrupted fit

For a planned stop, use `character_project cancel RUN_ID --checkpoint`
in another terminal after the managed trainer starts. Wait for the
attempt to end and inspect the verified step. The trainer saves after
a complete measured update. It can advance during the request or finish
first. Resume from the actual saved step, which can fall between
periodic saves. Keep the same trainer revision for continuation.
See [measured stops](../../docs/contracts/project-folder.md#interrupted-training-in-a-matrix).

By default the matrix requires uninterrupted fits. To compare model
quality after the same number of retained updates, pass
`--effective-updates` to `prepare.py`. This sets
`"recovery": "effective-updates"` in `design.json` before the first
preview. Commit that design with the project. The optional
`--fit-seconds` shortens the profile's wall limit for each training
attempt independently, including a continuation. Allow time to restore,
write checkpoints and export weights. The trainer must reach a
checkpoint before an interruption for continuation to be possible.

New copies of this trainer record the measured portion of each attempt
in the checkpoint after warmup. Use the current runner and trainer
together. A checkpoint from an older project can lack this evidence.
The [comparison rules](../../docs/contracts/project-folder.md#interrupted-training-in-a-matrix)
explain how the matrix checks the entire chain. Review `fits` in
`character_matrix --report --json` for the time spent across attempts
and any repeated updates. Equal effective updates can cost different
amounts of GPU time.

For an opted-in study, `verify.py` counts each parent only through
the selected step. It checks that retained steps are consecutive and
that every complete row beyond the checkpoint repeats exactly, including
the batch digest, loss, gradient norm and learning rate. A truncated
last row on an interrupted attempt cannot be checked. Keep every run
directory available for verification.

Inspect the failed run with `character_project run RUN_ID --json`.
Use its checkpoint step and identity in a reviewed continuation.
For example, the pilot saves at step 800. Use the original recipe
name and replace both placeholders before running the commands.

```bash
character_project plan recipes/chars-add-s17 --continue-from RUN_ID 800 IDENTITY --save-review "$base/review.json"
character_project build --review "$base/review.json"
```

A restore checks the data, trainer and model source, settings and
PyTorch version. It restores raw and EMA weights, AdamW, scheduler,
step and random streams. The child trace starts after the selected
step. Keep the parent trace only through that step when reconstructing
the sequence. Uncheckpointed updates are repeated.

In `cuda-pilot`, a restore from step 1,024 times 1,024 more updates.
With `--effective-updates`, the parent's 1,022 measured updates and
two warmups complete the accounting. Under the default policy, keep
recovery experiments in a separate project and use four uninterrupted
fits for the cost comparison. The original
[recovery measurements](../../docs/plans/single-computer-ai-research/i3-recovery.json)
include the repeated work and the time spent verifying and restoring
the checkpoint.
