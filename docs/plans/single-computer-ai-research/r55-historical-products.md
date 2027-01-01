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
