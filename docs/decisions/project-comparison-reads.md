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
  Listing and reading share output_tables.names. Train only reads a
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
