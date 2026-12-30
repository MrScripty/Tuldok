# B59 · Did the saved result point to the model it names?

## Reproduction and criteria

At d96dfbd2 the live exporter checks a benchmark's declared inputs.
The offline reader checks the inventory structure and verifies the
score files but silently accepts conflicting input declarations. On
disposable copies of the three [B36](b36-repeated-losses.md) lineage
exports, swap the recipe links for two models on the same seed. Then
separately remove the recipe link or point data at another named
output. Each change left both the two-subject case answer and the
cross-seed answer identical to the original. 18 silent acceptances.
The unchanged output trees still passed their digest checks.

Make both readers check the selected input names, references, output
selectors and subject recipe against the exact historical benchmark.
Use the same rule as the live exporter. Require rejection before
opening score files, identify the affected evaluation and subject,
and withhold partial reports. Apply to conditions and switches too.
Recheck selected link identities before returning. Test a v2 subset
that intentionally omits the upstream files, a constant without a
recipe, a working-tree change, a changed run ID during a read,
a named output and a v1 export. Keep the live exporter and the
database-free reader compatible.

Use fresh Git clones and hidden CUDA. Verify checksum lists before
and after. Check CLI and Python and require all 18 original refusals
on the repaired version, with exact answers after every repair.
Check that a separate change to unrelated payloads stays out of
scope. These are consistency checks only. The inventory cannot
authenticate who recorded a link or confirm that the named run
was consumed by the evaluator.
