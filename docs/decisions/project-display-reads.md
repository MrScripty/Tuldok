# Share verification within one project read

Accepted for the local candidate. The [plan decision](project-plan-review.md)
still governs execution. This decision governs display and metadata.

## Rule for a new caller

Identify what the caller will actually consume. Read a stored record for
authored fields. Ask for project status only when displaying freshness.
Collect the complete set of chart references before checking their
producers. Share a check only within one locked read, for the same
project, coverage and evidence policy. Never accept a caller's assertion
that a check has passed. Each subsequent operation checks its own inputs.

| Need | Interface | Owner and lifetime |
| --- | --- | --- |
| A title, script, source document or count | Project.definition_record, Project.definition_count or stored project state | Store reads its current transaction. No product state or permission is implied. |
| Status counts, definition labels and map | display.read | The display module runs builds.status once, derives local labels once and returns just the requested views. |
| Summary rows and study document | project.results with include_document on the first page | Store selects the document and rows together. The existing results rule separates historical rows. |
| One chart or a collection | charts.chart_data or charts.chart_collection | Resolve chart definitions under the lock, check the union of benchmark names once and preserve order and individual refusals. |
| A claim or an action | Assessment, plan, approval and execution interfaces | Each owns its evidence policy and checks current inputs independently. No display object is an approval. |

## Why this shape

Previously summary, map and definitions independently opened a project
and calculated the same ordinary build status. The project lock serializes
that work. Parallel HTTP calls moved the wait around. A chart loop repeated
producer queries even when all charts used one benchmark. Some code
loaded the full dependency graph to extract one title or document.

The project lock is the seam. The browser adapter asks project.summary
for workspace overview or map. It stores the projections under the same
keys as the original reads. Refresh and invalidation still use the
original keys. The map supplies the projection that needs the full build
entries, including adoption and provenance. Definition lists include
removed rows, while summary counts and the map exclude them. Each derives
its own graph labels from the shared build result. No shared state survives
on the server. A failed opening returns no partial verification.

The HTML report uses the same projections and a separate committed chart
collection. A standalone chart and the comparison module's tradeoff charts
use the same collection logic with their own policy. Resolving references
inside the module ensures callers cannot omit a benchmark from validation.
A missing chart is a local refusal. An unexpected failure of the common
check fails the read. An exploratory chart can still show the local work
allowed by its policy. A report must check committed producers. A separate
assessment checks objectives, identities, coverage and tolerances.

Deleting the display module would put scheduling and label construction
back in the report and the workspace. Deleting chart collection would put
coverage discovery and error ordering back in every chart loop. Adding
a graph field changes its projection. Changing what counts as a valid
producer belongs in result_rows and builds. The adapter knows the public
result fields and has no authority to choose verification rules. Catalog
registration, publication and process supervision remain separate.

## Preventing regressions

* The desktop test holds real responses and checks the opening request
  sequence. Opening Overview must use one summary with no extra map or
  definitions request. Opening a study must omit the full definition call.
* Service tests count status calls, compare the combined and individual
  answers, reject unauthorized reads and edit an input between reads.
* Store tests require zero status calls to obtain records or counts.
  The display architecture test flags inline metadata extraction from a
  full definition or summary anywhere under tuldok_project. Indirect
  lookups still need runtime coverage.
* The report test requires one ordinary check and one chart batch for
  four file-backed charts. Reopening must repeat both. Managed data can
  require a separate committed status pass. Batch tests check refusal
  ordering and both evidence policies against individual chart results.
* For a new multi-part view, add a test for its required checks, their
  invocation counts and a change between reads. Keep slow optional panels
  independent of the first usable display.

## Limits and rollback

A project lock cannot stop an external filesystem edit. A process cache
keyed by time, commit or project name could miss altered products, input
files or uncommitted edits. This design adds no such cache. It does
not yet combine separate study panel requests or remove periodic status
polling. Those are measured separately in the [walkthrough](../plans/finding/reports/walkthrough.md).

Both workspace arguments are optional. Existing clients retain the
ordinary summary and results shapes. Serve the bundled browser assets
and operation contracts from the same revision. Revert the opening and
chart change together to restore independent reads. Revert the earlier
study read separately if needed. There is no stored format change,
database migration or worker change.

For replay and handoff use the [comparison inspection](project-comparison-reads.md).
It requires committed recovery checks under a fresh project lock.

## Refresh after focus or an action

The initial page and a full refresh now request their views through
the same adapter. When the page asks for summary and map together,
the adapter always chooses the existing combined read. Overview also
selects the definitions in that read. A consumer can still request a
single view on its own. The service and permission checks are unchanged.

Wait for all watched responses before replacing any of them. Compare
each projection with its previous value under its ordinary key. Keep
the same objects for equal answers and preserve focus and scroll. Drop
unwatched details on changes. A failed refresh leaves the prior view
intact for the next attempt. The combined request covers one transaction.
Other activity feeds can still change independently.

The lightweight run and request lists cannot tell whether an existing
product was edited outside the application. A timer still checks summary.
It may ask for the map separately when status changes or work ends.
Keep that distinction visible in performance reports. The next change
to polling should exercise external edits as well as unchanged projects.

The browser test checks the actual request body and refuses separate map
or definition requests on focus. The adapter tests check failure of either
part of the refresh and recovery. The browser wait helper recognizes a map
in a combined response only when the request selected it. A plain summary
does not satisfy a map wait. Roll back the adapter and shell together.
