# G31 · How often can the decoder inspect GPU memory?

## Protocol before implementation

[G19](plan.md#g19-results) measured throughput after a sampled warmup.
It cannot tell a researcher what the four snapshots cost inside training.
Use its byte decoder, corpus, full attention, BF16 and AdamW. Keep the
study trainer untouched. At a2433966, compare two copies of Fit in one
process using the same initial seed, packed offsets, learning rates and
dropout RNG states. Restore the common RNG before each update and compare
the resulting states. Alternate first position. Synchronize before timing
and through completion. Include hooks, snapshots and summary construction.
Exclude RNG restoration, report I/O and the final state comparison.

Require exact traces including loss and gradient norm, equal scheduler,
parameters, gradients and optimizer tensors. Check all four phases,
allocator availability, input, activation, weight, gradient and moment
bytes independently. Record raw times and allocator peaks. The two fits
share one allocator. Its peaks describe this paired test, not one fit.
Check CPU-only first, including rejected device mismatches, report
publication and the existing guard and meter suites.

Run up to three separate managed trials on the reference GPU. Use six
warmup pairs followed by 50 timed pairs per trial. Use a 30 second
wall limit per launch, 8,192 MiB reserve, 6,144 MiB job cap and 128 MiB
background allowance. Observe admission for five seconds before each,
hold the workstation slot, check telemetry and kernel errors after each
and stop on refusal, missing readings, driver trouble or instability.

Report median paired extra time and ratio of median times per trial.
Investigate any trial over the G5 threshold of 2 ms added or a ratio
over 1.15. Report both orders separately. Treat launches as sessions
and steps as repeated observations. If over budget, profile the phase
reader on CPU and test a lower cost path against the same checks.
A cadence forecast may divide positive incremental cost by the interval.
Require actual timing before recommending a cadence.

## CPU cost follow-up before changing the reader

The CPU rehearsal took 10.38 ms extra per sampled update at 16 layers,
width 96, three heads, context 32 and batch two on one thread. A separate
cProfile run attributed 1.237 of the 1.378 seconds in sample to the
storage traversal. Across 224 samples it visited 132,036 tensors. Check
whether a single pass for parameters and gradients plus keeping device
objects through collection reduces this cost. Preserve overlap priority,
node limits and live state changes. Never reuse tensor identities across
snapshots.

Alternate the old and new readers over 100 pairs after ten warmups in
each of three processes. Take a four-phase report on one frozen post-step
model, including its gradients and AdamW state, at the rehearsal shape.
Require identical reports and target at least 10% lower median elapsed
time per process. Report misses. This isolates traversal, without timing
training or callbacks. Repeat the matched updates with the new reader.

## Hardware follow-up after the first launch

The original reader (93a1df9c) took 14.58 ms extra with a 1.257 ratio.
The trial recorded 47 device readings with at least 19,990 MiB free.
Use the remaining two launches to measure the revised reader, first
every update and then every fifth timed update. In both cases sample
every warmup. The fifth-update schedule samples five times per order.
For that trial also compare total synchronized elapsed time with the
control over all 50 steps. Target at most 5% total overhead. Keep
the sampled comparisons separate. This is a pilot with one launch
per condition. Host variation can mask changes across launches.

## December 30 measurements

[Raw pairs](g31-timings.json) are nanoseconds. In reader1 through
reader3 the first column is the original and the second is revised.
All 300 four-phase CPU reports agreed. The three median times fell
from 6.38 to 5.19 ms, 6.67 to 5.35 ms and 7.01 to 5.98 ms. The
14.6–19.7% reductions all passed the isolated target. The reader
walks weights and gradients together and converts device names to
strings once per device per snapshot. It still checks storage anew.

The remaining arrays are bare and monitored update times. The first
path ran first on odd rows, counting from one. All times below are ms.
The order columns give median monitored minus bare time within pairs.
Total compares the sums, including outliers.

| Array | Device and sampling | Median bare | Median monitored | Bare first | Monitored first | All pairs | Total change |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| rehearsal | CPU original, every step | 42.09 | 49.77 | 9.49 | 7.55 | 7.83 | +25.0% |
| rehearsalnew | CPU revised, every step | 37.23 | 43.29 | 10.79 | 3.74 | 4.33 | +20.2% |
| rehearsalfifth | CPU revised, every fifth | 56.42 | 57.21 | 0.65 | 0.06 | 0.58 | +3.2% |
| original | GPU original, every step | 61.23 | 76.96 | 13.35 | 17.29 | 14.58 | +26.5% |

Every continuous trial missed both thresholds. On CPU the fifth-step
trial passed the total target, with 9.84 ms extra on sampled steps
(9.63 and 10.21 by order) and 0.12 ms on other steps. Final CPU phase
reports matched byte for byte. Substantial differences between bare
medians prevent assigning cross-session timing changes to the reader.

The full decoder on CUDA used 50,759,680 parameters. After the final
optimizer step the report covered 203,038,720 weight bytes, as many
gradient bytes, 406,077,440 AdamW moment bytes and 528 CPU counter
bytes. The MLP activation, logits and shared input storage matched
16,777,216, 2,113,536 and 65,536 bytes. Peak allocated memory was
3,027,289,088 bytes. Across 47 readings the process peaked at
3,468,689,408 bytes. This includes both fits. Traces, RNG and final
states matched. Keep sampling outside timed training when possible.

The revised continuous GPU run **failed**. The trainer exited with
status zero and zero strays. Tuldok stopped on ownership after 43
samples and published no product. Both trials recorded at least
20,970,274,816 free bytes and zero peak background bytes. No matching
NVIDIA kernel errors appeared. Output files existed before shutdown.
Their timings are excluded. Stop here per protocol. The revised GPU
cost and fifth-step result remain open pending exit investigation.
The private decoder-probes-2026-12-30 archive retains both attempts.

## Reproduce

Use the [pilot preparation and limits](../../../examples/byte-decoder/README.md#check-gpu-memory-before-a-study)
and the following section on paired trials. Use CPython 3.12.3, Linux,
an isolated PostgreSQL 16 database and CUDA PyTorch 2.10.0+cu128 on the
RTX 5090 Laptop GPU. Retain the original GPU slot while using a private
projects home. Use the equivalent v1.trial with CUBLAS_WORKSPACE_CONFIG
set to `:4096:8`. Use 93a1df9c without the every option for the original,
727056fb for revised trials. Update the copy of tuldok_log as well.
Use four CPUs, 5 GiB host memory and no swap. Do not run the two
measurements at once. Keep the project's data and run reports private.

For CPU storage isolation, use torch 2.14.0+cpu and one thread.
Use the same prepared training data and config with device cpu,
width 96, heads 3, batch 2, context 32 and threads 1. In the
directory with train.py, decoder.json and train.bin, run with
the revised repository first on PYTHONPATH. Use a clean copy
of the original memory module for the argument.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$ROOT:$ROOT/tests"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
plan=docs/plans/single-computer-ai-research
git -C "$ROOT" show 93a1df9c:tuldok_log/memory.py > "$WORK/previous.py"
for i in 1 2 3; do
  taskset -c 4 python "$ROOT/$plan/g31_reader.py" "$WORK/previous.py" > "$WORK/reader$i.json"
done
cd "$ROOT"
python -m unittest test_tuldok_decoder_pilot test_tuldok_project_memory test_tuldok_project_gpu_guard
```

All 65 tests passed including the changed gradient and shared storage
checks. Ruff and the whitespace check passed.
