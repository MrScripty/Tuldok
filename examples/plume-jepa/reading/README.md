# Can two local models read the decision on a JEPA comparison?

Explicitly stating whether each requirement passed helped one reader.
**Keep per-requirement checks as a candidate for another test.** The
current summary already includes the joint decision. Readers may still
need to know which requirement failed, even when the improvement itself
is clear.

For example, in the sharp conservation study the density error fell.
The lower bound on improvement was 0.00972, short of the required 0.010.
Front error met its separate protection requirement. In the command
study neither requirement passed. Both decisions read `not_met`.
Qwen called protection unknown in the latter even with the upper loss
bound and limit visible. With explicit checks it got both examples right.

## One pass, no retries

[Protocol](../../../docs/plans/single-computer-ai-research/a18-reading-decisions.md)
· [Key](key.csv) · [All 36 predictions](predictions.jsonl)

Two CPU models each read three JEPA examples and three controls once per
rendering. Same numerical evidence and questions. Table gives intervals
and limits. Margins uses Tuldok's joint decision and adverse bounds.
Checks adds the two strict inequalities and boolean results, with null
for unmeasured. Each model saw the 18 prompts in its own shuffled order,
one message at a time. An exact pass requires all eight fields and valid
JSON. Real is the subset from the retained studies.

| Model | Rendering | Exact / 6 | Real / 3 | Prompt tokens | Generated tokens | Request seconds |
|---|---|---:|---:|---:|---:|---:|
| Qwen | Table | 1 | 1 | 2,202 | 390 | 141.193 |
| Qwen | Margins | 2 | 2 | 2,440 | 395 | 207.335 |
| Qwen | Checks | 5 | 3 | 2,626 | 398 | 212.191 |
| Gemma | Table | 0 | 0 | 2,292 | 491 | 111.119 |
| Gemma | Margins | 0 | 0 | 2,542 | 741 | 144.759 |
| Gemma | Checks | 0 | 0 | 2,734 | 551 | 117.461 |

Across both models, checks improved three matched answers over margins
(commands, higher, missing), lost none and introduced no new threshold
or mass errors. Prompt tokens increased 7.6% from 4,982 to 5,360.
This passed all four screening criteria. The net change came entirely
from Qwen. Checks left a wrong mass answer on the ties control. Qwen
treated 0.01 as exceeding 0.01 with margins and checks, but correctly
answered no with the table. An explicit decision on one question cannot
replace a separate scientific check.

| Wrong answers / 12 | Table | Margins | Checks |
|---|---:|---:|---:|
| Matched pairs | 6 | 6 | 6 |
| Families | 6 | 6 | 6 |
| Shared weights | 6 | 6 | 6 |
| Gain | 7 | 6 | 6 |
| Protection | 11 | 10 | 6 |
| Joint | 10 | 7 | 6 |
| Sign | 6 | 6 | 6 |
| Mass violation | 6 | 7 | 7 |

Gemma wrapped 14 finished answers in Markdown and hit the output limit
on four (three margins, one checks). Each invalid answer counts against
all fields. In an exploratory recheck, removing just the outer fences
still gave zero exact passes. All five finished checks answers got the
sign label wrong. On the sink example the two thresholds passed despite
a mass violation. Gemma called that diagnostic unknown even with checks.
A zero strict score also masks any partial regressions between formats.

The prompts asked for exactly the labels being proposed. Evidence came
from three related contrasts, including an exploratory sink control.
These are correlated observations. Times sum individual requests on a
shared workstation, excluding model loading. They do not benchmark
speed. No tools, prior project knowledge, navigation or human subjects
were involved. Test fresh tasks, including free explanations and
independent diagnostics, before changing the default response.

## Regrade without weights

From this revision's repository root with Python 3.12, use a new path
for the generated prompts. The generator imports the internal margins
function and uses the committed JEPA seed tables. The scorer checks
prompt hashes and order before grading.

```bash
export PYTHONPATH="$PWD"
reading=examples/plume-jepa/reading
python "$reading/test_reading.py"
python "$reading/prepare.py" inputs.json
python "$reading/score.py" inputs.json "$reading/predictions.jsonl"
```

The protocol, inputs and grading code were fixed at 8416fa6f, b2c198d5
and 7b083d29 respectively. Inputs used the margins implementation from
46c33d28. Regenerating from the integrated code gave identical bytes.

For new inference runs, use a private Unix socket and a local CPU
llama-server with the model's chat template. Set MODEL to qwen or gemma,
WEIGHTS to its local GGUF path and SOCKET to a new private socket path.
From a second terminal with the same variables, run the final command
once the server is ready. Stop that server before changing weights.

```bash
llama-server --model "$WEIGHTS" --host "$SOCKET" --no-webui --no-slots -c 4096 -ngl 0 -np 1 -t 6 -tb 8 --cache-ram 0 --no-warmup
python "$reading/run.py" "$SOCKET" inputs.json "$MODEL" "$MODEL.jsonl"
```

One unrelated number-to-word probe preceded scoring. All scored requests
reported zero cached prompt tokens. The retained CPU backend was
llama.cpp 616c931. Exact outputs may depend on backend and hardware.
SHA-256 identifiers follow in order for Qwen3 4B Instruct 2507 Q6_K,
Gemma 3 4B IT Q6_K and the server binary. Weights are local.

```
cd7b21b38b3e71400587c184b6a9b04d3beb4d13fdae6464d4075dee4f1bc5ad
336b1863be6079c176c18b21db335d0f9e49d6525ff37e92ec8a7ee059e5a3ac
b02aaf95d8191d0adde3ee0311efafb1040f340f3760625cd3de72558891afa9
```
