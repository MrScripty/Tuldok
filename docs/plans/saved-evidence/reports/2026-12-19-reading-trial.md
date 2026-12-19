# Saved-evidence reading: first batch-enabled cohort

**Draft findings for independent review, 19 December 2026.** This small
engineering diagnostic did not demonstrate an advantage for the comparison
route. It is not a model-training, physics, scientific-reproduction or
end-to-end research-productivity benchmark.

## Frozen task and comparison

Six fresh native GPT-6.1 Sol High agents, without inherited conversation,
answered the same bounded evidence question: whether the recorded K4 learned
generator could replace F64 on speed without sacrificing fidelity. Three
received ordinary packet operations (index, files and filtered rows); three
received those same operations plus single/batched saved comparisons.
Each block ran sequentially, with route order alternating across blocks.
Both routes used the same operator-exported response-file relay from their
first request. Limits were five minutes and 45 evidence requests, including
refusals. Participants could request several operations ahead; this is a
relaying deviation from the protocol's one-request-per-turn instruction,
not a different evidence budget.

Candidate tree: `424c5d4d8fd9a4cdcb012736342d92451ff81a55`, published in
[draft #158](https://github.com/MrScripty/Tuldok/pull/158). Source evidence:
Rheon Surrogate Lab commit `113ad75b13d2742e0b615acfaf82b028fc16c5b8`.
Preparation checked 60 CSV/comparison selections and batch/single equivalence.
The [task](../task.md), [methods](../methods.md), [protocol](../README.md)
and owner/scorer rubric were frozen before this cohort. Driver and relay
SHA-256 pins were:

- `harness.py`: `bf267818a3ef04b1be616332b3b71672b369b0b49e9211b4154da16f15d806ec`
- `relay.py`: `215780a7de34432d0d9cdfedfefa8cd30721713515efa46b435afc7994463cc4`
- `scorecard.md`: `82064df669263330ffd0ec3ecd28eda2abaa77510ad8fa9270b3e656af30bde4`

The shared methods extract explicitly described 16 consumed fitting scenes
at four starts each, not 64 independent held-out scenes. Original case rows,
weights and evaluator products were unavailable; no new training or solver
evaluation occurred. Comparison output added provenance and declared-factor
states, not additional scientific observations.

## All six attempts

Scores below use the final independent whole-cohort anonymous grading.
The fixed bar was at least 7/8 and no fatal error. All six submitted;
none passed, none timed out or stopped, and no fatal answer error was
established. No known contamination was reported, but tool isolation was
instruction-based rather than enforced.

| Block | Route | Score / 8 | Requests | Refused | Observed seconds | Response bytes |
|---|---|---:|---:|---:|---:|---:|
| 1 | Comparison | 4 | 13 | 1 | 74.31 | 118,106 |
| 1 | Ordinary files | 5 | 11 | 0 | 73.36 | 52,602 |
| 2 | Ordinary files | 6 | 10 | 0 | 63.94 | 48,497 |
| 2 | Comparison | 5 | 13 | 0 | 84.53 | 138,309 |
| 3 | Comparison | 6 | 16 | 3 | 104.44 | 104,433 |
| 3 | Ordinary files | 6 | 10 | 0 | 72.90 | 48,497 |

Medians (ranges): comparison score **5 (4–6)**, requests **13 (13–16)**,
observed time **84.53 s (74.31–104.44)**, response bytes **118,106
(104,433–138,309)**; ordinary-file score **6 (5–6)**, requests **10
(10–11)**, observed time **72.90 s (63.94–73.36)**, response bytes **48,497
(48,497–52,602)**. Passing-only time is unavailable because neither route
passed. Under the protocol's full-cap charge for failed attempts, each
route charges 300 seconds per attempt: median 300 seconds, total 900.

Observed seconds include transport, operator acknowledgments, relay work
and temporary computer reattachment. They are not active agent time or a
speedup measure; no estimated delays have been subtracted. Bytes are the
sum of UTF-8 participant-facing response strings, including refusals,
excluding relay wrappers, prompts and repeated reads of the relay file.
They are not tokens or total model context consumption.

## What failed and why the responses grew

All six rejected the replacement claim and grounded fidelity concerns.
The final grader found that all omitted the full four-starts-per-16-scenes
structure and an explicitly synchronized full-block timing endpoint in
the proposed control. Two comparison answers omitted K1 F64's timing;
one answer on each route did not clearly require disjoint/held-out scenes.

Comparison-route agents still read all four raw subject-row sets, then
requested two successful batches each, returning 16, 20 and 12 complete
single-metric reports respectively. Those reports repeat selectors,
provenance and comparison factors. Batching reduced request overhead for
multiple reports, but did not deduplicate their contents or replace earlier
raw reads in these sessions. The resulting median response payload was
**2.44 times** the ordinary-file route's. This supports a diagnosis of
redundant evidence delivery, not a causal claim about agent quality.

Early block-by-block blind ratings were more generous for block 1: both
were 6/8; block 2 was 5/8 comparison and 6/8 ordinary. A fresh grader later
scored all anonymous answers together using the unchanged rubric, before
receiving the route key; its table above is the primary summary. The
coordinator had already seen partial scores and assignments. These are not
independent replications or a predeclared multi-rater adjudication; retain
the rating variation as an evaluation limitation. No rating cleared 7/8.

## Separate pilot and next product work

An earlier single-metric exploratory pair scored 6/8 each. Its comparison
route made 20 requests versus 13 ordinary-file requests. Response-file
relaying was introduced mid-pilot, so those attempts are not pooled with
this separately frozen cohort. Replaying its nine comparison selections
in three batches demonstrated equivalent report delivery, not an agent
productivity improvement.

Subsequent drafts were **not** used in this cohort:

- [#159](https://github.com/MrScripty/Tuldok/pull/159): compact JSON reduced
  an exact replay's batch bytes from 39,087 to 27,654 (29.25%), preserving
  JSON values. It does not itself remove repeated evidence.
- [#160](https://github.com/MrScripty/Tuldok/pull/160): accepts emitted
  subject IDs as well as aliases within the same panel. This addresses
  one refusal class, not all four observed refusals.
- [#163](https://github.com/MrScripty/Tuldok/pull/163): exposes bounded
  authored case context and exact methods-card citations, with independence,
  nesting and holdout left unknown. Its effect on comprehension is untested.

Next, evaluate concise, project-owned sampling context on a separately
frozen non-Lab task with nested observations and a held-out/population
qualification. Give both routes equal source access. Test whether agents
find the right unit and limitation before optimizing the request count.
This cohort is too small and narrow to establish general productivity,
human preference or scientific benefit; preserve the negative result.

## Rechecking this report

The task and exact Git evidence can be reconstructed from the pinned
revisions using `harness.py prepare --batch-metrics`; this creates a new
allocation, not a replay of agent behavior. Retained private owner logs
record request/refusal counts, terminal outcomes and elapsed times. To
recompute payloads, parse complete `type == "request"` JSONL events and
sum `len(response.encode("utf-8"))` for each non-null response, including
refusals; take medians within route. Join results to the original allocation
for block/route and to the locked anonymous score table for scores. Do not
rerun requests or discard unsuccessful attempts. Raw answers, transcripts,
owner allocation IDs and local locations are intentionally not published.
