# A CPU pilot for a training budget

Use this example to ask how long ten times as much training might take.
The script trains one small causal attention layer on synthetic sequences
using one CPU thread. Each step predicts the next token. Five warmup
updates precede the measured window. The saved weights include those
updates. There is no download or GPU use.

To compare early stopping with training both candidates to completion,
see [Inspect a learning-rate sweep](#inspect-a-learning-rate-sweep).

Use a [configured local Tuldok project profile](../../docs/research-projects.md)
with a database. Start at the Tuldok checkout. Set `CPU` to the absolute
path of a trusted Python interpreter with CPU PyTorch installed. Here
`tu` runs `python -m tuldok_project` in the Tuldok environment. Use a
fresh working directory and copy just the script.

```bash
export TULDOK_ROOT="$PWD"
export PYTHONPATH="$TULDOK_ROOT${PYTHONPATH:+:$PYTHONPATH}"
mkdir -p ../decoder-pilot
cp examples/work-budget/fit.py ../decoder-pilot/
cd ../decoder-pilot
tu trial --cpu "$CPU" --use torch --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project reference -- python fit.py '{output}' --steps 160 --batch 8 --context 96 --precision fp32
```

Review the command and confirm. The reference measures 122,880 tokens.
Look for **Outside training** on the budget and run details. The timer
separates PyTorch imports, model and optimizer setup, five warmup updates
and the final save. Unassigned time includes everything else outside the
measured window. When a short pilot misses its forecast, compare these
durations with the observed run before changing the input pipeline.
The [timer contract](../../docs/contracts/project-folder.md#measured-training-budgets)
describes the optional measurements.

Set `PILOT` to the returned run ID. Save the projection before training
the longer run. Keep this local record outside the code directory.
Compare the requested eight hours with the trial's 60-second cutoff.
The JSON gives the projected token count at that cutoff in
`runs[0].pilot_limits.wall_units`. If `target_fits_wall` is false,
reduce the number of steps or review the longer trial's `--seconds`
before running it. Forecasts leave the limit unchanged.

```bash
tu run project "$PILOT"
tu budget project "$PILOT" --hours 8 --units 1228800 --json > ../decoder-forecast.json
tu trial --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project longer -- python fit.py '{output}' --steps 1600 --batch 8 --context 96 --precision fp32
```

Set `LONGER` to the second run ID. Inspect the signed time error and
compare the JSON with the saved prediction.

```bash
tu budget project "$PILOT" --units 1228800 --actual "$LONGER"
```

The percentage uses the observed time as its denominator. A negative
number means the job took longer than predicted. Read **Measured window**
for the error in the timed updates, including data waits and any scheduled
work. Read **Outside window** for the error in the rest of the command,
including startup, warmup and final output. For instance, a window error
of −5 s and an outside error of +3 s give an overall underestimate of
2 s. Extending the window may help when update rates vary. Check startup
and saving separately when most of the error is outside it.

The fixed output scenario is appropriate here because each run retains
only one set of weights. The linear scenario shows what the same rate
of output growth per token would imply. Neither includes temporary files.

For a counted trainer such as the byte decoder, you can also
[compare checkpoint intervals](../../docs/contracts/project-folder.md#compare-checkpoint-intervals-before-training).
The simple pilot here has no measured checkpoint and cannot estimate
the cost of a save.

For scripts that replace checkpoints, set `keep_last` and record total
retained bytes in the [phase schedule](../../docs/contracts/project-folder.md#checkpoints-that-rotate-or-skip-the-last-update).
Check **Rotation reserve** before extending a pilot. One more state may
need to fit while the previous one is still recoverable. Compare the
estimate with the run limit and leave room for logs and larger saves.

## Compare configurations

Repeat the trial under a new name for each row, using the flags below
after `'{output}'`. Keep the measured count at 122,880 tokens.

| Trial | Arguments |
| --- | --- |
| `wide` | `--steps 80 --batch 16 --context 96 --precision fp32` |
| `short` | `--steps 320 --batch 8 --context 48 --precision fp32` |
| `mixed` | `--steps 160 --batch 8 --context 96 --precision amp-bf16` |

Use the returned IDs in `tu budget project "$PILOT" "$WIDE" "$SHORT" "$MIXED" --hours 1 --units 1228800`.
The mixed trial requests CPU BF16 autocasting. Performance depends on
hardware and operator support. Equal token counts can involve different
compute, numbers of updates and input sequences. Use this comparison for
capacity planning. Run separate quality studies with matched conditions.

## Compare the pilots in Train

Open the project in the workspace. Under **Train**, select the successful
`reference` run and expand **Compare training budgets**. Pick **Time for a
work target**, enter 1 hour and 1228800 tokens, then use **Add pilot**
for each of `wide`, `short` and `mixed`. Choose **Update estimate**.
The cards show how much work the measured rates allow, how long the
token target would take, and two output storage scenarios.

Save the forecast with **Download forecast JSON**. For a separate
duration check, choose **Check against a run**, select `longer` and
update the estimate. By default the comparison uses only `reference`
and `longer`. If data or thread limits changed, inspect the differences
in a regular pilot comparison before repeating the check.

## Check how much the timing varies

Repeat the reference command twice with fresh names. Keep the script,
environment and training settings fixed.

```bash
tu trial --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project repeat-a -- python fit.py '{output}' --steps 160 --batch 8 --context 96 --precision fp32
tu trial --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project repeat-b -- python fit.py '{output}' --steps 160 --batch 8 --context 96 --precision fp32
```

Set `REPEAT_A` and `REPEAT_B` to those IDs. In Train, choose a work
target, check **Use the median of 3 to 16 matching pilots** and add
these two runs to `reference`. The equivalent commands are

```bash
tu budget project "$PILOT" "$REPEAT_A" "$REPEAT_B" --repeats --hours 1 --units 1228800
tu budget project "$PILOT" "$REPEAT_A" "$REPEAT_B" --repeats --hours 1 --actual "$LONGER"
```

The second command checks a run you already observed. To test a new
forecast, save the first command's JSON before starting a fresh longer
run and use its ID as the observation. Keep that run out of the pilots.
The range shows how far the estimates varied. In our
[five-pilot CPU check](../../docs/plans/single-computer-ai-research/g8-repeat.json)
the median underestimated the new run by 40.4%. Try longer measurement
windows if the spread would change your decision.

## Test whether longer pilots pay off

Use the Tuldok checkout and a disposable project profile. For this
driver, `CPU` must be a trusted Python with both Tuldok's requirements
and CPU-only PyTorch installed. The command runs 28 local trials and
automatically approves each of the fixed CPU commands in
[`calibrate.py`](calibrate.py). Inspect the script before using `--run`.
Each command has a 60-second limit. Use a new output directory each time.

```bash
PYTHONPATH="$PWD" "$CPU" examples/work-budget/calibrate.py ../decoder-calibration --run
```

Four rounds alternate the starting order of 160-step and 640-step pilots.
Each round saves `forecast-N.json` before starting a fresh 1,600-step
command. The first short pilot and the two three-pilot medians predict
the same observation. `checked-N.json` contains the individual runs,
predictions, and errors. `calibration.json` combines the four rounds.
If a trial fails, keep the earlier records and diagnose it before
starting a new study.

Compare median and worst absolute errors with total pilot seconds for
each strategy. The two short strategies share observations, so adding
their costs would double-count the first pilot. `trial_ns` includes
Tuldok's setup and recording overhead. `host_stall_us` is the change in
Linux CPU pressure during the whole trial, or null when unavailable.
This host-wide measure can include unrelated jobs. The experiment uses
synthetic inputs and short CPU commands. Its thresholds and results
apply only to this workload.

## Match training compute

For a short time budget, check [matched capacity](../../docs/contracts/project-folder.md#match-estimated-training-flops)
before launching the full comparison. The [scheduled pilot exercise](../../docs/plans/single-computer-ai-research/g48-matched-flops.md)
shows how to identify a shortfall and verify a smaller plan. The
example below uses its original FLOP ceiling.

From the Tuldok checkout with the local database profile active,
use the Tuldok Python environment for the driver. Point `CPU` at
the trusted CPU PyTorch interpreter. Choose a new study directory.

```bash
PYTHONPATH="$PWD" python examples/work-budget/match.py ../matched-decoder --cpu "$CPU"
```

Review each command before approving it. The driver runs three pilots
with `--count-flops`, saves `plan.json` in the new study directory,
then uses `v1.vary` to change only each command's measured step count.
It verifies three new runs and saves `verified.json`. Every job has
a 60-second limit. The directory `decoder` contains the trainer and
project files. The six local runs retain their own weights.

The pilots each measure 122,880 tokens. With a ceiling of 60 billion
training FLOPs, the largest exactly shared total is **57,755,566,080**
per run. These are the expected update counts.

| Batch | Context | Estimated FLOPs per update | Pilot timed steps | Matched timed steps | Matched steps including warmup |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 96 | 188,743,680 | 160 | 301 | 306 |
| 16 | 96 | 377,487,360 | 80 | 148 | 153 |
| 8 | 48 | 80,216,064 | 320 | 715 | 720 |

The `dense-matmul-v1` estimate counts two operations per multiply and
accumulate and charges three matrix products for each forward product
and its two gradients. Each update costs
`6 × batch × context × 64 × (192 + 256 + 2 × context)`.
The terms cover query, key and value projection, the vocabulary head
and two full attention matrices. This charges the entire square even
for causal attention. It excludes embedding lookups, bias, normalization,
softmax, loss, optimizer, recomputation and other kernel work. Different
devices can execute different amounts of arithmetic. The fixed seed
does not make the batches or training trajectories identical.

To inspect the plan and check it again, enter the new `decoder`
directory. Use the three pilot run IDs for `A B C` and the three
corresponding observed IDs for `X Y Z`.

```bash
tu budget project A B C --flops 60000000000
tu budget project A B C --flops 60000000000 --verify X Y Z
```

The [accounting contract](../../docs/contracts/project-folder.md#match-estimated-training-flops)
explains how to declare a different arithmetic model. Compare quality
separately on held-out cases across multiple fits.

## Budget validation and retained snapshots

With the CPU environment above, try a pilot ending between saves.
The script evaluates a fixed synthetic probe every 40 measured updates
and retains a fresh copy of the weights every 100. These are weight
snapshots for inspection. Continuing training also needs the optimizer,
RNG and other [trainer state](../continuation/README.md).

```bash
tu trial --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project periodic -- python fit.py '{output}' --steps 175 --batch 8 --context 96 --precision fp32 --scheduled
```

Set `PERIODIC` to the run ID. Check for four validation passes and
one snapshot. Save a forecast for 850 measured steps.

```bash
tu run project "$PERIODIC"
tu budget project "$PERIODIC" --units 652800 --json > ../scheduled-forecast.json
```

Before starting the extended trial, check `runs[0].schedule.capacity`
in the saved forecast. Compare its timed steps with 850. If the pilot
disk limit is binding, check how often you save and how many states you
keep. Replacing a checkpoint can briefly require room for both copies.
Allow extra space for temporary files and check the drive before launch.

```bash
tu trial --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project extended -- python fit.py '{output}' --steps 850 --batch 8 --context 96 --precision fp32 --scheduled
```

Set `EXTENDED` to the new ID and run
`tu budget project "$PERIODIC" --units 652800 --actual "$EXTENDED"`.
Expect 21 validation passes, eight snapshots and one final weights
file. Check the scheduled output error alongside the fixed and
linear scenarios. The validation batches overlap the synthetic training
distribution. They measure cost and cannot establish generalization.
See the [schedule rules](../../docs/contracts/project-folder.md#periodic-validation-and-snapshots)
before applying the estimates to your own trainer.

## Inspect storage at four phases

After connecting the CPU environment above, run the same pilot with
one profiled warmup update.

```bash
tu trial --env "PYTHONPATH=$TULDOK_ROOT" --seconds 60 --output weights=weights.pt project profile -- python fit.py '{output}' --steps 160 --batch 8 --context 96 --precision fp32 --memory
```

Set `PROFILE` to its ID and read `tu run project "$PROFILE"`.
The attention snapshot includes the embedding, query, key, value
and attention result. Three views share the query, key and value
projection. At loss computation the flattened labels are supplied
as temporary storage. The backward snapshot includes gradients.
At the update, AdamW has two moment tensors and one step counter
for each parameter tensor. The four snapshots describe different
instants. Adding them together would double count storage.

Use `tu budget project "$PILOT" "$PROFILE"` to inspect both pilots.
Collection ends before timing begins. It still contributes to the
fixed time outside the measured window. To measure its cost separately,
from the Tuldok checkout with the same `PYTHONPATH`, run
`"$CPU" examples/work-budget/overhead.py`. This compares 100 paired
updates with and without four snapshots, alternating order. The JSON
includes the raw timings. It excludes file publication and refuses
different losses, parameters, gradients or optimizer tensor state.

## Check replay

In the new working directory, initialize a Git repository and commit the
reviewed `fit.py` and `project` files. Rebuild both scratch results from
that commit and compare the files.

```bash
tu build --recover --env "PYTHONPATH=$TULDOK_ROOT" project steps/reference steps/longer
tu check-trials project "$PILOT" --control "$LONGER"
```

The measurement stays in private run history. Different timing records
can accompany identical model weights. See the
[forecast assumptions](../../docs/contracts/project-folder.md#measured-training-budgets).

## Inspect a learning-rate sweep

Start at the checkout root in a Bash shell. Use a fresh directory and a
trusted Python with Tuldok's requirements and CPU-only PyTorch installed.
The checked run used Python 3.12 and torch 2.14.0+cpu. Set `CPU` to the
absolute interpreter path. Configure a local database as above.

The trainer reuses the attention layer from `fit.py`. Each random symbol
predicts a partner token. Each rate starts from the same initialization
and sees the same 240 batches of 16 sequences, with 64 prediction targets
per sequence. Every 20 updates, validation measures next-token loss on
64 fixed sequences checked for exact overlap with training. The panel
is used for selection. It cannot establish performance on unseen data.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=""
STUDY="$(mktemp -d)/search"
PROJECT="$STUDY/project"
"$CPU" examples/work-budget/halving.py prepare "$STUDY"
git -C "$STUDY" init -q
git -C "$STUDY" add code project
git -C "$STUDY" commit -m "Compare two learning rates"
"$CPU" -m tuldok_project check "$PROJECT"
"$CPU" -m tuldok_project connect "$PROJECT" cpu "$CPU"
```

Review and confirm each build in the terminal. The control trains
both rates to completion. The fresh search can stop the second fit.
The third search starts with one fit. Save its history before extending it.

```bash
"$CPU" -m tuldok_project build "$PROJECT" sweeps/control
"$CPU" -m tuldok_project build "$PROJECT" sweeps/fresh
"$CPU" -m tuldok_project build "$PROJECT" sweeps/extend
"$CPU" -m tuldok_project sweep "$PROJECT" extend --json > "$STUDY/first.json"
```

In `$PROJECT/sweeps/extend.json`, change only `budget.trials` from 1
to 2. Commit that one file. The saved report stays outside the code
and project folders.

```bash
git -C "$STUDY" commit -m "Extend the search" -- project/sweeps/extend.json
"$CPU" -m tuldok_project build "$PROJECT" sweeps/extend
"$CPU" -m tuldok_project sweep "$PROJECT" extend
"$CPU" examples/work-budget/halving.py verify "$STUDY" > "$STUDY/results.json"
```

Expect the extended search to reuse the first fit and launch only
the second. The first target at step 10 has no validation score.
Look for the comparison at step 20 and the last logged step of the
pruned trial. The gap includes log polling and process shutdown.
The final logged step can trail the last update actually executed.

Verification compares the recorded first fit, every logged training and
validation loss against the corresponding control prefix, and every
halving decision against the expected schedule. It expects the faster
learner at 0.002 to win and the second fit to stop before 240 updates.
Check the exit status even when JSON was written. Short jobs can finish
before cancellation. Compare the control's new steps with the fresh
search or with the **sum** of the first and extended searches. Elapsed
seconds include process startup and shutdown. Repeat on your machine
before using timings for planning.
