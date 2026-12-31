# Resume a PyTorch fit between optimizer updates

Run this example from the repository root with Python 3.12 and CPU PyTorch
(tested with 2.14.0+cpu). It generates its own data and runs on one CPU thread.
No database or GPU is required. Pick a fresh directory for each attempt.

```sh
export PYTHONPATH="$PWD"
work=$(mktemp -d)
python examples/continuation/train.py --output "$work/first" --stop-after 8
identity=$(python -c 'import sys
from tuldok_log.checkpoints import inspect_checkpoint
print(inspect_checkpoint(sys.argv[1], 8).identity)' "$work/first")
python examples/continuation/train.py --output "$work/continued" \
    --resume-from "$work/first" --step 8 --identity "$identity"
python examples/continuation/train.py --output "$work/reference"
tail -n +9 "$work/reference/trace.jsonl" | diff - "$work/continued/trace.jsonl"
```

An empty diff means the two paths took the same samples and produced the
same losses, learning rates, scale factors, update counts and weight digests
from microbatch 9 through 24. The comparison uses the same environment, seed
and code. Changing the seed or trainer invalidates the compatibility key.
Each invocation writes a new output. `continued/continuation.json` records
the source identity, step, managed run ID when available and restore time.

## Why step 8 matters

Training accumulates three microbatches per optimizer update. At step 8
two updates are complete and two scaled gradients have accumulated for
the third. Restoring weights alone would lose those gradients. The trainer
also saves Adam, its schedule, the precision scaler, dropout RNG, sampler
generator, shuffled order and cursor. The next epoch exercises a new shuffle.
For GPU training, capture the device RNG and any additional stream or worker
state used by the trainer. This example verifies the CPU path only.

The writer retains its last two saves. The first attempt remains intact.
The training log records every save event, including ones later retired.
Use `tuldok_log.checkpoints.discover(output)` to list retained manifests.
Use a known step and identity when resuming. Only load checkpoints from
trusted training runs. A content digest detects a change relative to an
expected identity and cannot establish who created a file.

## Adapt this to another trainer

Choose a compatibility key that covers the data revision, preprocessing,
model, update schedule, runtime and serialization format. Keep the trainer's
choice of serializer. Pass a callback that finishes writing the entire state
before it returns. Wait for publication before adding a graph marker.

```python
from tuldok_log import checkpoints

writer = checkpoints.CheckpointWriter(output, compatibility=key, keep_last=3)
saved = writer.save(step, lambda stream: torch.save(state, stream))
log.checkpoint(step, saved.path, loss=loss)
```

To continue, choose the prior output and pin the identity at review time.
Read through `open_checkpoint` as in [the example](train.py). Pass the
verified parent to the new writer. If verification fails, stop and inspect
the problem before selecting any other step.

## Save before stopping

When you need the computer for another experiment, ask a participating
recipe to save at its next safe point. From a second terminal run
`tu cancel FOLDER RUN --checkpoint`. From a local Python notebook use
`v1.request_checkpoint_stop(folder, run_id)`. Watch the original build
until it ends. A short fit can finish before the request arrives.
For a cancelled run, inspect `tu run FOLDER RUN --verify-checkpoints`
and review the exact step to continue.

To add support, wrap the training loop once. Poll after each update
whose full state you can serialize. Use the existing writer and combine
the decisions so a scheduled save and a request never save twice.

```python
from tuldok_log.checkpoint_stop import CheckpointStop

with CheckpointStop() as stop:
    while fit.step < total:
        fit.advance()
        stopping = fit.step < total and stop.requested()
        if stopping or fit.step % save_every == 0:
            saved = fit.save(writer)
            if fit.step < total and stop.requested():
                stop.finish(saved)
```

Check again after saving. A request that arrives during a slow write
can use the checkpoint you just published. After the final check, a
later request may still have to wait for another safe boundary.

Let the exit from `finish` reach the command launcher. Do not publish
final outputs on that path. For accumulation, either preserve the
gradients as this trainer does or poll only after optimizer steps.
Outside a managed recipe the helper never requests a stop. Keep
periodic saves for crashes. See the [contract](../../docs/contracts/project-folder.md#stopping-at-a-safe-training-boundary)
for races, limits and failure handling.

## Continue a project recipe

This trainer already accepts the arguments Tuldok adds on continuation.
For a committed recipe that invokes `python train.py --output {output}`,
make sure its environment can import PyTorch and `tuldok_log`.

In **Train**, open the interrupted run. Under **Continue training** choose
a step and check the identity and size. Click **Review continuation**.
Check the parent run, step and command before choosing **Request build**
or **Save for approval**. Tuldok verifies the selected file before the
trainer starts. The trainer checks compatibility as it restores.

From the CLI, get the full run ID and choose one entry in
`recovery.checkpoints` from `tu run FOLDER RUN --json`. Copy its step and
identity together. For example, if the selected step is 8, use

```sh
tu plan FOLDER recipes/NAME --continue-from RUN 8 IDENTITY --save-review FILE
tu build FOLDER --review FILE
```

Replace the uppercase placeholders and keep the review file outside Git.
If you have since changed the trainer, choose **Review with original
code** or add `--parent-commit COMMIT` to the plan command. Use the full
`commit` from the interrupted run. Your staged and unstaged changes stay
in place. The recipe still needs its original definition, runtime and
input runs. If a current result already exists, it stays selected and
you can inspect the resumed result through its new run ID.

The new attempt gets a private copy of the chosen state and a fresh output
directory. The script records what it restored in `continuation.json`.
Use `tu run FOLDER NEW_RUN` or open the new run in the workspace to
inspect its parent, the trainer's confirmation and recovery times.
For example, a checkpoint at step 8 and a final metric at step 10 give
a logged gap of two steps. Sparse logging can miss additional work.
If the staged copy changed or the confirmation failed, choose an earlier
verified attempt. A regular build never infers a checkpoint choice. See the
[project contract](../../docs/contracts/project-folder.md#continuing-training-from-a-checkpoint)
for compatibility checks and disk requirements.
