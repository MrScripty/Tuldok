# Can two small models choose the right research tools?

A read-only session used to see an invitation to edit and save.
Every menu used to say that intervals were across cases within each
fit, even when paired training seeds were supported. We corrected
the specialist examples to reflect negotiated versions and permissions.
[Protocol and live checks](../../../docs/plans/single-computer-ai-research/a25-discovery.md)
describe the tests. This is a routing diagnostic. Neither model
called a tool or received credentials.

## What changed

| Menu | Inspect | Editor with cancellation | Partial inspect |
| --- | ---: | ---: | ---: |
| Original group labels (`before`, 05779315) | 7,837 | 7,837 | 1,589 |
| All available specialist names (`after`, 501b2268) | 8,572 | 8,889 | 1,262 |
| Scoped examples (`compact`, a859512f) | 7,828 | 7,789 | 1,274 |

These are compact UTF-8 bytes for initial tool names, descriptions
and input schemas. The full current list used 79,507 bytes. The
compact inspect menu saved 90.2% against that full list. Each style
loaded the same operations for the same credentials. The original
description was identical across all three menus despite different
correct answers.

## What failed

**Primary test.** Both models failed to return eight valid choices
on every request with both original labels and all specialist names.
All twelve replies therefore scored zero. For example, one Qwen reply
had four labels and Gemma sometimes supplied several labels on each
line. We cannot distinguish understanding from formatting in that test.

**One choice per request.** On paired training versus case intervals
and authority to save, original labels and all names both scored 4/8.
Only Qwen with all names distinguished current intervals from the
older contract in both directions. Both models wrongly recommended
a group for saving on the read-only connection with either menu.

**Second iteration.** We added two paired questions about cancellation
and saved studies and tried the scoped examples. The operation list
column includes the four prior individual responses per model and
four new ones. The same questions have appeared in batches.

| Model | All names correct | Scoped examples correct | All names tokens | Scoped tokens |
| --- | ---: | ---: | ---: | ---: |
| Qwen | 4/8 | 7/8 | 2,486 | 1,482 |
| Gemma | 3/8 | 3/8 | 2,850 | 1,470 |

The combined prompt cost fell 44.7%. The second test still missed.
On the partial connection Gemma chose statistics for unavailable
paired fits and evidence for a missing study checker. Its previous
answers were an invalid tool name and a correct denial respectively.
Both models chose training to cancel a run without cancellation rights.
The compact version addresses inaccurate help. It does not establish
a general improvement in tool use. Keep server checks and verify
the actual schemas after loading a group.

The results cover two local models, repeated questions and one short
request format. Workstation load varied. Elapsed times include local
inference and are unsuitable for a speed comparison. A future test
should use new tasks and evaluate recovery after an unavailable choice.

## Reproduce the scores

From the repository root with Python 3.12 and the agent dependencies,
choose a new working directory and run the following. The prompts,
model labels, shuffle order and hashes must match.

```sh
export PYTHONPATH="$PWD"
d=examples/agent-reading-study/discovery
out=$(mktemp -d)
python "$d/test_discovery.py"
python "$d/prepare.py" "$d/before.json" "$d/after.json" > "$out/inputs.json"
python "$d/score.py" "$out/inputs.json" "$d/predictions.jsonl"
python "$d/single.py" > "$out/individual.json"
python "$d/single.py" "$d/single.jsonl"
python "$d/compact.py" > "$out/short.json"
python "$d/compact.py" "$d/short.jsonl"
```

Run `python "$d/prepare.py"` without arguments to capture today's
registry. To regenerate the historical captures, use the source tree
at 05779315 and put the matching mcp_project_tools.py from the
table earlier on PYTHONPATH than the tree. Keep the experiment
scripts from this revision. The capture checks actual group loads
and unfiltered definitions for the permitted operations.

To rerun inference, use [the CPU runner and model hashes](../../plume-jepa/reading/README.md#regrade-without-weights).
Pass each generated input file to that run.py in place of inputs.json.
Concatenate Qwen then Gemma rows for each batch. For a complete rerun
use a scratch copy of these scripts and replace single.jsonl there
before scoring the last batch. The original records have no cached
prompt tokens. All inference used private local sockets.
