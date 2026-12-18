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

## Open a report without guessing the document type

Two readers tried benchmark reports in the paired case picker.
Train sent them immediately to the case-only operation and both
readers had to choose the files again. One picker now owns the
local preview and explicit checks. Train and Overview request the
same report inspection through resume. Both use the returned
decision and the same action for a linked follow-up.

The project reader recognizes the replay and decision blocks in
one pass. Delivery review uses the same decoder without opening
products. The case inspector compares the exact pair, verifies the
recorded observation on a match and supplies the existing rebuild
plan when missing. Explicit case reads and report reads share that
inspector. Study views use the existing optional view path. A bad
block ends the request before inspection. Historical selection,
builds and manual tables retain their own explicit operations.
No change to the catalog, database, approval boundary or file formats.

Old instructions may name either former picker. Use **Choose file**
for both, then choose the scope. Existing strict clients continue
to work. Update the service before the desktop. Roll back the
desktop first, then remove the opt-in report flag if needed.

## Open a known report or let the reader choose

Previously Open report always started a local file picker. Train and
Overview already shared the owner’s explicit request for committed
experiment notes. Train now uses that selection for Open report.
With no report it displays the list. Given a report from that list
it opens that exact object and focuses its question. Both use one
study card and the same explicit validation action.

A question in the chooser now calls the same selection action as
a related report link. Previously each question could expand its own
study and expose an identical check button. Only ordinary notes
expand independently. A validation action must still own the selected
report when invoked. Returning to the list restores focus to the
question by report identity. Closing a direct report restores focus
to the earlier evidence. Reverting the single-selection change brings
back independent expansion without changing the saved reports.

The project reader already associates a report with its declared
experiment targets. A checked study can offer links to other loaded
reports on those steps. The link implies no matching run, hash or
claim. Discovery is bounded, so this list can be incomplete. Refresh
retires old links. Neither the question nor a path authorizes a read.
The local file shortcut keeps its original permissions and preview.
Sessions without project note access still open the file picker.

A Lab author cited a validation receipt from an experiment README.
The link used to show a path only. For rendered experiment notes,
compare literal Markdown destinations with the relative paths of
studies already in this Git listing. An exact reference offers the
same named Open report action. The workspace never requests a file
from a Markdown destination. Images, external URLs and unavailable
reports provide no action. The source note and selected report together
identify the button to focus on return, even if several notes cite
one study. Refresh discards both identities. Remove the citation
buttons to restore the previous plain display.

This is a desktop change. No API, migration or file format changes.
Reverting the workspace restores the former button labels and separate
project browser. Existing reports are unaffected.

## Return to a checked receipt

Train keeps the previous completed inline receipt panel alongside
the active selection. The panel owns its original file, scope,
rendered evidence and check time. Returning moves the existing
panel back into view. The name is a label only. Every selection
starts unchecked even when its name matches. Explicit verification
clears the previous timestamp on that panel before making a new
request. Only a completed comparison sets the time again.

Retention is limited to one previous comparison in the signed-in
page. An unfinished check or refusal never replaces it. The
session change handler discards both selections. Case actions
and study rebuilds use their existing checked decision and approval
path. No browser storage, URL, catalog, plan or service changes.
Revert the desktop changes to return to single-selection behavior.

## Choose prediction files from the checked comparison

A plain receipt named the producing runs but had no route to their
predictions. Studies and follow-ups opened the right CSV, then
requested the current project product list to populate baseline
choices. That list can include newer experiments and final outputs.

The project comparison already supplies the matched state, validation
targets, local producers and named CSV outputs. Train and Overview
use one selector over those fields. On a match it carries only those
validation run IDs and output names to the existing CSV reader,
along with the return destination. The same selection supplies the
baseline choices and survives filtering. The service verifies the
requested producer when reading a table. Returning restores the
previously checked report. No new report check is implied.

Opening a file from a run remains exploratory and uses the product
list. Session changes drop table state. No catalog migration, new
endpoint or change to permissions, checksums or evidence formats.
Reverting the desktop restores the former choices and removes CSV
inspection from ordinary receipts. The explicit CLI selection remains
available.

## Reuse column names within a comparison

The prediction form previously asked for another preview to learn
a control's columns even if the reader had opened that file. The
validation choices now belong to one checked comparison object.
Redrawing that result preserves the choices. A new check creates
a different object, even at the same scope. Closing the session
drops the views that keep these objects alive.

Saved tables and requested previews supply column names only for
a matching run, output and file SHA-256. Unknown columns still need
a preview. This shortcut supplies the form only. Pairing, filtering
and paging still request the actual rows and check both producers.
Direct run exploration keeps its own product choices. Revert this
desktop change to request the extra preview again. There is no
stored data or service contract to migrate.

