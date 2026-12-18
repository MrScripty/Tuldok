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

## Count observation rows at the point of comparison

File inspection now keeps a verified output's digest, optional number
of observation rows and any requested CSV bytes together. The role of
the output is decided there. Previously the receipt builder classified
the same output again. CSV readers and trial comparisons now use the
same captured output. The count comes from the decoded values array
used for the normalized digest, with no additional disk or database
read. It includes null entries. Only the selected files contribute,
even when two historical selections share verified products.

The receipt check exposes that total on a selected match. A partial
match may cover only validation. Publication, objective success and
independent production still need their own evidence. Older clients
can ignore the field. Reverting the display and capture changes
requires no data migration or receipt rewrite.

## Let a project analyze the checked observation rows

A Lab recipient requested nine exports after verifying nine results.
Current measurements can change between requests, particularly when
checking historical products. With `observations` the same capture
retains the decoded array until the selected files have all matched.
The analysis receives those rows directly. No stored copy, second read,
new execution authority or project code runs inside the comparison.

This is optional on the existing inspector operation. The 2 MiB limit
applies to the sum of original result document sizes. It bounds the
extra data kept across files and leaves room in the agent response
for the plan and assessments. Normal response limits still apply.
On older installations omit the option. Existing requests, receipts,
stored projects and default desktop reads need no migration.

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

## Inspect the report on Overview

The owner's [opening view](../plans/finding/reports/overview-replay.md)
uses the same resume operation as the other readers. A local file
picker handles separate receipts without interpreting project-supplied
links or enabling server-side path access. The operator chooses scope.
A new selection clears the previous check. No background comparison
runs during a redraw. The result carries its own selected targets,
panel coverage, file comparisons, measured counts and examples.
Benchmarks and Overview render the same objective rows. Expanding the
list of misses or file identities uses that response without further queries.
Remove the controls to return to the read-only report. The receipt,
project and service contract are unchanged.

## From an objective to a prediction

The old report kept the case label and measured value. Opening the
ranked inspector separately meant choosing the subject again and
risked inspecting a later run. It also opened the trace file a second
time after verifying the product. A file could change between reads.

Assessment now derives each complete example's selection from the
already checked subjects and measurement groups. Desktop, CLI,
Python and agents submit it to the existing case inspection operation.
The locked inspection validates both subjects from its definitions,
checks the selected producers and captures optional prediction bytes
while verifying the product. It applies the same trace and lineage
rules to ranked and direct reads. Only the direct lookup limits the
query to a single case before paging. Count repeated IDs across every
group before choosing the exact group. An old run displaced locally
cannot be opened as current. The displayed snapshot lasts only for
this report. No ongoing verification or new stored identity is needed.

Rollback can remove direct selection from the readers and use ranked
inspection again. Keep the report and recheck producer IDs manually.
Catalog scheduling, approvals and historical product selection stay
with their existing owners.

## Report independent outcomes separately

A receipt compares the named local outputs with recorded digests.
An assessment compares registered statistics with the published Git
summary and evaluates objectives on the local rows. A study can have
a receipt without a published summary. The file status also tells
the researcher when a local summary has unsaved changes. None of
these decisions establishes the others.

Previously the CLI called the summary outcome reproduction even next
to a successful file comparison. Overview omitted the entire assessment
when no objectives were declared. It now uses the same summary labels
as the study listing and Benchmarks. The status and reason come from
the existing assessment in the receipt response. This introduces no
new read. Reverting the presentation leaves the stored evidence,
JSON fields, standalone assessment and exit codes unchanged.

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
