# W71 · Does the orientation of the same plume change the winner?

## Decision before running the intervention

[W70](https://github.com/MrScripty/Tuldok/pull/615) selected ordinary
families 8000030 and 8000043 because no six-pair subset showed a
pooled readout reversal. The [case diagnosis](https://github.com/MrScripty/Tuldok/pull/616)
found that JEPA lost its learned magnitude advantage on both commands.
This is a selection on the outcome. Treat everything here as exploratory.

Freeze the twelve W19 pairs, their fitted readouts and all test families.
Use all eight symmetries of the periodic square. Swap axes, reflect
either axis or both, with and without the swap. Transform the fork
frame and the eight velocity fields together. Velocities live on the
right and lower faces. Reversing an axis requires reversing the
corresponding signed velocity and shifting the edge index by one.
Check every transformed transport path against the original evolution
to absolute tolerance 1e-10 in float64. Check every transformed endpoint
against the recorded float32 panel to 1e-6. Use the same transformation
on the true scalar field. No interpolation, refitting or selection of
new cases. Rotated examples need not be typical of the training set.

Predict gradient magnitude directly and by applying the original
gradient operator to predicted density. Compute relative L2 error
per future. Report JEPA minus direct in percentage points, averaging
the two commands then the twelve paired seeds equally. Negative on
the learned route and positive on the derived route defines a strict
reversal. Require at least four of the seven changed orientations to
produce the reversal in **each** selected family to call it a common
orientation effect. Report all orientations, commands and exceptions.
Also count the original 924 six-seed choices per orientation for
each family. Compare to the 39 ordinary families that always reversed
at the original orientation. Report other families and sharp plumes
separately. Do not count symmetries as independent samples.

Check the identity predictions against W19 fields and all identity
subset counts against W70. Use an independent coordinate transform
and score calculation. Repeat from separate replay exports and a clean
bundle. Require new run identities and matching scores to 1e-9 points.
Verify a fresh database restore with no rebuilds, editable sources and
navigation to both input studies. Use isolated PostgreSQL, CPU only,
one math thread, two logical CPUs and 4 GiB per analysis client.

## Correction before completing the first transformed panel

The first attempt stopped on the horizontal reflection during the
first transport step. I assumed velocity was attached to the face
because flux crosses a face. In the [actual update](../../../examples/plume-world/code/simulate.py)
both the positive and negative velocities multiply density at their
own cell. Only then is reverse flux shifted. Thus velocity is
cell-centered. The one-cell shift above was wrong. On the first
ordinary step the largest discrepancies for reflecting x, y or both
were 0.04698, 0.05543 and 0.06363. Removing the shift gave zero for
those reflections and at most 2.23e-16 with axes swapped.

Use cell-centered vectors throughout. Reflect their component signs
and swap their axes with the scalar grid. Keep every threshold and
comparison fixed. Keep the failed commit and run for diagnosis.

## December 30 results

The [selected families](../../research/jepa-orientation.md) failed
the planned criterion. The correction passed the original transport
checks. The original orientation matched W19 fields and the W70 counts
for all families and both widths. A separate quarter-turn and diagonal
reflection implementation independently evaluated 98,304 scores per
export. The maximum discrepancy was below 1.56e-13 percentage points.
All 1,024 summary rows and the subset counts agreed.

The corrected study at 6f2bae3f, its clean bundle run and the project
ee5c235d prepared from independent replay inventories had different
run IDs. Both output files matched byte for byte. The study backup
preserves the failed attempt at 5a956541 and the corrected run.
A fourth PostgreSQL database restored both attempts with no rebuilds
and identical exported products. All three source restore commands
matched the saved revisions. The CPU JEPA suite passed 64 tests.

The installed workspace followed both research sources from each
working study and followed the Git parent to the failed revision
and back. The JEPA picker opened the editable study. The local guide
exercised 384 choices at both 1440 and 390 pixels. Refresh of 117
repositories left the 313 entries unchanged. The private archive
retains both source inventories, all four databases as dumps, the
failed physics assertion, code, scores, backup receipts and browser
checks.

### Reproduce

Use trusted W19 and W70 product exports from the same experiment
or their respective replays. Compare their manifest digests with
separate records. Choose an empty ROOT, a fresh OUT destination
and isolated storage. Use Python 3.12 with CPU PyTorch, SafeTensors
and NumPy. The code and notes are committed before the build.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ex=examples/plume-jepa
python "$ex/prepare_orientation.py" "$ROOT" "$W19" "$W70"
mkdir -p "$ROOT/project/notes"
cp docs/plans/single-computer-ai-research/w71-orientation.md "$ROOT/project/notes/protocol.md"
git -C "$ROOT" init -b orientation
git -C "$ROOT" add project code
git -C "$ROOT" commit -m 'Verify orientation on frozen plume models'
python -m tuldok_project connect "$ROOT/project" python "$(python -c 'import sys;print(sys.executable)')"
python -m tuldok_project plan "$ROOT/project" steps/orientation --save-review "$ROOT-plan.json"
python -m tuldok_project build "$ROOT/project" --review "$ROOT-plan.json" --yes
python -m tuldok_project products "$ROOT/project" --save-to "$OUT" --with-lineage
python "$ex/verify_orientation.py" "$W19" "$OUT"
python -m unittest discover -s tests -p 'test*jepa*.py'
```

The error array axes are width, orientation, seed pair, arm
(direct, JEPA), route (learned, derived), family and command
(continue, turn). Multiply the scores by 100 for percentage points.
In the CSV, swap exchanges axes before the indicated x or y reflection.
