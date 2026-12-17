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
| Activity, save status and due inspections | project.workspace_refresh | One service opening. Display owns product checks. The adapter owns timing and publishes only complete answers. |
| Summary rows and study document | project.results with include_document on the first page | Store selects the document and rows together. The existing results rule separates historical rows. |
| One chart or a collection | charts.chart_data or charts.chart_collection | Resolve chart definitions under the lock, check the union of benchmark names once and preserve order and individual refusals. |
| Unsaved benchmark results | result_rows.file_status | Compare the current CSV digest and recorded digest on each call. Share only the pure serialization result for equal rows. |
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
removed rows, while summary counts and the map exclude them. The display view
shares the definition index, labels and generations within the read.
Only a list that includes removed rows needs a separate graph when those
rows exist. The server retains
no project verification between reads. A failed opening returns no
partial verification.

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
files or uncommitted edits. This design adds no such cache. Separate study
panels and periodic inspections still incur work. See the
[walkthrough](../plans/finding/reports/walkthrough.md).

Both workspace arguments are optional. Existing clients retain the
ordinary summary and results shapes. Serve the bundled browser assets
and operation contracts from the same revision. Revert the opening and
chart change together to restore independent reads. Revert the earlier
study read separately if needed. There is no stored format change,
database migration or worker change.

For replay and handoff use the [comparison inspection](project-comparison-reads.md).
It requires committed recovery checks under a fresh project lock.

## Finding and removing competing rules

Start with one question from a screen or tool. Search by its visible
words, field names and state comparisons. Follow each caller to the
evidence it reads. Record who can change the fact, how long it is valid
and how often the evidence is checked during one user action.

| Question | Shortcut that failed | Pair to test | Decision owner |
| --- | --- | --- | --- |
| Has this recipe been built? | Current state or a training date | First run and rerun both running | workspace._model_history, projected by the adapter |
| May the map show this measurement? | Local products unchanged | Same saved CSV before and after an evaluator edit | result_rows.observation_problems |
| Can we keep the map? | Counts and save status unchanged | Clean replacement CSV with a changed median | display.read with prepared map evidence |
| Is the workspace idle? | Treat missing activity as empty | Waiting for responses and confirmed empty lists | Adapter standing |
| Should this tick inspect products? | Each panel asks for status | Identical progress tick and a changed request from another session | Adapter schedules, service compares activity |

Run the pair through two real callers. Make the mismatch fail a test.
Move the decision to the module that has the evidence, return the result
to every caller and remove the old predicates. Add a call count alongside
the answer and refusal tests. Recheck after invalidation. A static
boundary check can flag direct reads but cannot prove that two different
expressions mean the same thing.

Run `node --test tests/test_workspace_reads.cjs` for the browser boundary.
The service tests count opens and inspections. The saved measurement
test counts source proposals. See [reproduction](../plans/finding/reports/workspace-refresh.md)
for the comparison on both studies.

## Refresh after focus or an action

Open with the existing summary. Let the researcher search the study
index while the four status sources load together. Consumers join one
pending read. Only a later inspection may pair its own source and view
keys. Otherwise an import between the two opening reads could keep an
old map indefinitely.

Focus, controls and the timer use one adapter operation. The service
opens once, reads the default activity lists and performs any required
inspection under that lock. The individual operations share their
implementations with the refresh. The display view checks saved evidence
and local products against one proposed source snapshot. Prepare the
map facts before comparing keys. A matching key skips drawing the
projection and listing definitions. A change uses those same facts.

Validate all projections before publishing them under their ordinary
keys. Retain the exact default argument sets that were refreshed.
Discard filtered details when their inputs change. Preserve unchanged
objects, scroll and focus. Keep the last good
answer on failure. Missing model history is an incomplete response.
Changing a value after the lock is released can still require another
inspection. To roll back, revert the adapter, shell and service together.
Existing projects and individual operations need no migration.

## Which facts can change independently

A model starting its first run changed from `not-built` to `running`.
The map dropped its never-built marker on that transition. Train applied its
own state filter. An older map often hid the mistake until a refresh.
The editor also consulted an authored document for earlier work.

* The project engine joins the current product to the producing run.
  Keep that identity and finish time when applying activity and damage
  to the live state. The workspace projects one `build_history` from
  this record and any declared prior work. The [contract](../contracts/project-folder.md)
  defines the four cases. No additional timestamp query or stored flag.
