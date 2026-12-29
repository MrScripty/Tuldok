# R13 · Avoid suggesting an impossible continuation

At 172f13af three CLI tests reproduced the same problem. A child
published a checkpoint but damaged its staged source, recorded a
wrong restored step or saved only at the restored step. In each case
`tu run` suggested `tu plan --continue-at` for a checkpoint that
the planner could never accept. The workspace already filtered
these choices.

The CLI retains the manifest listing and now offers a read of the
preceding attempt when verification failed or no later step exists.
A missing report after builder exit is different. The planner can
still review the retained staged copy and trainer confirmation.
The help for `tu resume` points to training recovery before showing
the commands for working with research receipts.

On December 29 the affected tests followed each replacement hint,
opened the parent and previewed its latest step without launching
a run. Both trainer exits in the damaged-copy case were covered.
The invalid descendants remained refused. The builder-exit test
kept its step 6 preview and verified the retained copy. None of
the approval, validation or JSON contracts changed.

With the CPU-only interpreter, disposable PostgreSQL and repository
and tests on PYTHONPATH, run the following command.

```sh
python -m unittest test_tuldok_project_continuation test_tuldok_project_cli.EntryGuide test_decision_proposal_surface
```

Sixty-five tests passed. Both skipped disk-full tests passed separately
on an isolated 8 MiB volume using the [R8 procedure](plan.md#r8-linux-verification).
Three tests passed again after strengthening the checks on the
replacement preview and its unchanged history. Ruff and whitespace
checks passed. This exercises scripted CLI choices. It does not
measure how fast a researcher diagnoses a failure.
