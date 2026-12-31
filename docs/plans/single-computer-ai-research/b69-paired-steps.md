# B69 · Where did a paired forecast first get worse?

## Protocol before implementation

At 9f268e7e, inspecting one case with a baseline gives two separate
prediction tables. Finding the first observed regression, the largest
decline and any improvement means aligning them by hand. Add this to
the existing inspection on both current and pinned results. Share the
answer across the workspace, CLI and Python. Keep operation schemas,
stored measurements, assessment decisions and training unchanged.

Use only the two already verified traces of the same case and full
group. Match recorded integer steps and require the same recorded
target. Withhold differences across missing observations, target
mismatches, missing values or non-finite arithmetic. Count exclusions.
Respect direction, report neutral comparisons without choosing a
winner, and take the earliest step on ties. Never interpolate, infer
extra independent observations or silently compare unstepped traces.
Keep the two complete traces and producing runs available.

Restore the retained S6 CPU quick project in private storage. Update
only its validation evaluator to emit the S3 prediction series.
Require zero new fits and identical final metric values. Compare
Gather against Scatter and reverse the roles at both seeds across
all validation scenes and all six metrics. Compute expected answers
from the two saved prediction files independently. Check missing
early responses, ties, identity and evidence refusal. Confirm that
inspection schedules no work. Test uneven sampling and mismatched
targets separately. Exercise the workspace at 390 and 1440 pixels,
including a change of selection. Check that the browser and CLI
read the same answer without another inspection request. These
measurements cannot establish an independent researcher advantage.

## Results on 30 December 2026

On validation scene 50 at seed 17, Gather ended 5.648 percentage
points worse than Scatter on relative error. The first observed
regression was 0.197 points at step 1. The largest was 7.486 points
at step 31. Looking only at step 48 understated the worst gap.
The CLI, Python and the Benchmarks view at 390 and 1440 pixels
agreed on the same step and difference. A separate browser check
switched between steps by keyboard and mouse with no extra request.

The [independent check](b69_check.py) matched the [288 answers](b69-paired-steps.json)
from 144 comparisons in both orders. Ten of the 144 showed both gains
and losses over time. Across both orders 13,440 observations paired
and 384 had no response score during the eight steps before the
commands diverged. Reversing the order tests the sign convention.
Neither reversed comparisons nor successive steps supply independent
replicates. This locates a change without identifying its cause.

## Reproduce from the retained S6 quick backup

Use isolated storage and PostgreSQL with Python 3.12.3, CPU PyTorch
2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0. Set QUICK to the S6 quick
backup and ROOT to an empty working directory outside the repository.
Run from the Tuldok checkout with its CLI and the CPU interpreter
on PATH. The source project at 2fd2dcdc had 13 products and required
no builds on recovery.

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD"
tu recover-project "$QUICK" "$ROOT/quick" --expect a9a0b0e5195901b70e0a1bf3c21062e242e62db93450dfa4249da431560e5eb6
project="$ROOT/quick/project"
tu products "$project" --json > "$ROOT/before.json"
tu connect "$project" python "$(python -c 'import sys; print(sys.executable)')"
cp examples/plume-world/code/evaluate.py examples/plume-world/code/forecast_trace.py "$ROOT/quick/code/"
python - "$project/benchmarks/plume-validation.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
doc = json.loads(path.read_bytes())
doc['run']['sources'].append('forecast_trace.py')
doc['run']['outputs']['predictions'] = dict(path='predictions.json', role='report')
path.write_text(json.dumps(doc, indent=2) + '\n')
PY
git -C "$ROOT/quick" add code project/benchmarks/plume-validation.json
git -C "$ROOT/quick" commit -m 'Record validation predictions'
tu plan "$project" benchmarks/plume-validation --targets-only
tu build "$project" benchmarks/plume-validation --targets-only --yes
tu products "$project" --json > "$ROOT/after.json"
python docs/plans/single-computer-ai-research/b69_check.py "$project" "$ROOT/before.json" "$ROOT/after.json"
tu cases "$project" plume-validation --subject plume-gather-s17 --baseline plume-scatter-s17 --metric endpoint --rank regression --limit 1
tu plan "$project" benchmarks/plume-validation --targets-only
```

The private evaluation revision 4354342f reused all four fits. Only
four validation runs changed. All 288 final measurements matched
their earlier values exactly. Nine other products kept their run IDs.
Inspection left the run list unchanged and the last plan required
zero builds. A verified private backup retained all 17 runs and
products. New evaluations will have different run IDs.
