# Does a plume JEPA use the commands?

Two futures share the same density field through step 8. One flow
continues and the other turns. Can a model trained to predict *features*
learn to tell those futures apart?

[What does the teacher see?](../../docs/research/jepa-teacher.md)
compares two changes to the teacher's view of the future field.
[Train either cohort or run a pilot](../../docs/plans/single-computer-ai-research/w60-teacher-neighborhood.md#reproduce-the-study).

[Where does a mismatched starting teacher hurt?](../../docs/research/jepa-command-access.md)
uses the same frozen models with commands erased, pooled or kept
separate. [Repeat the probe analysis](../../docs/plans/single-computer-ai-research/w68-command-access.md#reproduce).

[When does steering start to help?](../../docs/research/jepa-command-timeline.md)
follows eight fixed observations per fit. [Run the timeline or its
pilot](../../docs/plans/single-computer-ai-research/w69-command-timeline.md#reproduction).

[Pattern or strength?](../../docs/research/jepa-pattern.md) tests the
ranking reversal on new families, including a separate calibration
split and a physical check on impossible negative front strengths.
[Which calibration change flips the winner?](../../docs/research/jepa-curves.md)
exchanges individual parts of a fitted rule on those frozen forecasts.

For a separate experiment with fresh scenes and twelve matched
training pairs, [replicate the readout comparison](REPLICATION.md).
Its full project includes both direct density training and JEPA.
See [why a discarded training head changed the comparison](../../docs/research/jepa-initial-head.md)
and how the early ranking differed from the final one.

![Step 16 forecasts on the turn in scene 10, training seed 17](../../docs/plans/single-computer-ai-research/s4-jepa.png)

This is a small action-conditioned joint embedding predictive architecture
(JEPA). The design draws on [I-JEPA](https://arxiv.org/abs/2301.08243)
and [V-JEPA](https://arxiv.org/abs/2404.08471). We use periodic
convolutions on simulated density fields. The entire future frame is
hidden from the predictor. The [simulator](../plume-world/code/simulate.py)
keeps both branches and all windows from each scene in the same split.

- The online encoder sees one frame. Its predictor gets either the next
  eight velocity fields or zeros. The blind arm has the same parameters.
- The target encoder sees the frame eight steps later. It starts as a copy
  of the online encoder and moves 1% toward it after each optimizer update.
  Gradients stop at the target. The loss is smooth L1 on normalized features.
- Once training ends, freeze the network. Fit a pixelwise ridge readout
  of density from target features at step 8 on the 96 training scenes.
  The readout lets us score predicted features in physical units.
- Each of 12 test scenes contributes its mean relative L2 error over two
  futures. Compare the arms using paired training seeds. Keep validation
  and test separate. The action arm advances regardless of validation.

## What happened?

| Mean step 16 error | Validation | Test |
| --- | ---: | ---: |
| Hold frame 8 fixed | 44.40% | 41.37% |
| Blind JEPA | 46.50% | 45.30% |
| Action JEPA | 32.14% | 29.67% |
| Action JEPA with the other future's commands | 61.75% | 59.37% |

Giving the model the correct commands reduced test error by 15.64
percentage points versus blind JEPA. The paired 95% t interval for
the reduction was 12.88 to 18.39 points on these fixed scenes.
It assumes independent, normally distributed seed differences.
Four seeds give little information about that assumption.

Swap the commands in the viewer. The blind forecast stays fixed.
The action forecast follows the wrong branch. Its mean error in the
*difference* between futures was still 65.88% with the correct commands.
Try scene 29, seed 59, **Turn** for the one regression against the blind
arm. Scene 32, seed 29, **Turn** has the largest action error at 60.56%.
These results concern known commands in one simulator. They leave
long rollouts, real video and comparisons with pixel training open.
[See the scores and interval](../../docs/plans/single-computer-ai-research/s4-jepa.json).

## Run locally

Use the [project setup](../../docs/research-projects.md), a local
PostgreSQL database and CPU PyTorch with NumPy and SafeTensors.
From the Tuldok repository root in Bash, run the following. Add
`--quick` to the preparation command for a two-seed, eight-update
workflow check. The study uses four seeds and 512 updates per fit.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=""
base=$(mktemp -d)
root="$base/study"
python examples/plume-jepa/prepare.py "$root"
git -C "$root" init
git -C "$root" add code project design.json
git -C "$root" commit -m 'Pin the JEPA comparison'
function jepa_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
function jepa_matrix() { jepa_project matrix "$root/design.json" "$@"; }
jepa_project connect python "$(python -c 'import sys; print(sys.executable)')"
jepa_matrix
```

Review the paired settings. Substitute the displayed review ID.
Expect one dataset, eight fits and eight validation evaluations
on CPU for the full study.

```bash
jepa_matrix --save REVIEW_ID
git -C "$root" add project
git -C "$root" commit -m 'Pair the validation fits'
jepa_project plan benchmarks/forecast-validation
jepa_project build benchmarks/forecast-validation
jepa_matrix --report
jepa_project save
git -C "$root" add project
git -C "$root" commit -m 'Retain validation results'
jepa_matrix --finalist action
```

Run `jepa_project cases forecast-validation --subject forecast-action-s17 --metric endpoint --json`
to inspect the highest-error scene for that fit. The `trace` shows
the reference and decoded peak density and zero-based (row, column)
on each branch. Ties use the first maximum in row order. This model
predicts step 16 from step 8 in one pass. There are no intermediate
forecasts. All metrics use full fields. Swapping the branches is a
scoring check, and the display retains the original branch order.

Use the new review ID. The final plan should reuse every fit.

```bash
jepa_matrix --finalist action --save FINAL_REVIEW_ID
git -C "$root" add project
git -C "$root" commit -m 'Freeze the test comparison'
jepa_project plan benchmarks/forecast-final
jepa_project build benchmarks/forecast-final
jepa_matrix --finalist action --report
jepa_project save
git -C "$root" add project
git -C "$root" commit -m 'Retain test results'
jepa_project products --save-to "$base/outputs"
python examples/plume-jepa/verify.py "$base/outputs" --viewer "$base/forecasts.html"
echo "$base/forecasts.html"
```

Open that file offline. The verifier checks both command orders, reads
the saved weights, recomputes case errors and checks the paired window
streams. After repeating in a fresh project, use `--replay SECOND_OUTPUTS`
to require distinct run IDs, identical fit records, weights and scores.

## Reading plume fronts from frozen features

[Compare scalar, clipped, signed-gradient and density readouts](COMPONENTS.md)
on fresh scenes. This follow-up reuses the paired models from the plume
readout replication and schedules no backbone training.

[Separate training scenes from paired seeds](../../docs/research/jepa-training-scenes.md)
to see why the six pairs and twelve pairs responded differently to a
change in the teacher, including the influence of seed 97.

[Separate the starting encoder and predictor](../../docs/research/jepa-initial-parts.md)
to see why two changes of similar size affected different teachers.
[Run the intervention](../../docs/plans/single-computer-ai-research/w64-initial-parts.md#reproduction).

[Exchange frozen components within each training seed](../../docs/research/jepa-exchange.md)
to test how the predictor and density readout work together.

[Separate the first backbone update from the training head](../../docs/research/jepa-first-update.md)
to see when the direct comparator changes the apparent JEPA ranking.

[Exchange spatial components in saved forecasts](../../docs/research/jepa-spatial-bands.md)
to see how broad structure, fine detail and the spatial mean affect
the ranking on the same plumes. The analysis reuses both readout studies.

[Which plumes change the answer?](../../docs/research/jepa-panel-exchange.md)
crosses the frozen teacher models with both calibration and test panels.

[Why did seed 97 favor the full teacher?](../../docs/research/jepa-seed-97.md)
separates the initial weights from the sampled training windows in
the six-pair study. [Build the grid or run its pilot](../../docs/plans/single-computer-ai-research/w63-seed-97.md).

[Does the advantage follow the student or the teacher?](../../docs/research/jepa-teacher-start.md)
crosses intact students with six starting teachers. The first-batch
check removes motion and prediction separately.
[Run the study and replay](../../docs/plans/single-computer-ai-research/w66-teacher-start.md#reproduction).

## Does orientation change the readout ranking?

[Rotate and reflect the plumes and velocities together](../../docs/research/jepa-orientation.md)
to test a frozen model on physically equivalent inputs. The
[reproduction guide](../../docs/plans/single-computer-ai-research/w71-orientation.md#reproduce)
includes the independent check and axis order.

## Replay the preparation of a committed input

Use the analysis project's directory containing `tuldok.json`, its
full commit in the research Map and both original saved exports.
Supply the separately recorded digests of their `products.json`
files. From the repository root, run the following with the CPU
study environment. The preview executes trusted Python and makes
temporary copies of the requested runs.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python examples/plume-jepa/replay_inputs.py "$LIBRARY" "$PROJECT" "$REVISION" subsets \
  --six "$SIX" "$SIX_SHA256" --twelve "$TWELVE" "$TWELVE_SHA256" --check
```

For a spatial study, select its own project and revision and use
`bands` in place of `subsets`. Omit `--check` to repeat and save
the verified preparation. Search for **Replayed inputs** in Map.

The subset preparation packs the paired differences into one file.
The spatial preparation recomputes predictions from frozen weights
and checks them against recorded fields. Each output has to match
its committed bytes. See the [Python contract](../../docs/contracts/script-v1.md#reproduce-a-prepared-analysis-input)
for what a successful replay establishes.
