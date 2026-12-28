# Keep the source revision of a completed command

Local decision for custom dataset, step, recipe and benchmark commands.
Read with [plan review](project-plan-review.md)
and [comparison inspection](project-comparison-reads.md).

## Why this matters

Three [matched Lab runs](../plans/finding/reports/sol.md#equal-duration-lab)
lost a completed native compilation. One participant edited tracked
analysis code. Two committed new evaluators. None touched a declared
recorder input. If they had edited a moment later, the planner would
have kept the same output.

The old check asked whether HEAD and every tracked file were unchanged
at both launch and completion. The reuse check already asked which
inputs the command consumed. Those questions serve different purposes.

## Ownership

| Decision | Authority |
| --- | --- |
| May this command start? | The build request and engine check the approved selection, commit, exact definitions, execution settings and inputs before each launch. Ordinary committed builds require a clean checkout. An explicit continuation can select the interrupted run's commit as described below. |
| Which bytes did the process see? | The committed execution archive and its integrity receipt. Snapshot checks the selected directory and checkout, including the root prefix. A damaged executed archive fails even if a fresh copy could be extracted. |
| Is a completed command still current? | For a custom command with nonempty sources, the same Inspection.dependency_problem used for an existing product compares the current archive and tracked edits against the recorded dependency evidence. |
| Is the product publishable? | The build engine still verifies the execution definition, staged inputs, runtime, local and external data, machine, upstream products, requested outputs and content. Failure leaves the run visible and cannot promote the output. |
| What revision does the result cite? | The run retains the original approved commit. A different current commit never replaces it. Approval never moves to the new revision. |

One inspection lasts for one locked verification. The current command
and upstream status share its definitions and proposed archive. When
the revision is unchanged, snapshot verifies and retains the original
archive for that inspection. If the revision moved it checks that Git
still has the original commit and inspects the delivered files at the
new revision. No command starts from a preview. Dirty declared inputs,
unreadable evidence and changed dependency identities refuse acceptance.
Only declared and detected dependencies are known. Include helper files,
configuration and source directories explicitly.

The single-computer review reproduced the same loss during training.
A researcher can edit, stage or commit a separate evaluator while the
trainer runs. Changes to the trainer or its settings still block publication
for ordinary builds.
The same check protects a running dataset command or a single benchmark
subject. A benchmark must still use the approved data and trained product.
An edited upstream trainer can invalidate those scores even when the
evaluator itself is unchanged. A researcher-edited results file remains
protected. Built-in operations, commands without explicit sources,
estimates and partial recovery retain their existing rules.
Scratch execution still uses working files. A new launch may stop
after a successful earlier command. Review the remaining plan.

## Continue a checkpoint with its original code

An explicit [parent commit](../contracts/project-folder.md#continuing-training-from-a-checkpoint)
binds review, launch and acceptance to the interrupted attempt's Git
revision. The build reads the original archive even if the trainer has
changed in the checkout. Git must still have the exact commit. Every
reused input must still be the original run and pass verification against
that archive. Project definitions and connected runtimes are checked
again. A missing cache can be rebuilt before execution. Damage to the
executed archive prevents publication.

Keep a competing product selected. The continued result remains available
in its own run. Without a competing product, publish the result normally.
Ordinary status and future plans compare products to the current checkout.

## Compatibility and recovery

No schema, on-disk format, CLI option, permission or project definition
changes. Older clients can read accepted products and will still refuse
concurrent edits in their own builds. Reverting this change restores the
old completion rule. A previous failed run has no trustworthy published
product to recover automatically. Keep the failure and rebuild after
review. See the [recorder exercise](../plans/finding/reports/finished-command.md).

## Record completion independently of folder import

In the [Lab repeat](../plans/finding/reports/checked-repeat.md#why-one-recorder-ran-twice)
an unrelated draft with invalid objectives prevented the runner from
reopening a project. The worker used the same path to close requests. A completed recorder
appeared to have lost its process. Recompiling produced the same bytes.

The store owns one advisory lock per project. Opening the folder
takes that lock and imports checked changes. New work and each launch
retain that requirement. The runner and request worker finish against
the original project identity under the same lock. Neither operation
imports the folder, creates a schema or rebinds it. An interrupted
command remains unknown. The launcher supplies exit status on a
normal failure, including when the folder cannot open.

Before publishing an output the runner verifies the active run and
plan, the project binding and manifest, and the saved files in the
selected dependency graph. The graph includes environments, models,
annotation tasks and benchmark inputs. Recipe comparisons and ancestry
alone create no runtime input. The store checks the saved digests and
associated result and annotation files. A working freeze must still
match the labels it staged even after another reader imported a newer
file. The ordinary input and output checks above still apply. The
next command has to open the project successfully.

This uses the existing run, product and request records. No migration.
The database and lock must remain available. Losing a process before
completion still requires recovery. Invalid drafts can block ordinary
inspection until repaired. On rollback finish active work first.
Older code imports the full folder at completion and can lose an
outcome if the folder cannot open.
