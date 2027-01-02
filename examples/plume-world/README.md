# Can a learned world model conserve a moving plume?

Predict the next 48 density fields from an initial state and a sequence
of commanded velocities. Both learned rules see the same local inputs.
They differ in how they move material. **Gather** lets each destination
take a weighted average of its neighbors. **Scatter** lets each source
send fractions of its mass to its neighbors. A softmax keeps fractions
nonnegative and summing to one. Only the outgoing rule guarantees that
every source accounts for its mass.

[Open the offline comparison](../../docs/plans/single-computer-ai-research/s1-scene-33.html)
by saving the HTML file and opening it locally. Move the slider through
step 8 and switch between **Turn** and **Continue**. This is scene 33,
the hardest held-out family for all four pilot models, at training seed
17. The two possible futures share the same first eight transitions.

![Scene 33 after the turn, with a synchronized view of the simulator, both forecasts and signed errors](../../docs/plans/single-computer-ai-research/s1-scene-33.png)

In the [CPU pilot](../../docs/plans/single-computer-ai-research/s1-pilot.json),
mean relative error at step 48 was 67.4% for gather and 8.1% for scatter.
A separate numerical baseline with knowledge of the transport equation
achieved 2.8%. This synthetic experiment tests mechanics of controlled
rollouts. It gives little evidence about learning physics from noisy,
partially observed video.

