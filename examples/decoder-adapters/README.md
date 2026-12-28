# Can a four-bit decoder still learn through small adapters?

Start with the [CPU byte decoder](../byte-decoder/). Freeze its weights.
Train a rank-eight update to each block's joint query, key and value
projection. Compare full precision with the same base after packing
all attention and feed-forward matrices into four-bit codes. Both
paths read the same byte windows in the same order within a seed.

## What happened

The 50,563,072 parameter decoder trained for 48 updates. Each of
four separate adapter fits trained 262,144 values for another 48
updates. Mean validation loss was lower after every fit. The winner
changed with the seed. All scores are nats per byte, lower is better.

| Frozen base | Before | Seed 29 | Seed 43 | Frozen tensor bytes |
| --- | ---: | ---: | ---: | ---: |
| FP32 | 3.151464 | 3.108452 | 3.113271 | 202,252,288 |
| Packed projections | 3.151625 | 3.119513 | 3.090328 | 32,382,976 |

This experiment measures continued learning on Python source after
short pretraining. The two seeds share a single base. The 32 validation
windows are the same as the decoder study. Some contain short phrases
also seen in training. The test panel stayed unused. See the
[results and limits](../../docs/plans/single-computer-ai-research/plan.md#f2-results-on-december-28-2026).

## Run offline

Use a trusted Linux checkout, Git with a local identity and a [local
project database](../../docs/research-projects.md). The CPU interpreter
needs the repository requirements, NumPy, PyTorch and SafeTensors.
We used CPython 3.12.3, NumPy 2.3.5, torch 2.14.0+cpu and safetensors
0.8.0. Keep the Python standard library files and license with any
redistributed data as appropriate. Allow at least 3 GiB for a reference
study with a saved copy, plus the environment.

From the Tuldok checkout, use Bash. Start with the quick profile,
then repeat in a fresh folder with `--reference` on the preparation
command for the table above.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
example="$PWD/examples/decoder-adapters"
python "$example/test_adapter.py"
mkdir -p "$HOME/Documents/Tuldok Research"
base="$(mktemp -d "$HOME/Documents/Tuldok Research/adapters.XXXXXXXX")"
root="$base/study"
python "$example/prepare.py" "$root"
git -C "$root" init
git -C "$root" add code project design.json
git -C "$root" commit -m 'Pin base, corpus and matched adapter fits'
function adapter_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
adapter_project check
adapter_project connect python "$(python -c 'import sys; print(sys.executable)')"
adapter_project build benchmarks/adapters
adapter_project products --save-to "$base/outputs"
python -m tuldok_project verify-products "$base/outputs" --index
python "$example/verify.py" "$base/outputs"
```

Open `outputs.html` next to the copy. Keep the whole folder and the Git
project. Each small adapter needs the exact frozen file in the metadata.
Use `recipes/decoder` for FP32 and `recipes/pack` for packed adapters.
The supplied `design.json` belongs to the underlying attention example.
Build `benchmarks/adapters` for this study.

## Inspect or repeat the experiment

* [Packing](code/adapter.py) uses one FP32 absolute maximum divided
  by seven per group of 32 values, rounding to the nearest integer,
  ties to even. A zero group uses scale one. Add seven to the signed
  codes and store the first code in the low nibble. Only projections
  are packed. One active weight matrix is expanded for FP32 arithmetic,
  then reconstructed for the input gradient. Packing originally needs
  the full decoder. This is a storage experiment without INT4 kernels.
* [Training](code/adapt.py) uses a frozen model with dropout disabled,
  a random down projection and a zero up projection. Each update adds
  the unscaled low-rank correction. Midpoint checkpoints store adapter
  parameters, AdamW state, step and RNG. The step selects the next
  batch. See the [continuation contract](../../docs/contracts/project-folder.md)
  for interrupted managed runs. To check a complete direct continuation
  from the packed seed 29 midpoint, pass its output directory to
  `verify.py` with `--resumed`.
* [Scoring](code/score_adapter.py) loads the adapter separately and
  compares it with its own frozen baseline. A positive change marks
  a regression. [Verification](verify.py) independently checks packing,
  input gradients and retained buffers, merges each update into a dense
  matrix and checks each loss. Add `--replay SECOND_COPY` to compare
  a fresh clone's saved outputs with the original. Use a new database
  and product store for that clone. Timing and run IDs can differ.
