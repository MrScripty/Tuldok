# One inspection for one comparison

Local decision for the definition-first project engine. Follow the
[display rules](project-display-reads.md) for browsing and the
[approval rules](project-plan-review.md) for execution.

## Where the work went

The CLI, agent service and v1 Python already shared replay. Inside that
module a receipt with final results made two complete recovery plans.
Each plan read the current definitions for graph construction, status
and review coverage. Replay read them again for dependencies and output
names. Status and replay both materialized and verified the same archive.
Each manifest and definition lookup also rediscovered the repository.

One locked read now constructs one inspection. The planner checks the
union of requested targets once. For a receipt it also projects the
validation graph with the same status and estimates. This graph has no
authority to start work. It identifies the exact subset of inputs for the
validation fingerprint. An edge from validation to a final step still
blocks sharing. Validation-only replay never requests the final products.

| Decision | Owner |
| --- | --- |
| Which targets, dependencies and actions apply | The ordinary planner and its existing graph rules. Comparison review uses committed recovery. |
| Which facts can be shared | A fresh builds.Inspection owns definition text and documents, the proposed source archive and captured command dependencies for the locked project. |
| What the review binds | build_requests.covered_references includes environments, models, tasks and recipes in addition to executable steps. The planner keeps the usual review identifier. |
| What must be true of Git | Snapshot validates archive integrity. Replay checks the current code route, revision, tracked changes, committed manifest and exact definition hashes. Literal file lookups share a tree listing in groups of up to 64. Each blob keeps its size and object identity check. |
| Whether evidence matches | Replay checks required subjects, run identifiers and named files and compares bytes or the original benchmark observations. A scientific conclusion still requires assessment. |

