# Cold handoff: a small continuity demonstration, not a format win

## Question and limits

On 19 December 2026, two fresh GPT-6.1 Sol High agents continued the same
small, authored service-latency investigation. One received a short Markdown
handoff, the other an equal-fact JSON rendering. Both routes used Tuldok's
Git-pinned saved-report check; there was **no standalone-development arm**.
The JSON rendering was an experiment input, not a new project format.

The scenario declared 12 versus 9 ms/request while changing both implementation
and cache state. These values are synthetic: no service, model training,
inference, simulation or performance experiment was run. The task was to
check recorded evidence and propose a useful continuation, not to establish a
latency improvement.

## Procedure

Before either agent started, the task, ten identical handoff field values,
shared evidence, runtime, allocation, request transport and assessment were
frozen. The two agents had separate clean recipient clones, no original
conversation or product store, equivalent access and limits of 20 requests,
300 seconds and 250 answer words. Markdown ran first, JSON second. Each could
request an actual offline CLI report check against its own clone.

Two independent assessors graded the first submitted answers without route or
usage information. The run owner checked execution records and operational
limits separately. Access containment was instruction-based; absence of an
observed prohibited access is not proof of sandbox isolation.

## Recorded outcomes

| Outcome | Markdown | JSON |
| --- | ---: | ---: |
| Continuation score, each independent assessor | 4/4 | 4/4 |
| Requests, including repeated index and live check | 6 | 6 |
| Delivered UTF-8 response-body bytes | 11,546 | 11,560 |
| Observer elapsed seconds | 55.26 | 55.38 |
| Submitted answer words | 207 | 213 |
| Refused or over-limit requests | 0 | 0 |
| Successful actual recipient report checks | 1 | 1 |

The score row records the owner’s locked grader results; the public aggregate
alone cannot reproduce those grades. The byte counts are not tokens. Elapsed
time includes operator/relay waiting
and is not agent-active time or CLI performance. Both attempts are retained;
there were no replacement attempts. Each check exited successfully, returned
the same saved report and recorded unchanged inputs. A subsequent record audit
also matched all frozen recipient files and runtime files and found both
recipient Git worktrees clean.

Both answers preserved the distinction between a Git consistency check and
empirical validation, rejected deployment from the confounded comparison,
recognized the completed work, and proposed a conditional matched
implementation-by-cache comparison. That proposed comparison was not run.

## What this supports

Two fresh agents could continue this tiny synthetic investigation through the
existing offline evidence path. Both formats met the same frozen criteria;
this pair provides **no evidence of a representation advantage**. Its size and
sequential order cannot establish equivalence or a productivity effect. It
says nothing about researcher preference, real model development, scientific
validity, larger projects or the broader competitive milestone.

The practical choice is to retain concise ordinary Markdown with a verifiable
report link, rather than introduce a handoff schema on this evidence alone.

## Tested history and public example

The attempts used the frozen local two-commit fixture history and an archived,
independently reviewed source-tree equivalent of the offline-check draft.
The [portable example](../README.md), published in
[draft #171](https://github.com/MrScripty/Tuldok/pull/171), was rebuilt against a
reachable published evidence commit. Independent clone and tamper checks
qualified that example mechanically. These were not participant attempts
on its public commit.
The original attempt records remain unchanged. This report publishes only
aggregate observations, not private answers, controls or the hidden rubric.
