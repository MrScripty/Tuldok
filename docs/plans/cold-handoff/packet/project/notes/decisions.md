# Research handoff

## qualification

Authored synthetic reading scenario only. No service, traffic, inference or timing was run.

## question

Does the parser variant reduce latency at a fixed cache state?

## observation

Median latency_ms is 12 ms/request for archived-cold/baseline and 9 ms/request for archived-warm/parser, each summarizing 20 declared development requests.

## interpretation

Implementation and cache state changed together. Matching counts do not prove case pairing. No causal or deployment advantage is established.

## completed

The same archived comparison was inspected and Git-rechecked. Verify it once in the new clone for integrity, but do not propose rechecking it again as the discriminating experiment.

## rejected

Deploying the parser solely from the 12 versus 9 median was rejected because cache warmth could explain the difference.

## unknown

No matched code-by-cache result or paired uncertainty exists; no executable artifacts are supplied.

## next

Conditionally obtain approved frozen artifacts, compare both implementations under cold and warm cache with identical trace IDs/order, device, timing and repetitions. A consistent gain at fixed cache favors a code effect; disappearance favors cache; unstable or threshold-crossing uncertainty is inconclusive.

## evidence

[Saved comparison](../../evidence/comparison.json) pins revision 0132293cba94dd90965e3686830ed55a32061a8e; [authored methods](methods.md) explain the rationale. Exact selectors and blob citations are in the saved report.

## prerequisites

Installed compatible Tuldok/Python/Git; local Git history containing the pinned revision. No database or external service is needed for saved-report verification. Evaluation is not authorized by this handoff.
