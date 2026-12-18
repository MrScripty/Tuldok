# One review for a definition-first build

Accepted locally for rc/finding. The [Lab trials](../plans/finding/reports/lab.md)
lost three long compilations after concurrent Git changes. Two
[digit recipients](../plans/finding/reports/digits.md) hit missing source
paths. Committing a source can still leave exploratory products in use.

## Trace

For a Lab benchmark the browser in a project workspace calls the folder
service. The project_folder agent profile exposes the same operations
through agent_api, using the schemas and permissions in
tuldok_project.operations. The folder CLI uses local owner authority.
Both paths open the Git definitions through store.

| Decision | Before | Now |
| --- | --- | --- |
| What to run | plan.build_plan for both | Unchanged. dependencies checks source and product identity. plan selects build order and explicit recovery scope. |
| What the reviewer sees | Service added capacity and review digest. CLI rendered the raw graph. | plan.review supplies both callers with digest, capacity and advice on draft reuse and concurrent edits. Presentation stays in callers. |
| Can a blocked or scratch recovery plan run? | Separate refusals in build_requests.request and builds.execute | Both call the same mode and blocked-target guards in plan. The request still rejects stale reviews first after planning. |
| Who can execute | Served owner approval, or direct local confirmation | Unchanged. The digest alone grants nothing. build_requests owns approval and rechecks. Service owns worker lifetime. builds owns execution through launcher, snapshot checks Git and integrity checks outputs. |
| What can travel | Local products and explicit summary publication | Unchanged. store saves definitions and selected results. assessment compares against declared tolerances. Case failures remain scientific results. |

The catalog CLI and catalog agent profiles still own dataset curation,
frozen releases, grants, built-in recipes and run coordination. A catalog
run ID cannot approve a folder build. No translation between the two
lineage models is implied. Disk estimates remain advisory and live
capacity is outside the reviewed identity.

## Compatibility and reversal

No manifest, schema, worker or permission migration. Existing callers
can ignore the extra plan output. Use JSON for machine inspection.
The CLI now accepts --recover. Explicit steps join benchmarks as valid
targets. Finish or decline new requests before reverting the application
to the prior revision. Older callers lack step recovery. Keep generated
history and re-plan on the selected version. Never edit request records.

The build request tests compare real CLI and agent service plans, use
one caller's review for the other, exercise decline and selective recovery,
compare blocked and invalid refusals, and commit competing changes in two
worktrees during a held build. The test uses a small local command.
Elapsed benefit requires independent repeat trials.

## Request completion and inspection

Eight terminal writes in the request engine each set state and finish
time. Adding an observer to just the worker would miss a decline, stale
review, prelaunch failure, cancellation, expiry or lost worker. A caller
polling for the end repeatedly imported the folder and loaded request
details. The agent, CLI and Python client now share one wait operation.

* The operation table groups the existing states once. The engine owns
  terminal classification and the sole write in build_requests._complete.
  Each decision still belongs to the code checking its own preconditions.
  The terminal write wakes listeners in the same PostgreSQL commit.
* The listener registers before checking the indexed request ID. It
  holds one autocommit connection, without a service or project lock,
  until completion or the requested limit. A wake carries no data.
  The ordinary request read under lock determines the answer, including
  any concurrent changes. Reject a different project identity.
* Keep displaying the last confirmed answer during a wait. A progress
  view has a different need and can still read logs. A timeout leaves
  the same request available. The worker owns recovery and cancellation.
  Do not start another build from a wait.

Older workers can finish without a notification. The timeout still
returns a current read. Clients without wait use ordinary status.
Reverting the operation, clients and completion writer together leaves
existing rows intact. The catalog has no project worker to change.
Use bounded waits sparingly on shared servers because each occupies a
connection. See the [diagnostic](../plans/finding/reports/prerequisite.md).

### Finding the next duplicated decision

Search for the question in both directions. Start at the UI label or
tool field, then list every writer of the evidence. For example, from
the repository root run

```sh
rg -n 'build_history|not-built|never.built' static/project-workspace tuldok_project
rg -n -U 'UPDATE [^ ]*build_requests[^;]{0,180}finished_at' tuldok_project
rg -n 'build_request|cancel_requested' static/project-workspace tuldok_project
```

Rank problems by their consequences. Start with a false claim, a lost
decision or a duplicate action. Use a pair that the shortcut treats alike.
A cancellation request and completed cancellation can both have
cancel_requested set. A first run and a rerun can both be running.
Test the difference through two callers. Change only the owner of that
decision, route callers through it, delete their old conditions and test
the refusal or invalidation. Keep presentation choices in the views.

