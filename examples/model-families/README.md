# Add a model family in Python

Start with one model file, one evaluator and one entry in
[families.json](families.json). The experiment owns the architecture,
data generator, loss, optional optimizer and held-out observations.
The example runner supplies the training loop, local project definitions,
work reports, a recoverable midpoint and SafeTensors export. No Tuldok
core registration is needed.

| Task | What to inspect | CPU pilot result |
| --- | --- | --- |
| [Sound](code/sound.py) | Conditional state-space impulse response and [eight generated notes](../../docs/plans/single-computer-ai-research/f1-notes.wav) | 0.84% and 1.12% mean waveform error |
| [Vision and text](code/vision.py) | Depthwise image filters, token-conditioned attention and ablations | 100% accuracy, about 34% with either input withheld |
| [LoRA](code/vision.py) | Follow each camera fit into a rank-two adapter for a reversed lens | 32 trainable values, 100% accuracy after adaptation |
| [Packed LoRA](code/vision.py) | Inspect signed 4-bit weights, stored scales and dequantized predictions | Frozen tensor bytes fell from 6,284 to 1,700 |
| [Control](code/control.py) | On-policy sampling, policy gradients and a custom optimizer | Mean episode costs 1.16 and 1.14, versus 15.53 coasting |

The [reinforcement learning guide](../../docs/research/steering.md)
traces the steering studies from the first two policies through
the later experiments on coasting and correcting mistakes. It
shows which studies trained new policies and which reused fits.

The [steering choice study](choice/) tests whether past results predict
which forecast rule will work best for each trained controller.

The [online steering study](online/) tests whether the controller
can recognize useful extra skips before seeing the next command.

On the Map, select **Vision 17** or **Vision 29**. Each has two
branches, LoRA and 4-bit LoRA. Both start from that seed's vision
weights. Neither adapter was trained from the other. Audio and policy
fits start independently. The two seeds are repetitions, so there
is no parent link between them.

These are small synthetic capability checks. Their success does not
establish large-model efficiency, natural language understanding or
superiority to other research tools. See [run IDs, scores, checks and
hashes](../../docs/plans/single-computer-ai-research/f1-pilot.json).

The [decoder adapter study](../decoder-adapters/) scales the four-bit
experiment to 50.56M parameters and checks the saved corrections against
a dense model on 32 validation windows.

## Start on CPU

Use Linux, Bash, Git with a local commit identity and a [configured
local project database](../../docs/research-projects.md). Start in the
trusted Tuldok checkout. Use a Python environment with Tuldok's
dependencies, NumPy, SafeTensors and CPU-only PyTorch. Tested with
Python 3.12.3, NumPy 2.3.5, safetensors 0.8.0 and torch 2.14.0+cpu.
Allow 2 GiB scratch space in addition to the environment and database.
The examples run offline.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
studies="$HOME/Documents/Tuldok Research"
mkdir -p "$studies"
base="$(mktemp -d "$studies/model-families.XXXXXXXX")"
printf 'Study folder  %s\n' "$base"
root="$base/study"
example="$PWD/examples/model-families"
python "$example/prepare.py" "$root"
git -C "$root" init
git -C "$root" add code project
git -C "$root" commit -m 'Pin family experiments'
function family_project() { python -m tuldok_project "$1" "$root/project" "${@:2}"; }
family_project check
family_project connect cpu "$(python -c 'import sys; print(sys.executable)')"
family_project plan benchmarks/sound
family_project build benchmarks/sound
family_project products --json
```

Review each plan before confirming. Look for `notes.wav` in the sound
benchmark output. The default checks use seed 17 and 12 updates per task.
For the pilot, append `--pilot` to the preparation command in a fresh
directory. It pairs seeds 17 and 29 across all tasks, with 240 updates
for sound, 400 for vision, 96 for each adapter and 360 for control.

## Run and verify the suite

```bash
targets=(benchmarks/sound benchmarks/vision benchmarks/lora benchmarks/int4 benchmarks/control)
family_project plan "${targets[@]}"
family_project build "${targets[@]}"
family_project build "${targets[@]}"
python "$example/direct.py" "$root" "$base/direct"
python "$example/verify.py" "$root" --direct "$base/direct" > "$base/verified.json"
family_project status
family_project save
git -C "$root" add project/results
git -C "$root" commit -m 'Retain every held-out case'
```

To [keep the trained outputs](../../docs/research-projects.md#keep-trained-outputs)
with the study, allow space for a second copy of every output, including
private data and checkpoints. Keep the whole `$base` directory. Use a
fresh destination for each later copy.

```bash
family_project products --save-to "$base/outputs"
python -m tuldok_project verify-products "$base/outputs"
```

A fresh pilot has ten fits and five benchmark definitions. Each
benchmark runs once per subject. The second build should do no work.
The first sound build above also counts toward the full suite. Both
adapters consume the exact vision export with the same seed. To change
only how sound is evaluated, edit `$root/code/sound_eval.py`, commit it
and plan the same targets. Only the sound benchmark should need work.
A changed score definition may need a matching update to its verifier.

The direct command runs the same trusted model and evaluator sources
in new CPU processes, outside the managed runner. It saves an ordinary
midpoint file in each fit directory. Verification compares complete
update traces, tensor bytes, per-case values and WAV or NPZ products.
A quick study can reproduce exactly while missing learning thresholds.
Read `learning`, `means` and `checks` in the verification JSON separately.

To reproduce, clone the generated study into a fresh installation
with a separate database and settings and product directories.
Connect the interpreter, review and build all targets. Run
`verify.py NEW_ROOT --replay-of /path/to/verified.json` with Python.
It requires new run IDs and the same numerical evidence. Exact checks
assume matching hardware, libraries and thread settings.

For a planned interruption use `family_project cancel RUN_ID --checkpoint`
from another terminal with the same project and function. The trainer
saves after a complete update if the request reaches it in time.
Short fits can finish first. After an interruption use
`family_project run RUN_ID --verify-checkpoints --json`. Use the
selected step and identity together. A pilot control fit automatically
saves at 180 updates. Substitute the actual step if you requested a stop
between saves. Review the planned continuation before launch.

```bash
family_project plan recipes/control-s17 --continue-from RUN_ID 180 IDENTITY --save-review "$base/resume.json"
family_project build --review "$base/resume.json"
```

The trainer restores model and optimizer state, the completed step,
Python and NumPy global RNGs, the CPU torch RNG and the explicit sampling
generator. It binds the parent to training sources, settings, package
versions and base tensor identity. The child trace starts after the
restored update. Join the parent prefix through the checkpoint with the
child trace when comparing recovery. The suite verifier checks complete
uninterrupted fits. [Recovery tests](../../tests/test_tuldok_model_families.py)
check the split trace and the child export.

## Supply another model

In a development checkout, create `code/pulse.py` beside the other
models in this example. This minimal example trains a linear response.

```python
import torch


