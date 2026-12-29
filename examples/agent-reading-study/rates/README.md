# Do explicit inequality checks help agents interpret throughput?

**The earlier improvement did not transfer consistently.** Qwen
corrected the decoder consistency answer. It also turned an unknown
efficiency result into a pass when a round was missing. Both model
totals stayed unchanged. Keep evidence and decision calculations
available to the caller. This experiment provides no basis for
making the longer rendering the default.

[Protocol](../../../docs/plans/single-computer-ai-research/a21-throughput-decisions.md)
· [Key](key.json) · [All responses and failures](predictions.jsonl)

## What the reader had to decide

The [three GPU comparisons](../../../docs/research/studies.md#what-does-the-90-threshold-mean)
use a minimum ratio of 0.90 for the median candidate training rate
divided by the median direct training rate. On plume that ratio
was 0.972 and one round fell below 0.90. On character flow it was
1.006 and the first result still arrived later. On the decoder it was
0.996 and every round passed. We recomputed the rates and first-result
medians from all 27 original trials, including DVC as a cross-check.
The questions compared Tuldok with direct training.

Each model saw each workload and three controls once per rendering.
Both renderings included all rates, the ratio of medians, its pass
flag, the matched ratios, observed misses and the two first-result
medians. Checks added four explicit inequalities with boolean or
null outcomes. Both retained the distinction between a measured
rate and end-to-end elapsed time. These are experimental prompts,
independent of the product CLI. No model operated Tuldok.

| Model and view | All six fields correct | On real workloads | Prompt tokens | Output tokens | Request seconds |
|---|---:|---:|---:|---:|---:|
| Qwen summary | 3/6 | 1/3 | 2,248 | 283 | 297.852 |
| Qwen checks | 3/6 | 2/3 | 2,482 | 281 | 141.800 |
| Gemma summary | 0/6 | 0/3 | 1,845* | 295* | 339.013 |
| Gemma checks | 0/6 | 0/3 | 2,035* | 297* | 305.114 |

\* Gemma totals cover five responses in each view. Both decoder
requests timed out at 120 seconds and count as failures. Durations
include timeouts. The workstation was shared with other CPU jobs.
The full prompt budget is unverifiable, so the budget gate fails
closed. The timings provide no reliable evidence of a speed benefit.
All 22 completed calls reported zero cached prompt tokens.

## What went wrong?

* Qwen corrected the consistency answer and list of misses for
  character flow but still said its median rate was lower or equal.
  It made the opposite speed error in both views on the constructed
  median control. This control had two passing rounds yet a ratio
  of medians of 0.8. In the missing case Qwen answered yes for
  efficiency even with an explicit null comparison.
* All ten completed Gemma responses fenced the JSON in Markdown.
  A separate post hoc check stripped exactly one enclosing JSON
  fence. None then had all fields correct. Eight of ten were still
  wrong about the round count and eight about the strict rate
  advantage. Formatting alone cannot explain these failures.

Only the real-task gain and absence of a per-model decline cleared
the five screening criteria. Repeated use of the same models and
three related benchmarks limits generalization. Independent timing
sessions are also distinct from independently trained models. A
future task should test whether agents can reliably carry through
a named decision and its missing-data state without guessing.
Preserve the original numerical evidence for independent review.

## Reproduce locally

Run from the repository root. The first three commands need only
Python 3.12. For fresh inputs choose a new output path.

```sh
study=examples/agent-reading-study/rates
python "$study/test_rates.py"
python "$study/score.py"
python "$study/diagnose.py"
python "$study/prepare.py" inputs.json
```

The protocol and inputs were committed at 66bf3c3c and 18b48722.
Each request used the [frozen A18 client](https://github.com/MrScripty/Tuldok/blob/58bef735f5b2a5393dccabe7c135d56a92417b04/examples/plume-jepa/reading/run.py).
To repeat inference, use a private directory and a local CPU server.
Set WEIGHTS to the corresponding GGUF, SOCKET to a fresh private Unix
socket and MODEL to qwen or gemma. Use the model's own chat template.
Start the server, then run the client in another shell. A separate
unrelated prompt asked for the English word for 2 with a 12-token
limit before each model's scored pass. Stop that server before
switching weights. Keep new responses separate from the original log.

```sh
git show 58bef735f5b2a5393dccabe7c135d56a92417b04:examples/plume-jepa/reading/run.py > run.py
llama-server --model "$WEIGHTS" --host "$SOCKET" --no-webui --no-slots -c 4096 -ngl 0 -np 1 -t 6 -tb 8 --cache-ram 0 --no-warmup
python run.py "$SOCKET" inputs.json "$MODEL" "$MODEL.jsonl"
python "$study/score.py" qwen.jsonl gemma.jsonl
```

The retained agent-throughput-2026-12-29 archive includes the client,
launch script, inputs and logs. SHA-256 values below identify the
local Qwen3 4B Instruct 2507 Q6_K, Gemma 3 4B IT Q6_K and llama-server
binary in that order. Outputs can vary with hardware and backend.

```
cd7b21b38b3e71400587c184b6a9b04d3beb4d13fdae6464d4075dee4f1bc5ad
336b1863be6079c176c18b21db335d0f9e49d6525ff37e92ec8a7ee059e5a3ac
b02aaf95d8191d0adde3ee0311efafb1040f340f3760625cd3de72558891afa9
```
