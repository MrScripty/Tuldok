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
