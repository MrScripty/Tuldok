# How much context does a byte decoder need?

Train on Python source from your interpreter. Compare unrestricted
causal attention with a sliding window of one quarter of the training
context per layer. This changes which keys each query can read. Both
arms do the same dense matrix work. Multiple local layers can carry
information beyond one window.

The quick CPU path exercises the full workflow. The reference CPU
path uses **50,563,072 learned parameters** and very few updates. Both
check the mechanics of an experiment. Neither produces a useful code
assistant. The [longer study](#longer-study) ran twice on one GPU
with **50,759,680 learned parameters**.

To freeze this decoder and study low-rank updates, try
[four-bit decoder adaptation](../decoder-adapters/).

## Choose a run

| Profile | Layers × width | Heads | Context | Batch | Updates per fit | Seeds | Training |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| `quick` | 3 × 96 | 3 | 128 | 2 | 16 | 17, 29 | CPU BF16 |
| `reference` | 16 × 512 | 8 | 128 | 2 | 48 | 17, 29 | CPU FP32 |
| `study` | 16 × 512 | 8 | 512 | 8 | 4,096 | 17, 29, 43, 59 | CUDA BF16 |

New `reference` projects use one CPU training thread. On the test
machine repeated four-thread runs with identical data and seeds first
differed in gradients at update two. The
[iteration comparison](../../docs/plans/single-computer-ai-research/plan.md#b1a--prospective-correction-after-the-first-failed-comparison)
records the discrepancy. The evaluation setting remains four threads.
Older projects retain their recorded settings. Keep those settings
for continuation. To compare with the revised default, generate a
fresh study and train both arms from the start. Exact replay on
different hardware or library versions is unverified.

For a performance comparison, see [the controlled CPU runs](../../docs/plans/single-computer-ai-research/plan.md#b3--separate-decoder-throughput-from-scheduling-delays).
The profiler measures process CPU time, scheduling delay, updates and
checkpoint work. It leaves the study trainer and saved state intact.

Start on Linux with a [configured local project database](../../docs/research-projects.md),
Git with a commit identity and a trusted checkout. Use one Python
environment containing the project requirements, NumPy, SafeTensors
and CPU-only PyTorch for the CPU profiles. Tested with CPython 3.12.3,
NumPy 2.3.5, safetensors 0.8.0 and torch 2.14.0+cpu. Check that the
interpreter includes the CPython standard library sources. A fresh
reference CPU study including the direct control retains roughly
4 GB plus the database and environment. Allow space for temporary
files, local snapshots and the operating system. Use a new private
directory outside the Tuldok checkout. These commands assume Bash.

Use the `safetensors[torch]` extra with your chosen PyTorch build.
Preparation checks the training writer without querying a GPU. If
the import fails, install the missing dependency in that interpreter,
then rerun preparation. SafeTensors 0.7.0 needs `packaging` for this
writer. Existing projects keep their original package pins.

### Prepare and review

```bash
export PYTHONPATH="$PWD"
studies="$HOME/Documents/Tuldok Research"
mkdir -p "$studies"
base="$(mktemp -d "$studies/byte-decoder.XXXXXXXX")"
printf 'Study folder  %s\n' "$base"
root="$base/study"
python examples/byte-decoder/prepare.py "$root" --profile quick
git -C "$root" init
git -C "$root" add code project design.json
git -C "$root" commit -m 'Pin Python corpus and attention comparison'
function decoder_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
function decoder_matrix() { decoder_project matrix "$root/design.json" "$@"; }
decoder_project check
decoder_project connect python "$(python -c 'import sys; print(sys.executable)')"
decoder_matrix
```

Preparation copies the scripts and logging package and pins file names,
sizes and SHA-256 digests in `code/manifest.json`. No training or
download happens here. Keep the full installation and relevant licence
information for replay. Source contents stay in local products. Check
permissions before sharing products, completions or training inputs.
A changed source inventory stops extraction. To study another Python
installation, prepare a new project.

### Check GPU memory before a study

Try one shape at a time in a disposable directory. Set `CUDA` to the
absolute path of a trusted CUDA PyTorch interpreter with the project
dependencies, NumPy and SafeTensors. Use the same GPU and Python
installation you intend to train with. From the Tuldok checkout,
prepare a separate copy of the full attention trainer and its inputs.
Keep the packed data private.

```bash
export PYTHONPATH="$PWD"
pilot="$(mktemp -d)"
"$CUDA" examples/byte-decoder/prepare.py "$pilot/study" --profile study
code="$pilot/study/code"
"$CUDA" "$code/corpus.py" "$code/manifest.json" "$pilot/packed"
mkdir "$pilot/trials"
cp -r "$code"/{train.py,model.py,corpus.py,tuldok_log} "$pilot/packed/train.bin" \
  "$pilot/study/project/recipes/decoder.json" examples/byte-decoder/pilot.py "$pilot/trials/"
cd "$pilot/trials"
```

The reference host used the following limits. Choose a visible device
and allowances suitable for your desktop. The monitor samples usage.
A sudden allocation can cross the limit before the next sample.

```bash
export CUDA_VISIBLE_DEVICES=0 TULDOK_GPU_RESERVE_MIB=8192
export TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
function decoder_pilot() {
  local shape="$1"
  shift
  python -m tuldok_project trial --device cuda --seconds 60 "$@" \
    --source train.py --source model.py --source corpus.py --source tuldok_log \
    --source decoder.json --source train.bin --env CUBLAS_WORKSPACE_CONFIG=:4096:8 \
    --output result=pilot.json project "$shape" -- python pilot.py '{output}' --device cuda --case "$shape"
}
decoder_pilot short --cuda "$CUDA" --use torch --use numpy --use safetensors
```

Inspect the run before trying another shape. Stop on a failed check,
driver warning or missing telemetry. Reuse the connection with
`decoder_pilot small`, then try `fp32`, `study` and `control` individually.
Use `python -m tuldok_project budget project RUN1 RUN2 --units 65536`
with the printed run IDs. The [reference measurements](../../docs/plans/single-computer-ai-research/plan.md#g19-results)
show how to interpret the phases.

| Case | Batch × context | Precision | Timed updates |
| --- | ---: | --- | ---: |
| short | 4 × 256 | BF16 | 64 |
| small | 4 × 512 | BF16 | 32 |
| fp32 | 4 × 512 | FP32 | 32 |
| study, control | 8 × 512 | BF16 | 16 |

Each trial runs two warmups and measures 65,536 training tokens.
Only the second warmup collects storage samples. The control skips
sampling entirely. Compare its `pilot.json` with the study result for
exact replay. Shorter contexts change the position embedding size.
The learning rate follows a shorter cosine schedule. These trials
omit saves and evaluation, so use them to choose a feasible shape.
Train the actual study to compare quality or forecast long runs.

### How much time does a memory snapshot add?

The pilot above measures throughput after warmup. To measure the
snapshot itself, use a fresh trials directory prepared as above. Copy
`examples/byte-decoder/probe_cost.py` beside `pilot.py`. This test
keeps **two decoder fits** on the device at once. Check that this
larger workload fits before running. Keep the same GPU limits.

```bash
python -m tuldok_project gpu-status --observe 5 --json &&
python -m tuldok_project trial --device cuda --seconds 30 \
  --cuda "$CUDA" --use torch --use numpy --use safetensors \
  --source train.py --source model.py --source corpus.py --source tuldok_log \
  --source pilot.py --source decoder.json --source train.bin \
  --env CUBLAS_WORKSPACE_CONFIG=:4096:8 --output cost=cost.json \
  project fifth -- python probe_cost.py '{output}' --device cuda --every 5
```

The two fits take the same 56 updates. Six warmups are excluded.
Each `paired_ns` row in `cost.json` gives synchronized nanoseconds
for the bare and monitored paths in that order. Execution order
alternates, starting with the bare path. Divide the sum of column
two by the sum of column one to compare total training time. To see
the difference on sampled steps, use the one-based `sampled_steps` rows
and take the median of their within-row differences. Use `--every 1`
and a different trial name to measure continuous sampling.

Each entry in `snapshot_times` identifies a sampled step. Its `phases`
break down the four snapshots and summary construction by elapsed
host time (`wall_ns`) and CPU time on the calling thread (`thread_ns`).
Use the [summary script](../../docs/plans/single-computer-ai-research/g38_summary.py)
with one or more cost.json paths to see the medians in both execution
orders. These calls add no GPU barriers. Kernels can overlap the host
measurements. Compare the synchronized update pairs for overall cost.

The summary also splits the total time difference into sampled and
unsampled updates, and identifies the timed step with the largest
gap. A large difference on unsampled steps makes it hard to attribute
the overall result to memory logging.

To check timing variation, repeat the same trial under a fresh name
with `--bare-pair` after the probe arguments. This is a separate
training job with the same two fits, resource limits and device checks.
For example, replace the last line of the trial command above with

```bash
  project fifth-control -- python probe_cost.py '{output}' --device cuda --every 5 --bare-pair
```

Both fits skip memory logging through warmup and measurement. The
control writes `cost.json` with `bare_pair` set to true, empty
`sampled_steps` and `snapshot_times`, and no memory report. The
summary uses `--every` to compare the same positions in each run.
All signed differences are second fit minus first fit. If the control
varies as much as the proposed overhead limit, repeat on a quieter
host before choosing a cadence. Keep each run separate. Subtracting
one session's noise from another can give a misleading result.
The [CPU experiment](../../docs/plans/single-computer-ai-research/g46-decoder-control.md)
includes both cadences.

For a monitored run, the final memory report covers one sampled update.
It attributes selected tensors to one fit. The allocator and process peaks include **both**
fits. The trial fails if training traces, RNG states, weights, gradients,
learning rate schedules or AdamW tensors differ. See the
[paired measurements](../../docs/plans/single-computer-ai-research/g31-decoder-probes.md)
for timing limits and hardware results.

On the [50.76M decoder](../../docs/plans/single-computer-ai-research/g35-decoder-meter.md),
taking four snapshots every update added 15.92% to measured training
time in one session. Sampling every fifth update added 1.30% in
another. The next trial stopped when other compute was detected.
A [later measurement with the revised logger](../../docs/plans/single-computer-ai-research/g40-qualified-meter.md)
found 1.07% extra total time every fifth update and 6.96% when
sampling continuously. Continuous sampling exceeded the 2 ms
median paired time target. Each schedule ran once on that build.
Start with occasional snapshots and measure the overhead on your own
workload before collecting them continuously.

### Trade extra compute for less activation memory

Add `--recompute-blocks` to the preparation command for a fresh study.
For example, replace the preparation line above with

```bash
python examples/byte-decoder/prepare.py "$root" --profile quick --recompute-blocks
```

Both attention arms now save block inputs and repeat the block math
during backward. PyTorch restores dropout randomness for the repeat.
The setting applies only during training with gradients enabled.
Generation and evaluation still run a single forward pass. The first
and last block output probes fire once per update. Hooks on operations
inside those blocks can fire again during backward.

Use this option when activation memory limits the batch or context.
Weights, gradients, AdamW moments and recovery files still need space.
The update count stays fixed and the design raises its compute ceiling.
Compare the two attention arms **within** a study at matched compute.
A default run and a recomputed run at equal updates spend different
amounts of compute. Use the original settings and trainer revision to
continue any saved fit. The trainer checks both before loading state.
For offline diagnosis of an older study, use the Tuldok revision that
prepared it.

### Train and compare

Inspect `design.json` and use the exact review ID printed above. Read
the generated definitions before committing. Change `quick` to
`reference` during preparation to run the same CPU workflow at 50M.
The direct control runs the first seed and full attention in PyTorch
with the same model, settings, corpus and optimizer. It writes one
ordinary torch checkpoint. Managed training uses Tuldok's verified
writer, logging, work reports and product checks.

Open a running fit in **Train** to see seconds per step and the
projected time from the last reading to the final update. After 24
logged intervals you can compare recent pace with the average since
the first reading. A widening gap is a reason to check for slower
updates or time spent saving. Allow extra time for final output and
verification. The same [readings](../../docs/contracts/project-folder.md#what-a-training-script-logged)
are available under `pace` in the `training` operation.

```bash
decoder_matrix --save REVIEW_ID
git -C "$root" add project
git -C "$root" diff --cached --stat
git -C "$root" commit -m 'Pair attention variants across seeds'
python examples/byte-decoder/direct.py "$root" "$base/direct"
decoder_project plan benchmarks/span-validation
decoder_project build benchmarks/span-validation
decoder_matrix --report
decoder_matrix --report --json > "$base/validation.json"
decoder_project status
```

Review the CPU plan before confirming. Expect one dataset, four fits,
four evaluations and zero GPU steps. A repeated build should execute
nothing. Keep the comparison even when restricted attention loses.
Check the sign and the individual case regressions. NLL is mean
negative log likelihood in nats per byte. Negative candidate-minus-control
differences favor the restricted model. Treat intervals from two seeds
as exploratory. The only unsaved result should be `span-validation`.

### Which prediction changed?

On a validation build, open a pair of cases in the inspector. The
trace shows what the model predicted after reading each true prefix.
To inspect one seed from Python, run this from the checkout after
building the validation matrix.

```bash
python - "$root/project" <<'PY'
import sys
from tuldok_project import v1
with v1.Project(sys.argv[1]) as project:
    pair = project.compare('span-validation', 'span-local-s17', 'span-full-s17',
                           'nll', rank='regression')
    print(pair['selected'])
    for local, full in zip(pair['trace'], pair['comparison']['trace'], strict=True):
        print(local['step'], local['target'], local['prediction'], full['prediction'],
              local['value'] - full['value'])
PY
```

Step 1 predicts the second byte. Targets are bytes 0–255. Predictions
can also be the two special tokens 256 and 257. The last column shows
the difference in **running mean loss**. A growing gap can come from a
change in confidence even when both models guess the same byte.

To rank windows across paired seeds and identify the largest individual
increase inside the worst mean window, save the products once. This
reader also repeats the calculation after dropping that position.
The omission changes the reported mean only. Later predictions still
use the full recorded prefix.

```bash
saved="$base/validation-outputs"
decoder_project products --save-to "$saved" --with-lineage --json > "$base/inventory.json"
cmp "$base/inventory.json" "$saved/products.json"
pin=$(sha256sum "$base/inventory.json" | cut -d' ' -f1)
python examples/byte-decoder/byte_report.py "$root/project" "$saved" "$pin"
```

Keep the pin separately for later offline checks. Use the same Git
checkout and design. The reader verifies the saved matrix, aligns cases
and checks the prefix and individual losses in `predictions.json`.
The quick [two-seed example](../../docs/plans/single-computer-ai-research/l4-byte-traces.md)
also checks what happens when the models share an inference mask.

**Keep these exports private.** The targets reveal almost all the
source bytes in each validation window. The example writes traces
only when its input file is named `validation.npz`. Preserve the
panel names and use a fresh output directory for each evaluation.
An older export with only window means cannot supply a byte trace.
For an unchanged earlier span study, review and commit just the new
`code/evaluate.py` in a child branch. Check that the plan reuses
the dataset and every fit before rebuilding validation.

### Does this trained model use distant keys?

The two arms train different weights. To isolate the effect of the mask
at inference, rerun validation on the same weights and bytes with
each layer's mask switched. From the checkout, run

```bash
CUDA_VISIBLE_DEVICES="" python examples/byte-decoder/context_probe.py "$root" > "$base/masks.json"
```

This CPU diagnostic checks the current validation matrix and replays
each original case before switching masks. It reads SafeTensors and
the validation windows. No fit, build or test split is required beyond
the completed validation study. Each window must contain predictions
beyond the local attention span.

In `arms.full`, a positive `difference` means restricting access hurt
the full model. In `arms.local`, a positive value means opening access
hurt the locally trained model. Each change measures switched minus
original loss in nats per byte **after** the first local window.
Both masks allow the same keys inside that first window. A change
above 1e-5 there or an original case loss off by more than 1e-5
stops the check.

Use `largest` to locate regressions. Each fit's `changes` follows
the order of `cases`. Look at differences across seeds. This is a
diagnostic on fixed weights and examples. Changing a trained model's
mask can disrupt behavior it learned during training. A local model
can also carry older information through multiple layers.

### Check validation cases against training text

The packer excludes exact 64-byte excerpts. Shorter phrases can recur.
To review them, add this optional dataset to a trusted study prepared
as above. Run from the Tuldok checkout with the same Python installation.
The audit uses the recorded training pairs and validation windows.
It has no input for the final panel. It adds a local copy of the
deduplicated training text, so keep this product private.

```bash
(
  set -eC
  cat examples/byte-decoder/audit/validation_audit.py > "$root/code/validation_audit.py"
  cat examples/byte-decoder/audit/validation-audit.json > "$root/project/datasets/validation-audit.json"
  decoder_project check
  git -C "$root" add code/validation_audit.py project/datasets/validation-audit.json
  git -C "$root" diff --cached --stat
)
```

Review both files. If already installed, skip the copy and commit.
After training, the plan should need just one CPU step. If it would
rebuild the corpus, check the study revision and environment first.

```bash
git -C "$root" commit -m 'Audit packed validation inputs' -- code/validation_audit.py project/datasets/validation-audit.json
decoder_project plan datasets/validation-audit
decoder_project build datasets/validation-audit
decoder_project products --json
```

Use the **validation-audit** run ID for both sides. Check the run's
two inputs refer to the same `datasets/python` run as the fits and
validation runs under review. Keep both split flags. Omitting them
compares every record with itself.

```bash
audit=VALIDATION_AUDIT_RUN_ID
decoder_project run "$audit" --json
decoder_project contamination "$audit" "$audit" --train-split train \
  --benchmark-split validation --group-by meta.source --phrase-words 5 --phrase-details --limit 32
```

Training IDs are file names. The validation ID `asyncio.queues.py.521`
corresponds to `asyncio/queues.py@521` in the scored cases. Read
`meta.case` in the audit's `records.jsonl` for the original ID and
`meta.source` for the file. The audit checks both columns of each
packed document and reads the pinned validation sources to check
the offsets and raw bytes. If a window cuts through a UTF-8 character
the text audit fails. Keep the byte-level checks in that situation.

On [one CPython installation](../../docs/plans/single-computer-ai-research/plan.md#d11-verification),
five consecutive normalized words matched training text in 2 of 32
validation cases. With three words, 16 matched. These are whitespace
words, including punctuation. The five-word matches were prose.
[Checking the same panel](../../docs/plans/single-computer-ai-research/d13-phrase-evidence.md)
found that those matches covered 15 of 446 words. The three-word
matches covered 108. To inspect a location, apply Unicode NFKC,
case folding and whitespace splitting within the named passage.
Read the requested number of words from the reported zero-based
start. The byte offset in the case ID refers to the original source.
The audit covers the full training corpus, including documents a short
fit may never sample. Review the findings alongside the original
scores. Keep the panel fixed and report any exclusions separately.

### Does overlap change the attention result?

After building the validation benchmark and the optional audit, run

```bash
python examples/byte-decoder/sensitivity.py "$root" > "$base/sensitivity.json"
```

Read `primary` first. It preserves all 32 cases and checks the result
against the matrix estimate. Each `difference` is local minus full NLL
in nats per byte. Negative values favor local attention. The two
`sensitivity` entries split the same scores into `matched` and
`remaining` at five and three words. A null subset has no cases.
`reversal` indicates opposite signs for the primary and remaining
means. `by_seed` shows each fit pair before averaging seeds equally.

In the [50.56M CPU check](../../docs/plans/single-computer-ai-research/plan.md#d12-verification)
local attention reduced mean NLL by 0.01973 on the full panel. The
reduction was 0.02134 on the 30 cases without a five-word match and
0.02570 on the 16 without a three-word match. Both checks reuse the
same two seed pairs. Treat them as descriptive. The script reads
existing results and leaves selection and final evaluation untouched.

### Inspect an intermediate checkpoint

After validation, inspect one matched seed from a trusted local quick
or reference CPU study. Use the same interpreter and repository
`PYTHONPATH` as above. The script calls the trainer's checkpoint loader
in a separate process. Only use runs and training state you trust.

```bash
python examples/byte-decoder/diagnose.py "$root" --seed 17 > "$base/diagnostics.json"
python examples/byte-decoder/diagnostics_view.py "$base/diagnostics.json" "$base/diagnostics.html"
```

Open the HTML file locally. Choose **Last query** to compare how much
probability each head assigns to keys outside the 32-token window.
Expand the case list to see which changes persisted. The renderer
uses only the Python standard library and requires a new output file.
The exported page works offline without scripts. It checks internal
consistency when rendered. Keep the JSON to inspect unrounded values.

In the [50.56M CPU example](../../docs/plans/single-computer-ai-research/m4-reference.html),
the largest increase in validation loss at update 24 disappeared by
update 48. Read the [paired observations](../../docs/plans/single-computer-ai-research/m4-reference.json)
and [timing limits](../../docs/plans/single-computer-ai-research/plan.md#m4-results)
before interpreting a short run.

The report pins five products by run, commit and content hash. It checks
the two fits and their validation runs against the same dataset, and
verifies both checkpoint identities. It expects complete uninterrupted
fits and the original single-thread CPU settings. No build is requested.
Keep the report outside the study checkout. Case IDs, generated bytes
and training offsets can reveal information about the corpus.

1. **At the save** compare the FP32 validation losses of the two models
   and their fixed-seed generated bytes. `local_minus_full_nll` follows
   `cases` in order. Positive means higher loss with a local window.
   The selected case has the largest signed increase, with a separate
   flag indicating whether it actually regressed. Its selected query
   is the position with the greatest increase in next-byte loss.
2. **Inside the model** inspect head zero at that position and at the
   last query of the same case, in the first and last blocks. Each
   distribution is reconstructed from projected queries and keys with
   the actual masking rule. The script checks the weighted values against
   the vector going into the output projection. This describes attention
   on one case. It cannot establish why a model made a particular error.
3. **On the next training update** look under `arms.full.replay` and
   `arms.local.replay`. Compare activation and gradient scales, AdamW
   moments, actual parameter changes and overhead. The trainer restores
   the save for each timed update. One warmup pair and four measured
   pairs run per arm. The timing includes collecting and encoding the
   observations. Setup, loading, full-state hashing and validation are
   separate. Expect significantly more work than a single update.
4. **At the end** check `replay.suffix`. The last instrumented replay
   continues through training. Every subsequent trace row and every
   final tensor must match. `final_validation_nll` comes from the
   existing benchmark at the end of training. The diagnostic never
   scores the test panel.

### Evaluate the predeclared candidate

Use the separate test panel once, even if validation looks unfavorable.
Save and commit the reviewed summary. A new review creates only the
test benchmark. Substitute its own review ID.

```bash
decoder_project save
git -C "$root" add project/results
git -C "$root" commit -m 'Record the validation comparison'
decoder_matrix --finalist local
decoder_matrix --finalist local --save NEW_REVIEW_ID
git -C "$root" add project
git -C "$root" commit -m 'Evaluate the same fits on unseen modules'
decoder_project plan benchmarks/span-final
decoder_project build benchmarks/span-final
decoder_matrix --finalist local --report
decoder_matrix --finalist local --report --json > "$base/final.json"
python examples/byte-decoder/verify.py "$root" --direct "$base/direct/fit" --weights > "$base/verified.json"
```

To [keep the trained outputs](../../docs/research-projects.md#keep-trained-outputs)
with the study, allow space for a second copy of every output, including
private data and checkpoints. Keep the whole `$base` directory. Use a
fresh destination for each later copy.

```bash
decoder_project products --save-to "$base/outputs"
python -m tuldok_project verify-products "$base/outputs"
```

Expect four evaluations and zero training. The verifier re-scores
each sequence using float64 log-sum-exp with an absolute tolerance of
1e-5, regenerates raw completions and checks every learned tensor
against the direct control for seed 17. It requires exact local
control agreement, including training traces and evaluation values.
`--weights` compares the first seed across arms with Tuldok's streaming
SafeTensors reader. Check coverage, relative movement and the largest
layer changes. Those changes alone do not demonstrate improvement.

### Check which data reached a fit

Keep `verified.json` alongside the data and attempt histories. The
verifier checks that each fit used the same training product and each
evaluation used the named fit and the intended split. It verifies the
dataset against its recorded digest before scoring either panel.

| Entry | What to compare |
| --- | --- |
| `packed_sha256` and `packed_pairs` | The full train.bin file and its count of input and target pairs. |
| `panel_sha256` | Exact bytes of validation.npz and test.npz separately, including the case IDs and their order. |
| `sampling` by fit | Seed, batch size, context length, number of contexts and digests of the scheduled offsets and sampled pairs. |

Offsets count input and target pairs from zero. The verifier replays
the block shuffle from the seed and checks each reported offset,
including the retained warmup and updates before a restore. It counts
each retained update once and checks discarded repeats against their
replacements. For `sampled_pairs_sha256`, concatenate the scheduled
blocks of `context` consecutive pairs in update and batch order.
Each pair contains two little-endian unsigned 16-bit integers.
`offsets_sha256` hashes Python's default JSON representation of the
nested integer lists encoded as UTF-8. Both arms should agree at
each seed. The [verification record](../../docs/plans/single-computer-ai-research/d15-decoder-inputs.md)
includes an independent check against the training iterator.

The sampled digest describes the logged schedule. It does not prove
a custom trainer used the inputs as logged. A phrase can occur in
the full corpus without appearing in any single sampled context.

### Try a different prompt

Get a trusted fit from your own project. Use the same CPU interpreter
and seed to reproduce a sample. Only the last context of the prompt and
generated bytes is visible at each step. The command prints escaped JSON.

```bash
weights="$(decoder_project products recipes/span-full-s17 --json | python -c '
import json, sys
from pathlib import Path
product, = json.load(sys.stdin)
print(Path(product["directory"]) / "model.safetensors")
')"
python examples/byte-decoder/sample.py "$weights" 'def average(values):' --tokens 24
```

### Inspect failures, resume and replay

For a planned stop, use `decoder_project cancel RUN_ID --checkpoint`
in another terminal after the managed trainer starts. Wait for the
attempt to end and inspect the verified step. The trainer saves after
a complete measured update. It can advance during the request or finish
first. Resume from the actual saved step, which can fall between
periodic saves. Keep the same trainer revision for continuation.
See [measured stops](../../docs/contracts/project-folder.md#interrupted-training-in-a-matrix).

- Use `decoder_project cases span-validation --subject span-local-s17
  --metric nll --baseline span-full-s17 --limit 4` to inspect the four
  largest local losses beside their controls. Add `--rank regression`
  to see the biggest losses relative to full attention first. A positive
  difference means worse local loss. Check both seeds before interpreting
  an example. IDs record the module path and byte offset. Use `values`
  to list raw measurements.
  `decoder_project products --json` gives the local directories.
  `sample.json` stores the prompt, sampling seed, completion bytes as hex
  and a display string. Never execute generated text.
- The trainer saves at update 8, 24 or every 512 updates respectively,
  before the end of training. For an interrupted recipe, inspect
  `decoder_project run RUN --json`. Choose an intact checkpoint in
  `recovery.checkpoints`. Review
  `decoder_project plan recipes/span-full-s17 --continue-from RUN STEP IDENTITY
  --save-review "$base/resume.json"`, then
  `decoder_project build --review "$base/resume.json"`. Use the actual
  interrupted recipe name. Restore requires the same settings, sources,
  data, torch build and runtime. Check `continuation.json` and the
  resumed trace. On a large restart the reader can verify the pinned
  file while the trainer constructs the model and optimizer. It checks
  the digest before PyTorch loads the state. In the confirmation,
  `construction_seconds` measures model and optimizer setup.
  `restore_seconds` measures additional elapsed time for selection,
  verification and loading outside that setup. Add them for the
  combined interval, which excludes imports and dataset setup.
  Older projects should keep the original trainer and checkpoint
  module together. Changing trainer source invalidates its key.

  By default the matrix requires uninterrupted fits.
  To compare equal **retained updates**, pass `--effective-updates`
  to `prepare.py` before the first matrix preview and commit the
  design with the project. New trainers
  attach measured work to scheduled checkpoints after warmup. Keep
  every attempt directory and use the same training revision. After a
  reviewed continuation, build validation as usual. The report shows
  the combined attempt time and the gap between saved and logged
  updates. With a save at eight and a stop after ten, the first eight
  updates contribute to the model and two updates repeat. The direct
  verifier joins the retained trace across attempts. It also checks
  every complete discarded update against its replacement. A torn
  final line is allowed only beyond the selected checkpoint of an
  interrupted attempt. The intermediate
  checkpoint inspector still needs an uninterrupted fit. Use fresh
  fits when total spent compute must match. See the
  [measurement rules](../../docs/contracts/project-folder.md#interrupted-training-in-a-matrix).
- In a clean clone of a completed experiment, connect the interpreter,
  build validation and final in order and run the verifier. Skip matrix
  creation. Use a fresh database and product directory. A different set
  of validation **run** IDs is expected on replay. Case IDs must agree.
  Use `--replay-of "$base/verified.json"` with the clone. If an older
  report lacks panel or sampling evidence, rerun this verifier on the
  original retained study first. The check compares packed training
  data, both panel files, sampled pairs, every retained update,
  named weights, paired schedules, held-out scores and generated bytes.
  Reused data, fit or evaluation run IDs fail the check. See the
  [matrix contract](../../docs/contracts/project-folder.md#matched-seed-and-ablation-matrices).

## Data and model details

The 258-token vocabulary has one token per byte plus start and end.
Training uses top-level standard library modules. Validation draws
from asyncio, email, unittest and xml. Test draws from http, urllib,
multiprocessing, importlib, ctypes and concurrent. Only regular sources
of 1 KiB through 1 MiB are eligible, with a 32 MiB total input limit.
The actual panel uses at most one window per file. Each panel requires
32 windows. The CPU profiles use 129 bytes per window. New CUDA studies
use 513. Score every byte after the first given the preceding bytes.
Earlier CUDA projects retain their 129-byte windows. Keep their
original checkout for continuation. The corpus source is part of
checkpoint compatibility, even when the packed bytes are identical.
The extractor drops exact duplicate training files and rejects a window
when one of its aligned 32-byte chunks occurs in earlier splits or
earlier windows of the panel. This excludes exact contiguous 64-byte
matches. Shorter copies, transformed code and shared conventions remain
possible. The study measures source prediction on one installation.

The trainer reads packed little-endian uint16 input and target pairs
by memory map. For each file it pairs start with the first byte and the
last byte with end. Position and attention masks reset at each document.
Each epoch traverses whole blocks with a deterministic coprime stride,
discarding fewer than one context of trailing pairs. The update number
identifies the next batch. Epochs can repeat data.

The pre-norm decoder uses learned positions, tied token embeddings,
GELU, dropout and AdamW with clipping and cosine decay. CPU BF16 keeps
GELU in FP32 for backward compatibility. Checkpoints contain weights,
optimizer, schedule, update count and RNG state. There is one update
per batch with no gradient accumulation or loss scaling. The readout
and sampler run on CPU in FP32. OMP, MKL and OpenBLAS thread settings
are recorded separately for training and evaluation. The same seed
alone did not guarantee exact equality across process environments.

With batch `B`, context `T`, layer count `L` and width `d`, the training
estimate per step is `6 B T [L (12 d² + 2 d T) + 258 d]`. It counts
dense forward and backward matrix products including the output projection.
It excludes nonlinearities, normalization, optimizer work and transfers.
The first two updates count toward compute and are excluded from the
throughput window. That window includes intermediate checkpoint time.

With `--recompute-blocks`, the design and trainer both use
`dense-decoder-recompute-v1`. Add `2 B T L (12 d² + 2 d T)` per update
for one more forward pass over each block. The tied output projection
is outside the repeated part. Both estimates count full square attention
for either mask. Hardware instruction counts may differ.

### Measure the memory tradeoff

Use the [reference CPU environment](../../docs/plans/single-computer-ai-research/b1-cpu.json),
a disposable local PostgreSQL database in `TULDOK_DATABASE_URL` and at
least 6 GiB free. From the repository root, choose a new directory
outside Git and an allowed CPU core. On the reference host we used

```bash
python scripts/benchmark_decoder_recompute.py /tmp/decoder-memory --core 4
```

The script runs eight 48-update fits sequentially on Linux. Each pair
uses the same engine, corpus, seed and core. The second pair per engine
reverses order. Read `report.json` for peak process RSS, tokens per
second, scheduling flags and the first forward pass measured separately
with autograd hooks. The latter counts unique underlying CPU storage
saved for backward, including inputs and masks and excluding model
parameters. It cannot predict peak VRAM. Treat a small drop in process
peak alongside slower updates as a reason to measure your own workload
before enabling this option for an overnight study.

In the [50.56M reference comparison](../../docs/plans/single-computer-ai-research/plan.md#l2-results),
Tuldok's median peak fell from 1,210 to 1,176 MiB, while training
slowed from 305 to 221 tokens/s. At context 128 and batch two, the
default is the better choice when the model already fits.

## Budget checkpoint saves

For a fresh `reference` fit, run `tu budget PROJECT RUN --units 24064`.
The target covers 94 measured updates at 256 tokens each, plus two
warmups outside the window. Saves fall on global updates 24, 48 and
72. The trainer skips the final update and keeps the latest payload.
The estimate charges all three writes and counts one retained checkpoint.
Allow extra disk for the new payload while the previous one is still
present, earlier runs, metadata and other temporary files.

If you have three independent builds of the same reference recipe,
save the median prediction before launching the longer run. Keep all
three pilots at 46 measured steps. For the observation change only
`run.settings.steps` to 94, commit and build. Use the four run IDs
in place of A, B, C and LONG.

```sh
tu budget PROJECT A B C --repeats --step-setting steps --units 24064 --json > ../prediction.json
tu budget PROJECT A B C --repeats --step-setting steps --actual LONG
```

The count excludes two warmup updates. Keep the command, source files,
dataset run, checkpoint policy and other settings fixed. A longer run
also changes this trainer's learning rate schedule. Use this comparison
for duration and storage only. Its loss curve answers a different question.

To check the estimate, use the CPU environment above with a disposable
local PostgreSQL database in `TULDOK_DATABASE_URL`, at least 6 GiB free
and a new directory outside Git. From the repository root run

```sh
python scripts/benchmark_checkpoint_budget.py /tmp/decoder-budget
```

The script compares direct PyTorch with a managed 48-update fit,
writes `forecast.json` before starting a fresh 96-update fit and
saves the comparison in `report.json`. The fit duration excludes
packing and evaluation. This is one short CPU trial. Repeat with your
own hardware and data before budgeting a long run.

The instrumented trainer reports `tuldok_work_v4`. Use a matching
Tuldok reader. Existing projects keep their copied code. Continue old
checkpoints with their original trainer commit because the compatibility
key includes the trainer source. Generate a fresh project to measure
this schedule. The new control must still reproduce the original
dataset, updates, weights, scores, case ranking and sample artifacts.

## Compare two completed recovery projects

Use the offline checker for two committed single-fit projects with
one current validation subject each. The control must have trained
without interruption. The second must have continued a cancelled
fit. Keep the original products, checkpoints and local database.
The checker hides CUDA and launches no training.

From the checkout with PyTorch and SafeTensors installed, use the
actual update schedule. For the [128-update CUDA comparison](../../docs/plans/single-computer-ai-research/plan.md#g16-cuda-decoder-continuation-at-study-shape)
the command was

```bash
python scripts/check_decoder_recovery.py "$control/project" "$resumed/project" \
  --control-home "$control/products" --resumed-home "$resumed/products" \
  --checkpoint 64 --cancel-after 68 --total 128
```

Omit the home options when both use the default products location.
The total includes warmup. Use the update at which you requested
cancellation even if more updates finished before the trainer stopped.
The JSON result includes repeated work, recovery timing and digests.
It checks both checkpoint payloads, every logged update including
repeated work, named tensor bytes, data, validation scores and generation.
It expects exact replay with matching training settings. A full matrix
has multiple subjects and uses the separate matrix verification above.

## Check recovery at reference size

From the repository root, use the [reference CPU environment](../../docs/plans/single-computer-ai-research/b1-cpu.json)
with a disposable local PostgreSQL database in `TULDOK_DATABASE_URL` and
at least 6 GiB free. Choose a new directory outside Git.

```sh
python scripts/benchmark_recovery.py /tmp/decoder-recovery
```

The check repeats the seed 17 control and requires the same interpreter
corpus and results as the recorded CPU run. It requests cancellation after
update 26, continues from step 24 through 48 and validates the result.
Inspect `report.json` in that directory for the actual number of repeated
updates, timings and hashes. The check compares every trace entry against
the uninterrupted run, including offsets, losses, gradient norms and
learning rates. It also checks the saved state, final named tensors,
validation scores, worst case, generated outputs and reuse of the data.

To test recovery after starting a new experiment, use a second directory.

```sh
python scripts/benchmark_recovery.py /tmp/decoder-edits --parallel-edits
```

To exercise activation recomputation too, add `--recompute-blocks`
and choose a destination that does not yet exist. This uses the separate
recorded checkpoint for that mode.

This version changes the trainer in the disposable repository after
cancellation. It reviews the interrupted run's commit, then stages a
different draft and edits it again. Each later trainer would raise an
exception if launched. The check verifies that the original trainer
finishes, all three drafts survive, and an ordinary plan recognizes the
changed trainer. It then commits the original trainer again in the
fixture so evaluation can reuse the resumed result. Inspect `edits` in
`report.json` for the two checkout readings and the evaluation commit.

## Longer study

Preparation reads `torch.version.cuda` without initializing the GPU.
The installed package version can lack a `+cu` suffix even on a CUDA
build. Keep the recorded package version unchanged. To check both the
build and the SafeTensors import before connecting, run

```bash
CUDA_VISIBLE_DEVICES="" python -c 'import torch, safetensors.torch; print(torch.version.cuda)'
```

If this prints `None`, use a CUDA build. If SafeTensors 0.7.0 reports
a missing `packaging` module, include it in that interpreter. A successful
import alone cannot establish device availability or BF16 support.

The `study` profile requires a CUDA torch build, a single selected GPU
with native BF16, and a separate hardware plan. Preparation does not
approve execution. Review desktop headroom, measured memory, time and
storage before running a full matrix. Direct controls above are CPU-only.
The measurements below apply to one workstation.
See [the CPU evidence and limitations](../../docs/plans/single-computer-ai-research/plan.md#l1--a-decoder-at-reference-size).

After the [GPU pilot](#check-gpu-memory-before-a-study), use a fresh
folder in the [preparation steps](#prepare-and-review). Use the same
CUDA interpreter and monitored limits. For example, to allow recovery
and limit each training attempt to eight minutes, prepare with

```bash
python examples/byte-decoder/prepare.py "$root" --profile study \
  --effective-updates --fit-seconds 480
```

Adjust the deadline to your pilot. The option only tightens the
profile's limit. Check the preview for eight fits of 4,096 updates
including warmup. Each fit processes 16,777,216 tokens. Build just
`recipes/span-full-s17` first and check memory, elapsed time and
checkpoint size. Continue one recipe at a time. The other arm is
`local`. Use seeds 17, 29, 43 and 59. After the last fit, validation
and final should each plan eight CPU evaluations with zero GPU steps.
Skip the CPU-only direct trainer and omit `--direct` from verification.

The primary score averages 512 next-byte predictions per window.
The verifier also reports `first_128` and `remaining`. From prediction
129 onward, the local mask excludes at least one earlier key from
each layer. Multiple layers can still carry earlier information.
The two segments contain different target bytes. Compare arms on the
same segment and keep the paired training seed as the unit of analysis.

### What happened on one 24 GiB GPU?

On a GeForce RTX 5090 Laptop GPU the eight fits took about 29 minutes
of training commands, including the interrupted attempt. They averaged
78,103 timed tokens/s. Sampled job memory peaked at 2,498 MiB.
The first project retained 6.65 GiB of products. Budget extra space
for a fresh replay, transient copies, both Python environments and the
database. Measure your own pilot before choosing a deadline.

On 32 held-out windows the full model averaged 1.0891 nats per byte
and local averaged 1.1220. The local model did worse for three of
four seeds. The estimated change was +0.0329 with a paired bootstrap
95% interval of [−0.0258, +0.0694]. These results leave the better
architecture unsettled. The largest mean decline was on
`multiprocessing/context.py@3985`. Use the comparison's
`regressions.local.examples` to see how each seed contributed.

The [study record](../../docs/plans/single-computer-ai-research/plan.md#l3-gpu-results)
covers the resumed fit, the lost supervisor during replay, the
separate uninterrupted replacement and the verification checks.
Reproduction on other machines remains untested.
