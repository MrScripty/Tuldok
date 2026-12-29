# R14 · Which checkpoint supplied a scored model?

## Protocol before implementation

At f1864f41 a case names the benchmark and fit producers, but the
lineage reader only visits successful product inputs. Test a fit that
stops twice and explicitly continues from step 2 and then step 6.
The case screen, CLI, Python comparison and historical run inspection
should identify both checkpoint selections, in order back from the
successful fit. Keep attempts separate from the successful input
graph. Ordinary fits must retain their previous response shape.
Use only recorded history. Do not reopen interrupted files or imply
that payloads are still available. Keep statistical independence
and effective work checks separate.

Exercise missing, inconsistent, unconfirmed and cyclic history, and
a finite depth limit. Never silently substitute a current producer.
Check candidate and baseline, older results after a new fit and an
interruption during a continuation. Confirm that reads leave the run
list unchanged. Use an isolated PostgreSQL 16 cluster, CPU-only
PyTorch, CUDA hidden and the real decoder trainer for a second check
outside the fixture. Retain commands, results and disclosure limits.

Scope the change to lineage presentation in the project reader,
CLI and workspace, with targeted tests and contract documentation.
Keep build, approval and checkpoint selection rules unchanged.

## Results · 29 December 2026

The fixture initially failed at the missing `checkpoint_history` key.
At 643bab38 it selected step 2 with a later save available, then step 6.
Both choices survived removal of the original payload. After a fresh
uninterrupted build, the old evaluation still resolved to both attempts
and the new evaluation showed no restoration. Missing confirmation on a
successful fit, inconsistent metadata and cycles stop disclosure at the
last valid link. A missing intermediate report leaves the recorded
selection visible with an explicit `unrecorded` restoration.

On PostgreSQL 16 with a disposable home, ran these suites from the
checkout with `PYTHONPATH=.:tests` and the isolated database configured.

```sh
python -m unittest test_tuldok_project_continuation
python -m unittest test_project_recorded_lineage test_tuldok_project_case_inspection \
    test_tuldok_project_case_notes test_tuldok_project_run_input_parity
python -m unittest test_tuldok_project_uncertainty test_tuldok_project_matrix
node --test tests/test_project_author.cjs tests/test_workspace_reads.cjs \
    tests/test_workspace_approval_summary.cjs
```

179 Python checks passed in the normal environment. Two volume checks
skipped there passed separately with a private 8 MiB tmpfs, the database
role set explicitly and `TULDOK_TEST_PRIVATE_TMPFS=1`. All 38 Node tests
passed. Chromium followed the step 32 source into Train and returned
to the case with both identities at 1440 and 390 CSS pixels.

## Decoder check

Used the R13 source with a fresh project and payloads. The 50,563,072
parameter FP32 decoder trained on one CPU thread at seed 17 with
Python 3.12.3 and PyTorch 2.14.0+cpu. The full attention fit stopped
at updates 18 and 34. Each review selected the last save, step 16 then
32. Both restorations were confirmed. The 32-token variant shared the
design and trained independently. Both reached 48 updates including
two warmups. The two archived checkpoints matched their reviewed
identities and the exported products passed verification.

```sh
tu cases decoder/project validation --subject decoder --baseline local \
    --metric nll --rank regression --limit 50 --json
tu run decoder/project 99f1a72cd76947e18812d621f1a73a83 --lineage --json
```

Reversing the comparison put the same history on the other side.
After removing only the new optional field, both 32-row responses
and both historical lineages equalled f1864f41. The seven run records
were unchanged. This checks ancestry. It cannot establish an effect of
attention span or prove what arbitrary training code did with the state.

The retained `checkpoint-lineage-2026-12-29` study includes a source
bundle at fff372cd3bf56c94327912a9cc93bccb4c64a861, both selections,
case data, historical reads, screenshots and replay instructions.
The full local archive also retains `fit.py`, `evidence.py`, the browser
driver, payloads, products and test logs. The saved research map links
the study to R13 and the local variant to its design parent. The study
report records the actual restoration sequence separately.
