# R41 · Which frozen weights did the analysis receive?

## Protocol before implementation

At cd32c14e a JEPA analysis can link to two exports even when every
weight in the analysis has been replaced. The project and revision
in an inventory identify potential sources. Check content equality
between committed analysis files and verified saved output files.

Add an explicit option to map-results and v1.map_results. Require
an exact analysis revision already in the Map. Check the complete
set of committed inventories, their separately supplied digests
and every output tree in each copy. Consider all declared source
files, excluding the inventories. Count matches by content, including
renames. Preserve multiple possible producers, flag missing matches
and keep file paths out of the Map. Group duplicate files from one
run together. Never equate equal bytes with proof of copying,
execution or scientific validity. Keep ordinary mapping unchanged.

Require preview and repeatable publication, refusal on stale or
unrelated inputs, failure without side effects on changed or unsafe
files and a clear statement of scope in the browser. Check a renamed
file, two possible runs, a modified input with the same inventory,
a moved checkout, a dirty tree, bad digests, missing copies and a
damaged sibling. No project code or database for matching.

Check both W74 projects and the stopped revision against the W19
and W72 exports. Independently hash the committed and saved files
and compare complete sets of producing runs and counts. Expect
the 24 probes, scenes and the width scores to match. Inspect any
additional matches. Check the study in the native desktop Map,
including returning to the earlier study. Use CPU only. This is a
provenance check and carries no speed or human usability claim.