def model(cfg, base):
    return torch.nn.Linear(1, 1)


def loss(net, cfg, rng):
    x = torch.rand(cfg['batch'], 1, generator=rng)
    return (net(x) - 3*x).square().mean()
```

Add `code/pulse_eval.py` for held-out scoring.

```python
import torch


def evaluate(module, net, cfg, out):
    prediction = net(torch.ones(1, 1)).item()
    (out / 'prediction.txt').write_text(str(prediction))
    return {'unit': {'error': abs(prediction - 3)}}
```

Add this property inside the top-level object of `families.json`.
A single-entry file also works.

```json
{
  "pulse": {
    "module": "pulse", "title": "Linear response",
    "batch": 8, "unit": "points", "steps": 40, "lr": 0.02, "cases": 1,
    "artifact": "prediction.txt", "metrics": {"error": "lower"}
  }
}
```

Prepare a new project, then use `benchmarks/pulse` as the target.
If you kept the other families, include it in the full targets list
for verification. The test suite exercises this path and changes the
metric to squared error without changing the fit.

- The model must return an ordinary CPU torch module. A task with
  `"base": "vision"` receives the matching seed's exported weights
  during training. Construct the same structure with `base=None`
  for restoring the self-contained trained state during evaluation.
- Use the supplied RNG for sampling. Return one finite scalar loss per
  update. Define `optimizer(net, cfg)` to replace AdamW. This small
  runner clips gradient norm to one. Keep any persistent state in
  the model or optimizer and provide a safe state dict.
- Put evaluation-only logic in the separate evaluator. It receives the
  module, trained network, settings and output directory. Write the
  declared artifact and return one dictionary per stable case ID with
  every declared metric. The generic verifier checks coverage and
  reproduction. New tasks have a null learning result until they have
  a scientific check.
- This example supports generated inputs, one Python file per model
  and one per evaluator. Add any new dependencies and sources to the
  definitions and compatibility checks. For other training loops or
  external corpora use the [ordinary script workflow](../../docs/agent-quickstart.md).

## Read the results critically

**Sound.** A network conditions three complex poles on pitch and
brightness. The harmonic frequencies are given. The network learns gains
and decays. The forward pass evaluates the analytic impulse response.
The verifier advances a complex state sample by sample. The eight test
pitches never appear in training. Waveform error is relative L2.
One Fourier bin is 3.90625 Hz at 8 kHz with 2,048 samples. The peak
score uses the closest observed FFT maximum and a one-bin tolerance.
Even the nearest bin may miss a quarter-bin threshold.

**Vision.** The input contains two distinct simple shapes and the word
“left” or “right”. Both queries to a scene form one case. The encoder
gets the two fixed crops and uses learned position keys. The test set
uses a separate random seed. The shape vocabulary and rendering process
are shared. The mirrored task flips the image while keeping the original
physical side labels. Adapter training changes only the two low-rank
factors on the query projection. The packed version rounds convolution
and linear weights per output channel, stores two codes per byte and
dequantizes for FP32 operations. Scales, embeddings, keys and biases
stay FP32. Byte counts exclude file headers, optimizer state and
temporary allocations. No 4-bit compute speedup is implied.

**Control.** Each update samples fresh positions, velocities and
20 actions per episode. The policy learns from reward-to-go with a
batch baseline and entropy bonus. The custom optimizer uses the sign
of a look-ahead momentum and keeps a slower gradient average. Test
actions are greedy on 128 fixed initial states. The verifier independently
integrates the saved actions and recomputes cumulative cost. The
untrained network and zero thrust are weak controls.
The [steering follow-up](steering/) compares the same policies with
feedback and optimal actions on the original and fresh starts.
The [forecast budget study](margin/) tests where a limited number of
extra predictions help on new starts with the same trained models.
The [veto experiment](veto/) tests which controller can choose
useful occasions to skip thrust given the same vehicle history.
The [steering forecast comparison](packing/) measures how much CPU time
can be saved while keeping every tested command unchanged.
The [scale experiment](scale/) holds the size of the input change
fixed to test why disturbing position costs more than disturbing velocity.
The [steering endings analysis](tail/) measures how much of an early
mistake the learned controller could still correct.
The [forecast depth study](depth/) tests learned feedback against
passive drift on 24 newly trained countdown controllers.
