# G42 · GPU admission while the project is busy

## Reproduction

At 7271bb7a a monitored step checked the GPU twice, then waited
to reopen its project and verify inputs. The project wait alone
can last 60 seconds. A short command could start and finish before
the next reading. With CUDA hidden, inject a 1.2 second delay into
input verification, two quiet readings and a third reading with
200 MiB of outside compute. The command wrote its PID marker and
succeeded with zero training samples. The third reading was never
requested.

## Independent lock check on December 31

Repeat with a second Python process opening the fixture project
through builds.opened. Hold it for 1.8 seconds from the second
admission check. Use the real PostgreSQL project lock, GPU slot,
build and launcher. Script only the monitor readings and timing
of lock acquisition. Keep CUDA hidden. Supply a 3,000 MiB reserve
and 6,000 MiB job limit. Start with 12,000 MiB free. Run a CPU
command that writes its PID and exits immediately.

| From reading three | Before, checks and launch | ea2643ed, checks and launch | Revised stop |
| --- | --- | --- | --- |
| Unchanged | 2, yes | 5, yes | None |
| Outside process, 512 MiB | 2, yes | 3, no | external |
| Free memory down to 8,900 MiB | 2, yes | 3, no | capacity |

The last case recorded the new minimum. All six histories counted
zero training samples. The check count comes from the stand-in,
independently of the stored sample count. These results demonstrate
the decision on a delayed launch. They cannot predict a driver
response or prevent activity between observations.

## Change and verification

One worker uses the existing isolated probe while the calling thread
checks the project. No project or connection moves to the worker.
The worker uses the full admission rules, including any earlier
background identities. It keeps the configured thresholds. The
launcher takes over the probe only after this worker exits.

A late query requires another input check. A second overlap refuses
launch instead of repeating indefinitely. A delayed worker also
checks an overdue sample. A test exposed an initial error path that
lost a simultaneous driver failure when inputs changed. The final
implementation propagates the monitor failure so an estimate batch
stops. The [contract](../../contracts/project-folder.md#the-gpu-lock)
describes the limits.

Use a disposable PostgreSQL 16 database reachable by Unix socket,
isolated settings and project home, a private network namespace and
CPU PyTorch. Run the suites sequentially in that namespace. The
fixtures set their own simulated policy. Preserve workstation settings
outside the test shell.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
unset TULDOK_GPU_RESERVE_MIB TULDOK_GPU_LIMIT_MIB TULDOK_GPU_BACKGROUND_MIB
python -m unittest -v test_tuldok_project_gpu_guard test_tuldok_project_builds.Ownership \
  test_tuldok_project_cuda_trial test_tuldok_project_launcher test_tuldok_project_cpu_runtime \
  test_tuldok_project_serving
```

The CPU run passed 193 tests. The additional late capacity estimate
case and its original driver failure counterpart both passed separately.
The late capacity case started neither command and skipped the second
estimate. The original delay regression, busy lock results, private
harness and logs are retained under gpu-admission-2026-12-31 in
Tuldok Research. The desktop GPU had multiple compute clients at
the initial observation. No CUDA workload ran.

The combined tree 8b0c28a6 also included the [checkpoint registration
test change](https://github.com/MrScripty/Tuldok/pull/659) at ef4e9ef6.
All 53 tests passed in test_tuldok_checkpoint_stop and the Monitored
and Desktop classes of test_tuldok_project_gpu_guard. Ruff passed on
the changed Python files.
