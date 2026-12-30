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
