# B44 · Which run failed verification?

## Before implementation

On the three relocated B38 projects at 80a4d6b5, a changed weight
made the ranked case reader call a recipe out of date. A change in
the data made it report an input out of date. A changed evaluation
suggested checking permissions even though the file was readable.
All three hid the affected run ID. A researcher might start another
fit without checking a potentially recoverable local copy.

Return the exact run and reference for a failed product check in the
selected evaluation's recorded input history. Use the checks already
made on the current products. Do not attribute another subject's
problems or substitute newer runs. Keep the existing bounded history
and respect incomplete or ambiguous evidence. Distinguish differing
content from unreadable data. Preserve ordinary stale code guidance,
empty rows on failure and the shape of service responses.

On disposable B38 copies, change a byte without changing file size.
Use evaluation output, weights and dataset on each project separately.
Require nine correct run IDs and references, no rows and no private
paths. Verify CLI and Python reports together, all three intact product
graphs after each repair and no new launches. Check missing products,
unreadable files, shared inputs, a broken peer, replacement of a run,
and incomplete histories. Use CPU only with private PostgreSQL.

## Results on December 30, 2026

The [ranked case reader](../../contracts/project-folder.md#inspect-individual-cases)
reported the affected run and reference for all nine same-size
changes. The previous reader reported no affected run IDs in these
cases. All nine suggested run lookups returned the expected producer.
Neither interface returned a ranked row during a failure. Both agreed
on the explanation. Each repair restored the exact original response
and each project retained its 13 runs and three current products.

| Study | Evaluation file | Data file | Fit file |
| --- | --- | --- | --- |
| Decoder | results.json | train.bin | model.safetensors |
| Character flow | observations.npz | train.npz | ema.safetensors |
| Plume | curves.npz | train.npz | model.safetensors |

The test changed the middle byte of each file on an isolated copy.
The product check identifies the affected tree. The file names above
come from the test. Inspecting the run returns its historical status
and metadata. It cannot restore missing bytes.

Combined separately with [multiple rankings](https://github.com/MrScripty/Tuldok/pull/543)
at 5f341a24, all nine changes again led to the correct run. Restoring
the original files reproduced every combined ranking byte for byte.
These checks measure correct attribution. Researcher time remains open.

### Reproduction

Use the private B38 copies with isolated PostgreSQL 16, CPython 3.12.3,
CUDA hidden, one math thread, one CPU per suite and a 4 GiB limit.
The producer-errors-2026-12-30 archive retains inspect_failures.py,
rankings.py, original refusals, updated commands and suite logs.
Use only disposable copies. The scripts require a temporary home
with files distinct from the retained source.

```bash
export PYTHONPATH=.:tests CUDA_VISIBLE_DEVICES=''
python -m unittest -v test_project_recorded_lineage \
    test_tuldok_project_{case_inspection,integrity,output_tables,saved_cases,builds,service} \
    test_tuldok_product_diff
```

The broader suite passed 175 tests. After adding the explicit run
command, all 30 recorded lineage and case inspection tests passed
again. The combined checkout passed 64 tests across those two modules,
integrity, output tables, recurring cases and seed pairs.
