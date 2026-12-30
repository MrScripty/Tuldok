# R31 · Stop a live command at its deadline between ordinary polls

## Before changing the launcher

At d890c694 a supervised decoder trial with a 30-second limit
reported success at 30.147 seconds. Elapsed time includes cleanup,
so that observation alone cannot tell us when the trainer exited.
Check whether a shorter command can keep doing work beyond its
limit and still succeed. Use an independent child which sleeps for
250 ms before publishing a marker, a 100 ms wall limit and the
ordinary half-second interval. Verify cancellation, exit status and
the marker. Check both polling and event-driven waits with a simulated
clock and include time already spent measuring disk usage.

Repeat a real 1-second boundary three times each on the original
and fixed versions. Alternate versions. Require commands sleeping
1.15 seconds to time out without a marker. Use a 0.5-second sleep
as a positive control. Measure command outcomes separately from
cleanup. Use CPU only. Keep the optional pre-timeout save and
cancellation behavior.

## Results on 30 December 2026

The ordinary launcher could wait another half-second with only a
fraction of a second left. The existing shorter wait applied only
when an early checkpoint was requested. The launcher now caps
each wait at the remaining time, including after checking disk use.
It still checks for cancellation and respects an observed exit.
An exit during a slow disk check initially triggered an unnecessary
stop in the revised code. A separate regression test covers that race.

| Command limit | Child sleep | Wait mode | Original marker writes | Revised marker writes |
| --- | --- | --- | ---: | ---: |
| 100 ms | 250 ms | Ordinary | 3/3 | 0/3 |
| 750 ms | 900 ms | Ordinary | 3/3 | 0/3 |
| 750 ms | 900 ms | Early cancellation | 0/3 | 0/3 |
| 1 s | 1.15 s | Ordinary | 0/3 | 0/3 |
| 30 s | 30.12 s | Ordinary | 0/1 | 0/1 |

The one-second test aligned with the normal half-second poll. Both
versions timed out. The short command reproduced the late success
in all three runs. In the additional 750 ms checks only the original
ordinary poll allowed a late marker. Each absent marker corresponded
to a timeout. All 24 positive controls completed and wrote their
markers after sleeping 30, 350 or 500 ms within the respective
budgets. These checks use the marker as evidence of the child's
progress, independent of the time reported after cleanup.

A follow-up at the [decoder trial](https://github.com/MrScripty/Tuldok/pull/585)
limit recorded 30.073 and 30.038 seconds including cleanup. Both CPU
children timed out. This leaves the GPU trainer's exit time unknown.
The deadline check is subject to scheduling and filesystem delays.

## Repeat

Use Linux, CPython 3.12 and private PostgreSQL 16 storage with CUDA
hidden. Run the following from the repository root. The launcher
suite includes the marker test and simulated waits after a 375 ms
disk check with 500 ms left. Both waits fell from 500 to 125 ms.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
python -m unittest test_tuldok_project_launcher test_tuldok_checkpoint_stop \
  test_tuldok_project_trial test_tuldok_project_cuda_trial \
  test_tuldok_project_check_trials test_tuldok_project_trial_decline_cli
```

All 144 tests passed. A separate preview on 22c49ed6 included the
checkpoint changes in [PR 579](https://github.com/MrScripty/Tuldok/pull/579)
and passed the 70 launcher and checkpoint stop tests. The local
command-deadline-2026-12-30 archive retains the scripts, per-run
observations and logs.
