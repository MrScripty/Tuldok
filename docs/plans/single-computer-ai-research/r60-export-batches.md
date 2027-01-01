# R60 · Check earlier runs when the last batch finishes copying

## Reproduction on 56d59783

An offline recipient can select 17 runs, edit a copied file in the
first run while run 17 is copying and receive a successful inventory
for the wrong bytes. Restoring from two transfers has the same
problem. Both use the export path that checks groups of 16. The
first group had passed before the edit and was never checked again.
A selection could also publish after an unexpected top-level
directory appeared. The original study stays unchanged. A later
verification can detect the discrepancy, after the export was
already reported as successful.

Keep early checks so a corrupt group still stops a long copy. After
all transfers finish, walk every destination tree against the
requested digests and require exactly the requested run directories.
Use the existing local file identity checks to reuse hashes. For up
to 16 runs there is still one verification walk. For larger studies,
the earlier groups incur another metadata walk. The destination
remains private. Keep it stationary through publication. This
narrows a specific race during copying and does not freeze writes
during or after the final verification.

## Independent check with the steering study

Use the 48-run score export of the forecast priority experiment
(project commit `ad7432bf`). Its 24 trained controllers and 24
evaluations span three batches. The [reproduction](r60_race.py)
checks the independent inventory pin and every input chain, then
injects a change in the first evaluation when the last run starts
copying. Only temporary destinations are changed. The recovery path
takes a separate patch containing one fit.

| Change during last batch | Prior selection and recovery | Revised selection and recovery |
| --- | --- | --- |
| Flip one byte of episodes.npz | Published, diagnosis found the damaged run | Refused both |
| Remove episodes.npz | Published, diagnosis found the damaged run | Refused both |
| Add an empty directory | Published, diagnosis found the damaged run | Refused both |
| None | Both verified | Both verified |

The prior run used 56f85538 with the regression tests added. The
fix is 3e5195c3. All six refusals identified the affected run and
left no published inventory. All four clean copies matched the
original inventory bytes and all 24 input chains. Both checks
reverified the source. These tests cover offline export integrity.
They do not test continuation of a trainer.

Run from each revision with a trusted, stationary F28 score export.
Use `prior` at 56f85538 and `fixed` at 3e5195c3.

```sh
export PYTHONPATH="$PWD:$PWD/tests" CUDA_VISIBLE_DEVICES=''
plan=docs/plans/single-computer-ai-research
python "$plan/r60_race.py" "$SCORES" fixed
python -m unittest test_tuldok_product_layout test_tuldok_select_products
```

The test with 17 runs and the unexpected directory test failed on
the prior implementation. All 173 tests across 13 modules passed
afterward with a private PostgreSQL 16 database and CUDA hidden.
The local export-batches-2027-01-01 archive retains the logs.
