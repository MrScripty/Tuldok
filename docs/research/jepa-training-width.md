# Does changing the training data change which plume model wins?

## W28 protocol

Reproduce the [twelve pairs](../../examples/plume-jepa/REPLICATION.md)
and change one training input. Halve the widths of the four initial
plumes for every training family. Keep the same centers, random draws
and commands. This also changes mass and the downstream dynamics. It
does not isolate a single frequency band. Keep calibration and both
test panels fixed. The [calibration experiment](https://github.com/MrScripty/Tuldok/pull/418)
changed the examples used to fit the readout. Here the predictors
themselves train on the altered distribution.

Cross ordinary and narrow training with direct and JEPA objectives.
Keep the original matched convolution budgets (698 direct updates,
687 JEPA, including warmup). Reuse the original twelve seeds, with
96 training, 32 ordinary calibration and 64 test families, both
futures and both test widths. Hold initialization and sampled windows
fixed within seed and objective. Use single-threaded CPU PyTorch and
hide CUDA. No tuning, exclusions, optional stopping or new samples
from replays. A separate quick profile checks wiring only.

Score the same gradient magnitude on both paths. For each seed take
JEPA error minus direct error under each readout. Subtract the gap
when learning magnitude from the gap when learning density first.
The primary contrast is that difference on sharp tests after narrow
training minus the same difference after ordinary training. Use
relative L2 error, averaging futures within scene then scenes within
seed. Require a decrease over one percentage point with a two-sided
paired 95% t interval below zero to support attenuation. Assume roughly
normal independent seed differences conditional on these fixed data.
Check the mean rankings separately. Report all outcomes including
the ordinary test panel. This is a mechanism study on known cases,
with no fresh generalization claim.

Verify generated panels, fit records, window streams, all original
weights and the independent solution for every forecast and score
within 1e-9. Repeat from a clean clone and empty storage. Require exact
learned tensors and score agreement. Retain both projects and inspect
whether the native paired analysis recovers the interaction.

## Execution comparison

Measure the complete build after environment connection from empty
storage. Use one CPU thread per command, up to four evaluations,
zero GPUs. Compare the present serial recipe launches with a fresh
replay allowing at most four simultaneous independent CPU recipes.
Require at least 10% lower elapsed time with identical products by
the above scientific checks. Include startup, dataset construction,
training, evaluation and publication. Exclude export and verification.
Record CPU and memory observations and any failed attempts. This
single paired measurement on a shared workstation tests workflow cost.
It cannot establish sustained speed or relative GPU efficiency.

## Result and follow-up question

The attenuation criterion failed. On sharp tests narrow training
**increased** the gap between the readouts from 9.21 to 15.12
percentage points. The paired change was +5.91 points (95% interval
+2.36 to +9.45), positive in eleven of twelve seeds. The ordinary
test change was +1.11 (−2.42 to +4.64). The original 24 trained
controls matched the archived replication exactly.

The biggest shift was in JEPA's density-based estimate of front
strength, from 35.48% to 48.69% error. This could reflect a mismatch
between narrow training and ordinary calibration. Before interpreting
the difference as lost information, refit both readouts on sharp
versions of the same calibration families for all 48 frozen predictors.
Repeat the same training contrast at that calibration width. Also
score density itself. Compare all ordinary-training controls with
the prior calibration intervention. This follow-up is exploratory
because we have examined the test scores. No weight updates, changes
in commands or additional independent fits.

### How the data changed the result

The table shows **JEPA / direct** mean relative error in percent on
the same sharp tests. The first two measures score the strength of the
same front. The last scores the underlying density field itself.

| Training | Calibration | Learn magnitude | Calculate from density | Density itself |
| --- | --- | ---: | ---: | ---: |
| Ordinary | Ordinary | 54.79 / 59.07 | 35.48 / 30.54 | 31.18 / 26.94 |
| Narrow | Ordinary | 56.03 / 57.54 | 48.69 / 35.09 | 43.95 / 31.55 |
| Ordinary | Sharp | 46.74 / 52.00 | 34.94 / 29.63 | 29.40 / 25.04 |
| Narrow | Sharp | 49.49 / 51.66 | 46.36 / 31.64 | 39.94 / 25.96 |

Under ordinary calibration JEPA's mean advantage learning magnitude
**shrank**, from 4.28 to 1.51 points. Its deficit calculating magnitude
from density grew from 4.93 to 13.60. That larger deficit drove the
increase in the primary contrast. Seven of twelve narrow pairs and
nine of twelve ordinary pairs changed winners in the expected direction.
A larger average contrast need not imply more individual reversals.
See [paired gaps](jepa-training-width.csv) in fractional units.

Matching calibration to the narrow training and sharp testing data
helped both methods. The estimated training effect persisted at
+6.32 points (exploratory 95% interval +3.30 to +9.33). Density
itself remained harder to recover. Relative to ordinary training,
JEPA density error rose by 10.55 points and direct error by 0.92 on
these matched sharp readouts. The evidence implicates training data
in the size of the difference. A mismatch at calibration cannot by
itself account for this pattern.

The two objectives are compared under fixed schedules. Direct
training explicitly rewards density prediction. Both methods use
linear probes with a fixed penalty. Lower accuracy can mean information
is harder to extract with this particular probe. We cannot infer
that it has disappeared. Width changes several physical statistics
together. An informative next control would hold the amount of
material fixed when varying width and check whether the change
survives. Motion complexity has not been varied.

### Reproduce the primary contrast

From the repository root use the CPU environment and fresh local
project database described in the [replication](../../examples/plume-jepa/REPLICATION.md).
Choose a new destination outside the repository. Add `--quick` to
both example scripts for the wiring test. Review the plan before
confirming the build. The full study has 97 runs and quick has 17.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
root="$HOME/plume-training-width"
python examples/plume-jepa/prepare_readouts.py "$root" --training-width
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Cross training width with objective'
python -m tuldok_project connect "$root/project" python "$(python -c 'import sys; print(sys.executable)')"
python -m tuldok_project plan "$root/project" benchmarks/test
python -m tuldok_project build "$root/project" benchmarks/test --evaluation-jobs 4
python -m tuldok_project products "$root/project" --save-to "$root-outputs"
python examples/plume-jepa/verify_training_width.py "$root-outputs" > "$root-report.json"
```

Pass `--original` with a matching replication export to check
the ordinary controls. Pass `--replay` with a second training-width
export to compare all learned tensors and scores. Read `sharp.interaction`
in the report. The frozen follow-up uses the [W27 evaluator](https://github.com/MrScripty/Tuldok/blob/30e216b3/examples/plume-jepa/calibration_width.py).
Apply its `prepare` to the same validation and test panels with
start 7000000. Run `evaluate` on each exported probe and matching
fields, grouping by calibration width before computing the contrast.

### Evidence on December 28, 2026

Protocol 0ad008da preceded training. The serial run used 08dd8f9c.
The replay used 1b4ea4e2 and added `--recipe-jobs 4`. Both used
project a906782, Python 3.12.3 and torch 2.14.0+cpu, on the same Linux
workstation. All 97 runs succeeded in each fresh store. Planning again
scheduled zero work. All 48 sets of weights and 36,864 measured values
matched exactly. The independent solver shares the forward pass.
Tuldok's paired factorial comparison at bb982256 recovered every
seed contrast and both intervals to 1e-9. Use the two settings
`--factor objective direct jepa --factor training_width ordinary narrow`
on `test sharp_change` or `test ordinary_change`.

The first build took 442.8 seconds. The four-job replay took 161.0
seconds, 63.6% less, above the 10% threshold. Both used four evaluation
jobs. GNU time reported CPU use of 124% and 385%, and maximum RSS
of 396832 and 396284 KiB respectively. The RSS figures do not measure
the concurrent total. Other tests ran on the same desktop. Process
startup, filesystem caching and fixed run order can affect the result.

The follow-up protocol c8bf3f54 preceded recalibration. Both builds
produced identical panels of 73,728 errors. All ordinary-training
observations matched the prior calibration experiment exactly.
The private jepa-training-width-2026-12-28 collection retains both
builds, quick check, verification scripts, seed results and viewer.
