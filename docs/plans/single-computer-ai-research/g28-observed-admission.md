# G28 · Check for intermittent GPU contention before committing to a fit

The interrupted plume continuation could start but stopped after
25 seconds when GPU compute could no longer be attributed. A separate
90-second trace found other compute in 11 of 180 readings. A later
trace found it in 19 of 180. Neither trace tells us which process
interrupted training.

## Before implementation

Keep the existing one-shot CLI and Python response. Add an optional
bounded period after the first successful admission. Recheck the same
policy against the same initially observed desktop clients. Never enroll
an arrival as an existing client. Stop at the first refusal, unavailable
lock or monitor error. Do not occupy the GPU slot between checks. Keep
the JSON size bounded and exclude client names and IDs. A successful
observation cannot authorize a launch.

Test the CLI, Python and the real isolated probe protocol with scripted
readings on CPU. Require the original check to pass on a quiet first
sample and the extended check to detect a brief later arrival. Verify
terminal evidence, changes in client identity, slot contention, invalid
durations and monitor loss. Rehearse the timing of both stored traces
with a same-user stand-in at the measured allocation sizes and a quiet
synthetic utilization, since the original trace has no process identity.
Compare outcomes on the first 90 seconds. Retain the original time
spacing for at least one replay. Separately use a short read-only
hardware observation with the desktop policy. No CUDA workload.

## December 29 results

At 02a4f4a9 both single checks passed. The extended checks refused
the first arrival, including a small allocation below the background
limit. The allowance is for clients present on initial admission.

| Local trace | First compute reading | Bytes as MiB | Passed checks | Observed seconds | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| After the stop | 84 | 140.60 | 83 | 41.551 | external |
| Second observation | 11 | 9.09 | 10 | 5.005 | external |

For each 180-reading trace, keep the free and client bytes, use
24,463 MiB total and set utilization to 4% to isolate client arrival.
Represent each nonempty sample with the replay process's own PID
and use the original half-second spacing. Run the one-shot and then
the extended check from the beginning of each trace through
`tests/project_gpu_probe_stand_in.py`. The driver rows are simulated.
Only the observed bytes and arrival order came from hardware.

An initial replay shared a GPU lock with the live status check. It
returned busy after 6.53 seconds as required. The table uses separate
project homes. A second test takes the slot during sleep and checks
that the observer yields. A keyboard interrupt must close the probe
and release the slot.

The separate read-only observation used an RTX 5090 Laptop GPU and
the following settings. It stopped immediately at the first reading.
Existing compute clients used 2,478.91 MiB with 20,514.31 MiB free.
The command returned `background` and exited 3 without launching CUDA.

```bash
export TULDOK_GPU_RESERVE_MIB=8192 TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
python -m tuldok_project gpu-status --observe 5 --json
```

The private copy under `plume-gpu-2026-12-29/observations` contains
the replay script, responses and test logs. This is evidence that
the checks can detect these arrivals before training. It cannot
predict which jobs will arrive later or quantify GPU time saved.

## Integrated check

Combine the following commits in order on ee3cb785 in a disposable
checkout. The local merge commits are unnecessary to reproduce it.

| Commit | Change |
| --- | --- |
| 461ad1ba | Confirm trainer exit after a cancellation request |
| 13fa0a69 | Explain an unattributed GPU allocation |
| d8a0d711 | Check repeated plume updates |
| ed4a55f4 | Compare validation forecasts before and after restoration |
| 02a4f4a9 | Observe GPU admission over time |

With CUDA hidden, CPU PyTorch and isolated PostgreSQL, the following
78 tests passed in 107.259 seconds. Ruff passed on the observation
changes. No extra processes remained from the interrupted probe test.

```bash
PYTHONPATH="$PWD:$PWD/tests" python -W always::ResourceWarning -m unittest -v \
  test_tuldok_project_gpu_guard test_tuldok_project_v1 test_tuldok_plume_world
```

Against the second restored plume database, the combined checkout
also reproduced the 83 matching updates, child failure status and
[M11 validation comparison](https://github.com/MrScripty/Tuldok/pull/512). Scores, interactive
HTML and the overlap report matched the individual branch results
byte for byte. Use the original PyTorch build with CUDA hidden for
that comparison.