## Select both prediction roles on the checked report

Opening one CSV implicitly made that file the selected side. The
reader had to know this before choosing a file. The report now
offers both roles together when several validation CSVs are
available. Both choices begin empty. Neither output order nor a
name establishes the intended scientific control. The reader may
choose one file twice when it contains two prediction columns.

The selection belongs to the same comparison as the column names.
Opening either a single file or a pair sends the same eligible
choices to the existing inspector. The pair initializes its baseline
draft with the chosen run and output. The inspector owns column
matching, requests and filters. The service continues to verify
both producers and compute the paired outcomes. No evidence is
written or approved by choosing roles. Removing the pair controls
restores single-file navigation without migration.

## Inspect outcomes from a saved prediction comparison

One [reader](../plans/finding/reports/experiment-notes.md#independent-review-of-the-rebuilt-study)
paged through a validation study 17 times to find four errors. Keep
the saved view intact for reading and review. Use the ordinary
prediction filters in both the exploratory table and the saved view.
Only offer direct inspection when both local producers, output names
and SHA-256 digests agree with the checked validation files. Take the
column mapping from that comparison. Use the same match rule for
remembering the columns and restoring the pair.

An explicit filter asks the table reader to check the selected
products and compare those rows. It does not verify the whole
receipt again or change the author's control selection. Returning
restores the prior evidence. Rechecking the study still asks for a
fresh inspection. Existing saved files and service contracts remain
unchanged.

## Cite prior studies from a decision

The case receipt captures a pair of local producers. A prior diagnostic
may cite different runs of those same steps. Treating one set of IDs
as the other would lose provenance. Earlier readers could paste titles
and manual navigation instructions or append a later follow-up.
The first approach was ambiguous and the second changed the chronology.

Case drafting now accepts optional named references. ProjectDocuments
reads the named regular notes from the exact commit already reviewed
for the pair. The existing study decoder checks the receipt and
structured blocks. The resulting case selection contains arguments
for saved_case, covered by the case checksum. That operation still
owns the individual comparison and refusal on change. Train, CLI
and Python use it directly. The catalog, planner, execution and
approval rules are unchanged.

Receipt review now returns a named record shared by offline summaries
and export. Export checks references against the same inventory of
parsed blobs it already holds. Working files, current products and
Git assertions remain separate. A match for one comparison establishes
nothing about a second comparison until a reader checks it.

No database or manifest migration is required. The optional field
extends a closed case schema. Older clients can still check the
ordinary receipt but may reject the full extended decision. Keep
the previous client available for plain cases, or regenerate a plain
case with the new client before a rollback. Preserve the original
decision and its cited reports. Do not strip fields from a signed-off
case by editing the checksum block.

## Link a follow-up to a complete report

Previously a draft link read just the replay block. It could point
to a comparison missing a producer or an intact receipt embedded in
a damaged case decision. Export inspected the full document later.
The case reader now uses the same delivery decoder as export when
drafting either a new follow-up or a link to an existing one. It
checks the named document only. Export still resolves references
across the entire committed inventory.

For replay the reader checks the pinned bytes and decodes the report.
The existing comparison inspector owns producer coverage and local
file checks, once per requested comparison. This requires no changes
to files, approvals or the catalog. Valid links remain usable.
For a malformed link preserve the original record and add a new
follow-up citing a corrected report. Reverting this reader change
restores the weaker draft check. Keep export review in place.

## Return a study to its originating case

Previously the caller had to extract four fields and separately
identify a comparison. This allowed accidentally mixing the prose
from one report with the evidence from another. A committed study
now supplies both in a single named selection. The Git reader
resolves the manifest and the regular file at one revision. It uses
the existing project identity, code root, receipt decoder, producer
coverage and optional study checksum checks. The CLI, local Python
function and service use that reader. Train passes the checksum
of the study the owner saw. Opening the chooser shares the existing
experiment note request. No product checks or builds run in the draft.

The decision keeps a historical copy of the four fields and a hash
of the exact comparison. Changing the study cannot silently rewrite
that history. Replaying a changed file is refused. No schema change
to saved notes, catalog entries or database records is needed.
Older readers can use the existing follow-up and link blocks.
For a rollback use the manual form and existing comparison path.
Keep separate reports when the study lies outside the code root.

## Carry study requirements through every comparison

The linked path decoded the receipt but omitted the study's input
requirements when asking for a replay. As a result the plan omitted
the supplied input guidance and could miss a declaration that
contradicted the definitions. The definition digest checks remained
in effect.

The comparison inspector now requires the decoded study on each call,
including an explicit empty mapping for a plain case or receipt.
Direct, linked, selected and historical checks supply the study.
Only the receipt checker reconciles it with the reviewed input
bindings. Explicit local runtime connection remains optional.
Links keep their original target scope and do not automatically
load a table. This changes no persisted or API formats. Rolling back
loses the comparison check for linked requirements, so check the
study directly with older clients.

## Separate row selection from pairing

Some validation outputs contain both predictions and repeat IDs
across splits. Pairing by ID rejects duplicates to prevent spurious
joins. Readers tried unrelated columns as substitute IDs when only
a single-file inspection was needed.

The operation schemas share the exploratory selection rules.
The table reader applies conditions to parsed, checked rows before
pagination, whether reading a run or inspecting bytes captured by
replay. The browser sends column names and text only on submission.
A change of page keeps the filters. A change of filter starts at the
first match. The file count and matching count remain distinct.
Pairing still requires unique IDs. Control checks and saved reviews
continue to cover their original selections. No filter goes into a
receipt or changes its assessment. Older clients can omit the new
argument and page through the same file. No data migration is needed.

## Check a returned CSV before using its rows or columns

A simulated reply with a changed digest lost the column shortcut
but still displayed rows under a checked report. All exploratory
table requests in Train now enter one reader. For a report it binds
each reply to the selected run, output and checked file digest,
including the assigned roles in a pair. It accepts the whole reply
before either retaining column names or showing rows. The reader
also checks a proposed study review against the displayed pair,
including the original column mapping. A mismatch leaves the draft
unavailable and allows a fresh check. This uses fields already
present in the response and requires no extra product read.

The service still verifies the product bytes. The browser check
protects against a mismatched response, and does not authenticate
a server or validate scientific conclusions. Standalone run previews
have no prior report to match. Reverting this browser change leaves
the service and stored receipts intact but removes this refusal.

## Identify the incomplete input history

After a Git handoff the two readers saw the same generic message
for an absent cited producer as for incomplete local data. The
existing lineage walk already knows which chain stopped and
whether its root was verified. Receipt comparisons now expose
that reason and a shared explanation to all callers. The target
and subject come from the selected comparison so an unavailable
root can still be reported. No new query or product read is needed.

The general unavailable state remains authoritative. A missing
record and a rejected record both prevent a conclusion. Keep
the same limit on traversal and never report partial overlap.
The optional reason affects read results only. Older clients
can use the general state. Reverting drops the detail and leaves
the Git history, run database and scientific checks unchanged.

## Identify the observations in the ranked case list

A reader following a checked Lab study could read three significant
digits locally. Higher precision required trusting a table in the
author's note. The ranked case response already supplies each value,
the full group and the producing run. Use that response directly.
Share one display rule across the ranked list, paired results and
objective examples. Suppress an id group that only repeats the case
label. Keep every key when selecting the row or requesting its trace.

Train keeps a reference to its completed comparison. The case list
shows the producer from the inspected lineage. Only a matched study
with observations for this benchmark and subject can supply a run
for comparison. A different run prompts another check. This describes
local producer identity only. The original citation, input overlap and
scientific interpretation remain separate. Neither display requires
a new product inspection.

This change affects the desktop only. Reverting it restores compact
case labels and leaves the services, receipts and stored data intact.

## Draft a new decision from matched benchmark evidence

Previously only a paired CSV inspection could transfer its selection
to the study editor. A benchmark reader had to reconstruct targets,
counts and producer identity separately after checking the study.

Replay now takes the current producers from its existing comparison.
The same selection function binds those producers for the preview.
The desktop asks for no extra check until preview. The handoff
operation rechecks the selection once for Python, CLI, agent and
desktop callers. A replacement run invalidates the review even when
the normalized measurements agree. This detects stale selections.
It grants no authority to run work or certify an interpretation.

The two editors share the form and download behavior. A benchmark
draft is scoped to its source study and checked evidence. A new
decision is an ordinary validation study, so older readers still
open it. The CSV review format stays unchanged. Roll back by removing
the optional result and its consumers together. No data migration
or project changes are required.

## Include the committed decision in report selection

A returned Lab project showed the new decision on Overview but
offered only the original study in Train. Include the fixed Overview
path in the existing bounded Git read after named documents. Use the
same project, receipt and experiment target checks as a named study.
Mark this entry with `overview=true` so clients can label it without
knowing the reserved filename. Ignore other decision types and unrelated
studies here. Ordinary file selection is unchanged.

Overview continues to read the working project. The chooser shows
committed text and the revision it came from. Combining their caches
would risk labeling a working edit as committed. Reverting this extra
selection keeps the file available through Overview and Choose file.
