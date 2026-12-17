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
