# R54 · Resume an interrupted fit from the mapped archive

## Protocol before recovery

At 7954f658, use the three [G30](g30-checkpoint-intervals.md)
interrupted backups whose digests are in the 1 January private Map.
Restore each with a new private PostgreSQL 16 database, product store,
checkout and settings file. Each already contains a successful child.
Check whether the old fit can be continued now without displacing that
child or its accepted evaluation. Use the original committed trainer
and same CPU environment. Never modify an archive or deserialize a
state from an untrusted source.

Choose the latest published slot for all three, then the earlier
retained slot for flow and plume. Review the identity and parent
commit before explicit approval. During the first fit in each project
edit a tracked file, stage it and commit another change in the restored
checkout after the first resumed trace row. Preserve all of these edits.
Check that every recovery is a distinct, confirmed continuation, the
prior product IDs remain current and the validation plan is reusable.

Check every trace row including repeated work against the uninterrupted
G30 run, requiring byte equality and its pre-existing trace digest.
Check all final named tensor hashes, including EMA where present.
Independently run the original evaluator with the new outputs. Require
all validation scores, worst cases and deterministic artifacts to match
the recorded control exactly. Report refused requests and all failures.
Time recovery, review, build and progress beyond the interrupted step.
Distinguish the sampled monitor from the actual first new trace entry.
Compare the amount of recomputation for both choices. These are
replays of one seed per project, without new inferential evidence.

Use Python 3.12, the original CPU PyTorch interpreter, hidden CUDA,
one numerical thread, at most four CPUs and 5 GiB per project with
no swap. Use private copies only. Require 10 GiB available on disk
before starting. Keep the trusted backups, reviews and new evidence.

Before evaluation, inspection of the original benchmark definitions
showed the decoder evaluator declares four OpenMP and MKL threads.
Run all trainers on one thread as planned. Use each original evaluator
environment (four threads for decoder, one each for flow and plume)
to preserve the control and keep the four-CPU ceiling.

## Findings on 1 January 2027

All five approved continuations finished at the original commit.
The new child had a distinct ID, confirmed restoration and remained
in history. All three prior product lists stayed identical and
planning validation requested zero builds. A tracked design edit was
staged and committed during each latest run, observed by steps 33,
1,251 and 1,020 for decoder, flow and plume respectively. The edit
added whitespace in design.json, leaving code and project definitions
intact. The earlier-slot attempts used those same edited checkouts.

The [measurements](r54-timings.json) start the progress and exit
clocks at build submission after review. Progress comes from polling
the new trace every 10 ms. The monitor samples from staging and can
skip steps. All durations are seconds. One launch per cell on a
shared machine cannot establish a speed advantage.

| Study | Selected step | Repeated | First new trace step | Monitor step | Progress | Build exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 32 | 3 | 36 | 36 | 33.561 | 60.328 |
| Flow | 1,250 | 64 | 1,315 | 1,316 | 12.087 | 27.730 |
| Flow | 1,000 | 314 | 1,315 | 1,315 | 12.860 | 18.745 |
| Plume | 1,000 | 87 | 1,088 | 1,089 | 13.375 | 19.519 |
| Plume | 800 | 287 | 1,088 | 1,114 | 12.098 | 14.430 |

Archive recovery took 2.390, 1.686 and 1.058 seconds in table study
order. Reconnecting Python took 0.637, 0.598 and 0.570. Latest
reviews took 1.157, 0.684 and 0.660. Earlier reviews took 0.666
for flow and 0.630 for plume. Earlier saves cost 250 and 200 extra
updates. Launch conditions varied and the runs overlapped.

Every recorded trace line matched byte for byte, including each
discarded segment. Tuldok reported exact matches on all five chains.
Named tensor digests and all 316 validation values across replays
matched the original controls. So did worst cases and deterministic
artifacts. The direct evaluator used each new historical fit explicitly.
An ordinary validation build still uses the accepted child. Exporting
the replay with its original inputs needs a run selection beyond the
current-product and matching-evaluation paths.

### Reproduction

Use a trusted G30 interrupted.backup per project with a separately
recorded Map digest, an empty project home at WORK/products and new
settings at WORK/settings.local. On the original Python 3.12.3 CPU
environment use torch 2.14.0, NumPy 2.3.5 and SafeTensors 0.8.0.

```sh
tu recover-project "$BACKUP" "$WORK/checkout" --expect "$DIGEST" --json
project="$WORK/checkout/project"
tu connect "$project" python "$PYTHON"
tu plan "$project" --check-latest "$PARENT" --parent-commit "$REV" --save-review "$E/latest.review"
tu build "$project" --review "$E/latest.review" --json
```

Use --continue-at RUN STEP in place of --check-latest RUN for the
earlier choice. Keep approvals separate. The private archive
mapped-continuation-2027-01-01 holds prepare.py, preview.py, earlier.py
and launch.py with the isolated profile guards, choices, local receipts,
uninterrupted controls and each child's run JSON. From the repository
root run the [verifier](r54_replay.py) with WORK, evidence directory E
and latest or earlier after setting PYTHONPATH to the repository.
Use the restored run store and matching disposable database.
Verified new backups contain five decoder attempts with four products
and six attempts each for flow and plume with five products each.
These are CPU histories. GPU compatibility remains open.
