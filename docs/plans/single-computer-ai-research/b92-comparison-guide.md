# B92 · Recover a validation comparison from the saved design

## Decision before implementation

At de3bdd45 the offline seed reader requires a benchmark, metric,
seed key and ordered arm labels. The B42 exports include a design in
the Git tree at evaluation time. The three original designs expanded
to byte-identical recipes and validation definitions in a preliminary
check. The study recipient should not have to infer assignments from
names or know whether window, scatter and gated use numeric labels.

Add a saved matrix route to the seed CLI and Python interface. Given
the project, export and repository-relative design name, use the
evaluation commit and historical templates to recover the validation
metric, control, candidate names, seeds and subjects. Require an
unambiguous validation panel or an explicit benchmark. Recreate
the generated definitions and match every byte. Verify all input
trees and fit links, including earlier fit revisions. Keep explicit
selection for ordinary comparisons. Refuse drift, partial coverage,
unexpected assignments, ambiguous metadata and missing lineage.
Never read current edits as the historical design, execute project
code, open a database, inspect final results or claim compute
compliance, independence or a scientific pass.

## Comparison before timing

Start each method with the same B42 project path, saved directory,
trusted inventory digest and design filename. Identify the primary
validation question. Return the ordered run IDs and fit IDs, direction,
mean candidate score minus control score in the metric's units,
effect per seed, number of cases worse and five worst affected cases.
Require exact identities, order and counts, absolute numerical
agreement within 1e-12 and zero changed source files.

Compare with the ordinary explicit Tuldok reader after resolving the
labels from Git, and direct Python using the same historical lookup
and full output and input verification. Include lookup, reduction and
answer encoding. Also measure a prepared Python reader with labels
already supplied, separately. Use trusted stable archives, clear
process digest caches, keep filesystem caches warm and omit imports
and writing the readers. Rotate all 24 method orders after one warmup
per method. Reverse study and method order in a separate pass. Run on
CPUs 4, 6, 8 and 10, one numerical thread, 4 GiB and no swap with
CUDA hidden. A speed advantage requires 10% lower median time than
the fastest applicable control on both passes. Report misses. Count
manual fields separately. These are automated CPU pilot tasks, not
evidence of human performance or full candidate acceptance.
