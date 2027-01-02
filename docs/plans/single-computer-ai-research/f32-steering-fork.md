# F32 · Can a steering controller afford to simulate both complete paths?

## Decision before scoring

[Steering routing](f31-steering-routing.md) found no alternating schedule
meeting its timing rule. Leave that decision in place. Test a different
execution strategy on fresh simulated starts. At the first extra offer
to coast, exactly two continuations remain. Predict both together using
the known dynamics, starting state and frozen policy alone. Compare
their remaining costs and send the lower-cost sequence. Never read
future observations. This only applies to the deterministic simulator
and the single optional offer in this family of policies.

Branch from Steering routing at 3322fbb0. Recover the trusted backup
twice. Keep all 24 countdown policies (401–424) with their original
weights. Use validation panels 721001–4 with 512 starts each, generated
as in Steering demand with initial velocity multiplied by 1.5. Include
the negative of each state as a check only. No tuning or training.
Leave at least 10 GiB free. Use CPU PyTorch, one math thread per job,
two evaluation jobs at most, four logical CPUs, 4 GiB without swap,
CUDA hidden and five minutes per evaluation.

Compare the existing two and four command forecasts with the complete
ten-command simulation. The offer rule and late veto stay fixed. On
ties keep thrust. Reconstruct the two and four command decisions from
the two paths and check against the original simulator, including all
commands, offers and costs. Independently execute the alternatives
with separate policy calls. Require reflection, identical replay and
distinct evaluation producers, and verify reuse of the original fits
and zero builds on replan. Keep the study, backup, scores and parent
on the native Map.

Use average cost per trip within each controller, then equal weight
across controllers. Report gains, ties, losses and omissions by fit
and panel. Count changes and reversals at the offer. Report the
worst individual loss against four commands even if none occur.
For a useful improvement require lower mean cost than four commands
on every panel and after each single-fit omission, with no increase
in mean cost on any controller. Retain unexpected floating point
differences. Treat all comparisons as descriptive. The independent
units for trained policy variation are the 24 fits. The second copy,
shared starts and reflections do not add independent fits.

## Work and time

Compare the three methods on the same batches. Count actual network
calls and input rows outside the timing loop. Include action selection,
state simulation and returned actions and costs. Exclude network loading,
file verification, mirrors and writing outputs. Warm each method once
per batch then run all six permutations once per controller and panel.
Reverse controllers, panels and permutation order for the second copy.
Use core 6 with the same memory and CPU thread limits. Keep interruptions.
Sum per-controller, per-panel medians separately for elapsed and calling
thread time. Require at least 10% less time than both baselines on both
clocks in both orders to recommend the implementation for this simulator.
Report network work separately. A speed change cannot by itself establish
which operation caused it or how this behaves on a GPU or a physical device.

## Follow-up after observing the timing result

Complete forecasts met both original criteria. They made 960 calls and
processed 2,949,120 rows. The shorter policies made over four times
as many calls while processing fewer rows. Test how much the comparison
changes when the two shorter policies also batch their ordinary proposal
and late veto queries, including both reflections. Keep the original
conditional lookahead code and its network shapes. Require identical
actions, offers and costs and exactly 30 fewer calls per batch at the
same row count for each shorter policy. Repeat the same three-way timing
protocol and threshold. Keep the first result regardless of this outcome.
Any residual difference includes both conditional scheduling and the
different amount of forecasting. Do not attribute it all to call count.

## Result on 1 January 2027

[Study and measured tradeoffs](../../../examples/model-families/fork/README.md).
Both criteria passed against the two original implementations.
Batching their ordinary queries preserved all outcomes and removed
2,880 calls per policy. Complete forecasts missed the time requirement
against batched two-command forecasts. Keep the four-command result
separate. The two timing comparisons ran in different sessions.

Tuldok db77199b recovered the same trusted parent twice with private
PostgreSQL 16. Both plans reused the 24 existing fits. Only the new
benchmark ran. The 48 evaluation IDs were distinct. Both copies
exactly matched the original controller IDs and weight digests.
All commands and costs matched two independently simulated paths.
Every stored cost agreed with the benchmark readings. Both replans
required zero builds. Two copies of the backup verified 1,184 products.
The three focused tests and all 121 steering tests passed on CPU.
The first isolated test loader inadvertently unloaded native modules
and crashed on reimport. Restore only the example modules. The first
random policy made no offers so the regression uses an outward thrust
policy to exercise the branch. Neither fixture supplied study results.

