# One declaration for a script or study

## Decision

Ordinary scripts could only create steps. Evaluator authors repeated
the command, environment, input links, file roles and limits in a
handwritten benchmark. A second problem surfaced on a clean replay.
Registration interpreted any different local summary as an edit that
would be saved. Ordinary save already protected assessed publications.
This is duplicated decision logic. A visible difference alone cannot
answer whether an operation would overwrite someone's work.

| Decision | Owner |
| --- | --- |
| What the command needs | The researcher chooses arguments, source files, named links, environment and outputs. The project owns scientific code, controls, cases and criteria. |
| Which definition to propose | scripts.declare maps a command to an existing step or benchmark. operations.STUDY_FIELDS bounds the public options. Only a study can give its results output the results role. |
| What to stage | scripts.stage resolves literal sources and the environment. Project.create_definitions checks pending work and stages all additions together under the existing project lock and transaction. The project checker validates the graph and benchmark. |
| Which differences block creation | Project._protected_results identifies assessed summaries for both registration and save. Keep these differences visible in status. Ordinary unsaved results, other edits and changed files on disk still block creation. |
| Who can act | Local v1.script and the CLI save. The service requires edit access and records the proposed target. A draft cannot request execution or publication. Review, worker, approval, publication and assessment keep their existing owners. |
| What constitutes a values file | measurements_v1 supplies the envelope to the optional standalone writer and served evaluator. The results reader applies coverage, identity and numeric checks. A writer cannot certify a finding. |

The catalog retains its own registrations, training lifecycle, data
and access decisions. The agent operation registry exposes the project
edit. There is no new catalog study store, worker or publication path.

## Compatibility and rollback

Existing steps, including outputs named results, keep ordinary file
roles. Existing benchmark definitions, bundles, database schemas and
execution digests need no conversion. No backfill or automatic edits.
A newly formatted definition still needs a new receipt. Keep the old
definition and receipt together for exact replay.

Older clients can use the definition editor. Check capabilities before
attempting a delegated draft. To roll back, review and save or revert
pending definitions, then run the earlier application. The ordinary
definitions and any copied writer remain usable. Keep protected local
replays for comparison. Returning to the earlier guard can again block
script creation in that workspace. Do not publish as a workaround.

Test the same inputs and refusals through local Python, CLI and
authenticated service calls. Cover interrupted saves, changed summaries,
protected replay, writer isolation and the published example in the
[walkthrough](../plans/finding/reports/walkthrough.md#register-a-scientific-check-from-python).
