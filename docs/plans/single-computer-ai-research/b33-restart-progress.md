# B33 · When does a restarted trainer make new progress?

## Comparison fixed before changing the harness

At 172f13af the [B12 comparison](b12-restarts.json) stopped its launch
clock after the first resumed update. All three trainers still had
another repeated update to do then. Use the same CPU checkpoint layers,
profiles, seeds and order rotation. Keep the original launch endpoint.
Measure launch through the last repeated update and through completion
of the first update beyond the interrupted trainer's last observed step.
Determine the boundary from its recorded trace before launching the child.

The primary endpoint is elapsed seconds from fresh process launch to
the first new completed update. For each project take the median of
three restarts per engine and compare Tuldok with the faster median
of direct PyTorch and Accelerate. Require at least 10% less time to
claim a win on that project. Show all timings including misses. Keep
the first resumed update, catch-up and new work separate from restore
latency. Comparisons cover trainer startup and training, excluding
project staging, user decisions, failure detection and cancellation.

Run the nine quick rehearsals first. Use the B12 settings of 48,
1,600 and 1,200 updates for the decoder, image generator and world
model. Checkpoint halfway and complete two more updates before exiting.
Require exact traces including both repeats and the first new update,
equal final training state including RNG, and rejection of same-size
corruption on every restart. Compare settings, dataset, trace and
final state with B12 and identify any drift. Retain raw step traces
privately. Keep historical timing reports readable.

Use the same CPU and Python environment for all engines, CPU 4,
one training thread, CUDA hidden, offline data and a 3 GiB memory
limit for the group. Require 3 GiB free before each launch and use
the existing 600-second process deadline. Stop the comparison after
55 minutes. The three within-machine timings measure variability
of repeated launches. They do not represent independent model fits.

## Results on December 29, 2026

Only the image generator cleared the preset time threshold on this
machine. Tuldok reached new work after 2.461 seconds there, 14.2% sooner
than direct PyTorch. It took 1.1% longer on the decoder and 10.7%
longer on plume than Accelerate. Each number below is the median of
three rounds at 2421b17d. Times are cumulative seconds from launch.

| Trainer | Checkpoint layer | First repeat | Caught up | First new update |
| --- | --- | ---: | ---: | ---: |
| Decoder | PyTorch | 5.389 | 7.151 | 8.881 |
| Decoder | Accelerate | 5.226 | 6.919 | 8.499 |
| Decoder | Tuldok | 5.696 | 7.001 | 8.595 |
| Character flow | PyTorch | 2.824 | 2.845 | 2.868 |
| Character flow | Accelerate | 3.302 | 3.328 | 3.354 |
| Character flow | Tuldok | 2.423 | 2.441 | 2.461 |
| Plume | PyTorch | 2.081 | 2.094 | 2.106 |
| Plume | Accelerate | 1.873 | 1.889 | 1.904 |
| Plume | Tuldok | 2.083 | 2.096 | 2.108 |

On the decoder the original launch endpoint understated time to
new progress by a median 3.440 seconds for Tuldok. That is the median
of differences within restarts. The corresponding gaps for image and
plume were 37 and 26 milliseconds. Each restart repeated two updates.
The first new steps were 27, 803 and 603, respectively.

The [individual readings](b33-restarts.json) show substantial variation.
Accelerate reached new image work in 5.720, 3.354 and 1.696 seconds.
Tuldok beat PyTorch by at least 10% in each image round but lost to
Accelerate in the third. Other work ran on the host, including tests
on a separate CPU and a small CPU study during the plume runs. The
three rotations cannot isolate host load, cache state or startup noise.
The results do not establish a general speed advantage or a causal
effect of the checkpoint layer. The [managed decoder measurement](plan.md#r12-results-on-december-28-2026)
includes staging and launcher sampling, so it has a different clock.

All nine rehearsals and 27 reference restarts reproduced the complete
control trace and final state. A separate audit read the saved traces,
checked the boundaries and recomputed the medians. For each study
the trainer, data, package versions, settings, control, interrupted
and resumed trace digests and final state digests matched B12. Each
corrupted copy was refused after changing one byte without resizing.
Peak trainer RSS stayed below 1,216 MiB. No timing target was used
as a correctness assertion.

## Reproduction

Use CPython 3.12.3 with the application requirements and CPU PyTorch
2.14.0+cpu, Accelerate 1.16.0, SafeTensors 0.8.0, NumPy 2.3.5 and
Pillow 12.3.0. Set BASE to a fresh directory outside Git and KMNIST
to the four local archives from the character flow example. Use only
trusted local checkpoints. The reference run took about 25 minutes.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONPATH="$PWD:$PWD/tests" HF_HUB_OFFLINE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m unittest test_tuldok_decoder_benchmark test_tuldok_restarts test_tuldok_research_benchmark
taskset -c 4 python -m scripts.benchmark_restarts "$BASE/quick" "$KMNIST" --quick
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 -p RuntimeMaxSec=3300 \
  taskset -c 4 python -m scripts.benchmark_restarts "$BASE/reference" "$KMNIST"
```

All 48 tests passed. The private restart-progress-2026-12-29 collection
contains the per-step traces and an offline audit. The full local copy
also contains source, templates, generated training data and logs.
