# Name an independent experiment once

In the [Lab handoff](../plans/finding/reports/lab-extension.md#colliding-submissions),
three independent agents working on the same idea produced conflicts in four
files in every pair of submissions. They used the same
descriptive name for different choices of validation grids. Each local
create-only check was correct. No checkout could see the other two.

## Decision

Offer [one authoring operation](../contracts/script-v1.md#independent-experiments)
when work is likely to proceed in parallel. The local Python function
allocates a readable name with a random suffix, creates one empty
directory and derives the suggested step, model, test and note paths.
The CLI renders that result. An exclusive directory creation refuses an
occupied entry. A process interrupted just after creation can leave an
empty directory. Recover its name from the checkout or start again.
There is no shared counter or manifest entry to reconcile.

The scientist chooses what to write and owns the module and note.
The directory is a Python namespace package when used as shown in the
[guide](../agent-workflows.md#work-in-parallel). Script registration
continues to own creating a checked definition. Explicit inputs, local
entry points and declared imports determine dependencies. Avoid listing
the whole directory as a source if the note and tests are independent
of the computation. The normal build still reviews the command and
inputs and creates a separate product directory for each run.

The random suffix only reduces collisions. It cannot guarantee
global uniqueness, prevent authors editing shared files or resolve
semantic conflicts. Review Git merges and inspect the resulting plan.
The name is neither a credential nor proof that evidence belongs to
the current code. Run IDs and the verified receipt still identify
the observations.

## Compatibility and rollback

No database, project schema, catalog, approval, runtime or worker
changes. Existing names stay as they are. An older client can use the
resulting ordinary module and step with the existing project features.
For rollback keep the files and register subsequent scripts with
manually chosen distinct names. No migration or deletion is needed.
