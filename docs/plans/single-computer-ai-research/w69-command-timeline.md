# W69 · When does the JEPA teacher mismatch reduce command use?

## Protocol before training

[The final linear probes](../../research/jepa-command-access.md) found
a larger gain from steering information when the initial teacher and
student matched. Trace its development on the same 72 fits, without
selecting models or stopping on test errors. Use the full and center
teachers crossed with the six student and six teacher draws from
[W66](w66-teacher-start.md). Preserve stream 97, EMA rate 0.01 and
687 updates. Freeze the initial state and the states immediately after
updates 8, 32, 64, 128, 256, 512 and 687. Keep the Tuldok training
graph, branch parent, design parents and paired comparisons.

For each state fit new linear probes on 32 ordinary calibration
families only. Reuse W68's 64 test families, giving each future equal
weight. Record the per-future relative density and learned edge
magnitude errors for both widths and all four feature sources.
Keep training and evaluation separate. The test set is already known.
This study is exploratory and cannot provide new independent evidence.

At each step, define command gain as the pooled error minus forecast
error in percentage points. For a student subtract its average gain
over the five other teachers from its matched gain. Average over
students. The primary series is sharp density for the full teacher.
Report the first sampled step from which this gap remains at or above
half the final positive gap, including the final step. Require this
at the same step and later in all six leave-one-seed-out subgrids,
using each subgrid's own final gap and dropping that seed on both
axes. Label it early only at or before 128, when the initial teacher
coefficient 0.99^step is still above one quarter. Report exact sampled
values even if this criterion fails. Do not interpolate onset. Examine
the center teacher and magnitude as secondary checks. A temporal
association cannot identify why the gap appears.

Pilot 307 and 311 at steps 0, 2, 4 and 8. Require zero initial gap,
the original W66 traces, fit reports and final tensors, complete
measurements and independently calculated effects. Require all final
full-study errors to agree with W68 within 1e-8. Verify a fresh Git
bundle replay with disjoint run IDs, identical snapshots and scores,
and zero remaining builds. Use a private PostgreSQL 16 socket, hidden
CUDA, four single-thread recipe or evaluation jobs, 5 GiB combined
with swap disabled. Preserve private projects, evidence and backups.

## Results on 30 December 2026

The [primary result](../../research/jepa-command-timeline.md) missed
the early cutoff. The sharp density gap reached 3.88 points by 128
and 9.98 by 256. It ended at 10.49. The first persistent crossing
in each row below uses the full grid and all six omissions. Final
ranges show the six reduced grids. They measure sensitivity to
individual seeds and do not give confidence intervals.

| Teacher | Plumes | Outcome | First update | Final gap, points | Omission range |
| --- | --- | --- | ---: | ---: | ---: |
| Full | Sharp | Density | 256 | 10.49 | 9.78–11.47 |
| Center | Sharp | Density | 256 | 10.01 | 9.60–10.33 |
| Full | Ordinary | Density | 128 | 8.36 | 7.90–8.88 |
| Center | Ordinary | Density | 128 | 7.86 | 7.39–8.23 |
| Full | Sharp | Edge strength | 128 | 0.65 | 0.50–0.86 |
| Center | Sharp | Edge strength | 256 | 1.12 | 0.82–1.32 |
| Full | Ordinary | Edge strength | 256 | 1.37 | 1.14–1.71 |
| Center | Ordinary | Edge strength | 256 | 1.06 | 0.78–1.19 |

The [448 rows](w69-gains.csv) use field for density, raw for learned
edge strength and jepa for the full teacher. Blank omit retains all
seeds. Negative gains mean that the pooled readout did better. These
linear probes use both futures and cannot serve as deployable controls.

## Reproduction

Use the repository root and the CPU environment from [W66](w66-teacher-start.md#reproduction).
We used Linux, Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5 and
PostgreSQL 16. Set STUDY_DB and REPLAY_DB to different empty databases.
The generator creates a local teacher-start commit before branching
to command-timeline. Supply a trusted W66 project bundle with
`--bundle PATH` to use the historical parent instead. The pilot
uses two seeds and has no omission decision.

```bash
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
ex=examples/plume-jepa
dest=$(mktemp -d)
options=()  # or options=(--quick)
python "$ex/prepare_timeline.py" "$dest/study" "${options[@]}"
git -C "$dest/study" add project code
git -C "$dest/study" commit -m 'Observe steering at fixed updates'
git -C "$dest/study" bundle create "$dest/project.bundle" teacher-start command-timeline
git clone -q -b command-timeline "$dest/project.bundle" "$dest/replay"
run_steering_timeline() {
  export TULDOK_DATABASE_URL="$1" TULDOK_PROJECT_HOME="$dest/$2-home"
  export TULDOK_SETTINGS="$dest/$2-settings.json"
  local project="$dest/$2/project"
  python -m tuldok_project connect "$project" python "$(command -v python)"
  systemd-run --user --scope -p MemoryMax=5G -p MemorySwapMax=0 \
    python -m tuldok_project build "$project" benchmarks/test \
      --recipe-jobs 4 --evaluation-jobs 4 --yes
  python -m tuldok_project products "$project" --save-to "$dest/$2-export" --with-lineage
  python -m tuldok_project plan "$project" benchmarks/test
}
run_steering_timeline "$STUDY_DB" study
run_steering_timeline "$REPLAY_DB" replay
python "$ex/verify_timeline.py" "$dest/study-export" "$dest/gains.csv" "${options[@]}" \
  --replay "$dest/replay-export" --refit > "$dest/decisions.json"
```

To check earlier work, also pass `--parent W66_EXPORT` and, for the
six-seed study, `--access W68_EXPORT` from the [command probes](w68-command-access.md#reproduce).
The JSON flags indicate which comparisons ran. Refitting checks all
measurements using NumPy least squares with an unpenalized intercept.
The verification uses the same PyTorch backbone. The observation
files contain frozen states and omit the optimizer and random streams.
They support evaluation only.

## Checks

Protocol f7679f83 preceded the pilot. Trainer 5b8be98e on 2de61efd
produced pilot e7763336 and full study a92a625e. The original
reports, steps, losses, gradient norms and final tensors matched W66.
All 147,456 final relative errors matched W68 within 1e-8. Separate
least-squares solves at all 576 snapshots reproduced the 1,179,648
measurements within 1e-8. The verifier checked every sharp steering
score in Tuldok against its array and recomputed gaps from differences
in error penalties. Initial forecasts agreed across teachers.

The replay used new IDs for all 145 runs. Snapshots, measurements,
scores and the complete gain table matched exactly. The pilot rejected
its own export as a replay. Generating a separate project from source
changed two logging files. The resulting e35a8989 run set matched
the archived data, traces, reports, tensors, scores and decisions.
Each full build finished with 74 built definitions and zero rebuilds.
The 61 CPU tests from `python -m unittest discover -s tests -p 'test*jepa*.py'`
passed.

Recovery into another database restored all 145 products byte for
byte with zero planned builds. Four private backups, product exports
and five database dumps are retained under
`jepa-command-timeline-2026-12-30`. The desktop library preserved
172 entries and added four revisions. We restored each source from
its Git bundle. Search Map for **When does steering diverge?** from
Small research experiments. The starting teacher study is the Git
parent. The command-access study is a related analysis. In Chromium
at 390 and 1440 pixels, both paths, model ancestry and the two full
study backup records were visible. The offline report exercised all
56 selections per width. Refresh across 98 repositories found no
changes. The [case filter correction](https://github.com/MrScripty/Tuldok/pull/603)
addresses an extra CLI check. The scientific results used unfiltered
exports throughout.
