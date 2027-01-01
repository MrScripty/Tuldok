# A80 · Which models produced these paired comparisons?

## Before changing the reader

At 848d19df the seed reader can verify training inputs while
capturing scores. The condition, switch and grid readers use the
same historical definitions and panel checks but omit that option.
A user can reproduce the JEPA readout reversal from scores alone
even if the model files were lost. Require an explicit verified
path across these three readers and both CLI commands. Preserve
the original descriptive path for legacy exports. Reuse the same
inventory, settings and fit checks as saved seeds.

Require one result capture per evaluation, one verification per
distinct dependency and exact equality of the original reports
apart from provenance. Verify CLI, Python and capability discovery.
Refuse incomplete history, wrong or repeated pins, a changed
manifest, changed fit, changed shared dataset, mismatched recipe
and changed score. No partial answer on failure. Include shared
fit warnings. Verification cannot prove independent fits.

## Replay

Use two trusted copies each of the 12-seed JEPA replication (sharp
plumes by method and future), the encoder and predictor intervention
study (sharp field) and the steering grid (late cost). Recover legacy
links from the two original trusted JEPA run lists using separate
copies and verify those archived receipts. Use the prior W65 and
steering settings. Require agreement with separate full input
verification including all fit IDs, and exact prior numerical reports.
Require identical paired effects on both copies. Compare both JEPA
readouts independently using all 64 cases, both futures and 12 pairs.
Keep the original exports and Map unchanged.

Measure an offline read plus separately pinned input verification
against the combined reader, including the historical recipe checks
on the combined route. The separate commands lack a joint check on
inventory replacement. Use stable archives and encode the same
numerical answer and provenance, excluding interpreter startup and
imports. Clear process file caches. Warm both paths, run six pairs
alternating which starts, then reverse study order and starting
method for the replay copies. Record elapsed and process CPU
nanoseconds, including misses. Require 10% lower median elapsed time
on both copies for a speed claim per task. No direct framework or
human advantage follows. Run CPU only with CUDA hidden, four logical
CPUs, one math thread, 4 GiB without swap and no training.

## What changed

The [condition, switch and grid readers](../../contracts/script-v1.md#choose-a-saved-comparison)
now accept the same input checks as saved seed comparisons. Use
`--verify-inputs` to follow recorded links or `--expect-inventory` to
require a particular inventory. Check the evaluation-to-fit mapping
and groups of identical output trees before interpreting the result.
A trusted legacy export with an original run history can be linked
into a new directory. We used this separately for each JEPA copy
after checking the archived checksums for both inventories, both
project bundles and both run lists.

```python
from tuldok_project import v1

receipt = v1.link_saved_runs(project, source / "outputs", source / "runs.json", linked)
report = v1.compare_saved_conditions(
    project, linked, "test", "sharp", arms=["objective", "direct", "jepa"],
    change=["method", "magnitude", "density"], split=["future", "continue", "turn"],
    expect_inventory=receipt["inventory_sha256"],
)
```

## What the original models tell us

All 48 JEPA study and replay evaluation links matched the original
run histories. There were 48 distinct fit IDs. No complete fit tree
matched across copies, yet **all 24 corresponding probe.safetensors
files matched byte for byte** by SHA-256. Each copy had 24 distinct
probe digests. Counting runs or whole-tree digests as independent
models would double the evidence. Keep 12 seed pairs.

For each copy, direct arithmetic on 24 × 64 × 2 × 2 sharpness scores
reproduced every per-seed difference and change to within 1e-12.
JEPA minus direct was −0.042768 on magnitude and +0.049339 on
density, with lower scores better. The mean winner changed from
JEPA to direct in 57 of 64 cases. A strict majority of paired seeds
showed this reversal in 35 cases. The same fits produced both
readouts. Comparing different fit rosters cannot explain the reversal
here. This check cannot separate a property of the data from the
model or measurement.

The [initialization switches](w65-paired-switches.md) and steering
grid also reproduced their effects exactly. Each copy checked
24 evaluations + 24 fits + 1 dataset, 32 + 32 + 1 and 128 + 128 + 0
respectively for replication, switches and grid. All six verified CLI
reports matched Python. One score capture per evaluation and one
check per upstream tree sufficed. On disposable copies all 14 faults
failed closed. Each study rejected a wrong digest, changed score,
changed fit and inventory replacement during capture. The two with
shared data also rejected a changed dataset. Restoring the files
restored the original reports.

## Cost on this CPU

[Raw times](a80-times.jsonl) give elapsed and process CPU nanoseconds,
warm-up first. Median elapsed milliseconds over six measured reads
follow. Each cell compares the two separate reads at 848d19df with
the combined read at a55bc4af, in that order.

| Task | Study | Replay |
| --- | ---: | ---: |
| JEPA readouts | 221.2 → 215.6 | 216.7 → 207.3 |
| Initialization switches | 318.2 → 318.1 | 348.1 → 329.2 |
| Steering grid | 838.5 → 804.3 | 791.9 → 746.8 |

None met the 10% timing target. The benefit is one request with a
consistent inventory and historical fit checks. This is a warm
filesystem comparison on a shared workstation.

Run [the driver](a80_replay.py) with this checkout on PYTHONPATH
and arguments for the old checkout, project clones, linked JEPA
root, switch root and grid root. The clone directory holds
`jepa/project`, `parts/project` and `grid/project` at 5d24de06,
36f9d398 and afb5edc3. Each archive has study and replay subfolders
containing `linked` for JEPA or `outputs` for the others. Use trusted
copies matching the six embedded pins. The private archive
`verified-conditions-2027-01-01` retains both new linked exports,
receipts, fault and probe checks, reports and test logs.

The final targeted suite passed 290 tests across 13 modules with an
isolated PostgreSQL 16 cluster. No new training or GPU work ran.
