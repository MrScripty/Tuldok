# F33 · Does feedback preserve the steering forecast advantage after a push?

## Before scoring

[Steering fork](f32-steering-fork.md) found a lower cost on all
24 controllers when forecasting both complete trajectories rather
than their first four commands. It used exact dynamics throughout.
Branch from the retained 2a5283f2 and reuse those same frozen fits
(401–424). No new training, tuning or final test access. Use four
fresh validation panels 722001–722004 with 512 starts each and
Steering fork's speed multiplier of 1.5.

First fix each controller's choice between taking and declining
the one extra coast offer. Use the clean predictions for both
forecast lengths. Immediately after the offer's transition and cost
add a one-time velocity change of plus or minus 0.0225, half a
thrust increment. Neither forecast sees the sign. Apply both signs
to every offered start. The push has no effect without an offer or
after the last command. Compare two ways to finish each branch.

* Open loop executes the remaining planned commands.
* Feedback queries the original frozen policy on the displaced
  state from the next tick. Keep the single late veto if the
  forecast declined the offer. Taking the offer spends the veto.
  Never make a second offer.

For a fixed sequence the state change is linear in the push and
the state cost is quadratic. Equal and opposite pushes cancel
the linear term. The quadratic penalty is the same on both
paths from the same offer. Require the mean of the two open-loop
changes in cost advantage to agree with zero within 0.000003 per
trip. Check that single signs can still cause losses. Feedback can
change the sequence and break cancellation. Report how often the
two forecasts disagree, how many of those decisions help or hurt
on mean and individual outcomes, and how many changed commands
precede a loss. Compare the largest mean loss with both recorded
trajectories. Check a no-push feedback replay and reflection.

Use four-command cost minus complete cost. Average signs first,
then starts within controller and controllers equally. Do not
count signs, reflections or repeated controllers as fresh starts.
Report all panel means, leave-one-controller-out range and count
of improving fits. Call the benefit robust here only if positive
on each panel and each omission, at least half the clean mean
remains and no single-sign trip loses more than 0.01. Preserve
every miss. This is a perturbation test in one simulator.

Run the benchmark twice from independent recoveries of the parent,
one CPU thread per job, two jobs, four logical CPUs, 4 GiB without
swap, five minutes per job, no CUDA and 10 GiB free. Verify all
producer links, trajectories and scores independently. Require
distinct evaluation IDs, retained fits and zero planned rebuilds.
Save both exports, backup and native Map ancestry.

## Follow-up after the sign reversal

The complete forecast won cleanly but lost with feedback on every
panel. On these same starts check whether keeping the late veto
explains the reversal. Hold both clean choices and the two pushes
fixed. For the branch that declined the extra coast, replay the
planned prefix through the offer. From the next tick onward use
ordinary observations and the same policy without its late veto.
All other actions remain subject to the original feedback rule.
Require equality before the decision and on starts without an
offer. Validate the ordinary replay against all recorded costs.
Group by which forecast took the offer and compare mean gains
and sign-specific worst cases. Restoring a positive mean would
support the veto as a sufficient explanation for the sign here.
A negative mean leaves a loss even without that mechanism.
This is exploratory. It cannot change the original decision.

## Outcome on January 2

[Results and mechanism](../../../examples/model-families/impulse/README.md).
The complete forecast lost 65.51 millionths per trip under feedback.
Removing the late veto after declining the offer left a loss of
75.91 millionths. Fixed actions retained the mean clean advantage,
as predicted. The observed change in sign therefore depends on
feedback in this simulation. It does not identify the learning
algorithm as the cause.

Steering impulse at db7602bf has parent 2a5283f2 (Steering fork).
All 24 training inputs still come from Steering demand at 8b4bf786.
Two fresh database and product homes recovered the original backup.
Both plans scheduled only the new benchmark. The 48 evaluation
IDs were distinct and both replans requested zero builds. The
independent calculation used separate network calls for each path,
recomputed every action and cost, and checked all 294,912 scores
per copy. The two sets of 24 episode archives were byte-identical.
The three within-fit comparisons reproduced all 144 gain values
exactly. All 123 steering tests passed on CPU.

## Reproduce from the retained project

Use the trusted Steering impulse directory as F. Set APP to the
Tuldok checkout and WORK to a new private directory. Use Python
3.12, CPU PyTorch 2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0.
Keep assertions enabled. Use Linux, one math thread and no GPU.

```sh
set -eu
BACKUP=4d23ab1c437b1e42bbfd9e3f21cda09cc29c224d39f36436ca4d11ac9ffa0b83
A=47685c2a9821bd76793cc3c5b47177cbd86f085b4c441d3de519c029a2b8c6ea
B=6b93bff6efe1a57771dd7048f85880b9e9d611ccb7d9f3f1eb523d4a6efc23c4
git clone -b study/steering-impulse "$F/project.bundle" "$WORK/project"
export PYTHONPATH="$APP:$WORK/project/code" CUDA_VISIBLE_DEVICES=''
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m tuldok_project verify-backup "$F/backup" --checkpoints --expect "$BACKUP" --json
for copy in study replay
do
  pin=$A
  if [ "$copy" = replay ]; then pin=$B; fi
  python "$F/replay.py" "$F/$copy/scores" "$pin" "$F/study-frozen.json" > "$WORK/check.json"
  cmp "$WORK/check.json" "$F/$copy/check.json"
  python "$F/summary.py" "$F/$copy" "$pin" > "$WORK/results.json"
  cmp "$WORK/results.json" "$F/results.json"
  python "$F/intervene.py" "$F/$copy" "$pin" > "$WORK/intervention.json"
  cmp "$WORK/intervention.json" "$F/intervention.json"
done
```

To rebuild, recover the [parent](f32-steering-fork.md) separately
and run add.py on its workspace root. Commit the evaluator and
benchmark on a new branch. Plan benchmarks/impulse, review the
24 built recipes and build with two evaluation jobs. Export
benchmarks/impulse with both --with-inputs and --with-lineage.
Use the resulting inventory digest for the new run.

For an independent Tuldok comparison point project at the cloned
project subfolder, scores at either saved scores folder and pin at
its inventory digest.

```python
from tuldok_project import v1

pairs = [(mode+'_deep', mode+'_complete') for mode in ('clean', 'fixed', 'live')]
report = v1.compare_saved_seed_metrics(
    project, scores, 'impulse', [m for pair in pairs for m in pair],
    arms=['signal', 'clock'], paired_change='within-arm', metric_pairs=pairs,
    expect_inventory=pin, reading_limit=24*2048*6,
)
for change in report['paired_changes']:
    print(change['before'], change['after'], change['by_seed'])
```

## Finding the study

The study ran on Tuldok 2e30d7d9. In the retained research Map,
search for “after a push” under Reinforcement learning. Follow
the parent to Steering fork or select an evaluation to inspect
its saved training input from Steering demand. The 365-study Map
passed the desktop and narrow browser checks, including all 24
links to training runs. The verified backup contains 1,208 products.
The portable folder is Reinforcement learning/Steering impulse
under the local Tuldok Research library.
