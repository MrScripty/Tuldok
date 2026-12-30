# R23 · Check diagnostic and requested-stop reader changes together.

At ca736234 combining #524 and #530 with 99241cfb reproduce the
unrecognized decoder sources before changing the qualification table.
Repeat the B36 protocol with R21 as reference at CPU 4, one math
thread, no GPU and 3 GiB RAM. Require all eight 48-update fits to
match R21 on each fingerprint including both restart payloads,
activation storage and validation ranking. After registration verify
the actual interrupted trainer in a parallel-edit replay and all prior
records. No timing claims. Keep pre-integration failures visible.

## Reader qualification

The original source assertion failed on the combined checkout.
The generated project now hashes to `93b2023e…` instead of R21's
`b7855d27…`. Replacing just the digest of code/tuldok_log/checkpoints.py
in the inventory restores the exact R21 hash. Earlier source checks
still lead back through B36 to B19.

[Eight fresh CPU fits](r23-decoder.json) each recorded 48 updates on
the 50,563,072 parameter reference profile. All fingerprints and ranked
cases matched in direct PyTorch and Tuldok. Each training mode kept
its own R21 checkpoint bytes. Storage, settings, Python packages,
runner, profiler and comparison harness matched too. A concurrent
qualification ran on CPU 8. Ignore timing and host activity flags for
performance comparisons. The 28 decoder benchmark tests passed after
registering the new source inventory.

Use Python 3.12.3 with the recorded CPU packages, an empty destination
outside Git and a disposable local PostgreSQL database. Set one thread
for OpenMP, OpenBLAS and MKL and hide CUDA devices. The test used a
3 GiB memory ceiling with swap disabled.

```sh
taskset -c 4 python -m scripts.benchmark_decoder_recompute "$OUT/recompute" --core 4 --verify-only
taskset -c 4,6 python -m scripts.benchmark_recovery "$OUT/recovery" --parallel-edits --by-step
```

## Cancellation during parallel edits

[Full continuation observation](r23-recovery.json). A separate direct
fit ran all 48 updates. The managed parent logged 26 before cancellation.
Its 606,915,037 byte state at update 24 was selected by step and by
identity with identical reviews. The child repeated updates 25 and 26
exactly, then made new progress at 27, 7.543 seconds from the start of
staging. The joined trace, model, 32 evaluation observations and case
ranking matched the direct control. The checkout retained the separate
commit, index and draft. An ordinary request correctly reported stale
work. This is a forced interruption with two repeats, distinct from
the cooperative checkpoint-stop protocol.

All 92 tests passed using PYTHONPATH=.:tests and the same CPU
environment with the following command.

```sh
python -m unittest -v test_tuldok_decoder_benchmark test_tuldok_decoder_gpu_benchmark \
    test_tuldok_restarts test_tuldok_research_benchmark test_tuldok_checkpoints test_checkpoint_audit
```
