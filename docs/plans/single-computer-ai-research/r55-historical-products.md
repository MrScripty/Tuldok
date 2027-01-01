# R55 · Take a historical fit and its actual inputs offline

At 7954f658, after continuing a fit that already has an accepted
successor, products --save-to still exports the accepted run. The
new result may need independent checks on another machine. A full
project backup carries unrelated work and private history. A matching
evaluation cannot identify a fit that has never been evaluated.

Allow products --from-run RUN to select one product by full ID or
unique prefix. Keep it independent of current definitions and plan
selection. List or save it without promoting, rebuilding or running
project code. Preserve --with-lineage for direct edges. Offer
--with-inputs for the original committed input chain and the same
selection through a Python save function. Use the existing traversal,
verification and inventory formats. Reject unavailable, ambiguous,
unrepresentable or damaged selections without switching to a current
run. Check the chosen identity against all recorded links and release
the project before large copies.

Test replacement of the selected run and upstream runs, damage, CLI
options, Python parity, adoption and incomplete history. Exercise all
five mapped continuations. Require the exact chosen model, recorded
dataset, digests and unchanged current selections. Compare all final
named tensors and validate all 316 measurements directly from the new
offline copies with the original trusted evaluators. No training.

## Result on 1 January 2027

All five continuations selected their original dataset. The three
latest choices used the CLI. The two earlier choices used Python.
Each preview and inventory contained exactly the requested fit followed
by its recorded dataset. The list of current products stayed identical
before and after each export. All five attempts to export an interrupted
parent without a product failed before creating a destination.

| CPU study | Step | Export bytes including inventory | Validation observations |
| --- | ---: | ---: | ---: |
| Decoder | 32 | 827,449,515 | 32 |
| Flow | 1,250 | 90,845,246 | 70 |
| Flow | 1,000 | 113,358,084 | 70 |
| Plume | 1,000 | 80,267,967 | 72 |
| Plume | 800 | 80,382,377 | 72 |

After closing the file digest cache, verify_saved_inputs checked both
trees. The copied training traces matched the exact remaining bytes
of the uninterrupted controls. Every named tensor digest matched the
[G30 controls](g30-intervals.json). Running each trusted evaluator on
the copied inputs with no database configuration reproduced the full
validation records including all 316 observations. Appending one byte
to each temporary trace then caused all five checks to refuse the
changed run. These are repeated measurements on the same CPU studies.
They add no independent seeds or GPU evidence.

## Recheck

Restore a post-continuation backup from the mapped-continuation-2027-01-01
archive with a fresh database, checkout and product store. Choose the
successful child by its full ID from the matching child record. See
[the selection rules](../../contracts/project-folder.md#saving-an-earlier-run).

```sh
tu products "$PROJECT" --json > before.json
tu products "$PROJECT" --from-run "$CHILD" --with-inputs --json
tu products "$PROJECT" --from-run "$CHILD" --with-inputs --save-to copy
tu verify-products copy --trace "$CHILD" --json
tu products "$PROJECT" --json > after.json
cmp before.json after.json
```

The local historical-fit-export-2027-01-01 archive retains replay.py,
r55-results.json, validation outputs and logs. The script uses the
original disposable profile paths. For another checkout use the same
committed evaluator, replace the fit and data paths with the two
directories under copy and compare to G30 by parent ID. Only modify
a disposable copy for the damage check.

The saved product, recorded lineage, selection, evaluation restore,
replay, CLI entry guide, offline Python evidence, benchmark origin
and adoption suites passed all 145 tests against the implementation
at 4eed942e. Ruff passed on the changed Python files.