The RequestOwnership test flags another literal SQL completion writer.
Waiting exercises a real concurrent decision, a wake without a result,
a timeout, permissions and repeated reads. A source search cannot prove
semantic equivalence or find every dynamically built statement. Use the
[display examples](project-display-reads.md#finding-and-removing-competing-rules)
for regression pairs and checks of how much work each action triggers.

## Explain an interruption from recorded evidence

Train inferred a failed run from the request state. An approved request
can fail before launch. A cancelled step can leave its enclosing request
failed. A request can also stop between successful steps. Preserve the
request outcome and each run's own state.

The request engine selects the last interrupted step when reporting
a failed build and when explaining the saved runs. Request details
derive recovery guidance from the existing ordered runs of that plan.
The drawer, Python, agent and CLI consume this result. A run ID is
provided only for an actual interrupted step. The plan view still owns
rechecking what can be reused. A reader can inspect it without queueing
anything. No new read, permission, stored flag or automatic retry.

Older records keep their original problem text. The optional field
leaves existing required keys intact. Revert the drawer, CLI rendering
and detail projection together to restore the previous presentation.

## One set of inputs per request decision

At 4b325001, request submission, deferred approval and worker pickup
each obtained a reviewed plan and independently reconstructed coverage.
A fixture changed Git HEAD after the token comparison. The request
stored the newer commit despite the earlier review. The coverage
counter rose to 2, 4 and 6 at those three boundaries.

ReviewedPlan already carries the dependencies, reused products, routing
and steps from that inspection. Pin the commit there when resolving
a token. Derive the request record from the same facts, retaining the
original target scope and scratch choice. Approval and worker pickup
each start with a fresh plan. Owner authorization still precedes binding
private import digests. No review fact is shared across these decisions.
The same tests now count 1, 2 and 3. The stored commit stays the one
reviewed and the later approval refuses the change.

Every-target, explicit, committed and scratch request records match
the earlier format. No migration or catalog change is required.
Older application revisions can read these records but reintroduce the
race. Keep the checkout fixed while reverting and reviewing requests.

## Show the same limits at review and launch

A copied CPU step kept a 0.125 GB disk allowance and 11.25 seconds.
The local review promised 50 GB and 11 seconds. It read the default
disk constant and rounded wall time independently of the launcher.

The plan and worker both convert validated resources with
`run_limits.for_run`. A sweep uses its recipe for this calculation.
The worker reads the approved definition, so changing a displayed
plan cannot raise a threshold. The local trial callback derives its
fields from the one build step. The CLI, agent and desktop read the
same plan. Totals still omit unknown declarations. Estimate commands
retain their own smaller fixed budget. No new database or file reads.

Older readers can ignore the additional fields. Reverting this
change leaves existing data and approval scope intact. Check custom
allowances in the definition manually on older clients. Keep the
same application version for review and launch because the definition
digest covers declared values and defaults live in application code.

## Recheck a pending plan only on demand

A request records coverage, not a second definition store. Previously
approval and worker pickup each compared that coverage to a new plan,
while a reviewer saw only references. The same comparison now lives in
`build_requests._current`. A preview gets the matching plan or an
explanation. Approval can decline a stale request. Pickup can fail a
stale job. The check runs once for each explicit decision. Reading
status, listing requests and waiting never ask for a preview.

The preview has no new submission token. Before approval it does
not bind a private import. A match concerns what the request covers,
so scratch source still requires review. The desktop uses the existing
step renderer without request or runtime controls. Ordinary status
calls keep their existing shape. Roll back clients and operation schema
together. No stored record or catalog change is needed.

## Carry a local selection across commands

Previously a separate CLI preview left operators to reconstruct targets
and recovery options. The next direct build accepted whatever selection
they typed. Now a private [build selection](../contracts/script-v1.md#reuse-a-build-selection)
carries the resolved references and digest to a later local decision.
Both CLI and workspace use `build_requests.review_id` to pin the revision
and compare the digest on the current plan. Both use that same plan
for their next step. No second planning pass is needed to match the file.
The CLI never loads a command from it. Launch still checks the snapshot,
inputs and producers after review. A saved selection has no effect on
ordinary reads, request ownership, catalog decisions or database layout.

Roll back by discarding private files and using the original interactive
build with explicit targets. Older clients reject the new options.

## Decide working-file reuse before approval

A Lab retry spent 68.2 seconds compiling the same recorder. The planner
applied the assessed benchmark rule before it saw the working-file
choice. Request coverage rewrote a committed decision as scratch, the
CLI trial independently captured sources, and the desktop changed a
checkbox after displaying a plan. Older scratch products lacked evidence
to support a more selective decision.

A working-file inspection now captures the command inputs once per
reference during a locked read. Planning, a local trial and a queued
request use the same capture. A reviewed plan keeps source details
private and binds digests to its mode. The desktop requests a new plan
on a mode change. Approval, pickup, launch and acceptance check fresh
evidence at their respective boundaries. Working-file status uses the
same dependency comparison when considering reuse. The scheduler
binds sweep trials to the base command and the generated settings.
Regular browsing and committed replay never opt into this policy.
The catalog continues to own access, product storage and approvals.

The existing run dependency and request coverage objects carry the
additional evidence. An older scratch command with no dependency
record needs a fresh run for checked reuse. No database migration.
Before rolling back, finish or decline pending working-file requests
and keep private stores intact. Older clients retain scratch history
but cannot verify reuse this way. Rebuild from Git for publication.
See [the request contract](../contracts/script-v1.md#retry-with-working-files).

## Limit builds to named targets

A validation proposal using two frozen fits would have built four
additional dependencies in an empty profile. The agent manually
checked the plan and withheld the request. The populated profile
needed only one benchmark. Both plans were valid for their machines.

The planner now checks the existing approval record's scheduled
steps against explicit targets on request. This single rule covers
the CLI, Python and served commands. A reconnect checks the original
record before returning it. The guard performs no new product reads.
Approval and worker checks still bind the exact steps, subjects and
reused products. No second plan, permission or stored flag is needed.
Default behavior and saved selections are unchanged. On rollback
omit the option and inspect every scheduled step manually.

## Inspect a pending experiment at its requested revision

The first owner could find the protocol and commands but could
not check the evaluator. The optional owner preview now takes
the commit, scheduled reference and definition digest from the
same successful request comparison. It reads the standard module,
README and definition through the bounded project document reader.
It uses the experiment layout and committed manifest. No user-supplied
source path, import traversal, product read or second plan is needed
to add these files. A working edit cannot replace the Git text.

The local owner command and signed-in desktop share this read.
Plain status, agent previews, stale plans and scratch plans carry no
source text. Approvals still recheck the selection. No schema or
permission migration is needed. Omit the optional request field when
rolling back. Inspect nonstandard commands and dependencies in Git.
