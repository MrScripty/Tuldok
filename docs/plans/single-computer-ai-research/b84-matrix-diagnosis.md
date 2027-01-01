# B84 · Identify the first dependency blocking a matrix report

## Failure

While checking a restored byte decoder on 1 January 2027, changing
one byte in the packed training data made the report on `75b5fcd4`
say “Review and build benchmarks/span-validation before analysing it.”
The Python error carried no references. The plan already identified
`datasets/python` as changed since run `67218f811b9b`. Four fits and
the validation benchmark depended on it. Rebuilding everything could
waste the original training budget.

## Change

Use the existing plan order. On the first unfinished non-environment
step, keep `not-ready` and return the reference followed by the
requested benchmark, once each. Show the short run ID only for an
exact match to the output integrity message. Otherwise show the step
state and direct the reader to the plan. A change in the wording of
the integrity message would also take this fallback. Raw reasons can
contain filenames and training logs. Additional blockers and the exact
changed file remain for investigation. The first affected step alone
cannot establish why an output changed.

## Reproduction and checks

Run the matrix suite with a disposable project home and test database.

```sh
PYTHONPATH=.:tests python -m unittest -v test_tuldok_project_matrix
```

The changed-weight regression failed on the original empty references.
It checks the CLI, Python and workspace routes, rejects a report while
the weights differ and recovers the original report after repair.
A separate check covers six states and a private suffix on a reason.

On a private PostgreSQL 16 restore of the decoder, change one middle
byte in one dataset product file at a time, then restore the original
bytes and permissions before the next check. Use a disposable copy
with no shared file links. From the workspace run these commands.

```sh
tu plan project benchmarks/span-validation --json
tu matrix project design.json --report --json
```

For each of `train.bin`, `validation.npz` and `test.npz`, the CLI
returned status 1 with empty stdout and Python named the same dataset
and run. After repair the full report returned with unchanged runs.
With the decoder verifier from `9ca6aff2` and this change together,
the verified report matched the original byte for byte (SHA-256
`47edad8bd299c827df45de80f7236e929fbf1087050d623c0e24b6143a6e1e43`).
Local logs and the probe are in `matrix-diagnosis-2027-01-01`.