In the [full GPU study](../../docs/plans/single-computer-ai-research/s2-results.json),
scatter improved step-48 error for each of four training seeds. Test
error averaged 4.47% for scatter, 64.12% for gather and 2.76% for the
numerical solver. On twelve new scenes at step 192, scatter's error
rose to 8.64% despite conserving mass. Inspect scene 33 for the largest
held-out scatter error across seeds. These comparisons are conditional
on the simulator and fixed evaluation scenes. A [fresh local replay](../../docs/plans/single-computer-ai-research/plan.md#s2-replay-result)
reproduced every retained training row, model tensor and case score.

## Run the study locally

Use Linux, Bash, a Git commit identity, a trusted checkout and a
[local project database](../../docs/research-projects.md). Use a Python
environment containing the Tuldok requirements, NumPy, SafeTensors
and CPU PyTorch. The pilot used Python 3.12.3, NumPy 2.3.5,
safetensors 0.8.0 and torch 2.14.0+cpu. Allow 3 GiB of scratch space
plus the installation and database. No download or external dataset
is needed. The generator is ordinary [NumPy code](code/simulate.py).

Use the `safetensors[torch]` extra with your chosen PyTorch build.
Preparation checks the training writer without querying a GPU. If
the import fails, install the missing dependency in that interpreter,
then rerun preparation. SafeTensors 0.7.0 needs `packaging` for this
writer. Existing projects keep their original package pins.

| Profile | Hidden width | Unroll | Batch | Updates | Seeds | Device |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| quick | 16 | 2 | 4 | 16 | 17, 29 | CPU FP32 |
| pilot | 48 | 4 | 6 | 1,200 | 17, 29 | CPU FP32 |
| capacity | 128 | 12 | 32 | 128 | 17 for sizing | CUDA BF16 |
| study | 128 | 12 | 32 | 5,000 | 17, 29, 43, 59 | CUDA BF16 |

Quick tests the workflow. Change the profile to pilot before preparation
for a longer CPU experiment. The following commands use the CPU only.
Run them from the Tuldok repository. See [GPU sizing](#gpu-sizing)
for the two CUDA profiles.

```bash
export CUDA_VISIBLE_DEVICES="" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
studies="$HOME/Documents/Tuldok Research"
mkdir -p "$studies"
base="$(mktemp -d "$studies/plume-world.XXXXXXXX")"
printf 'Study folder  %s\n' "$base"
root="$base/study"
example="$PWD/examples/plume-world"
python "$example/prepare.py" "$root" --profile quick
git -C "$root" init
git -C "$root" add code project design.json
git -C "$root" commit -m 'Pin the simulator and transport comparison'
function plume_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
function plume_matrix() { plume_project matrix "$root/design.json" "$@"; }
plume_project check
plume_project connect python "$(python -c 'import sys; print(sys.executable)')"
plume_matrix
```

Inspect the generated settings. Substitute the displayed review ID below.
The direct control executes the first gather fit in PyTorch and evaluates
it on validation without the project runner. Confirm the managed plan
only after checking that it requests one dataset, four fits, four
evaluations and zero GPU steps.

```bash
plume_matrix --save REVIEW_ID
git -C "$root" add project
git -C "$root" diff --cached --stat
git -C "$root" commit -m 'Pair transport rules by seed'
python "$example/direct.py" "$root" "$base/direct"
plume_project plan benchmarks/plume-validation
plume_project build benchmarks/plume-validation
plume_matrix --report
plume_project status
```

Inspect the highest endpoint error for one fit with
`plume_project cases plume-validation --subject plume-gather-s17 --metric endpoint --json`.
The `trace` follows the selected scene for 48 steps. Use `--offset 1`
to inspect the second case. Each field summary shows peak density and
zero-based (row, column) for continue and turn, taking the first maximum
in row order. Scores use the full fields. Endpoint and persistence refer
to the current step. Average and teacher are means through that step,
and mass is the worst drift so far. Response has no value while the
reference futures coincide. The displayed forecast always comes from
the free rollout, even when inspecting a comparison with the teacher.

Keep the scatter candidate regardless of performance. Record validation,
then review the separate test panel with its own review ID. The test
build reuses the simulator output and all four fits.

```bash
plume_project save
git -C "$root" add project/results
git -C "$root" commit -m 'Retain validation results'
plume_matrix --finalist scatter
plume_matrix --finalist scatter --save NEW_REVIEW_ID
git -C "$root" add project
git -C "$root" commit -m 'Freeze the held-out pair'
plume_project plan benchmarks/plume-final
plume_project build benchmarks/plume-final
plume_matrix --finalist scatter --report
python "$example/verify.py" "$root" --direct "$base/direct/fit" > "$base/check.json"
python "$example/compare.py" "$root" "$base/forecasts.html" --seed 17
plume_project products --json
```

To [keep the trained outputs](../../docs/research-projects.md#keep-trained-outputs)
with the study, allow space for a second copy of every output, including
private data and checkpoints. Keep the whole `$base` directory. Use a
fresh destination for each later copy.

```bash
plume_project products --save-to "$base/outputs"
python -m tuldok_project verify-products "$base/outputs"
```

Open the exported file in a local browser. The field and signed error
scales are fixed across the two forecasts, all time steps and both
commands within a scene. The error plot marks the divergence point.
Choose another seed when exporting or add `--scene 33` for a smaller
file. The export includes full floating-point fields and run IDs.
The project also exposes the aligned fields via `fields` and
`field_compare` on each benchmark run. Axis 2 is time, with slice 0
representing step 1. The HTML viewer includes the initial field at 0.

### Find the first conservation failure

In a newly exported pilot comparison, choose **Scene 33** and **Turn**.
Press **First drift over 1%** under Gather. Playback pauses at step 9
for both pilot seeds. This is the first step where the absolute change
in total mass strictly exceeds 1% of the initial mass. The threshold is
a diagnostic choice. It does not determine which model wins the study.

![Pilot at step 9 with both local error peaks marked](../../docs/plans/single-computer-ai-research/s3-turn.png)

At seed 17 the Gather rollout has gained 1.60% mass, yet its largest
local error is a deficit of 0.54456 at (7, 11). The square marks the
largest absolute error at the selected step. Ties use the first cell
in row order, left to right. The velocity is the x and y command at
that cell for the transition into this step. Neither the cell nor its
command alone explains the global imbalance. Scatter stays within the
threshold but still has local errors. A small mass change alone cannot
establish forecast accuracy.

### Account for gains and losses

To inspect what happened to density at each **source** cell, request
an additional CPU pass over the saved forecasts.

```bash
CUDA_VISIBLE_DEVICES="" python "$example/compare.py" "$root" "$base/balance.html" --seed 17 --mass-budget
```

Use the same Scene 33, Turn, step 9 example on the original CPU
pilot. The new **Where did mass change?** maps show how much of a
source cell's density the model used above or below the amount
available. The largest imbalance at (6, 15) was −0.04559 density.
The largest prediction error was at a different location, (7, 11).

![Source balance and destination error at step 9](../../docs/plans/single-computer-ai-research/s7-balance.png)

Over the transition from step 8 to 9, Gather drew 2.42% extra and left
1.66% unused. The net gain of 0.76% added to earlier changes, reaching
1.60% cumulative drift. All percentages use the scene's starting mass.
Scatter can have substantial local prediction error while conserving
the total. The two maps use separate scales for source balance and
destination error. The viewer hides the circle when every source
imbalance is below 0.000001 density.

The optional pass replays one transition at a time with the previous
forecast and that step's velocity field. Each Gather destination mixes
five sources. We sum the weights applied to each source by all five
destinations. A sum of one uses exactly the available density. Scatter
already normalizes the weights at each source. These sums explain the
accounting, but cannot show which features caused the learned weights.
See [the checks and measured overhead](../../docs/plans/single-computer-ai-research/s7-plume-mass.md).

Older exports keep their original controls. Run `compare.py` again
on the saved project to add the new controls without training. To check
a full export against the original prediction arrays with NumPy, set
`BROWSER` to a local Chromium executable and use Node 24.

```bash
python "$example/check_drift.py" "$root" --seed 17 > "$base/expected.json"
node "$example/check_viewer.cjs" "$base/forecasts.html" "$base/checked.png" "$base/expected.json"
```

### Trace the final error back to earlier steps

For a completed pair, add `--error-budget` to replay the transitions
on CPU and show which steps contributed most to the step 48 error.

```bash
CUDA_VISIBLE_DEVICES="" python "$example/compare.py" "$root" "$base/endpoint.html" --seed 17 --error-budget
```

Choose a scene and a command. In **Which steps shaped the final error?**,
use **Largest contribution** to jump to the step with the largest absolute
net contribution. Both charts share a scale. Every bar is in percentage
points of final relative L2 error. A negative bar offsets other errors.
The sum over 48 steps gives the final error, up to display rounding.

- **One step** measures error starting from the simulator's previous field.
- **Routing** measures the change in transport weights when the previous
  forecast replaces that field. Both terms follow the later forecast weights.
- **Residual** accounts for the small difference between stored predictions
  and replaying those weights at higher arithmetic precision.

These values describe the recorded trajectory. Correcting a step could
change subsequent weights. To inspect a different question, add
`--mass-budget` to see where the total amount of material changed.
See the [pilot results and independent calculation](../../docs/plans/single-computer-ai-research/s8-endpoint-error.md).

## GPU sizing

Use a separate directory for each profile. Follow the
[CUDA build check](../byte-decoder/README.md#longer-study) and make
one BF16-capable device visible. Keep the single-thread settings.
Use the CUDA PyTorch interpreter for preparation and as the connected
project interpreter. Use a Tuldok installation with the NVIDIA monitoring
binding for the CLI. On our 24 GB workstation we used these host settings
with the [shared desktop guard](../../docs/contracts/project-folder.md).

```bash
export CUDA_VISIBLE_DEVICES=0 TULDOK_GPU_RESERVE_MIB=8192
export TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
```

Prepare `--profile capacity`, review and save the matrix as above.
The matrix defines all eight recipes. Build just the two below, one
at a time. Review the first run before proceeding to the second.
Skip the direct PyTorch command, which runs outside the launcher.

```bash
plume_project plan recipes/plume-gather-s17
plume_project build recipes/plume-gather-s17
plume_project run RUN_ID --json
plume_project plan recipes/plume-scatter-s17
plume_project build recipes/plume-scatter-s17
plume_project run SECOND_RUN_ID --json
```

Each command allows 30 seconds for training. It includes two warmups
and saves at update 64. Estimate full command seconds as
`seconds + (4998 / 126 - 1) * work_report.window.elapsed_ns / 1e9`.
Check memory and variability as well. Our gates were under 135 seconds
forecast and under 4,096 MiB sampled job peak for each rule. Stop on
monitor refusals, driver errors or desktop trouble. Sampling can miss
short peaks.

For `--profile study`, before committing or expanding the matrix, set
`run.resources.wall_hours` in `project/recipes/transport.json` to your
limit (we used 0.05 hours, replacing the eight-hour default). To count
retained updates across interruptions, use a runner supporting measured
checkpoints and add `"recovery": "effective-updates"` to `design.json`
before review. Keep all attempt directories for verification. Build each
of the eight recipes separately, then the validation panel. Check that
both validation and final plans reuse the fits and require zero GPU
steps. Follow the same selection and verification steps, omitting
`--direct` unless you made a separate direct control.

## Forecast one full fit

For a [checked forecast](../../docs/plans/single-computer-ai-research/plan.md#g23-results),
prepare a separate `study` project with the GPU limits above. The
`capacity` profile changes the save interval. Before expanding any
matrix, set `run.settings.steps` in `project/recipes/transport.json`
to 1498. Keep `save_every` at 500. Commit, connect Python and
run the following using the helper in this guide. Replace PILOT
with the training run ID. The target counts windows after two warmups.

```bash
plume_project plan recipes/transport
plume_project build recipes/transport
plume_project budget PILOT --hours 8 --units 159936 --json
```

Review time, sampled GPU memory and free disk. The scheduled output
estimate covers logs and the last two checkpoints at completion.
Allow extra space for the pilot, staging and a third save during
rotation. To check it, restore only `steps` to 4998, commit and
repeat plan and build. Expect reuse of the data. Repeat the budget
command with `--actual FULL` using the new run ID. Preserve the
original code and logging library when resuming older studies.

## Understand the forecast

The world is a periodic 24×24 grid with four initial density peaks.
A spatially varying compressible velocity field and density-dependent
diffusion move material between a cell and its four cardinal neighbors.
For density ρ, the diffusion fraction per neighbor is
`0.015 + 0.030 ρ / (1 + ρ)`. At each step the outgoing fraction
in a direction adds the positive part of velocity in that direction.
The source keeps the remainder. The commanded velocities are known
during prediction. Future states are withheld.

Each initial field defines a family. The simulator generates two
branches that share the same state through step 8. The second branch
then reverses the applied steering component. A fixed permutation assigns
96 whole families to training, 12 to validation and 12 to test. The
generator refuses repeated family IDs or byte-identical initial fields.
Overlapping windows within a training trajectory are allowed. Branches,
pixels and time steps within a family are correlated observations.

[The neural rule](code/transport.py) uses density, the two local velocity
components and the corresponding components of neighboring velocities.
Two hidden layers produce five logits at every location. The current
prediction becomes the next input. Training backpropagates through all
steps of a sampled window, using mean squared error and AdamW. The two
warmup updates count toward the training budget. FLOPs include dense
forward and backward matrix products, excluding indexing, shifts,
activation functions, optimizer work and evaluation.

- **Endpoint** is relative L2 error at step 48. Divide the L2 norm of
  the difference by the reference norm. Average the two branch errors
  inside a family, then average over families and paired fit seeds.
- **Average** summarizes open-loop error over all 48 steps.
  **Teacher** uses the true preceding state at every step. The gap
  reveals error accumulation.
- **Response** compares the predicted and actual difference between
  the two final states. A model predicting no reaction scores one.
  **Persistence** holds the initial state fixed.
- **Mass** is the largest absolute fractional mass change across the
  two branches and all steps of a family. Verify the worst case over
  the entire panel as well as the mean of family maxima. Check minimum
  density and every horizon in `curves.npz`.

The pilot gate requires the conservative rule to beat persistence and
zero response, with finite nonnegative predictions and peak drift
at most 1e-5. Even short fits may pass this weak threshold. Always
inspect the actual error magnitudes. With only two independent fit
pairs, bootstrap intervals are exploratory and conditional on these
scenes.

## Forecast under new commands

Use the products listing to locate a recipe's `model.safetensors`.
The stress check supplies twelve new scenes and 192 commands apiece.
It compares against untrained rules, persistence and a simple numerical
solver that knows the upwind law but assumes constant diffusion 0.030.
This is an additional analysis after the primary test.

```bash
python "$example/stress.py" "$root" --example "$base/new.npz" > "$base/stress.json"
python "$example/forecast.py" /path/to/model.safetensors "$base/new.npz" "$base/prediction.npy"
```

For your own command sequence, supply a NumPy archive with only
`initial` of shape (24, 24) and `commands` of shape (T, 24, 24, 2).
Axis order is time, row, column, then horizontal and vertical velocity
in cells per step. Use 1–512 steps, absolute components at most 0.341
and nonnegative initial density. The output contains steps 1 through T.

## Inspect an interrupted gather continuation

If both the original gather fit and its continuation stopped early,
you can compare forecasts before deciding whether to spend more GPU
time. Use the original trusted project, local profile and PyTorch build.
The command reads the trainer's own serialized state. Never use it with
untrusted files. Keep both runs, their chain of retained checkpoints
and the original simulator output. Choose a child run with a confirmed
restoration and at least one later checkpoint.

```bash
CUDA_VISIBLE_DEVICES="" python "$example/diagnose.py" "$root" CHILD_RUN_ID "$base/diagnosis"
```

Use a new destination outside the project. This loads verified weights
on CPU and regenerates the validation cases. It checks the original
dataset digest without scoring the test panel. It cannot continue the
fit, change selection or publish a completed model.

Pass `--mass-budget` to the same command to show both checkpoints'
source balances. Add `--error-budget` to compare contributions to final
error on the same validation scenes. Both options can be combined.
The trainer source and PyTorch version are part of
checkpoint compatibility. If these changed, use the original trusted
version of the example and its runtime. The [S7 instructions](../../docs/plans/single-computer-ai-research/s7-plume-mass.md)
describe using the newer diagnostic with the earlier trainer.

### Test whether prediction errors change subsequent routing

Add `--feedback` to the diagnosis command for an intervention on
the routing network. In a normal forecast it sees the model's own
density. During guidance it sees the previous simulator density.
The five weights it computes still move the model's predicted density.
This requires extra validation observations unavailable at inference.

The terminal compares the selected restore point and the last retained
checkpoint. Read both error columns before interpreting the difference.
In [the retained example](../../docs/plans/single-computer-ai-research/s9-plume-routing.md)
guidance narrowed the gap because it hurt the earlier checkpoint more.

| Guidance | Steps that use the previous simulator field for routing |
| --- | --- |
| free | None |
| prefix | 1–8, before the commands diverge |
| suffix | 9–48, after the fork |
| full | 1–48 |

`routing.json` includes checkpoint identities and step 48 errors for
each family in Continue, Turn order. Values are fractions. Multiply
differences by 100 for percentage points. A positive `feedback_effect`
means the gap between late and early errors was larger under free
routing than under full guidance. Each `without_family` recomputes
that effect with both commands for that scene removed. Ordinary
forecast scores and the viewer stay unchanged.

### Compare equal periods of feedback

Use `--feedback-windows` to include the four comparisons above and
guide one eight-step window at a time. Each starts from the ordinary
forecast. Once guidance stops, the model uses its own predictions
again. Read each row as the final error at step 48, even if the
intervention ended earlier. The first window repeats the prefix.

To check whether feedback matters especially when commands diverge,
look at `fork_contrast` in `routing.json`. Subtract the late minus
early gap under guidance at steps 9–16 from the gap under guidance
at steps 1–8. A positive value means the later checkpoint caught up
more with guidance just after the fork. Check the absolute errors
too. A narrower gap can mean the earlier model got worse. The
`stable` flag requires both command means and every omission of one
family to have the same strict sign. It does not test significance.
See the [worked example](../../docs/plans/single-computer-ai-research/s10-plume-windows.md).

### Inspect the checkpoint comparison

Open `comparison.html` to compare the selected restore point with the
last verified save in the child. The first scene has the largest signed
increase in endpoint error, averaged over both commands. Expand **All
validation checkpoints** to see the retained trajectory. Inspect
`scores.json` for each family, training commit, run ID and save identity.

The mass adjustment tests how much error remains after scaling only
the final density field. The error bound tests a separate question.
A gather update averages five neighboring densities and cannot produce
a value beyond their range. The [interrupted study](../../docs/plans/single-computer-ai-research/m11-plume-recovery.md)
explains the calculation and what it can establish.

## Interrupt and reproduce

For a planned stop, use `plume_project cancel RUN_ID --checkpoint`
in another terminal after the managed trainer starts. Wait for the
attempt to end and inspect the verified step. The trainer saves after
a complete measured update. It can advance during the request or finish
first. Resume from the actual saved step, which can fall between
periodic saves. Keep the same trainer revision for continuation.
See [measured stops](../../docs/contracts/project-folder.md#interrupted-training-in-a-matrix).

The quick checkpoint is at step 8 and the pilot checkpoint at 600.
Inspect the failed run and replace the recipe, run ID, step and checkpoint
identity with those of your attempt. Review the continuation before
building. The trainer restores optimizer, scheduler, model, RNG streams
and step. Child metrics begin immediately after the chosen checkpoint.
Discard the parent's later rows when joining traces.

```bash
plume_project run RUN_ID --json
plume_project plan recipes/plume-gather-s17 --continue-from RUN_ID 600 IDENTITY --save-review "$base/review.json"
plume_project build --review "$base/review.json"
```

If the first attempt logged more updates after saving the checkpoint,
you can check those updates as soon as the continuation stops. Supply
the child run ID. Keep both attempts in the local run store.

```bash
python "$example/verify.py" "$root" --overlap CHILD_RUN_ID
```

The verifier follows the recorded restoration and compares complete
trace lines byte for byte, including batch hashes, losses, gradient
norms and learning rates. It reports the common range and the child's
actual state. A partial last line contributes no evidence. A mismatch
or zero complete shared updates fails the check. A matching prefix
does not establish that the remaining updates, weights or predictions
match. See the [interrupted GPU study](../../docs/plans/single-computer-ai-research/s6-plume-retention.md)
for a failed continuation with matching repeated updates.

For a clean replay, clone the study in a fresh installation with separate
database, settings and product storage. Connect Python, then build
validation and final in that order. Run `verify.py` with the new root
and `--replay-of /path/to/check.json`. It checks fresh run identities,
exact traces, weights, forecasts, spatial fields and scores. Exact
agreement assumes matching libraries, CPU and thread settings. The
verifier also checks simulator trajectories against a second calculation,
recomputes every horizon and reads the worst case through Tuldok's field
API. All numerical checks use absolute tolerance 1e-6 or stricter.

## Reuse validation fields when recovering a transfer

If exactly one validation output is missing but the original validation
dataset survives, [reference_basis.py](reference_basis.py) can prepare
the 24 ground-truth fields locally. It checks the inventory and
recorded dataset before reading the trajectories. It skips frame zero
and places time on the last axis, just like the evaluator. The helper
creates no forecasts, scores or run records.

Use the CPU example environment and trusted stable local copies.
Set the paths and digest as in the [transfer guide](../../docs/contracts/project-folder.md#reuse-unchanged-bytes-from-a-damaged-copy).
From the Tuldok checkout with rsync supporting zstd, run

```bash
set -eu
work=$(mktemp -d "$scratch/plume.XXXXXXXX")
PYTHONPATH=. python examples/plume-world/reference_basis.py \
  "$damaged" "$work/fields" --expect-inventory "$SHA256"
rsync --recursive --times --checksum --no-whole-file --stats \
  --compress --compress-choice=zstd --copy-dest="$damaged" \
  --copy-dest="$work/fields" -- "$intact/" "$work/staged/"
tu verify-products "$work/staged" --diagnose --expect-inventory "$SHA256"
```

Use only the verified staged copy. The fields directory is a hint
for rsync. If its bytes differ, rsync can still obtain the originals.
This saves transfer bytes on the measured validation study but requires
reading the dataset and writing temporary files. On fast local storage
the extra work can cost more time than it saves.
