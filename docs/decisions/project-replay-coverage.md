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

## Evaluate each limit once

Previously `reviewed` read the union of measurements but walked the
same cases again for each receipt count and each titled objective.
`_Objectives` now owns the observations and decisions for one benchmark
in one inspection. Handoff needs only the number of misses. Replay can
ask the same object for the assessment. Only the display title is
excluded from rule identity. Reports attach their own titles, examples
and exact run selections. Incomplete decisions never acquire selections.

No cache survives the benchmark, including between two historical
plans in the same request. A fresh review must see edits, damage or
different producers. The catalog and publication checks retain their
own authority. Restoring separate calculation needs no migration,
receipt update or change to the public responses.

## Show the limiting case of a passing control

A count of zero misses does not verify a written maximum. The same
objective loop tracks the limiting value for a fixed bound. It
returns that case only for a complete pass across multiple cases.
A tie uses the first case ID in lexical order, independent of row
order. A paired target varies by case. The measured value alone
cannot establish which paired case came closest to failing.

The new optional field leaves the existing example list intact.
Assessment binds the exact case, group and producer through the same
selection builder as for misses. The CLI and both desktop views
present that field. Only opening a case requests more detail. Older
callers may ignore the field and newer readers accept its absence.
Reverting needs no storage, definition or receipt change.

## Keep an open example through a display change

Loading chart intervals can redraw Benchmarks while a case read is
in flight. The old render discarded the response container. The same
assessment can now recover its expanded objective lists and reuse
the panel receiving the case response. Weak keys use the objective
and selection objects from that assessment. A new assessment gets
new objects, even when it cites the same run. No result is reused
by name or run ID across assessments. Reverting affects only the
browser's open state.

## Inspect the report on Overview

The owner's [opening view](../plans/finding/reports/overview-replay.md)
uses the same resume operation as the other readers. A local file
picker handles separate receipts without interpreting project-supplied
links or enabling server-side path access. The operator chooses scope.
The embedded text and the chosen file each use the same check controls,
request and result renderer. A new file clears only the file result.
Both keep their own pending state and source label. No background comparison
runs during a redraw. The result carries its own selected targets,
panel coverage, file comparisons, measured counts and examples.
Benchmarks and Overview render the same objective rows. Expanding the
list of misses or file identities uses that response without further queries.
Overview and Train use one size limit and UTF-8 decoder in
`noteSource`. Each selection owns a lazy promise for the chosen text.
The optional local preview and explicit checks share those bytes.
Changing the selection replaces its controls and preview together.
A late read can only update the detached preview. The owner can
reselect the same path after edits. Every check still asks the
service to verify current local products. The Markdown display shares
the Git report renderer, keeps links inactive and falls back to plain
text for large notes. JSON is always shown as plain text.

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

## Return to the handoff after navigation

Each visit to Overview still reads the committed decision. Previously
leaving the view discarded the chosen local file and expanded checks.
Retain the owner's handoff card in memory during navigation. Restore
it after the same handoff text and revision return for the owner.
The original timestamps travel with the results. A session replacement,
an unreadable or changed source or a different decision drops the card.
No receipt or verification state enters browser storage or the URL.
An explicit check always calls resume. Reverting this change loses
the in-memory selection when the reader switches tabs.

## Read a receipt with an optional saved view

Train used to require a saved CSV view. Overview only checked
files, even when the author had selected rows. A benchmark receipt
therefore failed from Train and worked from Overview. Both now use
the same validation request, local text reader and receipt controls.
Train initially checked validation on selection. Two readers
then had to repeat that work for full checks. Both screens now
keep the file local until the reader chooses a scope. A single
selection owns its preview and comparison controls. A late response
cannot replace a newer selection. A session change drops the open
report. The first checked study passes its existing response to
the paging and rebuild controls without another inspection.

The existing resume reader chooses the view from the validated study
blocks. Reuse its one parse, one inspection, checked products and
original filters. A missing optional view permits an ordinary
comparison. Never retry refusals or infer the final scope. Study
reports still offer their existing paging and review controls in
Train. Paired case notes still verify the individual observation
before enabling follow-ups.

No catalog change, new permission, storage or document migration.
Clients with the old contract can keep the explicit view and plain
checks. Deploy matching desktop assets and service together. Revert
the assets before removing the optional value from resume.
