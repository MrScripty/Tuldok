# Does attention need position information?

Each sequence contains all 16 symbols once, in random order. A query
asks for the symbol at a particular slot. A single attention head
learns a query embedding per requested slot and a key per input
position. Its values are one-hot symbols. Mask the keys and the
attention weights become uniform. Every symbol then has probability
1/16, so the first symbol in the vocabulary wins every tie.

Use Python 3.12 with PyTorch. To run independently from this directory
without a GPU or Tuldok, use fresh destinations for the CSVs.

```bash
python -m unittest -v test_fit
out=$(mktemp -d)
python fit.py --device cpu --positions off --out "$out/off"
python fit.py --device cpu --positions on --out "$out/on"
```

## Try the same script in a local project

[Configure Tuldok and check GPU headroom](../../docs/agent-quickstart.md#try-an-ordinary-pytorch-script-on-cuda).
Set `CUDA_PYTHON` to the absolute path of a trusted Python with CUDA
PyTorch. Copy only [fit.py](fit.py) into a fresh directory outside
the checkout and work there. Capture reads package metadata without
running the fit. Review the command, source files and pins before
importing it. Keep the temporary file outside the project.

```bash
git init
tu new project --name "Attention recall" --code-root ..
draft=$(mktemp)
tu capture --interpreter "$CUDA_PYTHON" --device cuda --seconds 60 \
  --output cases=cases.csv project blind -- python fit.py --device cuda \
  --positions off --out '{output}' > "$draft"
cat "$draft"
tu script project --from-preview "$draft"
tu connect project cuda "$CUDA_PYTHON"
tu build project steps/blind --scratch
```

Keep the seed, examples and 128 updates fixed. Check that the preview
changes only `off` to `on`. Compare all 256 validation cases, including
any where the new prediction lost a previously correct answer.

```bash
variant=$(mktemp)
tu vary project blind aware --replace off=on --preview > "$variant"
cat "$variant"
tu vary project --from-preview "$variant"
tu table project steps/aware cases --compare steps/blind cases case truth prediction prediction --outcome regressed
```

## Verify the result from Git

An ordinary build may reuse working-file results. Request a fresh
build of each step from the commit with `--recover`. Review each plan
and check GPU use before the next build.

```bash
git add fit.py project
git diff --cached
git commit -m "Compare masked and visible position keys"
tu build project steps/aware --recover
tu build project steps/blind --recover
tu check-trials project steps/aware --control steps/blind
```

Look for a validation file match for each arm. This checks every
prediction and confidence in the two CSVs. The [reference run](../../docs/plans/single-computer-ai-research/plan.md#a6-results)
got 17 of 256 correct with the keys masked and 256 with them visible.
These are unseen permutations of the same symbols at one fixed seed.
The exercise tests the mechanism and replay. It does not measure
generalization to new lengths or estimate variability across seeds.
