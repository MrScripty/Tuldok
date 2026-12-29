# B29 · Independent CPU training on one workstation

The training width study has 48 independent CPU fits. At bb7dd022
Tuldok ran only the evaluation commands in parallel. This made the
training phase a useful way to measure iteration time. The
[study protocol](https://github.com/MrScripty/Tuldok/blob/08dd8f9c/docs/research/jepa-training-width.md)
selected four simultaneous CPU recipes, four evaluations in either
build and a 10% minimum reduction in elapsed time. Keep the same
workload and command limits per run. Require exact tensors and scores.

## Behavior

Use [recipe jobs](../../contracts/project-folder.md#train-independent-cpu-recipes-together)
only for independent CPU commands that can safely share a machine.
Use one job by default. Extend the existing benchmark group runner
to cover approved, adjacent CPU recipes with no product dependency
within the group. Keep each start callback clear of project access
by its siblings. Interrupt all active supervisors from the foreground,
drain the group before continuing and retain the original acceptance
checks for each product. Keep GPUs, continuation, scratch, workers
and sweeps out of parallel training. No change to the stored schema.

## Verification on December 28, 2026

Ran separate builds of the same a906782 project, from the same
source bundle, with empty PostgreSQL databases and product stores.
Each used Python 3.12.3, torch 2.14.0+cpu, one trainer thread, CUDA
hidden, 96 simulation families and 12 sets of four fits. Timed the
complete build with GNU time after environment connection.

| Build | Concurrent fits | Concurrent evaluations | Seconds | CPU use | Maximum RSS in KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Serial 08dd8f9c | 1 | 4 | 442.8 | 124% | 396832 |
| Replay 1b4ea4e2 | 4 | 4 | 161.0 | 385% | 396284 |

Run timestamps confirmed the concurrency limits and no overlap
between training, evaluation and data preparation. All 97 commands
succeeded per build. The 48 weights files matched tensor for tensor
and all 36,864 scores matched exactly. Replanning scheduled zero work.
Elapsed time fell 63.6%. Total reported user plus system CPU time
rose from 550.53 to 620.18 seconds. Maximum RSS does not measure total
memory across simultaneous fits. The fixed order, other tests on the
desktop and filesystem caches limit inference from this single replay.
This measures local automation. It establishes no advantage against
other tools or on GPU runs.

The initial overlap test failed before the option existed. Testing
also exposed a cancellation race when start callbacks could compete
with sibling project writes. The final 16 CPU job tests cover that
case, preparation failure, selective invalidation, individual and
group cancellation, dependency and device barriers, failed fits and
reuse. The broader build, CLI, continuation and snapshot run passed
208 tests. Both deferred disk tests passed on a private 8 MiB tmpfs.
The private jepa-training-width-2026-12-28 archive includes the two
inventories, timing records and independent verification.
