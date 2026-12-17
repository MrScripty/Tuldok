# Report what the replay checked

The [Lab repeat](../plans/finding/reports/finished-repeat.md) exposed a
gap between matching the selected files and checking the final finding.
One reader stopped after matching 72 validation values. Two earlier
authors reported 12 half-step spatial misses where 13 occurred.

## Decision

The existing replay comparison owns both panel states. The reviewed
targets determine selection. The comparison checks every declared
output and subject, then partitions the differing files by target.
The CLI, agent operation and Python interface receive the same
[coverage](../contracts/project-folder.md#portable-comparison).
A pending plan leaves both selected panels unchecked. A final product
already on disk cannot change an omitted panel into a match.

Assessment owns case counts. A complete objective gives the number
of misses across all cases even when it returns only ten examples.
Incomplete and pending results leave that number unknown. Desktop
and terminal present these totals. Neither counts examples or reads
the product files again.

The project's evaluator owns pairing, thresholds specific to the study,
fallbacks and interpretation. Lab checks the exact trace bytes it reads
against the receipt after the public replay has finished and released
its lock. This closes the gap between verification and use without a
second project inspection. Tuldok never executes a receipt-supplied
analysis or infers which panel an arbitrary written claim describes.

## Compatibility

No receipt, saved study, catalog record, database or approval changes.
The existing state and exit status still describe the selected files.
Clients that require coverage must check for the field. Old versions
can replay the same receipt with explicit final selection. Reverting
the readers and comparison together restores the former display.
Lab's decision command refuses to conclude on a missing coverage field.
