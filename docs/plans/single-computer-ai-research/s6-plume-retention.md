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

## First restoration checks on December 29

At a20d493d the isolated plume and GPU guard suites passed 56 tests.
The CPU quick study produced 13 runs. Store the project Git bundle,
the complete project home, a schema dump and a separate export of the
current products. Restore the dump into a new database and use the same
project and product paths. All 13 IDs and states matched. The example
verifier returned identical JSON, both panels planned zero builds and
offline product verification passed. A second restore into a private
local service opened in the desktop picker. The Python API returned
the same 13 runs there. This does not test moving the original paths.

The two CUDA sizing fits at seed 17 passed. Gather took 8.010 s with
a 780 MiB sampled peak and 89.41 s forecast. Scatter took 8.511 s with
a 778 MiB peak and 95.76 s forecast. The first full command stopped
after the requested cancellation. It also recorded an ownership stop,
so the sequence halted. The 54.482 s attempt logged 2,583 updates.
Both the 2,000 and 2,500 checkpoints verified. A separate restore of
the in-progress study's database into an empty database returned the
same run and checkpoint report byte for byte. Keep these records and
the guard stop visible even if a later continuation succeeds.

## What survived the failed continuation?

After the CPU shutdown regression and a separate bounded GPU cancellation
check at 6a2e7159, explicitly continue the interrupted gather fit from
update 2,500. A restored trainer logged updates 2,501–3,670. An external
compute refusal ended the command with SIGTERM and no strays. It produced
no accepted model. The new checkpoints at 3,000 and 3,500 both verified.
The latest one leaves 170 logged updates to repeat.

The background peak was zero for the admitted clients. The old report
does not identify the rejected allocation. In two subsequent observation
periods with training stopped, 11 and 19 of 180 half-second readings
respectively included GPU compute. Peak observed allocations were
161.79 and 227.79 MiB. These samples cannot establish the source of
the earlier refusal. Keep the full training sequence stopped until
a new capacity review finds a suitable interval.

Restore a fresh schema dump into another empty database. Both run
and checkpoint reports match the originals. Open the same paths in
a private desktop profile. The project has the simulator run and
two training attempts. The saved map contains both this project
and the earlier CPU rehearsal. Check all six scatter recipes against
their gather controls at the same seeds and verify the common design
parent. Recipe entries describe the design, including unbuilt arms.

With CUDA hidden, run the [overlap check](../../../examples/plume-world/README.md#interrupt-and-reproduce)
against the restored profile. The continuation ID starts with
`9dbf8d65`. Its recorded parent starts with `84830634`. The verifier
reported the child state as failed and matched all 83 complete rows
from 2,501 through 2,583 byte for byte. This comparison exercises
actual GPU continuation. It has no evidence about the final weights.

The example suite passed all 15 tests in 77.586 seconds on CPU,
including changed batch, learning rate, loss or gradient, missing
steps, partial writes, zero overlap and the complete quick study.

```bash
python -m unittest -v test_tuldok_plume_world
```

The remaining S6 checks are a finished continued fit, seven other
fits, both panels, uninterrupted replay and full product recovery.
Keep the verified partial study separate from S2's completed results.
