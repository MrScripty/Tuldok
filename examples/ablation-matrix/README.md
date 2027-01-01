# Compare network width and activation under equal training compute

Can a wider network or a different activation reduce absolute error on
a nonlinear regression? This CPU example starts with one hidden layer
of 16 tanh units. Change only the width to 32 or the activation to ReLU.
Compare both with the original on seeds 3, 7, 11 and 19. Choose the
non-control arm with the lower validation mean, breaking ties in design
order. Keep both findings even if both alternatives lose. Test the chosen
arm and control once on a second, fixed panel.

## Prepare

Use a [configured project database](../../docs/research-projects.md),
Git with a commit identity and Python with Tuldok's project dependencies,
NumPy and CPU-only PyTorch with a `+cpu` version suffix. The check used
Python 3.12, NumPy 2.3.5 and torch 2.14.0+cpu. From this checkout, choose
a new directory outside the repository. Preparation copies the trainer,
data generator, evaluator and training logger, then writes editable JSON.
It installs nothing. Run the following blocks in the same Bash session.

```bash
export PYTHONPATH="$PWD"
root="$HOME/curves-study"
python examples/ablation-matrix/prepare.py "$root"
git -C "$root" init
git -C "$root" add code project design.json
git -C "$root" commit -m 'Predeclare a matched regression study'
function curves_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
function curves_matrix() { curves_project matrix "$root/design.json" "$@"; }
curves_project check
curves_project connect cpu "$(python -c 'import sys; print(sys.executable)')"
curves_matrix
```

## Review and run validation

Check the planned work and the [design](design.json). Substitute the
preview's review ID below. Each save creates ordinary project files.
Inspect the generated files before committing. Review each build before
confirming it. Expect zero GPU steps, one dataset, 12 fits and a
validation benchmark that runs once per fit. The `--plan` check
compares the generated files with the study before listing work.
If you edited a template, review any mismatch before building.

```bash
curves_matrix --save REVIEW_ID
git -C "$root" add project
git -C "$root" diff --cached --stat
git -C "$root" commit -m 'Fit three variants with four paired seeds'
curves_matrix --plan
curves_project build benchmarks/curves-validation
curves_matrix --report
curves_project status
```

On **Map**, open `curves-wide-s3`. Under **Compared with**, select
`curves-base-s3` to see both variants that share this control. Follow
`curves-relu-s3` to see which setting changed. All three branch from
`recipes/template` and train independently.

The only unsaved result should be `curves-validation`. Save it and
commit it before adding the test benchmark. Capture `curves_matrix
--report --json` outside the tree if keeping local run evidence.

```bash
curves_project save
git -C "$root" add project/results
git -C "$root" commit -m 'Keep both validation comparisons'
candidate=relu
curves_matrix --finalist "$candidate"
```

Use the candidate selected by your validation results. ReLU had lower
validation error in the recorded CPU trial. Check the new review ID and
confirm that only the final benchmark will be added.

```bash
curves_matrix --finalist "$candidate" --save NEW_REVIEW_ID
git -C "$root" add project
git -C "$root" commit -m 'Evaluate the chosen variant on unseen cases'
curves_matrix --finalist "$candidate" --plan
curves_project build benchmarks/curves-final
curves_matrix --finalist "$candidate" --report
python examples/ablation-matrix/verify.py "$root" "$candidate"
```

Expect eight evaluations and no new training. Repeating either build
should start zero runs. In a fresh clone of the finished study, connect
the CPU interpreter, build validation and then final, and run the last
two checks. The report flags different validation run IDs on replay.
The verifier checks disjoint features, selected fit reuse, step and
operator counts, all 2,560 absolute errors against a float64 NumPy
forward pass, and the paired mean differences.

## Interpret the budget and result

The trainer samples batches of 32 with replacement from 1,024 examples,
using an independent sampling generator per seed. Both evaluation panels
have 128 different examples. Adam uses a learning rate of 0.01. The
`linear-v1` convention charges two FLOPs per multiply-add and counts
forward and backward matrix products. The first layer needs no input
gradient. At width `h` one update costs `32 × h × (4 × 8 + 6)`. A
PyTorch dispatch counter checks the first update. At the common total
of 1,245,184, width 16 gets 64 updates and width 32 gets 32, both
including two warmup updates. This matches estimated linear algebra.
Exposure to training examples, activation costs, optimizer work and
wall time can differ.

Read [the example report](../../docs/plans/single-computer-ai-research/w4-final.json)
and the [matrix contract](../../docs/contracts/project-folder.md#matched-seed-and-ablation-matrices).
Lower is better. A negative paired difference favors the candidate.
Check **Omit one seed pair** in Benchmarks or read the rows under
each CLI estimate. If the sign reverses, record which pair changed
the conclusion and consider adding independent seeds in a new study.
Keep every pair in the original result and follow the selection rule.
Look at the cases that got worse as well as the mean. The same four
seeds and selected fits appear again on the test panel. Four seeds,
selection and synthetic data limit what the result can establish.
