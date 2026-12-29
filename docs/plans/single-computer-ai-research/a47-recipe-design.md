# A47 · Record model ancestry while generating a study

## Acceptance checks before implementation

At b50f8714, the branch command records the design parent and a matrix
pairs same-seed controls. Generating a custom factorial grid in Python
leaves every model at the root unless the generator also builds the
links. Nine plume generators rely on a private helper in
`examples/plume-jepa/prepare_readouts.py`.

Give Python authors a reusable, offline operation on native recipes
before saving their project. The author names the ordered settings
that define the design and the reference level of each. Allow reference
levels that depend on the training seed. Keep one root per seed. For
every changed factor, connect the same-seed control that restores it
while keeping all other declared factors fixed. Restore the last
changed factor for the primary branch. Do not infer weight transfer,
independence or equivalence of other settings. Protect setting values
by default. Preserve human notes and refuse conflicting ancestry.

Check shuffled and sparse grids, repeated cells, missing factors and
controls, distinct JSON types, invalid seeds and settings, existing
links, unchanged inputs and stable reapplication. Use all nine plume
generators with the new interface. Compare the full and quick outputs
to the baseline, including the run, settings, sources, group labels,
benchmark and all relationships. Ignore only random project IDs.
Check the project validator and follow all paths to their seed roots.
In an isolated database, train a crossed JEPA design from scratch and
check the actual workspace map against the plan. Verify that adding
the design to an unannotated project reuses all fitted models and
scores. Keep these checks separate from new research evidence.
