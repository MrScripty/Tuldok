# Keep the source revision of a completed command

Local decision for custom project steps. Read with [plan review](project-plan-review.md)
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
| May this command start? | The build request and engine check the approved selection, commit, clean checkout, exact definitions, execution settings and inputs. This applies again before each new launch. |
| Which bytes did the process see? | The committed execution archive and its integrity receipt. Snapshot checks the selected directory and checkout, including the root prefix. A damaged executed archive fails even if a fresh copy could be extracted. |
| Is a completed ordinary step still current? | For a custom step with an explicit command and nonempty sources, the same Inspection.dependency_problem used for an existing product compares the current archive and tracked edits against the recorded dependency evidence. |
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

The exception is deliberately bounded to the kind that failed in Lab.
Built-in operations, custom steps without sources, datasets, recipes,
benchmarks, estimates and partial recovery retain their existing rules.
Scratch execution still uses working files. A new launch may stop
after a successful earlier command. Review the remaining plan.

## Compatibility and recovery

No schema, on-disk format, CLI option, permission or project definition
changes. Older clients can read accepted products and will still refuse
concurrent edits in their own builds. Reverting this change restores the
old completion rule. A previous failed run has no trustworthy published
product to recover automatically. Keep the failure and rebuild after
review. See the [recorder exercise](../plans/finding/reports/finished-command.md).
