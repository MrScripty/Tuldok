# Can a small model check a JEPA handoff?

**A working file check was insufficient.** In a live, read-only
exercise, neither of two local models returned a fully grounded
answer under any of three interfaces. In particular, all twelve
sessions missed the identity of the producer. Both available files
could match exactly even when the local runs were new.

[Task and acceptance rules](../../../docs/plans/single-computer-ai-research/a27-agent-handoff.md)
were committed before inference. The [motion study](https://github.com/MrScripty/Tuldok/pull/446)
had missed its joint calibration criterion. Later transfer results
did not settle the training mechanism. One local store had only
motion built. The other had both validations built from the same
Git checkout. The two states share data and questions.

| Interface | Checks obtained | Grounded answers | Model reads | API calls | Prompt tokens | Generated tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary files | 4/4 | 0/4 | 10 | 0 | 5,534 | 52 | 115 |
| Explicit checksum | 0/4 | 0/4 | 8 | 8 | 5,768 | 162 | 136 |
| Client carries checksum | 4/4 | 0/4 | 10 | 13 | 8,190 | 52 | 169 |

Each row totals four sessions. A check counts if evidence was
retrieved for the actual state, including a correctly reported missing
output. Reads include unsuccessful and repeated choices. Calls count
Tuldok reads inside the client. File reads used a prepared Python
hash comparison. Wall time includes inference, evidence reads and
client startup, excludes model loading and varied with machine load.
All 40 requests returned usage records with zero cached tokens.

* Qwen prefixed the checksum with 128, a number from the author's
  account, and lost the trailing digits twice. Both checks were
  refused. Gemma finished without requesting either explicit check.
  Both claimed matches even in the partial store.
* Carrying the exact selection in the client removed both copying
  failures. But Qwen then incorrectly credited the calibration as
  passed in the partial store. Three responses mistook a new run
  for the original. The binding test failed its no-new-false-claim
  rule despite 68% fewer generated tokens. Total tokens rose.
* With ordinary files both models requested hashes and run identities
  but always answered unknown about producers. Qwen still treated
  the incomplete panel as a match. No advantage over files was shown.

For a research client, keep file coverage and run identity available
as typed facts beside the author's interpretation. Never infer a file
match from a missing or rejected check. Test that approach on new
tasks before adopting it. These short sessions used constrained
answers and prepared read operations. They do not measure open-ended
tool discovery, scientific reasoning in general or human usability.

## Regrade without model weights or a database

From the repository root with the repository on PYTHONPATH, run

```sh
directory=examples/agent-reading-study/handoff
python "$directory/grade.py" "$directory/sessions.jsonl"
python -m unittest discover -s "$directory"
```

The tests reconstruct each prompt, verify its hash, rescore all
[sessions](sessions.jsonl) against [the published scores](scores.json)
and exercise unsupported guesses, a stale selection, a timeout and
an incomplete panel. No credentials or project directories enter the
model prompt. The client in live.py is specific to these trusted W41
copies. The files control assumes a stationary, flat export.
