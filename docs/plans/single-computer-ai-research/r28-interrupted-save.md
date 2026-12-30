# R28 · Cancel during serialization in all three reference trainers

## Protocol before testing

At f4daed12 the reference runs cover recovery after a completed save.
Use the actual project launcher, cancellation, checkpoint audit,
review and continuation on CPU. For each trainer, compare with an
uninterrupted direct PyTorch control. Use the same source bytes for
both, including a test hook in the generated copy. Pause only the
second scheduled save of the first managed attempt, after flushing
32 KiB of PyTorch serialization into its private staging directory.
Fail the experiment if the pause expires. Use no special signal handler.

Exercise quick profiles first. Then run the reference CPU decoder,
pilot image generator and pilot world model for 48, 1,600 and 1,200
updates respectively. Halve each original save interval. Require one
published checkpoint at one quarter, a partial save halfway and an
explicit restart from the first checkpoint. Check both review forms.
Require identical prefix, repeated updates, suffix, final weights,
validation cases, ranking and comparable artifacts. Compare the final
scheduled checkpoint at three quarters with the direct control.
Require exactly four managed runs including the cancellation and
no work on the next plan. Record cancellation and recovery times,
including how many logged updates were lost. This is a correctness
test. One observation per profile cannot rank recovery performance.

Use an isolated local PostgreSQL 16 database, CPU PyTorch with CUDA
hidden, at most four CPUs, 6 GiB memory, no swap and at least 8 GiB
free before each study. Keep generated projects, private state and
logs outside the repository. Record failures and rerun fixed checks
in fresh directories.

## Rehearsal findings and revised checks before the larger runs

The quick plume save finished at 24,085 bytes before reaching the
pause. Use 8 KiB there and retain 32 KiB everywhere else. The quick
decoder and image trajectories and validation matched, but subsequent
PyTorch files had different hashes. The ZIP members with different
CRCs were data.pkl and the serialization ID. Every top-level state
field had the same fingerprint, including tensor dtype, dimensions
and contents. Require equality of these decoded state fingerprints
at the exact three-quarter step and keep both raw file hashes.
Continue verifying each published file against its own manifest.

The two cancellations left a partial state beside a verified step.
The audit gave no indication that a write had been interrupted. Count
private write entries by name in the existing inventory. Do not enter
them, treat them as published, change the verdict, guess a step or
recommend deletion. Check a write without a prior checkpoint, a mix
with verified and damaged slots, retirement entries, a link and the
inventory cap. Confirm the result in Python, CLI text and JSON and
on the real cancellations. Keep ordinary discovery unchanged.

## Generated trainer qualification

Changing the audit in checkpoints.py changes the code inventory
copied into every new decoder. Retain the B39 reference. Before
registering another source tree, repeat all eight B39 verification
fits with CPU 18, 3 GiB memory and no swap in a separate database.
Require the same storage observations, training fingerprints in
both modes, per-mode checkpoint bytes, rankings and runner. Verify
the inventory reverts to B39 by changing only the digest of the
checkpoint module. Do not interpret timings under concurrent load
as performance measurements.

## Results on December 30, 2026

All three 16-update rehearsals and the three longer CPU runs matched
their uninterrupted controls after the adjusted checks. Cancellation
left exactly one private partial state and one verified checkpoint.
The CLI and Python agreed when checking each stopped run again. The
two file hashes within each parent and its four-run project history
remained unchanged. Only the earlier completed save was selectable.
Both forms of plan review produced identical requests.

| Trainer | Parameters | Restored | Cancelled at | Repeated | Cancel to exit (s) | First observed new step | From staging (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 50,563,072 | 12 | 24 | 12 | 1.05 | 25 | 20.60 |
| Character flow | 1,399,568 | 400 | 800 | 400 | 0.78 | 829 | 7.56 |
| Plume | 2,981 | 300 | 600 | 300 | 0.91 | 603 | 4.53 |

Observation can lag progress between polls. All intervening update
records were present and matched. From the checkpoint through the
last logged step the respective trainer clocks advanced 15.44, 5.29
and 3.21 seconds. The three full continuation commands took 51.39,
19.22 and 11.46 seconds through completion, excluding planning and
evaluation. Every last scheduled save differed in serialized bytes
from the direct control. The full decoded fields matched, including
optimizer, schedule, random streams and the flow model's EMA.
The final weights and all 32, 70 and 72 validation observations
matched. Each final plan scheduled zero builds.

These are the CPU reference and pilot sizes. The image and plume
models are smaller than the GPU studies. No power loss, display
failure or physical GPU interruption was attempted.

### Reproduce

Use Linux, Python 3.12.3, PyTorch 2.14.0+cpu, the B1 packages, an
isolated PostgreSQL 16 database and an empty output directory outside
Git. Set KMNIST to the folder containing the four verified archives.

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for profile in quick larger; do
  options=()
  if [[ "$profile" == quick ]]; then options+=(--quick); fi
  for study in byte-decoder character-flow plume-world; do
    systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=0 \
      taskset -c 4,6,8,10 python -m scripts.benchmark_interrupted_save \
      "$OUT/$profile-$study" "$study" --kmnist "$KMNIST" "${options[@]}"
  done
done
```

The private checkpoint-write-2026-12-30 archive retains the original
failed checks, generated projects, raw traces, registration data,
audits and logs. The first rehearsals predated the audit change.
They were rechecked with the updated reader.

See the [three longer run records](r28-results.json) for per-field
digests, file hashes, observed times and exact selections. The
additional case check was run after training on all six retained
projects. The worst case in each project matched the direct evaluator
and led back through the resumed fit to the cancelled run, original
commit, exact checkpoint identity and confirmed restoration. On
the longer runs these were decoder window asyncio/windows_utils.py@796,
character group validation-5 and validation-scene-50 for the plume.
The comparison script now repeats that read after validation.

A fresh database restored from the private dump reproduced all six
case checks against the same local files. This tests record recovery
on one machine. The checkpoint audit, continuation, training, staging,
stop, restart and research benchmark suites passed 118 tests.
Two disk-full tests skipped in the ordinary suite then passed in the
[R8 isolated volume](plan.md#r8-linux-verification) with the database
user explicit. The namespace's default database role did not exist
on the first attempt. No host volume was filled.

A trainer exiting inside its first write leaves an empty audit with
one ignored write and no continuation command. The lost-service
test also verified the ignored write count before continuing.

### Decoder qualification results

The original pinned-source test rejected the changed reader. All
[eight verification fits](r28-decoder.json) then matched the B39
rankings, per-mode checkpoint bytes, storage and training fingerprints.
Only the source inventory, selected CPU and per-trial observations
differed in the two reports. Two trials reported host pressure.
Both activation modes passed with both engines. Registered the new
inventory alongside B39 and checked that replacing only the bundled
checkpoint module digest reproduces the B39 inventory. All 35 decoder
benchmark tests passed on CPU, including the source guard.

```bash
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 \
  taskset -c 18 python -m scripts.benchmark_decoder_recompute \
  "$OUT/qualify" --core 18 --verify-only
python -m unittest -v test_tuldok_decoder_benchmark test_tuldok_decoder_gpu_benchmark
```
