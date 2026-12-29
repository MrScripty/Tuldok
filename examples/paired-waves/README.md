# Compare two learning rates across four paired seeds

The study uses the [tiny project's](../tiny-project/) CPU training path.
Eight fits share the same 4,000 synthetic training waves. For each seed
(3, 7, 11, 19), fit the same network with Adam at 0.001 and 0.002,
200 updates and 256 examples per batch. Each fit predicts the next
16 points of 400 held-out waves. The outcome is mean per-wave RMSE.
A negative difference favors 0.002.

Use a configured local [project database](../../docs/research-projects.md),
Git with a commit identity and a Python environment with Tuldok's
project dependencies, NumPy and a CPU-only PyTorch build with a
`+cpu` version suffix. The check used Python 3.12 and torch 2.14.0+cpu.
Start from the Tuldok repository with this environment active. Choose a
new destination outside this checkout. The preparation step copies
the four scripts and writes editable project definitions. It does not
install packages, initialize Git or start training.

```bash
export PYTHONPATH="$PWD"
root="$HOME/paired-waves"
python examples/paired-waves/study.py prepare "$root"
git -C "$root" init
git -C "$root" add project code
git -C "$root" commit -m 'Pair two learning rates on four wave seeds'
python -m tuldok_project connect "$root/project" cpu "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/held-out
python -m tuldok_project build "$root/project" benchmarks/held-out
python examples/paired-waves/study.py report "$root" > "$root/../paired-waves-report.json"
```

Review the plan before confirming. Expect ten build steps with zero
GPU steps. The benchmark step expands to eight evaluations, so the
first build executes 17 runs. Repeating the build should execute none.
The report checks the project plan, resolves subjects to local run IDs
and checks their recorded seeds. Keep the report outside the working
tree. Change the output name when preserving an earlier report.

You can also see the subject and recorded seed for every pair in
the terminal. The example report above additionally checks that the
subjects and seeds match this study's design.

```bash
python -m tuldok_project uncertainty "$root/project" error --unit fit \
  --pair-seeds held-out wave-0- wave-1-
```

Read `estimate.difference` and the four `examples`. Each example points
to a zero-based entry in `pairs` with both benchmark and fit IDs.
The interval measures variation across the four paired fits on this
fixed panel. Four seeds provide little information about the tails.
Use this as a check of the workflow. It cannot establish an optimal
learning rate. If you tune on these observations, reserve new waves
for final evaluation.

If you expect independent, identically distributed normal differences
across training seeds, you can choose a paired t interval for that
same fixed set of waves. Choose the method before inspecting results.

```bash
python examples/paired-waves/study.py report "$root" --interval-method paired-t
```

In the [CPU check](../../docs/plans/single-computer-ai-research/plan.md#w6-verification),
the mean change was −0.00522 RMSE and the 95% paired t interval was
[−0.00692, −0.00353] with three degrees of freedom. Four differences
are too few to assess normality reliably. In a simulation with skewed
differences, only 88.19% of four-pair intervals covered the true mean.

To ask about both new fits and new waves, reuse the same products.
The generator samples amplitude, frequency, phase and input noise
separately for each wave. The training waves remain fixed.

```bash
python examples/paired-waves/study.py report "$root" --unit fit-case > "$root/../paired-waves-crossed.json"
```

In the [CPU example report](../../docs/plans/single-computer-ai-research/w5-wave.json),
the mean change was −0.00522 RMSE. The nominal 95% interval with fixed
waves was [−0.00609, −0.00440]. Resampling the wave sample together
with paired seeds gave [−0.00689, −0.00357]. The same sampled waves
appear across all sampled fits on both sides. Check `axes` and
`warnings`. Even 400 waves leave considerable uncertainty with four
fits. The [coverage check](../../docs/plans/single-computer-ai-research/plan.md#w5-coverage-check)
illustrates why these intervals can be misleading.

To ask about variation across waves for one fixed pair, copy its
baseline and candidate benchmark run IDs from the report.

```bash
python -m tuldok_project uncertainty "$root/project" error --unit case --pair BASELINE CANDIDATE
```

This resamples 400 waves for those trained weights. The 50 repeated
timing passes in each evaluator describe one session. See the
[experimental unit contract](../../docs/contracts/project-folder.md#paired-experimental-units)
for repeated timings and nested source groups.
