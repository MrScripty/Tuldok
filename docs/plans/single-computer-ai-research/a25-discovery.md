# A25 · Can an agent find the right specialist?

At 05779315 the optional project MCP menu offers editing and saving
to read-only agents. It describes only case intervals even when the
server supports paired training seeds. The tools themselves are
filtered. Check whether matching help to scope and negotiated versions
makes the next choice easier.

## Protocol before implementation

Exercise three menus. Use an ordinary inspect credential with all
current contracts, an agent with inspect, edit and cancel scopes, and
an inspect connection offering only the limited operations in the
fixture with v1 intervals. Offer at least one operation per listed
group. Keep the old and proposed listings identical except for loader
help. Check every negotiated tool against the existing registry.
Require exact loaded sets, no new operations, no execution, no
unavailable edits in the new descriptions and no claim of paired
seeds on older intervals. Keep the initial inspect-only input schema
list at least 70% smaller in compact bytes than the full profile.
Test one live local inspect connection against a real research project.

Separately ask two local CPU models which specialist to load or
whether the operation is unavailable. Use identical questions in the
same order within each profile pair. Each prompt contains the loader
description, no other definitions, and eight tasks. Reuse the existing
reading study runner, local Qwen and Gemma weights, one fresh request
per menu, no prompt caching, deterministic shuffle, 160 output tokens
and a 120 second client timeout. Run one model at a time, at most
eight CPU threads, without GPU access. Stop on a failed health probe.

Grade the complete reply as eight space-separated case-sensitive
choices. Extra text, refusals and incomplete or timed out requests
score zero throughout. Report exact choices, wrong groups, false
availability, mistaken denials and invalid replies separately. Require
a strict total gain, no decline per model, no new false availability
and at most 50% more prompt tokens on complete usage records before
claiming this format passed the screen. A missing usage record leaves
that check open. Keep adverse outcomes. Correct inaccurate menu claims
independently of the screen. Never infer permissions from a model answer.

This tests short routing decisions. Repeated tasks within a request
are correlated. Neither model calls tools or sees evidence from other
requests. Full autonomous workflows, decisions about scientific merit,
unfamiliar human users and real client context costs remain separate.

Before generating prompts, give the limited menu three available
answers to avoid a panel where guessing unavailable always wins.
Keep v1 case intervals and omit saved study verification and leakage.

## Follow-up after seeing malformed Qwen lists

Keep the original analysis intact. Ask a single question per independent
request and repeat the same question on two different menus. Test the
specific capability distinctions that motivated this change. Use the
paired-seed question for current and limited inspect access, and the
save question for current inspect and editor access. Use both models,
both styles and the same engine settings. Do not use grammar constraints
or repair replies. For each task count a distinction only if both
positive and negative choices are correct. Count individual answers
and new false availability too. This small diagnostic was added after
viewing responses and has no adoption threshold.

## Second iteration after both models missed read-only access

The operation list exposed the menu accurately but cost 71% more
tokens in the single-question follow-up. Both models still tried
to save in an inspect-only session. Try shorter examples selected
from the offered operations and state the access restriction directly.
Use the same single tasks and add cancellation (inspect and editor)
and saved study verification (inspect and limited). These two questions
have already appeared in the batch. Treat this as a development test,
without a new claim of independent generalization. Use exactly the same
models, runner and grading. Compare the shorter menu against the full
operation list on all eight individual tasks per model. Reuse the
four earlier individual requests per model for the operation list.
Require fewer total prompt tokens, no decline by model and no new
false availability to call the comparison favorable. Do not change
authorization, contracts or profile selection.

## Live checks on the JEPA motion handoff

On 29 December 2026 we cloned the [motion project](https://github.com/MrScripty/Tuldok/pull/446)
and rebuilt both steps on CPU with PostgreSQL 16. Both tables matched
the retained exports byte for byte. A fresh inspect agent connected to
a local server through the stdio bridge. It read the research summary,
passed its verification selection to the saved study check and requested
a short receipt. The second project was the minimal test fixture with no
saved study. All sessions agreed on the records. Both runs were correctly
reported as different producers despite matching bytes. Run IDs and plan
remained unchanged.

| Startup at a859512f | Initial listing | Through study check | Requests | No study |
| --- | ---: | ---: | ---: | ---: |
| Research, load evidence on demand | 21,215 | 78,347 | 6 | 22,450 |
| Preload evidence | 50,367 | 56,287 | 4 | 51,602 |
| Prototype with saved_case in research | 24,274 | 30,194 | 4 | 25,509 |

These are serialized JSON-RPC response bytes including the relist
notification where applicable. Requests count messages with IDs,
including initialization. The prototype moved only saved_case from
evidence into research in a private copy of the bridge. It reduced the
study path by 46.4% against preloading evidence, with 14.4% more
initial listing bytes than research. Opening a project without a study
also cost 3,059 extra bytes. Keep the startup groups unchanged while
measuring how often new sessions need study verification. The existing
evidence preload saves two requests when the task is known.

The menu tests and prediction files are in the [discovery experiment](../../../examples/agent-reading-study/discovery/).
All three snapshots reproduced against the corresponding registry
revisions. The live sessions used real credentials with inspection
access. The language models only read generated menus.