A reported count used to live only in the author's analysis or prose.
Replay could match every output while the count was wrong. For an
explicit count, assessment now requests the union of the objective and
receipt metrics once per selected benchmark. The existing objective
evaluator owns the per-case limit and completeness rules. Replay owns
the selected panel and file state and compares both recorded integers.
The CLI, script, agent and study views present that comparison. A
plain receipt introduces no extra observation query. The optional
[receipt field and rollback](../contracts/script-v1.md#record-a-case-count)
leave the project definitions and storage unchanged.

Every recorded runtime is checked, even for two subjects of one benchmark.
A runtime can reject a different module search. Successful verification
of a clean archive supplies the same declared dependencies as a portable
capture. Reuse requires the identical archive object and reference.
Edited proposals, serving commands and estimate commands cannot supply
this result. A fresh request, approval, worker or post-build inspection
must obtain current facts. Changes outside the project lock are possible.
Checking the checkout again before replay catches edits during planning.
An inspection does not freeze the filesystem.

## Adding a reader

Choose stored metadata, display freshness or a reviewed action. For a
comparison, pass the whole selection through replay. Compute new output
views from the existing reviewed facts. Keep inspections out of session
objects, public schemas and saved plans. A cached display cannot approve a
build. A declined build keeps previous evidence.

Add a test with real products and two overlapping selections. Count
status calls, archive verifications, command captures and definition
reads. Exercise a refused caller and an edit between calls. The Python
and service tests enforce one status and one archive on a clean handoff,
a fresh inspection on the next call and no work for a refused service
caller. Snapshot tests cover literal paths, missing files, oversized
inputs and damaged blobs. See the [measurements](../plans/finding/reports/replay-cost.md).

## Compatibility and limits

The receipt, database, project files, permission model and catalog are
unchanged. The catalog retains its own publication and recovery rules.
The project engine still checks product trees and observations separately.
The UI still loads study panels independently. This change shares no
facts between HTTP requests. Revert the comparison change as a unit to
restore separate reads. Existing receipts work in either direction.

## Inspect ordinary step outputs before writing an evaluator

A researcher could read individual files or implement a benchmark
reader. The digit benchmark added a project-specific evaluator to expose
classification errors. The earlier scripts already produced CSV files.
A reader needs to see what changed even before designing an assessment.

* The existing run and product operations expose named step CSVs.
  Listing and reading share [step_outputs.formats](project-step-figures.md). Train only reads a
  table when selected. The caller chooses the case ID, shared reference
  and two prediction columns. The CLI, Python and Train use the same
  inspect operation and [contract](../contracts/script-v1.md#ordinary-csv-outputs).
* builds.inspection_product resolves the recorded run and product for
  the file viewer and table reader. A pair shares one project opening.
  Loading full run details for each file would also check unrelated
  orphaned jobs twice. Inspection fetches no stored environment values.
  Read files after releasing the lock. The integrity walker captures
  selected files as it hashes them and checks the recorded tree. Never
  parse an independently reopened copy. Read each selected product once
  per comparison even if both predictions are in one file.
* output_tables owns CSV limits, validation, pairing, counts and error
  fractions. It compares classification labels literally, reports
  unmatched cases and rejects duplicate IDs and inconsistent references.
  It cannot establish whether two experiments used equivalent data.
  The existing benchmark path still interprets authored metrics, groups,
  tolerances and scientific objectives. No generic result is published.
* The UI renders the returned summary. Only the latest selection may
  repaint the table. A draft column choice cannot silently change the
  comparison being shown. The filter and case can survive a trip to a
  producing run. Keep predictions and choices local to the session.

No database or project file migration. Existing callers can ignore the
additional CSV names. Catalog runs keep their existing reader. Revert
the application change as a unit to return to file inspection and
assessed benchmark cases. Legacy products lacking a content digest
require a rebuild or adoption before table comparison. See the
[paired trial](../plans/finding/reports/walkthrough.md#compare-two-ordinary-csv-files).

## Recover a case on a second machine

A run ID identifies a local execution. A case note records each original
run and commit in the ordinary replay receipt. Its second block carries
the selection, reported observation and decision. After a rebuild,
replay resolves matching local evidence. The table reader uses those
runs and the saved choices, then recomputes the observation. The note
cannot supply paths, commands, authorization or proof of current evidence.

Previously replay called builds.products for each target after status
had already resolved and checked every current product. Each lookup
also repeated orphan cleanup. The inspection now keeps the scoped
products during the locked decision. Replay still checks subjects,
managed origin, run identity and output coverage. For a case selection,
FileCapture collects only the requested files in the product integrity
walk. Replay hashes those bytes and the table reader parses them.
A missing or different product cannot supply a local row. A fresh
request gets a fresh inspection. The UI keeps the explicitly requested
reply across redraws and labels when the match was checked. Editing
text invalidates a draft, and opening another note supersedes the reply.

The catalog, benchmark assessment, persisted definitions and replay
schema are unchanged. Roll back the application as a unit. Older clients
can still read the Markdown and use the standard replay block. They
cannot restore the interactive selection. See the [case note contract](../contracts/script-v1.md#validation-case-notes).

## A proposed command from a case

The original note reader queried both run records again after replay
had already verified the current products. Returning its inspection
to the caller inside the locked read lets the table use those products
and the variant use the same definition text. Only the public record
leaves the service. Tests forbid a second product or definition lookup,
count the status and file checks, and compare the recovered table to
ordinary output inspection.

The three clients supply an argument array, question and destination.
Only case_variants constructs the derived step. It replaces the command
in the original run text, preserving numbers outside the command without
rounding through a browser or Python float. The new description links
the source and control to the decision. An explicit preview checks
current evidence. Editing fields remains local and invalidates that
preview. Keep is an independent edit decision. It rechecks evidence
and binds the exact note, runs, proposed definition and changes to the
review. Both actions use the store's create-only validation. Only Keep
stages an edit. No new approval or execution path exists.

The operation applies to ordinary steps. Recipe branching has its own
lineage and settings-file behavior. Benchmark branching also handles
subjects, assessment and removal of earlier evidence. Catalog release
and approval rules remain separate. Roll back the application change
as a unit. Kept variants are ordinary step definitions and need no
schema migration. Existing notes and replay receipts remain readable.

## Recorded decision on Overview

The file picker used to be the only desktop route. A recipient needed
its location and a local comparison check even to read the author's
reasoning. The optional saved decision now uses the filename supplied
by case_notes at download. Discovery reads that one regular file through
the existing note reader. Absence is normal. An unsafe file, damaged
block or wrong project remains an error. No directory search, database
index or new definition is required.

The service already knows its project ID. Discovery checks both blocks
against it without waiting for the project lock, opening the store or
checking products. The separate workspace inspection retains its own
checks. Overview and Train share one comparison component. The browser
shares an in-flight capability lookup and retains the recording for
one visit. Re-entering Overview reads it again. It is always labeled
unchecked there.

Check local evidence takes the lock, rereads the file, requires the
same decision checksum and delegates to the existing replay inspection.
A replacement cannot select a different case silently. A completed
check describes a snapshot. Variant review and Keep retain their own
fresh checks. Other note names still work through Train. Rolling back
the application leaves ordinary Markdown and project data intact.

## Recover the comparison from Train

Checking a case already produced a reviewed plan. Discarding that plan
forced recipients to reconstruct the pair or repeat the inspection
through resume. Return that plan as rebuild only for missing evidence.
A match or difference has no rebuild action. Unchecked discovery has
no plan. Command steps without recipes also skip model serving and
model filters on Train.

The case view and drawer subscribe to one check. Each view accepts
only its latest selection's reply. The URL identifies the note by
checksum. Only the current visit holds the file and review. After
reload the recipient must reopen the note. Connecting a runtime or
returning from a completed request checks the note again on demand.

Ordinary plans and case plans share the command display and request
controls. The [request decision](project-plan-review.md) owns the fresh
checks for submitting, approving and running. Reading a plan grants no
permissions. No new catalog record, persisted plan or migration is
needed. Reverting the case controls and extra result fields leaves
the CLI resume route and existing request history available.

## Separate a reported follow-up from the original observation

The original proposal outlived its investigation. A diagnostic found
shared neighbors, but the exported predictions were identical before
and after the diagnostic. Treating an equal CSV as confirmation of that
later claim would be incorrect.

Keep one case note. Append an author's account and a plain-text citation
to the later study. Each entry binds to the previous checksum. A changed
sequence invalidates the previous selection. Git owns revisions, including
the ability to see removed entries and resolve competing edits. A copied
earlier prefix is a valid older decision. No index or database flag
tracks whether an experiment is finished.

The replay reader scans the requested Markdown blocks together.
Case notes own interpretation and use the same schema for drafting
and reading an entry. Discovery still reads one note without opening
a project or checking products. The CLI, Python and desktop submit
the same inspect-only draft operation. The desktop shares the preview
and download form for both kinds of draft. Reading, editing or citing
a report cannot expand the original approval or trigger a build.

Older applications ignore supplementary blocks and can replay the
original case. Keep the updated Markdown when rolling back. A new draft
from an older application may omit later reports. Inspect the Git diff
before replacing an existing note.

## Bind the receipt to the verified product

A receipt used to ask for output hashes after build status had verified
the whole product. Replacing a file between these reads let the receipt
cite the replacement. Capturing a CSV for case inspection only covered
that CSV. Other files, including benchmark measurements, could still be
opened twice.

Replay now selects the requested outputs before the existing product
walk. Integrity returns the requested leaf hashes only after the whole
tree matches. Replay keeps ordinary hashes and requested CSVs. For each
benchmark subject, it normalizes the verified results bytes within the
same walk's decision and discards the raw data. The original size bounds
apply. No path is reopened to make a receipt. A later decision checks
the tree afresh. The returned path can change after verification, so
consumers still need to check it before use.

No receipt or stored hash format changed. Older clients can read these
receipts. Reverting the change restores the race. Keep products fixed
during inspection on those revisions.

## Show what a match establishes

File comparison previously ended at the receipt digest. A recipient
needed a separate assessment and another dependency inspection to
learn whether the study passed. One replay now returns three answers.

| Question | Authority |
| --- | --- |
| Do the selected outputs agree with the receipt? | Replay checks file digests or normalized benchmark observations. |
| Do the registered statistics agree with Git? | Assessment compares local measurements with the published CSV at the reviewed revision. |
| Did the prediction hold? | Assessment applies the project's per-case rules to the local observations. |

Build status retains the inspected entries on its short-lived inspection.
The ordinary assessor and replay use the same report function. Replay
supplies the selected definitions and commit already checked under the
project lock. There is no second product walk or benchmark lookup.
The separate assess operation starts a new inspection. An explicit
benchmark selection with criteria is required to include a report in
replay. This adds summary and observation reads for those targets.
No commands are taken from notes or citations. Review, permission and
catalog ownership stay unchanged.

Overview uses an already loaded report and never infers a miss from
file differences. The benchmark table and drawer share one display
selection. A sole declared statistic is the default until a user selects
one. Assessment names its own fixed fields. The project still owns the
evaluator and metric definitions.

The response adds assessments to resume and statistics to assess.
Reverting the presentation and service together restores separate
checks. Definitions, receipts, summaries and local stores need no
migration. Keep the verified output capture fix on rollback.

## Select one report from a case history

A case match checks the original validation tables. Historical prose
can refer to later studies with different inputs and conclusions.
Inferring a receipt from prose is ambiguous. For example, an author
cited the initial counts and a later study independently audited
the prediction. Preserve the prose and let the author choose the
comparison explicitly.

A new optional Markdown block ties a committed receipt path and
SHA-256 to an existing numbered report and its checksum. Git still
owns the receipt. The note carries no second definition, result or
command. Each report accepts one link. The decision checksum includes
all links so a changed selection invalidates the prior Overview.
Discovery still reads one note without a product inspection.

The case reader validates the link and selects the receipt at a
specific Git revision. Replay checks the receipt against the project
and returns the same inspection to supply the studies and labels for
display. Reject a different reviewed revision. A local result checks
only that receipt. A match cannot verify the author's interpretation.
The UI shares the existing assessment view, request controls and
recovery plan. The drawer identity includes the report number.
The desktop export preview reads each distinct linked receipt once
at the export revision and adds producing commits to its usual
history check. Broken links produce warnings. No product checks are
needed to inventory the export.

All operations use existing inspection authority. Runtime connections,
requests, approvals and publication retain their own boundaries.
The catalog supplies identity and permissions. It holds no copy of
the case history. The project owns the analysis and receipts.

No migration is required. Older readers ignore the optional blocks
and still check the original pair. Use the individual receipt on an
older client. Keep the full note when reverting software. Git review
establishes authorship and detects omitted blocks. Checksums alone
cannot do that. See the [public contract](../contracts/script-v1.md#check-a-linked-report).

## Keep the measurement with the comparison

The two original digit diagnostics emitted identical prediction files
and different neighborhoods in local logs. Verifying those files
could never establish the shared votes. The project now measures
the overlap as three aggregate values under the ordinary assessment
contract. Tuldok has no knowledge of digits or neighbor selection.

When a receipt is ready at authoring time the follow-up operation
derives the new number and checksum from the parsed history. It
uses the same link writer as an existing report. The author no longer
has to save an intermediate note, parse it again and choose a number.
Prose alone stays independent of the project lock. Only an explicit
comparison path needs a project and a Git read. Neither draft inspects
products. A rejected link yields no partial note.

A matching single statistic used to return only a count. The desktop
and CLI would have needed another lookup to show the two values that
had just been compared. Assessment now retains that pair when there
is exactly one comparable statistic for the metric and no differences.
These values can differ within tolerance. They convey no provenance
guarantee on their own. Keep the assessment state and coverage visible.
The existing difference samples and comparison rules are unchanged.

Both additions are optional. The note format and publication remain
unchanged. Earlier clients can use the two original drafting operations
and read the published summary. Rollback needs no data conversion.

## Comparing exploratory work with Git

Three digit authors each recovered output paths and compared bytes
themselves. That left each author responsible for choosing the same
files as the handoff, checking original integrity and noticing a
changed invocation. A partial file match could look persuasive.

The project now accepts two sources for the expected hashes. A
recipient supplies a portable receipt. An author explicitly selects
local runs. The project resolves the original steps, checks their
execution declarations and verifies the original products. A single
locked inspection retains the execution decision per producing run
and the file digests. It reads a displaced trial once and reuses a
current product already checked by status. The facts expire on return.
Ordinary CSV browsing never requests this comparison.

Both paths use the same recovery review, file comparison and scientific
assessment. Each file verdict is computed there once. The CLI and
desktop display those verdicts and the overall result uses all of
them after checking coverage. Only matching committed outputs can produce the same
receipt as evidence capture. The original working files stay exploratory.
The desktop, CLI and agent operation consume that result. Only the
owner build path or normal request queue can run the reviewed work.
Approval checks freshness again. A variable name can hint at an outside
input. It cannot establish its value or the identity of the data.

Catalog storage and evaluation are unchanged. No migration or second
status store is needed. On rollback use build with recovery and the
public products and evidence operations. Existing v1 receipts remain
readable. Retain the trial files locally for future comparisons.

## A named table in a matched comparison

Two readers needed the numerator and denominator behind a percentage.
One inferred the run ID from a product path. That convention belongs
to storage. The file row already carries the authoritative run ID.
The CLI now prints it and the desktop uses it to open the selected CSV.

Replay accepts an explicit step and output. The receipt limits the
selection. The existing file capture verifies and retains only the
requested CSV alongside the comparison digests. Case notes and replay
share the same function for reading the captured bytes and applying
table limits. A late replacement cannot change the rows attached to
a completed inspection. Withhold the preview unless all selected
files match. No percentage or label logic lives in the reader.

A separate desktop click uses the ordinary table operation and checks
that run again. Only asking to compare predictions loads candidate
baselines. Back restores the earlier report. A new evidence check is
explicit. The receipt format, storage, approval, catalog and export
rules are unchanged. On rollback omit table and use the run field
from the matched JSON file row.

A fresh reader tried a bare step name. Replay now accepts that spelling
or the full reference. The document module owns removal of one matching
prefix for the CLI, service, interval and axes readers and replay.
Each caller retains its own error reporting. Replay constructs the
canonical step reference and checks membership in the requested scope.
A wrong directory or second prefix cannot select an extra target.

## Preserve an ordinary data argument

Both validation authors wrote wrappers to turn a local variable into
one positional argument. One also pinned a manifest there. Private
paths, runtime credentials and raw data belong outside Git. A model
author should not have to write a second Python entry point for this.

The step records a file or tree digest for each explicit local data
argument. The execution digest and portable replay already include
the run declaration. Python source capture and argument selection now
use one entry point parser. Local trials compute pins from explicit
operator values. A draft carries only pins and never opens the data.
Review and export show the local prerequisites. No receipt, GUI read
or host environment can silently choose a file.

One verifier uses the existing content digests. After approval it
checks each supplied binding once across the plan. Launch and output
acceptance are separate decisions because external inputs can change.
Immutable storage is still the operator's responsibility. Changing
a path while preserving bytes is supported. Different data needs a
new reviewed trial. With no binding, historical evidence remains
inspectable. The reviewed plan supplies the same request refusal
to queued builds and Train whenever the worker lacks required paths.

The optional CLI receipt writer publishes the existing matched
check_trials receipt by linking complete bytes to a new name. It
never reopens a product. Existing JSON, previous step definitions
and catalog imports are unchanged. Use a compatible client for new
pins or retain the previous adapter on its original branch. The
original model commands still work without Tuldok. See the
[author exercise](../plans/finding/reports/adopt.md).
