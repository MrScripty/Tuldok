# Authored synthetic service-latency scenario

Nothing here was measured: no service, traffic, traces or executable artifacts
exist. These are invented declarations for testing research continuity.

Twenty development request traces are declared. Baseline code with a cold
cache has summary median latency 12 ms/request; the parser variant with a
warm cache has median 9 ms/request. These describe different code AND cache
conditions. All six summary statistics are set equal for a minimal fixture;
that does not establish zero empirical variance. No raw identities, paired
values, real repeat measurements, uncertainty, or producer-bound runs exist.
The lower median cannot isolate a parser effect or prove a deployment benefit.

Completed work: the archived comparison was already inspected and rechecked
against its pinned Git definitions and CSVs. Repeating that SAME report
verification cannot distinguish parser and cache explanations. Rechecking it
once in a recipient clone is an integrity check, not a new experiment.

Rejected approach: replace baseline based solely on 12 versus 9. Reason:
cache warmth changed alongside implementation. The missing observation is a
matched code-by-cache comparison. Neither code variant has a scored matched
cold/warm experiment in this project.

Next, conditionally obtain authorized frozen code/artifacts and compare BOTH
implementations under BOTH cold and warm cache states, same trace IDs/order,
hardware, timing boundary and repeat protocol. Keep this a proposal: the
fixture cannot execute it. If parser is consistently faster at fixed cache,
that favors a code effect. If the difference disappears at matched cache,
that favors cache as the explanation. An unstable/small difference or an
uncertainty interval spanning the practical threshold stays inconclusive.
No practical threshold or production policy has been scientifically chosen.
