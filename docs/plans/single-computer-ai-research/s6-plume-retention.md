# S6 · Can we reopen and verify a full plume study after losing the active database?

## Protocol recorded before training

Use the same simulation, architecture comparison, seeds, precision and
5,000 updates as [S2](s2-results.json). The original GPU products are
unavailable. Treat the new runs as reproductions of the same design.
Never pool them as additional independent seeds. Preselect scatter
for the paired test irrespective of validation. Keep every attempt.

Rehearse the workflow on CPU. Use one monitored CUDA command at a time
on the shared 24 GiB workstation. Reserve 8,192 MiB, cap the job at
6,144 MiB and allow at most 128 MiB of background compute. Check the
desktop and free capacity before each launch. Stop on a guard refusal,
monitor loss, driver errors or desktop instability. First run only
gather and scatter seed 17 at capacity, each limited to 30 seconds.
Require a sampled job peak below 4,096 MiB and a forecast below
135 seconds per fit using the [capacity formula](../../../examples/plume-world/README.md#gpu-sizing).
Limit each subsequent training attempt to 180 seconds.

Cancel gather seed 17 after logging at least 2,520 updates. Verify and
resume the checkpoint at 2,500. Record discarded work and require all
eight models to finish at 5,000 effective updates. Use separate CPU
validation and test commands with no additional training. Repeat from
fresh storage and a new project with uninterrupted training. Require
different run IDs, identical effective training identities, predictions
and case results using the example verifier. Report any discrepancy.

Keep editable Git projects and bundles, run directories including the
interrupted attempt, exported products, project database dumps and
local environment details. Verify products offline. Restore into an
empty database and check the same runs, verified measurements and
zero new builds for both panels. Report which dependencies are still
external. This tests same-host recovery, not hardware loss.
