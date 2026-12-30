# B63 · Can a decoder skip random initialization when resuming?

## Decision before measurement

Use the [B48](b48-restore-overlap.md) trusted step 24 restart directory
on 23f45fec. Keep the original source files, checkpoint bytes and identity
checks. Compare ordinary decoder construction with construction on the
PyTorch meta device followed by to_empty on CPU. Test both Tuldok with
overlapped verification and direct PyTorch with manifest verification.
Only the replay harness will change construction. Keep strict state loading,
AdamW, cosine schedule and deterministic settings. Never train from the
empty model without loading the saved state.

Use CPUs 4 and 6 with one math thread, CUDA hidden, a shared bytecode
cache and fresh interpreters. Warm each method once. Then balance order
and preceding method across four rounds using ABDC, BCAD, CDBA, DACB.
A and B are ordinary and empty Tuldok. C and D are ordinary and empty
direct PyTorch. Keep every time. Record host pressure before launch.
Stop at a trace mismatch on any of steps 25–27, disagreement in the
step 27 model, optimizer, scheduler, cursor or RNG fingerprints, peak
trainer RSS above 3 GiB, or a process timeout of 600 seconds. Limit
the whole group to 4 GiB with swap disabled.

Require at least 10% lower median launch-to-restore time than ordinary
Tuldok to pursue this change. Separately require 10% less median time
through step 27 than the faster direct method to claim a competitive
gain on this task. Report step 25 and peak memory as well. These clocks
exclude staging, post-training state checks and project selection.
This is a shared-host CPU screening experiment. A changed trainer would
require fresh qualification before adoption.

## Results on 30 December 2026

The prototype passed both screening targets. Empty allocation reduced
the managed median through restore by 11.9%. It reached update 27 in
6.506 seconds, 17.3% sooner than the faster direct median. All
[20 launches](b63-starts.json) reproduced the three uninterrupted
updates. Their final state fingerprints agreed, including optimizer,
scheduler and RNG. Times are medians in seconds after warmup. Peak
RSS includes warmups and the final fingerprint check.

| Method | Restored | Step 25 | Step 27 | Step 27 range | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Managed | 3.006 | 4.421 | 7.033 | 6.181–12.987 | 1209 |
| Managed empty | 2.648 | 3.975 | 6.506 | 6.115–9.103 | 1228 |
| Direct | 3.355 | 4.958 | 8.646 | 6.513–9.878 | 1219 |
| Direct empty | 3.386 | 5.044 | 7.870 | 6.151–8.110 | 1210 |

The host varied substantially. Ten-second CPU pressure before measured
launches ranged from 2.57% to 38.39%. Managed empty beat ordinary
managed through restoration in three of four rounds. At update 27 it
beat direct empty in three rounds, with a margin of only 35 ms in
the last. Direct empty itself took slightly longer to restore than
ordinary direct by median. Four rounds cannot separate the overall
gain from scheduling effects.

This warrants a repeat on a quieter host. Before changing the example,
check resume with a freshly qualified trainer and compare with
Accelerate as well as direct PyTorch, including project staging and
a real interruption. The [B33](b33-restart-progress.md) recovery
result remains the reference. This experiment does not measure GPU
recovery. Fresh fits still need ordinary initialization.

## Reproduce the screening experiment

Use Linux, Python 3.12.3, CPU PyTorch 2.14.0 and NumPy 2.3.5. Start
from the trusted B48 starts directory after verifying its checksums.
The replay uses the original generated trainer including its benchmark
print statement. It overrides construction inside the worker process.
Never point the script at the archived directory. It creates a cache
and writes continuation metadata. Set SOURCE to the B48 starts
directory and WORK to an empty private directory outside the checkout.

```bash
mkdir "$WORK/starts"
cp -a "$SOURCE"/{restore.json,template,train.bin,saved,checkpoints-v1,report.json} "$WORK/starts/"
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4,6 \
  python "$plan/b63_replay.py" "$WORK/starts"
python -m unittest test_decoder_empty_restore test_decoder_restore_overlap \
  test_tuldok_restarts test_tuldok_decoder_benchmark
```

The four suites passed 46 tests. The private decoder-empty-restart-2026-12-30
archive contains the protocol, replay inputs, logs and results.

## Second series declared before repeating

Repeat the four methods from ef1f6dc3 with the same hardware, inputs,
warmups, balanced order, memory limits, state checks and both 10%
thresholds. Before **every** launch, including warmups, call
scripts.benchmark_decoder.quiet_start. Require ten-second CPU and I/O
pressure below 1% within 180 seconds. Retain all launches, even if load
rises during training. Keep the series separate. Require the same step 27
fingerprints as the first series. Treat only a second pass on the same
endpoint as replication. After this comparison, test against Accelerate
and include staging before making a claim about the complete workflow.

### Admission result on 30 December 2026

The first quiet_start call timed out after 180 seconds before
launching a trainer. Observed I/O pressure exceeded the 1% ceiling.
No timing or state observation qualified. The quiet replication
remains open. To repeat with the same fresh starts copy procedure,
use this entry point in place of the direct replay command.

```bash
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4,6 \
  python - "$WORK/starts" <<'PY'
from pathlib import Path
import runpy, sys
from scripts.benchmark_decoder import quiet_start
measure = runpy.run_path('docs/plans/single-computer-ai-research/b63_replay.py')['measure']
measure.__globals__['pressure'] = quiet_start
measure(Path(sys.argv[1]).resolve(strict=True))
PY
```

The separate [staging comparison](https://github.com/MrScripty/Tuldok/pull/608)
kept all shared-host timings and added Accelerate. The prototype missed
both 10% targets there. Its original 17.3% margin does not justify
a change to the example.

### Completed retry on 30 December 2026

When both starting readings fell below 1%, we retried from the
first warmup with the same criteria. The previous attempt had
produced no launch records. All [20 launches](b63-quiet.json)
passed admission. Maximum CPU and I/O readings before launch were
0.33% and 0.97%. Other processes could still run during a measurement.
Every trace and final state fingerprint matched the first series.
Peak trainer RSS was 1,243,364 KiB.

| Method | Median seconds through restore | Step 25 | Step 27 |
| --- | ---: | ---: | ---: |
| Managed | 2.029 | 3.190 | 5.312 |
| Managed empty | 2.016 | 3.199 | 5.394 |
| Direct | 2.214 | 3.338 | 5.492 |
| Direct empty | 2.098 | 3.303 | 5.540 |

**Neither timing result replicated.** Empty allocation reduced median
restore time by 0.66%. It reached step 27 in 1.77% less time than
the faster direct control and 1.56% more time than ordinary managed
recovery. Keep ordinary initialization. The two series do not isolate
which host conditions contributed to the different margins.
