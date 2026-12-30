# G27 · Check trainer exit during requested cancellation

At a20d493d, a managed RTX 5090 Laptop plume run received a cancellation
request at update 2,522. The trace ended at 2,583. The supervisor recorded
SIGTERM, no strays and cancellation. Both retained checkpoints verified.
The GPU report recorded an ownership stop after 108 samples. The last
trace write preceded the outcome file by 516 ms. No matching NVIDIA
kernel errors appeared. The monitor did not record the process exit
delay, so this observation alone cannot establish the cause.

## Reproduction and decision

On Linux, start a Python child with the launcher's run ID, 110,000
separate anonymous 4 KiB mappings and no GPU. Read its PID in a simulated
780 MiB device row. Request termination, wait until the child's environment
disappears and repeat the reading. Measure through process exit. Three
trials hit the 200 ms ownership stop and exited at 320.5, 363.4 and
320.3 ms. The same experiment with a cancel file and the changed guard
confirmed all three exits at 301.1, 300.7 and 292.3 ms.

Only an explicit cancel file extends the shared deadline to 500 ms.
The custodian checks the request independently. Live or reused processes,
outsiders and pressure must still fail. A deterministic 350 ms simulated
exit during cancellation failed before this change. The same exit must
still fail outside cancellation. Require refusal at 600 ms either way.

## Bounded hardware check

After the CPU supervision tests, repeat one controlled cancellation at
capacity size, keeping the 30 second wall limit, 8,192 MiB desktop reserve,
6,144 MiB job limit and 128 MiB background allowance. Keep the interrupted
outputs and review the monitor before proceeding. Stop on any refusal,
driver error or instability. This check can verify cancellation on a
physical GPU. It only exercises the longer deadline if Linux actually
takes more than 200 ms to confirm the sampled process exit.

## Verification on December 29

With CUDA hidden and an isolated PostgreSQL service, run the following
from the repository with the root and tests on PYTHONPATH.

```bash
python -m unittest -v test_tuldok_project_{gpu_guard,cuda_trial,serving,sweeps,launcher,continuation}
```

At 6a2e7159 the suites ran 240 tests in 275.081 seconds. 238 passed.
Two tests requiring a separate full-volume fixture were skipped.
Ruff passed on both Python files.

Using the same capacity project, request cancellation of gather seed
29 after update 66. The trainer had logged all 128 updates by shutdown.
The custodian recorded cancellation with SIGTERM, 5.818 seconds and
zero strays. Step 64 verified. The monitor recorded 11 samples, 780 MiB
job peak, over 22,400 MiB free and no guard stop. The exit timing probe
was never called in that attempt. This confirms a clean cancellation on
hardware. Only the CPU tests demonstrate the longer wait, and this
trial still discarded 64 logged updates after the last checkpoint.
