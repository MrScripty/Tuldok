# R21 · Can a planned stop preserve measured work between periodic saves?

## Protocol before implementation

At 28da58d9 none of the three reference trainers accepts the R14
request. WorkMeter requires a due checkpoint phase. The budget reader
assumes the selected update is on that boundary, including after a
restart. Reproduce both limitations. Keep ordinary checkpoint windows
strict. A request must stop after a complete measured update and
before the final update. Keep the original global save cadence, even
after multiple interruptions. Do not count a requested save as a
periodic measurement. Require the selected step, original warmup,
counts and phase offsets to agree across the chain.

Run isolated CPU tests first. Qualify the changed CPU decoder using
the B36 verification-only procedure on core 4, three GiB, no swap.
Require the eight standard and recomputed fits to match B36 on
data, update traces, weights, ranking, generation, evaluations and
saved activation storage. Expect changed checkpoint hashes because
the trainer source contributes to the compatibility key. Compare the
hashes within mode and across engines. Keep the old references and
refuse unknown inputs. This is a correctness run under contention.

For each CPU reference trainer use the original B33 profiles at seed
17 and one math thread, hidden CUDA and 3 GiB per study. Request a stop
from a second process after observing at least 26 of 48 decoder updates,
900 of 1,600 image updates and 700 of 1,200 plume updates. Record any
missed request. Save the reviewed selection and resume it. Require zero
logged updates to repeat, byte-identical joined traces, identical final
tensors and matching held-out validation outputs against an uninterrupted
control. Compare effective steps, warmup, units and FLOPs. Confirm no
extra fit is planned after completion. Retain the projects, original
logs and failures. Measure request through exit and launch through new
work. These are planned stops. No relative speed, unplanned interruption
or GPU claim follows from this test.

## Results on December 29, 2026

All three CPU trainers stopped after a complete update. Each resumed at
the next update and finished with **zero logged updates repeated**.
A request is asynchronous. For example the plume trainer completed
39 more updates while a new CLI process requested its stop.

| Fit | Total updates | Last scheduled save | Request observed at | Saved at | Request through build return | Review launch through first new trace row |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Byte decoder | 48 | 24 | 26 | 27 | 5.51 s | 8.78 s |
| Character flow | 1,600 | 800 | 900 | 932 | 1.80 s | 3.07 s |
| Plume transport | 1,200 | 600 | 700 | 739 | 1.63 s | 2.82 s |

The extra saves preserved 3, 132 and 139 updates beyond the previous
scheduled saves. These are counts in the observed runs. Ordinary
cancellation could have stopped at a different step. The restart
clock began immediately before submitting the reviewed build. The
observer polled every 10 ms and saw one complete row on its first
positive read in all three cases. The times include CLI startup and
staging. Concurrent tests and host load varied. Each row represents
one planned stop, with no speed comparison.

At a2f94d56 the same seed-17 trainer ran under Tuldok and as a direct
uninterrupted CPU control. Training on each side used one thread.
The decoder had 50,563,072 parameters. The smaller image and transport
pilots had 1,399,568 and 2,981. All input files, joined trace bytes,
named model tensors, validation measurements, case rankings and
deterministic evaluation artifacts matched. The effective work reader
counted two warmup updates once per fit. These are fixed-work training
cost estimates, excluding evaluation and recovery overhead.

| Study revision | Timed work | Training FLOPs | Validation measurements | Parent → continuation |
| --- | ---: | ---: | ---: | --- |
| 0e016b53e9 | 11,776 tokens | 3,875,209,740,288 | 32 | 7dd967ec → 300fbea6 |
| 0fba14b4c5 | 102,272 images | 813,904,691,200 | 70 | 503225d2 → d532df5f |
| 3b7f455ba0 | 7,188 windows | 283,867,545,600 | 72 | 966c32ba → 74e39902 |

The [runner](../../../scripts/check_measured_stop.py) uses the B1
instrumentation and the matrix work reader on one fit per task. It
does not select a finalist or compare model quality. The retained
runs used the prefix's training labels and independently derived
total FLOPs. A second check after relocation constructed all expected
fields from the saved designs. The published runner incorporates
that stricter check.

### Recovery and failure checks

Combined a84da329 with the branch recovery integration at 7f24436f
in a private source export. The three verified backups contained
12 attempts, nine products and five checkpoints. Recovered them into
another PostgreSQL database and fresh storage on this machine. Checked
the saved step and manifest and payload hashes directly. Re-read the
attempt chains, recomputed expected work from the designs, joined
trace bytes, compared the CPU tensors via NumPy and checked all 174
measurements against direct PyTorch. Every plan required zero builds.
An early decoder check saw only 43 of the control's 48 updates. The
reported check ran after the control completed.

The three quick regression cases also request stops during warmup
and at update 11. The first verified stop is at 3. At first the test
wrongly expected the step-11 save to refer immediately to step 3.
The writer correctly chained through step 8. The test now inspects
the intermediate checkpoint before rotation and checks both links.
A separate matrix test rejects a changed stop step and a changed
offset. A stopped work prefix cannot serve as a final measurement.

### Repeat locally

Use a fresh PostgreSQL database, Linux, Python 3.12.3, torch 2.14.0+cpu,
SafeTensors 0.8.0, Pillow 12.3.0 and NumPy 2.3.5. Supply the licensed
local KMNIST cache. Use new directories outside Git. Keep the database
and project paths private. The desktop library entries under
**Planned stop** contain sources. The private measured-stop-2026-12-29
archive contains the original logs, hashes, backups and audit.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tests" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for name in plume-world character-flow byte-decoder
do
  systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 taskset -c 6 \
    python -m scripts.check_measured_stop "$name" "$BASE/$name" --kmnist "$TULDOK_KMNIST_CACHE"
done
```

The decoder ran on CPU 8 concurrently with image training on CPU 6.
The example above runs sequentially. The prior S6 GPU experiment uses
its pinned older source. Keep its project unchanged for continuation.

### Decoder compatibility

The [three recovery records](r21-recovery.json) preserve the attempt
IDs, costs, timings and validation hashes. Separately, all eight CPU
fits in the [decoder verification](r21-decoder.json) matched the
[previous decoder](b36-decoder.json) on inputs, updates, final weights,
evaluation, generation, rankings and saved activation storage. The
step-24 checkpoint hashes changed with the trainer compatibility key
and agreed between engines within each mode. The largest recorded
training RSS was 1,229,196 KiB. The host was busy during this check.
Do not use these times for throughput comparisons.

```bash
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 taskset -c 4 \
  python -m scripts.benchmark_decoder_recompute "$BASE/recompute" --core 4 --verify-only
```

### Regression checks

All 300 selected tests passed across the following modules. In the
first group 232 ran directly. The two KMNIST studies ran separately
with the local cache. The two disk exhaustion tests ran on a private
8 MiB volume using the [R8 procedure](plan.md#r8-linux-verification).
The second group passed 64 checks after registering the decoder record.

```bash
python -m unittest -v test_tuldok_project_work_budget test_tuldok_project_matrix \
  test_tuldok_checkpoint_stop test_tuldok_checkpoints test_tuldok_checkpoint_training \
  test_tuldok_project_continuation test_tuldok_byte_decoder test_tuldok_character_flow \
  test_tuldok_plume_world
python -m unittest -v test_tuldok_decoder_benchmark test_tuldok_decoder_gpu_benchmark \
  test_tuldok_restarts test_tuldok_research_benchmark test_checkpoint_audit
```
