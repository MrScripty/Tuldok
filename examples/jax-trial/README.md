# Can a linear model turn in both directions?

A point (x, y) rotates by a quarter turn. A sign s selects clockwise
or counterclockwise. Both models have six coefficients. One sees
(x, y, s). The other sees (sx, sy, s). The second representation
makes the exact next point (−sy, sx) linear in its inputs.

Both use 128 full-batch updates on the same 256 points. Test on 64
different positions, feeding each prediction back into the model
for 16 turns at a fixed sign. Check intermediate errors too. Four
turns return to the starting point, so a model that never moves
would look perfect at the final step alone.

## Check the math on CPU

Use a Python environment with JAX. From this directory run

```bash
out=$(mktemp -d)
for arm in linear interaction; do
  JAX_PLATFORMS=cpu python fit.py --device cpu --features "$arm" --out "$out/$arm.json"
  python verify.py cpu "$arm" "$out/$arm.json"
done
```

The checker uses scalar Python, an explicit gradient and complex
multiplication for rotation. It compares all 128 losses, six final
weights and 1,024 rollout errors to within 0.0001 absolute.

## Try it in Tuldok

Use a [configured local workspace](../../docs/research-projects.md).
Point CUDA_PYTHON to an absolute interpreter path with [JAX for
CUDA](https://docs.jax.dev/en/latest/installation.html). The recorded
run used Python 3.12.3 and JAX 0.12.2 with CUDA 13. Adapt the two
plugin names to your installed versions. Use a separate definition
for PyTorch. If both frameworks are pinned Tuldok checks PyTorch.

Read the [GPU limits](../../docs/agent-quickstart.md#try-an-ordinary-pytorch-script-on-cuda)
and configure them for your machine. The commands below assume the
shared 24 GiB reference host. Run each command separately and check
GPU status before each launch. Stop if a check fails.

```bash
study=$(mktemp -d)
cp fit.py "$study/"
cd "$study"
git init
git add fit.py
git commit -m 'Pin signed quarter turns'
export TULDOK_GPU_RESERVE_MIB=8192 TULDOK_GPU_LIMIT_MIB=6144 TULDOK_GPU_BACKGROUND_MIB=128
tu gpu-status
tu trial --cuda "$CUDA_PYTHON" --use jax --use jaxlib \
  --use jax-cuda13-plugin --use jax-cuda13-pjrt --seconds 60 \
  --output report=report.json project linear -- \
  python fit.py --device cuda --features linear --out '{output}/report.json'
tu vary project linear interaction --replace linear=interaction
```

For a CPU project instead, start in another empty folder with
`--cpu "$CPU_PYTHON" --use jax --use jaxlib`, omit both plugin pins
and change the trainer argument to `--device cpu`. Use the same
output declaration and variant. From the example directory check
each printed output path with `python verify.py cuda linear FILE`
or `python verify.py cuda interaction FILE`, substituting cpu for
cuda when appropriate.

## Replay from the commit

From the study directory review and commit the definitions, then
request the two fresh builds.

```bash
git add project
git diff --cached
git commit -m 'Compare two feature maps'
tu build project steps/linear --recover
tu build project steps/interaction --recover
tu check-trials project steps/interaction --control steps/linear
tu plan project --all
```

The [recorded runs](../../docs/plans/single-computer-ai-research/plan.md#j1-results)
matched exactly within each device. CPU and GPU floating-point values
differed slightly. This one-seed synthetic experiment tests a known
feature interaction. It cannot rank frameworks or demonstrate
generalization to unseen dynamics.
