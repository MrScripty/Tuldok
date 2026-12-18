# Python v1 results and recovery

[Start here](../agent-quickstart.md). Methods return JSON-compatible
records. capabilities() gives each operation's closed argument schema,
authority rule and required result keys. Use bare names with Project.call.
Prefer project_folder credentials when different people need distinct
identities. Inspect the grants before using them.

| Field | Shape and meaning |
| --- | --- |
| plan.targets, notes, blocked_targets | Lists of strings, including resolved references and live advice |
| plan.review | SHA256 string for this selection, excluding changing free space |
| plan.counts | Action name to integer count. build counts scheduled steps |
| plan.steps[] | reference, kind, action and state strings. command is an argument array or null. inputs maps names to reference and optional output name. resources gives declared values, estimate gives forecast or null. scratch and adopted flag exploratory inputs |
| steps[].blocked_by[] | reference, rebuild and reason. Review blocked_by_more for omissions |
| request.id, state | String identifier and state. Read status by ID after reconnect |
| request.covers | commit or null, steps with reference and list of subjects, definitions mapping references to digests, products mapping reused references to run IDs |
| request.requested_by, decided_by | actor_id, kind and label. No decision yet gives null for decided_by |
| request.problem, result | Failure or decline message and execution report, nullable |
| status.runs[] | Ordered local run records with id, reference, state, seconds, bytes and problem. Use run for details and progress for each log's next offset |
| Project.handoff(validation, final=(), variables=()) | Markdown string with one [portable comparison](project-folder.md#portable-comparison). Supply sequences of references and variable names. No file is written. |
| Project.resume(receipt, include_final=False) | Takes the evidence dict, JSON text or full Markdown string. Returns state, plan, validation, final and files. Each file has target, subject, name, run, comparison, path, sha256 and expected. Keep local paths private. |
| compare | rows for the requested page, total, summary, selected case and trace when available. Inspect reason when no trace exists |

Awaiting-approval needs owner action. Queued work can expire before
starting. Running work can have cancel_requested set before it stops.
Succeeded, failed, declined, expired and cancelled are terminal. These
are request states. A successful execution can miss the scientific
target. Inspect actual case values. `v1.Error` carries code, references,
files and problems. Consult capabilities()["remedies"] for common
refusals. A stale review needs a new comparison. A decline should
remain declined. Do not ask again automatically.

Local export uses the desktop's review and Git checks. Read the
inventory and warnings before choosing a new file outside the repository.
Review history for deleted private material. current_only=True produces
one snapshot commit and omits older source revisions.

```python
from tuldok_project import v1
review = v1.preview("project", current_only=True)
print(review["inventory"])
# After local owner review
v1.export("project", "../review.bundle", reviewed=review)
```

Share separately through an authorized channel. A bundle does not
include your private profile. Supply approved data and installed runtime
requirements separately. Never send credentials, receipts or logs.
