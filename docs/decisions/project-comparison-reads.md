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
