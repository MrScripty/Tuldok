# Optional sampling context: six-agent diagnostic

**Draft findings for independent review, 19 December 2026.** Optional
`case-context` did not improve the observed pass rate in this bounded
synthetic task. It added evidence requests and response bytes. This is not
a model-training, scientific-performance or research-productivity benchmark.

## Frozen comparison

Six fresh native GPT-6.1 Sol High agents without inherited conversation
answered the same question: do saved classifier aggregates justify replacing
a baseline for new people? Three sequential matched blocks alternated route
order. Both routes could request an index and the same 11 exact source files;
the context route could additionally request a Git-pinned `case-context`
response. Both used the same response-file relay from the first request,
with limits of 250 answer words, 300 seconds and 20 requests including refusals.
All attempts are retained; none was restarted.

The [owner runner](../OWNER-RUNNER.md) was published in
[draft #167](https://github.com/MrScripty/Tuldok/pull/167), commit
`7a4440eb632860070e673663c6c0f5bff1ee6eeb`. The frozen source fixture is
[draft #166](https://github.com/MrScripty/Tuldok/pull/166), tree
`4c6ea3b9eb0b577ca20f862bb1df824bb4280809`; the context implementation is
[draft #163](https://github.com/MrScripty/Tuldok/pull/163), tree
`960d6c5d1222b82eec06fe2edc40f133f524e224`. Product, fixture, task, protocol,
private rubric, runner, relay and response hashes were fixed before launch.
The owner rechecked every frozen file hash without finding a mismatch.

The runner preflighted six actual offline CLI invocations and served their
exact cached stdout during sessions. Thus this compares evidence discovery
and interpretation, not CLI execution speed. It used no model training,
inference, generated data or external research services. All classifications,
people, accuracy and timing values in the fixture are invented declarations.

## All attempts and locked scores

Two independent fresh graders received anonymous first answers, the task
and the frozen rubric, without route or request data. Their locked scores
agreed. The predeclared primary pass required at least three of four
context-discovery criteria, all four interpretation criteria, and compliance
with the operational limits. It did **not** require a perfect eight-point
score. The score columns below are owner-reported locked grading aggregates;
raw answers and private grader materials are not published with this report.

| Block | Route | Discovery / 4 | Interpretation / 4 | Primary pass | Requests | Context calls | Delivered bytes | Observed seconds |
|---|---|---:|---:|---|---:|---:|---:|---:|
| 1 | Optional context | 2 | 4 | No | 14 | 2 | 11,925 | 75.56 |
| 1 | Ordinary files | 2 | 4 | No | 12 | 0 | 7,979 | 81.17 |
| 2 | Ordinary files | 3 | 4 | Yes | 12 | 0 | 7,979 | 82.05 |
| 2 | Optional context | 3 | 4 | Yes | 13 | 1 | 9,951 | 84.98 |
| 3 | Optional context | 3 | 4 | Yes | 14 | 2 | 11,925 | 81.77 |
| 3 | Ordinary files | 3 | 4 | Yes | 12 | 0 | 7,979 | 74.98 |

Both routes passed **2/3** attempts. All six submitted within the limits,
with zero refused or over-cap requests, and no observed prohibited access or
fabrication. Scope was instructed, not technically enforced. Answer lengths
were 234/238/229 words for context and 226/228/239 for ordinary files in
block order.

Every participant requested the index and all 11 shared files. Optional
context added two, one and two requests respectively rather than replacing
source reads. Median requests were **14 versus 12**; delivered UTF-8 response
bodies were **11,925 versus 7,979 bytes**, a **49.45%** increase. No complete
response body repeated within an attempt, so exact-body-deduplicated bytes
were the same; semantic overlap with the source files remained. These are
not model tokens or total context consumption.

Median elapsed observations were **81.77 versus 81.17 seconds**, with ranges
75.56–84.98 and 74.98–82.05 respectively. They include operator relay and
acknowledgment overhead, not active agent time, product runtime or a speed
comparison. No estimated delays were subtracted.

## Interpretation and next decision

All six correctly identified clustered observations and reuse: 600 images
were not 600 independent people, and the named holdout had influenced
selection. All recognized the absent new-person score and proposed a
comparison rather than endorsing replacement from the aggregates. One
answer per route omitted explicitly distinct reserved people; none supplied
the exact methods-note citation required by the discovery rubric.

The optional lookup provided provenance and authored declarations but did
not establish a decision-quality advantage here. The next useful slice is
to attach a concise, verifiable citation to the finding the agent is already
producing, rather than require another lookup. Any effect of that change
needs a separately frozen task; this scenario must not be repeatedly tuned
and relabeled confirmatory. Later CLI/Markdown citation changes were not
used in this cohort.

This is one synthetic scenario with three attempts per route, not a powered
or generalizable benchmark. There was no standalone development arm, human
researcher assessment, training, actual held-out evaluation or proof of
scientific benefit. Neither the tied pass rate nor near-equal elapsed
observations establishes equivalence. Preserve the null result and the
extra evidence cost alongside the usable offline capability.

## Recheck boundary

Request counts, terminal states, word counts, elapsed observations and bytes
were independently recomputed from the retained private allocation, event
and result records. Sum UTF-8 lengths of delivered request-response bodies
(including any refusals), excluding task text, transport wrappers, relay
rereads and acknowledgments. Exact-body uniqueness is by complete-response
SHA-256, not by overlapping meaning. Join the original allocation to obtain
block and route, and use all attempts for medians. Grades require the
separately locked grader output; the public source and aggregate table alone
cannot reproduce the agents or independently establish their scores.
