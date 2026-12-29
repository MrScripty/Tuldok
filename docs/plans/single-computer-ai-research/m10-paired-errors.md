# M10 · Does emphasizing the response harm the shared forecast?

[W37](https://github.com/MrScripty/Tuldok/pull/431) found lower
mean response error but higher midpoint error against rotation. The
arms diverged from initialization. Test whether changing the last 128
updates of the *same* JEPA training history produces this tradeoff.
Use only W37's twelve paired trajectories, training products and
ordinary calibration split. Keep the original test scores out of the
new comparison. This tests late optimization in a particular simulator.

Replay through update 559 on one CPU thread per seed. Branch the complete
training state including EMA, AdamW moments and step counters. Feed every
branch the original remaining batches through step 687. The first branch
must reproduce the original final tensors exactly.

* Paired continues with base smooth L1 plus four times smooth L1 on
  half the difference between latent forecasts versus teacher targets.
* Base removes the extra term.
* Scaled uses the base gradient multiplied by the ratio of the paired
  gradient norm to the base norm at its own current state and batch.
* Balanced adds four times smooth L1 on the midpoint to the paired
  objective. Match its gradient norm to paired in the same manner.

Use the full online parameter vector before the original unit clipping.
Reject zero or nonfinite scaling norms. Matching does not equate
parameter displacement under AdamW. Measure norm agreement and step
lengths. Scaled tests gradient direction while controlling the local
gradient norm. Balanced explores whether adjusting the learning signal
to the shared component helps. Neither identifies individual layers.

Refit the original affine density probe at updates 559, 560, 575 and
687 on the same 32 calibration families. Test on 64 fresh families
starting at 67000000, both ordinary and sharp, step 8 to 16. Use
the Tuldok paired error probe for each family. Normalize by the mean
energy of its two targets. Average families equally within each seed.
Report shared and response contributions, total squared error and gain.

Primary question at 687 on sharp plumes. Does paired versus scaled
increase shared error AND decrease response error? Require both
two-sided 95% paired t intervals across twelve seed differences to
exclude zero in those directions. Treat other comparisons, steps,
the ordinary panel and family counts as descriptive. Replays add no
independent seeds. Do not select a winning checkpoint on this panel.

Retain the states, draws, fields, cases and verification scripts with
the original project locally. Check against the independent W37 replay,
recompute scores from arrays by a second method and verify the shared
start, gradient scaling and endpoint. Record runtime and overhead of
the new diagnostic. Test its decomposition, scope limits, degenerate
responses, invalid inputs and use on mixed precision CPU tensors.

## Follow-up after reading the first scores

Balanced and scaled have nearly identical average errors. For quadratic
loss the midpoint and response losses sum to the original mean pair
loss, so balanced would just multiply base by five before normalization.
Check the smooth L1 regime and gradient vectors on all 128 updates of
the balanced trajectories. Compare with the paired gradient direction
at those same states. Restore the saved AdamW and model tensors at step
559 and verify the subsequent states. Treat this as exploratory.

## Exploratory control for step length

Mean parameter displacement per update differed between paired (0.00964)
and scaled (0.00786) even after gradient matching. From the same saved
fork, use scaled gradients and AdamW moments. At each of the 128 updates,
also take a disposable paired step from the same local state. Rescale
the online parameter displacement of the scaled branch to match that
step's length including decay. Keep the scaled moments, then update EMA
once. Require relative length error below 0.001. This matches local
length, allowing trajectories and the lengths along them to diverge.

Refit the same readout, evaluate only step 687 for this new branch,
paired and scaled on 64 new ordinary and sharp families starting at
68000000. Compare paired minus each control. Does matching local step
length remove the average midpoint penalty? Report the response and
total too. Keep this descriptive given the prior findings and reused
seeds. Check the replay against the independent archive.

## What changed on December 28, 2026?

**One part of the hypothesis held up.** Emphasizing the response cost
accuracy on the shared forecast in this comparison. The evidence for
a corresponding improvement in the response was inconclusive. We
required both. The shared result was close to the decision boundary.

Mean sharp errors across twelve training seeds. These squared ratios
are dimensionless. Lower is better. The last column measures recovery
of the response along its true spatial pattern, where one is ideal.

| Training at 687 | Shared | Response | Total | Gain |
| --- | ---: | ---: | ---: | ---: |
| Paired | 0.047413 | 0.042889 | 0.090302 | 0.726 |
| Base | 0.046328 | 0.043880 | 0.090208 | 0.716 |
| Scaled | 0.045096 | 0.044056 | 0.089152 | 0.715 |
| Balanced | 0.045096 | 0.044056 | 0.089151 | 0.715 |

Paired minus scaled increased shared error by 0.002317 (95% interval
+0.000036 to +0.004599, nine seeds higher). Response error fell by
0.001166 (−0.003204 to +0.000871, ten seeds lower). Total error rose
by 0.001151 (−0.002443 to +0.004745). Of 50 families with a better
mean response, 46 had higher mean shared error. Families share fits.
Intervals assume independent, approximately normal seed differences
on the fixed panel. They describe variation across seeds only.

A single update would have given a different impression. At 560,
paired had lower mean shared and response errors than scaled. At
575 both were higher. On ordinary plumes at 687 the differences were
+0.000394 shared and −0.000158 response. The result depends on the
task and training point. It cannot establish a universal property of
JEPA or separate changes in the predictor from the refitted readout.

### A redundant control

Let a and b be feature prediction errors for the two commands.
The sum of squares of (a+b)/2 and (a−b)/2 equals (a²+b²)/2.
Where smooth L1 is quadratic, the balanced objective therefore
multiplies the base loss by five. Gradient matching cancels that
factor. Only one of 113,246,208 individual base errors exceeded
one across 1,536 balanced updates (seed 1747, step 563).
The maximum Euclidean distance between normalized balanced and
base gradients at those states was 0.000148 rounded up. For paired
versus base the median was 0.544. Count balanced as a numerical
check on scaled. It provides little additional scientific evidence.

### Does step length explain it?

Relative gradient norm mismatch never exceeded 0.00000022. No
step clipped. Paired moved farther per step on average. The second
panel matched local AdamW displacement within 0.00000115 relative
error and still showed the pattern. Compared with the matched
branch, paired had 0.002521 more shared error and 0.001449 less
response error on sharp plumes. Against scaled on that same fresh
panel the differences were +0.002419 and −0.001189. Local length
alone seems insufficient to explain these means. The twelve reused
seeds and separate paths limit the conclusion.

### Reproduce the main comparison

Use Python 3.12.3, CPU PyTorch 2.14.0, NumPy 2.3.5 and SafeTensors
0.8.0. Set `outputs` to a full verified
[command study export](https://github.com/MrScripty/Tuldok/pull/431).
From the Tuldok root, set `results` to a new absolute path. No
database or execution of scripts from the export is required.

```bash
set -e
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir "$results"
for seed in 1709 1721 1723 1733 1741 1747 1753 1759 1777 1783 1787 1789
do
  python examples/plume-jepa/fork_commands.py "$outputs" "$seed" "$results/$seed"
done
```

For each seed, take step 687 and domain sharp in `cases.csv`. Average
each column over the 64 families per arm and subtract scaled from
paired. Use the mean of the twelve differences plus or minus
2.20098516 times their sample standard deviation divided by √12.
See [the probe contract](../../contracts/project-folder.md#separate-shared-forecast-errors-from-response-errors).

### Verification and cost

Protocol dbd8ca90, training script 03895f7e, exploratory checks
df43e7f2 and 0c76204a, final code dd17259b. Source 9059f800
generated the W37 projects. Each main run took about 52 seconds
with four concurrent processes on the local CPU. The independent
W37 export reproduced every saved state, field and measurement.
Reconstructing the original optimizer states at the fork reproduced
all 144 later branch checkpoints. Independent least squares and
NumPy field errors agreed within 1e−9 absolute and relative tolerance
on 19,968 main and 4,608 follow-up family pairs. The archive
`jepa-loss-forks-2026-12-28` includes both projects, seed tables,
independent checks and the extra step-length experiment.

Ten alternating CPU timings on 1,536 loaded pairs gave median times
of 12.6 ms for total error alone and 140.3 ms with the diagnostic
added. Median paired increase was 83.4 microseconds per case. These
measurements exclude inference, training and I/O. The local integration
of main 6ba30b0f, 9059f800 and dd17259b passed 58 tests covering
JEPA, probes, training logs and the managed plume study with isolated
PostgreSQL 16. No GPU performance or human outcomes were measured.