The retained branch study/steering-fork at 2a5283f2 has 3322fbb0
as its sole parent. Each evaluation links to the original fit at
8b4bf786. The first Map check expected only the child to change.
Mapping the saved inputs also linked the existing fit study to
the new export. We checked both records and all unrelated entries.
The desktop Map showed the new branch and all 24 evaluation-to-fit
links at 390 and 1440 pixels.

## Reproduction

Use the retained Steering fork folder as F, a trusted Tuldok checkout
as APP and a fresh directory as WORK. Use Linux, Python 3.12, CPU
PyTorch 2.14.0, SafeTensors 0.8.0 and NumPy 2.3.5. Keep assertions
enabled. Original project backup digest and both inventory pins follow.

```sh
BACKUP=cc9f76a19520aebf90a8a259481f0e250b8af3718beacd64c587cd87db59a9c3
A=3b6ee1d199e2bb592bc0715c1336acbfa3a813f9cc43472ae5b7da68d11dc5af
B=98c1de932c9486aacfec54e6d9054e9bd59ffcfe79132547358945f2efd385e3
git clone -b study/steering-fork "$F/project.bundle" "$WORK/project"
export PYTHONPATH="$APP:$WORK/project/code" CUDA_VISIBLE_DEVICES=''
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m tuldok_project verify-backup "$F/backup" --checkpoints --expect "$BACKUP" --json
for strategy in original batched; do
  python "$F/summary.py" "$F" "$A" "$B" "$strategy" > "$WORK/$strategy.json" || exit 1
done
for copy in study replay; do
  pin=$A
  if [ "$copy" = replay ]; then pin=$B; fi
  python "$F/replay.py" "$F/$copy/scores" "$pin" "$F/study-frozen.json" check > "$WORK/$copy.json" || exit 1
  cmp "$WORK/$copy.json" "$F/$copy/check.json" || exit 1
done
```

For new times, use forward on study and reverse on replay in place
of check. Use replay.py for the original comparison and batching.py
for the controlled comparison. Run one at a time under the following
limits, writing to a separate results folder. The summary reader
expects forward.json under study and reverse.json under replay.
Prefix those names with batched- for the control. Keep check.json
and the scores directory under each. Wall times will vary.

```sh
timeout 580 systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 6 python "$F/batching.py" "$F/study/scores" "$A" \
  "$F/study-frozen.json" forward > "$WORK/batched-forward.json"
```

To rebuild from Steering routing, use add.py on a fresh recovery
of 3322fbb0. Commit the new benchmark and code. Plan benchmarks/fork,
check for 24 built recipes, save and review the plan and build with
two evaluation jobs. Export benchmarks/fork with both --with-inputs
and --with-lineage. Use the new inventory digest and evaluation IDs.

## Check the same question with Tuldok

In a separate check the saved comparisons matched all 96 per-fit
differences exactly (two contrasts, 24 fits, two copies). For
each pin pass the corresponding scores folder and the project
folder from the bundle. Each column of readings is a different
forecast on the same fit. Keep the paired comparisons within that
fit. Higher values of the reported improvement mean lower cost.

```python
from tuldok_project import v1

report = v1.compare_saved_seed_metrics(
    project, scores, "fork", ["short", "deep", "complete"],
    arms=["signal", "clock"], paired_change="within-arm",
    metric_pairs=[("short", "complete"), ("deep", "complete")],
    expect_inventory=pin, reading_limit=24*2048*3,
)
for change in report["paired_changes"]:
    print(change["before"], change["after"], change["by_seed"])
```

The local desktop launcher initially refused to refresh because it
lacked reviewed entries for two earlier decoder reports. Both report
packages passed their original manifests (304 files). Registering
those five links and the new steering report allowed a clean refresh
on a copy of the published library. All 364 studies and the rendered
guide were byte-identical. The installed report registry is local.
