# A native build survives an unrelated commit

[Matched observations](sol.md#equal-duration-lab) · [Ownership and rollback](../../../decisions/project-finished-commands.md)
· [Editing during a build](../../../contracts/project-folder.md#edit-during-a-committed-build)

The most expensive repeated failure was rejecting a finished Lab
recorder after a separate edit. The three rejected commands ran
for 70.2, 80.0 and 84.5 seconds. The failure happened at publication.
It did not indicate a failed compiler or a slow data read.

## Reproduction

Use [the offline harness](../README.md), the Lab protocol revision
7c02c8c5f, the installed locked Cargo wrapper and a clean disposable
Tuldok profile. Review the target and limits. Run from the Lab root.

```bash
p=projects/surrogate-lab
ref=steps/shear-wave-v2-recorder
git rev-parse HEAD > "$D/approved"
tu plan "$p" "$ref"
timed recorder tu build --yes "$p" "$ref"
```

In another terminal in that checkout after the recorder starts,
create a local experiment branch and add a comment to the new
surrogate/experiments/equal_duration.py file. Commit that file alone.
Leave the recorder manifest, lockfile, sources, definition and environment
unchanged. When the command exits, inspect the run and repeat.

```bash
tu runs "$p" "$ref" --json
tu plan "$p" "$ref" --json
tu build --yes "$p" "$ref"
```

The run d36401f7616c4f61b56cc90687ffcc25 succeeded in 71.177 seconds.
The enclosing CLI took 73.96 seconds, 137.45 CPU seconds and 601100 KiB
peak RSS. The checkout had advanced to 709838daa in the disposable
clone. The sole run still cited 7c02c8c5f. The next plan showed one
built product and zero jobs. The repeat launched nothing.

A temporary tracked edit to probes/shear-wave-v2/Cargo.toml changed
the plan to one job. Restoring its exact bytes returned to zero. No
command ran against the edit. The observer initially looked for a
dependency list in the CLI runs summary. That field is absent. The
audit compared the declared paths at the producing commit directly
against the new revision and checked the saved run ID and revision.

## Acceptance checks

The focused tests first reproduced rejection of unrelated tracked and
committed edits. The command and worker tests now check that declared
source and helper changes fail, a different revision cannot start the
next command, and a queued job retains its original identity. Missing
source declarations still require a fixed checkout. An archive test
checks one integrity read at the same revision, a different selection,
and a damaged archive after a later commit. No inspection may repair
and then accept that damaged archive.

This is one controlled real build and a regression exercise. It does
not change the [agent timing or completion scores](sol.md). The trial
and research branches remain separate.