* The adapter maps history to the hollow marker and Planned membership.
  It separately maps current state to the list of models to build.
  Train, the status strip and the drawer consume those projections. An
  active first run can remain planned without offering a duplicate plan.
  The editor shares the drawer's per-model runs because the global run
  list has a limit. Read the definition for its links when needed.
* History describes records available here. Removing a product record
  or moving to a clean machine can remove evidence of a prior build.
  A recorded build cannot establish that the files are still usable.

## Which reads are due

The adapter owns the timer policy. While work is active, check runs
and requests every two seconds. A single progress response per run
feeds the strip, row and open drawer, including the drawer's log offsets.
An unchanged activity poll leaves **Read at** alone. Keep the displayed
project while the next check runs. Reinspect on changed activity,
focus, controls, a backwards clock or a due check after 15 seconds.
Browser scheduling and read time can delay this. Retain the previous
views on failure and force inspection on recovery.

A quiet due check still inspects every product. The display key
covers the summary, project settings, definition index and texts, local
states, product checks, withheld subjects and plotted values. Equal counts can hide damage moving between products.
On change, return the map and any requested definition list from that
same check. Omit those projections on a match. Force a full response on
changed activity, save status, environments, focus or controls. The key
alone cannot describe the entire project. A caller missing its views
must request them. Keep independent checks for plans and execution.

Add a real transition test when introducing another history category
or timer trigger. Check both the visible state and the number of reads.
Revert the workspace scripts, optional service fields and build projection
together to restore the prior polling behavior. No database migration.

## Reporting unsaved results

Status and Results Overview used to rebuild every CSV separately and
each decided which ones differed. Now `result_rows.file_status` makes
one comparison for both callers. It uses the same projected rows,
producer resolution, CSV writer and recorded digests as save. A join
on the unique run ID and benchmark keys replaces the per-row lookups.
A missing managed run still produces no token. File rows still use
the imported producer, and manual values use their own attribution.

One service keeps just the last input and output hashes per benchmark.
On every read, under the project lock, PostgreSQL hashes the exact
binary projection in primary key order. This includes resolved
producer tokens from other tables, nulls and signed zero. Render each
new or changed benchmark through the save writer, discard removed
entries and replace the memo only when rendering succeeds. Always read
the recorded file hashes again. Saving identical rows changes what was
recorded without changing the serialization. Filesystem edits are a
separate question and status still compares actual bytes on disk.

This trades a database scan for less transfer and CSV work on repeated
reads. A first service read pays for both. One-shot calls skip building
the memo. Neither branch stores a dirty flag. A memo cannot establish
product validity, reproducibility or permission. Save always renders
from current rows and performs conflict and publication checks. To
disable reuse, omit the service's optional digest object. Reverting the
query and its consumers together needs no data migration.

When changing producer rules or exported fields, update the shared
summary projection and test the resulting save bytes. The service
tests exercise a second writer, a save with unchanged rows and a
producer-only edit. Store tests cover file damage with restored mtime,
interrupted replacement and a changed managed run identity.

## Which finding opens with a project

Three authors supplied a committed HANDOFF.md and no default study.
The old note reader answered only whether the study existed. Adding
Git discovery separately to the CLI and Overview would let each
choose a different revision, priority or evidence label.

`receipt_review.discover` owns selection for local Python, the CLI
and the service. It asks `case_notes` for the requested decision
first. Only an opted-in missing default can select the root document.
`snapshot` pins both paths to one commit and lists them together.
A missing entry costs no blob reads. The manifest gates reading the
report. The existing receipt parser owns declared panel names.

The service restricts this broader read to the owner. Overview reuses
one response per visit and role. Reload to see another revision.
The author can report success in prose. Only an explicit evidence
check can establish a local match. There is no new saved state.
Omit the option to revert to reading only the default decision.

## Keep publication state separate from replay

The project store already distinguishes pending local benchmark
summaries from result files changed on disk since import or save.
Needs you previously joined the two lists under one warning. It now
renders each existing field separately. A benchmark can occur in
both. The display never checks products or changes the publication
policy. A reader who wants file agreement needs the explicit receipt
check. The adapter alone owns this presentation. Reverting it needs
no migration and would restore the ambiguous label.
