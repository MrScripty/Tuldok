# R45 · Keeping optimizer updates on Ctrl+C

## Protocol before implementation

At 9406ae09 a foreground interrupt stops even a trainer registered
for checkpoint requests. Compare the ordinary interrupt with an explicit
opt-in on the CPU plume pilot, seed 17, 1,200 updates including warmup,
periodic save at 600. Use separate committed projects, private stores
and an isolated database. Hide CUDA. Use one CPU thread and a 4 GiB
client limit. Stop a build if it takes more than 600 seconds.

Send one SIGINT to the foreground builder after observing at least 750
complete trace rows. Require both builds to stop before completion
without publishing a fit. The ordinary stop should lose at least 150
logged updates relative to step 600. Require the opt-in stop to verify
a save at the last logged step and lose zero logged updates. Repeat
the opt-in after 250 rows to exercise a stop before any periodic save.
Reject a run that missed its intended interval.

Review each selected save, continue explicitly, and compare the entire
joined trace, including every repeated row, final weights and validation
scores with uninterrupted direct PyTorch. Require exact agreement and
zero builds when replanning. Retain and verify a backup of each project.
Report the observed step at signal, last complete step, saved step and
time to return. Timing is descriptive. This tests cooperative stops,
without claiming an advantage over other frameworks or protection
from sudden power loss.

## Results on December 30, 2026

Both opt-in stops preserved all logged updates. In the ordinary run,
150 updates had to be repeated. The trainer completed two and four
more updates after the last observation before each opt-in signal.
The [measurements](r45-results.json) include run IDs, checkpoint
identities and digests of the matching results.

| Stop | Rows seen before SIGINT | Last parent step | Verified save | First resumed step | Repeated updates | SIGINT to return |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary | 750 | 750 | 600 | 601 | 150 | 321 ms |
| Opt-in | 750 | 752 | 752 | 753 | 0 | 615 ms |
| Opt-in before first periodic save | 250 | 254 | 254 | 255 | 0 | 571 ms |

The ordinary process exited on SIGTERM. The other two exited with
status 75 and a verified checkpoint receipt. All three builds returned
1 and published no fit until explicitly continued. Every parent and
child trace row matched the corresponding uninterrupted PyTorch row,
including the repeated segment. Each control had 1,200 rows recording
step, batch digest, loss, learning rate and gradient norm. All three
controls also agreed on inputs, traces, weight tensors and 72 validation
measurements. The table uses the first actual trace row after restore.
The progress monitor sampled later steps 609, 758 and 265 respectively.

Separate offline checks verified the interrupted saves inside the
three backups. After recovery into an empty database and fresh product
stores each project retained four runs and three products. Reconnecting
the interpreter left zero builds and zero blocked steps for validation.
All nine exported products verified. Search the private research Map for
**Plume · Ctrl+C** to see the three follow-ups and their comparisons.
These are independent executions of the same design and seed.

## Reproduction

Implementation b32bbe92, Python 3.12.3, PyTorch 2.14.0+cpu, NumPy
2.3.5, SafeTensors 0.8.0, PostgreSQL 16. From the repository root,
use the CPU training environment with TULDOK_DATABASE_URL pointing at
a disposable database. Choose a new directory outside Git for OUT.

```sh
plan=docs/plans/single-computer-ai-research
export CUDA_VISIBLE_DEVICES="" PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  taskset -c 4 python "$plan/r45_interrupt.py" "$OUT"
```

Each project directory contains a backup and its separate receipt.
Follow [project recovery](../../research-projects.md) using a different
database, settings file and empty project home. Check the recovered
runs and plan `benchmarks/validation` after reconnecting Python.
The [script](r45_interrupt.py) signals only its own isolated CLI child.
The CPU experiment ran alongside regression tests on other cores.
There was one interruption per condition. Larger saves, GPU workloads,
unregistered trainers and abrupt failures need separate evidence.

The launcher, CLI, continuation, checkpoint, CPU parallelism and GPU
guard suites passed 260 distinct tests across overlapping runs. Five
required the CPU training interpreter and two required a private
8 MiB test volume. A real second interrupt stopped a waiting trainer.
Controlled-clock cases covered expiry, the original wall and disk
limits, SIGTERM and ordinary cancellation.
