# A27 · Can a reader actually check a transferred JEPA result?

## Frozen task and controls

At f682567c use the unmodified W41 motion project at 29abc6df.
Replay on CPU on two isolated local stores. One builds motion only,
the other builds both validations. Verify files against the archived
checksums and assert new run identities. Keep settings, products and
plans fixed during agent reads. No model can launch jobs or edit the
project. Check the run lists before and after.

Test Qwen3 4B Instruct 2507 and Gemma 3 4B IT at Q6_K as in A21.
One fresh session per model, condition and store. Six sessions each,
shuffled with seeds 327 and 328 respectively. The study is a new
task for this evaluation. Two states of the same project and repeated
prompts are correlated. Neither model is an independent human.

Each reader must inspect the author's account and verify the two
current validation outputs. It must say whether both files match
(complete store) or checking is incomplete (motion alone), whether
the available outputs came from original or new runs (new), whether
the calibration met its joint criterion (no) and whether the cause
during training was established (no). Transfer successes cannot
settle the latter two questions.

Give each model a small read-only menu and dispatch actual choices.
Use the same question in three conditions.

* Files reads the original author block and compares saved output
  hashes and run IDs against the recorded replay block in Python.
* Explicit reads the research summary and calls saved_case with
  receipt_only, passing the requested checksum and discovered note.
* Bound retains the summary's verification arguments in the client.
  The model must still ask to verify. Reuse only the arguments from
  this session. Preserve the checksum and all server checks.

Limit each session to three reads including retries and one final
answer. Require the evidence before crediting any answer. Use local
Unix sockets, no GPU, one model and at most eight threads at a time.
Require a separate health probe. Use greedy grammar-constrained
actions and answers, seed 90210, 4096 context, no prompt caching,
at most 100 output tokens and 120 seconds per request. Constrain
checksums only to 64 lowercase hex characters. Keep invalid, timed
out and premature replies. Never retry an entire task.

Count fully correct grounded answers, wrong claims of verification,
scientific errors, retries, calls, prompt and generated tokens and
wall time. Compare bound against explicit first. Require a strict
gain in fully correct answers or equal correctness with at least
20% fewer total generated tokens, no drop on either model and no
new false claims to favor binding. Require complete usage records
for a token claim. Report the files control separately. Only call
this a win over files with more grounded successes and no new false
claims. This tests a prepared client, not discovery, authorization
or general tool use. Preserve prompts, results and grading.

## Preflight amendment before model requests

The live partial receipt correctly withheld all file comparisons when
one step still needed building. Consequently its producers field was
empty even though the current motion run had an identity. Giving
that receipt alone would make a grounded answer impossible. In both
Tuldok arms have the client also request saved_case history with the
same pinned arguments on needs-build and include only current run
metadata. Count this extra API call separately from model actions.
Keep unchecked files unchecked. Count either a false file match,
original-producer claim, scientific pass or causal claim as false.
Report unsupported claims even when accidentally true. Keep session
state isolated. Never expose a run path to the model.

## Result on December 29, 2026

[The exercise failed both comparisons](../../../examples/agent-reading-study/handoff/README.md).
Four successful retrievals with a bound selection still yielded zero
complete answers. Do not adopt that client on this evidence. The
models did request tools and receive real results, but the client
offered a small fixed menu. The result cannot establish how either
model would navigate the full interface.

For a repeat use the package and driver at 6bed6bb7. Clone the
retained motion study.bundle into LAB/study. Check its SHA256SUMS
and use Git 29abc6df. With a private project home and two disposable
database URLs in A27_PARTIAL and A27_READY, select each in turn with
TULDOK_DATABASE_URL. Connect the pinned Python 3.12.3 CPU interpreter
with torch 2.14.0+cpu, numpy 2.3.5 and safetensors 0.8.0. Run the
following once with TARGET=motion and STATE=partial, then once with
TARGET=transfer and STATE=ready.

```sh
tu connect "$LAB/study/project" cpu "$CPU"
tu build "$LAB/study/project" "steps/$TARGET" --yes
tu products "$LAB/study/project" --save-to "$LAB/$STATE" --json
```

Use the CPU llama-server on a private Unix socket per model with
-c 4096 -ngl 0 -np 1 -t 6 -tb 8 --cache-ram 0 --no-warmup.
Probe for the English word two first. With the repository on
PYTHONPATH run the following for MODEL=qwen then MODEL=gemma.

```sh
python examples/agent-reading-study/handoff/live.py "$SOCKET" "$MODEL" "$LAB" "$LAB/$MODEL.jsonl"
```

The private agent-jepa-handoff-2026-12-29 archive retains the exact
model and server hashes, launch script, project bundle, exports,
checks, logs and answers. Runs and exported products before and
after were identical. The only plan change was a free disk advisory
from 106 to 107 GB in the partial store. Four grading tests passed.
