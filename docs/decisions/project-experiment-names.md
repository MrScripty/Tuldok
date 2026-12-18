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

## Discover earlier work

Two [independent readers](../plans/finding/reports/receipt-predictions.md#choose-the-changed-model-and-the-baseline)
proposed a test already documented beside a later step. The author had
no reason to edit the original receipt. Keep that separation. Use the
existing experiment layout to find a report by step or benchmark name.
There is no second index to update on merge.

The snapshot reader pins one Git revision for the manifest and files.
It also serves the existing root handoff. The report reader applies the
[selection rules and limits](../contracts/script-v1.md#find-earlier-experiment-notes)
once for the local CLI, v1 and the owner operation. Both workspace views
share the owner's explicit read until refresh or session change.
No new delegated scopes, implicit product checks or changes to existing
files are needed. Older clients can still read the Markdown in Git.
Reports with other names need separate directions in the handoff.

## Carry the evidence for a later experiment

The [first readers](../plans/finding/reports/experiment-notes.md#independent-review)
could compare the saved rows because their workspace still held the
author's runs. A fresh checkout has no such run IDs. Keep the existing
named validation study under project notes, including the optional
reviewed table. The experiment layout suggests its filename. Discovery
uses that same rule and checks the study with the export reader.
The project, checksums, citations and at least one matching validation
target must agree before the study becomes actionable. The README
remains separate prose. Neither document verifies the other.

An explicit workspace check sends the committed study text to the same
report inspection as a local file selection. Both use one comparison
for display, paging and any rebuild review. The original receipt keeps
its own check time. Local CLI readers can use the study checksum to
reject a different working copy. Earlier versions can open the named
file explicitly. No migration, database index or extra permissions.

## Extend a saved benchmark

Two independent Lab agents preserved the frozen source and all original
runs but chose identical paths for the benchmark, evaluator and tests.
All three paths conflicted on merge. The printed experiment name now
works as the benchmark name and the module directory. Use it for the
tests and note too.

The variant editor already owned Python entry changes for steps. The
benchmark path blocked those edits and rewrote only the command.
Both now use the same argument editor and source selection. Existing
file-based step drafts can still refer to a planned script. Reviewed
benchmark changes require regular local entries. Module resolution
uses the same declared search path for both. Source overlap, missing
entries and ambiguous arguments fail before staging. The benchmark
copier still owns protocol fields, precision, subjects and results
identity. It carries the original source dependencies into the
new definition. Reviewing the definition grants no execution authority.

Before downgrading, save reviewed edits or discard their private
previews. Old clients can use the resulting ordinary benchmark. They
cannot create the new evaluator variant through the old command.

## Start from a delivered study

Two more authors independently chose the same four paths even with
the editor available. The generated handoff now shows how to use
one name for all four files before the measured counts. A shared
formatter selects examples from validation references alone. Text
replay uses it too, withholding parent examples until a match. The
layout comes from the same pure function as the directory allocator.
Neither rendering path allocates a name or opens another inspection.

The instructions are optional prose outside the evidence block.
Existing receipts, JSON callers and permissions stay unchanged.
Older clients can still read the receipt. To remove the suggestion
from a draft, omit those lines without editing the evidence.

## Pass the benchmark name to the evaluator

An author and a recipient independently repaired the old result ID
in a copied command. The result reader already checks the file against
the benchmark selected for launch. Use the same definition reference
when filling `{benchmark.name}` for a run or estimate. This needs no
new lookup. A result still has to pass the independent output checks.

The definition checker owns where the placeholder is allowed.
The reviewed variant editor can bind one exact application argument
or append the binding. Once bound it travels unchanged through
future copies. No implicit search and replace is safe since a matching
literal can select a panel. The original command and review remain
unchanged unless the author requests a binding.

Existing literal commands still work. Replacing a literal changes
the definition and requires a new review. Keep the parent for prior
evidence. To use an older runtime replace the placeholder with each
benchmark's own name before switching. Recheck the plan and keep
earlier runs accessible from their original revision.

## Review the description with the new method

Both authors using the binding changed their descriptions outside
the preview. The parent described a registered evaluation. The new
work was exploratory. The benchmark editor now records an optional
description alongside title and cases in the same review. Omitting
it preserves prior proposals. Older editors cannot reopen a preview
with this new edit. The saved field was already part of the format.
A later description correction leaves the computation current.

## Compatibility and rollback

Independent directory allocation needs no database, project schema,
catalog, approval, runtime or worker changes. Existing names stay as they are. An older client can use the
resulting ordinary module and step with the existing project features.
For rollback keep the files and register subsequent scripts with
manually chosen distinct names. No migration or deletion is needed.
