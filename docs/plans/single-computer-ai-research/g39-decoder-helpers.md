# G39 · Qualifying the decoder with both memory logging changes

## Failure

[Job 163398953626](https://github.com/MrScripty/Tuldok/actions/runs/52789562982/job/163398953626)
ran 4,878 tests. The bundled decoder helper check failed on afa21301.
It also failed locally on 3aed8b15. The training template copies the
memory logger. The recorded [B48 source inventory](b48-joint-sources.json)
therefore describes neither new decoder. The decoder benchmark refuses
an unknown source tree before it can measure recovery or throughput.

## Verification protocol

Run the [G36](g36-storage-census.md) and [G37](g37-allocator.md)
changes together at b7938435. Before training require the generated
inventory to differ from B48 joint only in code/tuldok_log/memory.py.
Use the unchanged L2 harness with Python 3.12.3, CPU PyTorch 2.14.0,
a disposable local PostgreSQL 16 database and an isolated directory
outside Git. Limit to CPU 8, 4 GiB, no swap. Hide CUDA and set OMP,
MKL and OpenBLAS to one thread.

```sh
python -m scripts.benchmark_decoder_recompute "$OUT/qualification" --core 8 --verify-only
```

Require all eight fits across direct and managed execution, standard
and recomputed activations. Compare the training fingerprints,
per-mode checkpoint digests, rankings and saved activation storage
to [B48 joint](b48-joint-decoder.json). Retain the earlier records.
Require a helper inventory test without training packages and repeat
the full source and evidence checks on the reference interpreter.
Reject any difference beyond the approved file. This verification
does not compare timing or establish CUDA overhead.

## Results on 30 December 2026

The first terminal job ended with status 143 after five recorded
fits. A sixth trainer finished separately. We waited for its scope
to become inactive and retained the partial record separately.
The repeat ran as a single supervised service with a one-hour limit.

All eight [completed fits](g39-decoder.json) reproduced the per-mode
B48 joint fingerprints, rankings, checkpoint digests and activation
storage. Each trained 50,563,072 parameters for 48 updates and saved
at update 24. Only the memory logger changed in the
[source inventory](g39-sources.json). Peak trainer RSS reached
1,243,068 KiB. Every fit had at least one host load, wait or I/O
flag. Use these records only for correctness.

The application interpreter without PyTorch passed 29 tests with
one training-dependent skip. On the CPU training interpreter all
110 tests passed. With the repository and tests on PYTHONPATH and
a fresh test database, repeat with

```sh
python -m unittest test_tuldok_decoder_benchmark test_tuldok_byte_decoder \
    test_tuldok_checkpoints test_decoder_restore_overlap test_tuldok_project_memory
```
