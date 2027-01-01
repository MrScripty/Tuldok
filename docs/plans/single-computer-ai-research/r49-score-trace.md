# R49 · Did the scored model follow the uninterrupted training trajectory?

## Before implementation

At 50f79054 a researcher with the ID of a validation run must open
its input history, identify the subject recipe, copy the training
run ID and then request the [restart comparison](r48-restart-traces.md).
A newer fit can occupy that recipe. Picking the newer model answers
a different question.

Accept the score ID in the same Python and CLI operation. Use only the
recipe link from the historical benchmark subject. Validate its recorded
definition and inputs, resolve a full run ID and check that the producer
matches. Keep the existing committed fit, confirmed chain, complete
trace, file identity and field checks. Report the score, subject and
fit together. Reject constant baselines and malformed or inconsistent
links. Keep recipe results unchanged. Check a superseded fit and a
superseded update in a three-attempt history. Record scope explicitly.
This check cannot prove which bytes a trainer or evaluator consumed.

Recover the four [R48](r48-restart-traces.md) projects to private
storage. Start at their validation IDs. Compare full reports with
the prior two-call route and check CLI parity. Independently reconstruct
the observations from raw logs and reject a false match after changing
one resumed row in disposable storage. Require unchanged run lists
and exact agreement, including the repeated plume steps.

Use Python 3.12, PostgreSQL 16, CUDA hidden, a single client CPU,
one math thread and a 4 GiB client limit without swap. Compare warm
Python time from the score ID, control log and final step to the verdict.
Time the earlier public Python route including the lookup. Also give a
direct Python reader the same score ID and an open database connection.
Let it trust the recorded links and known traces. Compare updates, count
discarded observations and compute SHA-256 digests on each path. Require
all answers to match. Use one warmup followed by all six method orders
twice on each project. Keep all readings. Target one fewer public call
and 10% lower median elapsed time per project against the two-call route.
Separately compare with the faster alternative. Report slowdowns over
10% and keep human task time and release acceptance open.
