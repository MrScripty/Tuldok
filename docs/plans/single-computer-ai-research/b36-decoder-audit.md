# B36 · Qualify the decoder after adding checkpoint inspection

The R13 reader changed the checkpoint module at 129b02ca and hence the
source fingerprint that pins the CPU decoder benchmark. Reproduce the
refusal on 53d870ca before changing anything. Keep the original records.

Repeat the eight L2 fits on one CPU under a 3 GiB memory limit. This
is a correctness comparison on a busy host. For this mode record actual
initial pressure without waiting for a quiet machine and omit timing
comparisons. Keep the original gate for performance studies. Require
all four standard and all four recomputed fits to match B19 exactly
including the respective checkpoint payloads, training trajectories,
data, weights, scores, artifacts and ranking. Verify storage counts
and losses. Only register a new source after qualification. Repeat
the full interrupted decoder recovery check with the new record.
Keep evidence for prior revisions and refuse other source trees.

## Qualification on December 29, 2026

The offline source test on unmodified 53d870ca produced bb7b4b17 in
place of the B19 digest 1c1d2a54. Replacing only the checkpoint module
digest in that inventory with the prior publication study's digest
recovered the exact earlier source hash. No trainer settings changed.

At cbf7abc5, four direct PyTorch and four Tuldok runs used the
50,563,072-parameter CPU decoder with 48 updates each and one save at
update 24. [All eight records](b36-decoder.json) matched B19 on the
data, update trace, weights, validation observations, ranking, generated
artifacts and the respective checkpoint contents. The standard and
recomputed checkpoints have distinct keys and each payload is
606,915,037 bytes. Saved allocations, retained bytes and forward loss
matched B19. Peak trainer RSS stayed below 1,206 MiB.

The host's ten-second CPU pressure average ranged from 4.41 to 56.69
before launch. Six trials flagged pressure during training. Correctness
mode records raw readings under the current load and omits timing
ratios. Omit `--verify-only` for the original quiet-host comparison.
These repeat runs of seed 17 add no independent evidence about model
quality or performance. Prior source records remain selectable.

To repeat, choose a new directory outside Git and a disposable
PostgreSQL database via TULDOK_DATABASE_URL. Use Linux with Python
3.12.3, CPU PyTorch 2.14.0+cpu, NumPy 2.3.5, Pillow 12.3.0 and
SafeTensors 0.8.0. The run used 3 GiB memory scopes without swap.

```sh
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tests" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python -m scripts.benchmark_decoder_recompute "$BASE/recompute" --core 4 --verify-only
taskset -c 4,6 python -m scripts.benchmark_recovery "$BASE/recovery" --parallel-edits --by-step
```

## Recovery after qualification

The [fresh interruption](b36-recovery.json) at 244aa9f7 used another
uninterrupted 48-update control. Cancellation after step 26 took 1.603 s
to return. A review by run prefix and step matched the explicit selection
of step 24. The continued trainer repeated steps 25 and 26, then
completed through step 48. From the beginning of staging, the builder
observed update 25 after 9.636 s and new work at 27 after 13.141 s.
The checkout retained all three later trainer versions, committed,
staged and unstaged. The interrupted prefix, repeated rows, completed
trace, payload bytes, final tensors, generation and all 32 validation
observations matched the direct control. The next plan required zero
builds. This is one CPU recovery under contention.

The six modules below passed all 90 tests. The private collection
decoder-audit-2026-12-29 holds the raw reports and complete recovery
trees. The PostgreSQL project archive restored in an isolated database
and reproduced the run IDs and statuses. No GPU ran in this check.

```sh
python -m unittest -v test_tuldok_decoder_benchmark test_tuldok_decoder_gpu_benchmark \
  test_tuldok_restarts test_tuldok_research_benchmark test_tuldok_checkpoints test_checkpoint_audit
```
