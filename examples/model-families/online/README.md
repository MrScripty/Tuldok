# Can a steering controller recognize a missed chance to coast?

**Yes, on these trained controllers.** The rule we chose before
scoring saved more than the original controller and a random rule
that intervened equally often in expectation. A simpler control
saved even more on average. It also made **10 of the 32 countdown
controllers worse**.

## What could the controller know?

In [Steering scale](https://github.com/MrScripty/Tuldok/pull/703)
some sensor perturbations helped by causing a vehicle to skip a
thrust it would otherwise have taken. We could see which vehicles
never skipped only after watching the whole trip. Here the decision
has to be made before the next command.

A vehicle has ten steps to reach the target and slow down. It pays
for distance, speed and thrust. The steering network proposes a
command. A second reading of the network with its clock set late
can veto one thrust. After any veto, ordinary steering resumes from
the resulting state. Every rule keeps that first veto unless it
uses its one skip sooner.

We tried two additional reasons to skip. **Near** asks whether
moving the position reading 0.01 in either direction would make
the network coast. **Cheap** uses the simulator's known motion
equations to ask whether coasting would cost less on the very next
step. The proposed rule requires both conditions. None of these
rules needs to see another vehicle or the future commands.

## Cost saved over ten steps

Higher is better. Zero means the same cost as following the original
proposals without any veto. Each column averages 512 fresh starts
within each of 32 trained controllers, then weights controllers equally.

| Rule | Countdown training | Constant-clock training |
| --- | ---: | ---: |
| Original veto | 0.001280 | −0.000047 |
| Also skip near the boundary | 0.001300 | −0.000239 |
| Also skip for an immediate saving | **0.002104** | **0.001248** |
| Require both conditions | 0.001366 | 0.000132 |
| Allow an immediate saving only on the last step | 0.001654 | 0.000632 |
| Random extra skip matching the combined rule | 0.000928 | −0.000324 |

For countdown training the combined rule changed the decision on
1,753 of 16,384 starts. It reached 908 previously uninterrupted
paths and moved 845 skips earlier. It gained 0.000086 per start
over the original. The frequency-matched random rule lost ground.
Matching the count leaves the choice of step and vehicle open.

## Why did the simpler rule save more?

We investigated this after seeing the results. The proximity test
blocked 4,786 changes the immediate-cost rule would have made. On
those starts the simpler rule gained 0.000770 averaged over the
whole panel. In 589 other cases the proximity test delayed the
extra skip. There the simpler rule **lost** 0.000031 on the same
denominator. The difference explains its 0.000738 advantage over
the combined rule.

Almost all of the simpler rule's improvement over the original
came from skips on steps 1–9. Across all starts the immediate
gain was 0.001072, then the remaining trip gave back 0.000248.
Two examples from countdown seed 201 show how that can happen.
We chose them after looking for first-step skips with opposite
outcomes on paths the original and combined rules left alone.

| Start | Position | Velocity | First step saved | Later steps saved | Net saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| pair-3 | −0.02468 | +0.02352 | +0.004389 | +0.005608 | +0.009996 |
| pair-4 | −0.08325 | +0.03335 | +0.001124 | −0.018494 | −0.017371 |

The first vehicle would have thrust left, the second right.
Both coasted instead. The second vehicle gave up acceleration
toward the target. In this case the later trajectory cost far
more than the initial saving. A useful next test is whether
looking two steps ahead with ordinary feedback reduces these
losses on fresh starts. The simpler rule's lead here is exploratory.
Neither this test nor the random control establishes optimality.

## Reproduce on CPU

Use a trusted recovery of **Steering scale** at 50ff5ee3 with
its 64 trained fits, the CPU model family environment and an
empty directory at `base`. Set `root` to the recovered checkout.
From the Tuldok repository run

```sh
export PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
d=examples/model-families/online
git -C "$root" switch -c study/steering-online
python "$d/add.py" "$root"
git -C "$root" add code/online_eval.py project/benchmarks/online.json
git -C "$root" commit -m 'Recognize extra steering opportunities as each command arrives'
tu plan "$root/project" benchmarks/online --save-review "$base/review.json"
```

Check for 64 evaluations, no training and no GPU steps. Then run

```sh
tu build "$root/project" --review "$base/review.json" --evaluation-jobs 2 --yes
tu products "$root/project" --save-to "$base/outputs" --with-lineage
python "$d/verify.py" "$root/project" "$base/outputs" > "$base/report.json"
python "$d/feedback.py" "$base/outputs" "$base/report.json" > "$base/feedback.json"
```

The last two commands work on the retained full export. The smaller
scores export lacks the parent evaluations. Compare two independent
recoveries with `python "$d/verify.py" --repeat first.json second.json`.
See the [protocol](../../../docs/plans/single-computer-ai-research/f17-steering-online.md)
for the random control and checks.
