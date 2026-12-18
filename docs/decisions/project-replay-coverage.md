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

## Checking the whole receipt

In the [module repeat](../plans/finding/reports/module-variant.md#independent-repeat)
one recipient stopped after validation. All three separately checked Git
sources when the author's private run history was unavailable.

The shared citation check now applies to offline summaries, export
and replay. History can still diagnose a missing citation without
claiming to verify it. A receipt needs citations for each declared
target and none outside that set. Only the reviewed plan knows the exact
subjects and output names. Replay rejects missing and extra entries for
the selected targets there. Previously the offline check lived in the
summary reader and replay could ignore extra citations.

The receipt comparison publishes the fingerprint it already compared
with the receipt and derives a whole-receipt file match from the existing
selection result and panel coverage. No additional Git read, source scan,
product check or plan. The CLI formats read-only previews from the
caller's paths. It never carries local credentials or approval options
into a suggestion. Summaries stay disconnected and unchecked.

## Share measured counts

In the [repeat](../plans/finding/reports/checked-repeat.md) all three
authors had correct observations. One copied a wrong count. Only one
requested a structured count and it stayed outside Git.

The build command points to handoff from its successful review. It
does no extra product inspection. The author chooses the panels.
Assessment selects absolute upper limits and measures each benchmark
once per handoff. Replay uses the same receipt fields for automatic and
explicit selections. The writer and reader share one table renderer.
The existing Markdown scan returns any marked table with the receipt.
A discrepancy invalidates the document even offline. Removing both
markers makes the text ordinary unchecked prose, as in older notes.
For clients without count support use plain JSON evidence. No catalog
or execution change is required.

## Compatibility

No receipt format, saved study, catalog record, database or approval changes.
Regenerate malformed receipts from their original verified runs. Older
clients could ignore extra citations. On rollback validate the citations
separately and check the individual panels before claiming a full match.
The existing state and exit status still describe the selected files.
Clients that require coverage must check for the field. Old versions
can replay the same receipt with explicit final selection. Reverting
the readers and comparison together restores the former display.
Lab's decision command refuses to conclude on a missing coverage field.
