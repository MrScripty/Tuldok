# Retain the definitions approved for a local plan

A three-trial search can leave many valid settings untried. The trial rows
tell us what happened. Only the approved sweep can tell us what the search
allowed. A code commit can omit the project altogether, and the project can
contain unsaved edits. A digest can verify a candidate text without being
able to recover it.

## Decision

Ordinary builds and sweeps use the same plan writer. After confirmation,
`definition_versions.record_plan` takes the exact reference and digest
pairs from the [review](project-plan-review.md). The project database holds
one copy of each distinct UTF-8 text in `definition_versions` and links it
to each approved reference through `plan_definitions`. Formatting and
numeric spelling survive. A missing version requires matching project text.
A mismatch refuses the plan as stale. The per-project lock and transaction
cover publication, including the sweep run row. An interrupted publication
leaves no partial history.

`Project.plan_definition(plan_id, reference)` retrieves the exact local
text or returns `None` when the binding is unavailable. It does no Git or
filesystem reads. This is a record of approved inputs. A later step might
never start. Execution still checks live inputs. Ordinary and adopted run
rows retain the actual execution or adoption definition. Trial definitions
created during a sweep are recorded with their individual runs.

The [sweep reader](../contracts/project-folder.md#sweeps) derives historical
settings, objectives, strategy and budget from the retained text. Existing
run columns remain populated for older readers. Older plans have no bindings
and use their recorded fields and observed trial paths. No migration guesses
a definition from the current checkout. Reopening a project adds the tables
without rewriting prior runs.

Pending removal preserves bindings for undo. Permanent removal drops the
reference's bindings with its build history and releases text after its
last binding disappears. These local records can grow with the number of
distinct definitions. They do not travel with a clone, certify results,
or supply credentials, external inputs or execution permission.
