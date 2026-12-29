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

## Verified on December 29, 2026

At 68a7f3e5, [the Python API](../../contracts/script-v1.md#record-the-design-of-a-recipe-family)
is used by the nine plume generators. We generated all 18 quick and
full projects at b50f8714 and again with the new API. Each passed
the folder check. The 696 files outside the manifests were byte
identical, including all 406 recipes. The manifests matched after
excluding the new project IDs. Following each of the 310 design
links reached the expected one of 96 seed roots. All 486 comparison
links stayed within a seed.

The local crossed study replayed W48 at full size on CPU PyTorch
2.14.0 with one thread per launch, at most two launches, CUDA hidden
and isolated PostgreSQL 16. At private revision dec2fac the workspace
had 16 built recipes with no edges, groups or comparisons. After
adding design metadata in 685ea5d, `v1.Project.call("map")` exposed
two groups, 14 parent links and 24 matched comparisons. We checked
each against controls generated independently from the crossing of
initialization, sampling stream, batch order and objective.

Starting at `jepa-s227-w233-reverse` and moving toward the root gave
`direct-s227-w233-reverse`, `direct-s227-w233-original` and
`direct-s227-w227-original`. These steps successively restore the
objective, batch order and sampling stream. Each fit uses the same
dataset. No other model supplies its weights.

The plan required zero steps after the edit. All 33 product records
and both exported inventories matched. The crossed verifier compared
the probes and forecasts exactly to W48 and the four overlapping W19
fits. It produced the same report on both exports. These are repeated
observations of the earlier runs. Keep them out of pooled estimates.

The private `recipe-design-2026-12-29` archive contains the Git bundle,
reviewed plan, products, map reads, per-model paths, generator checks
and verifier outputs. The recipe design, JEPA, first update, components
and Python v1 suites passed 36 tests. The documentation example also
ran without a database connection.
