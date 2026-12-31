# B68 · Recover the plume trainer when the newest save is damaged

## Protocol before measuring

Start at 3abd0cd5 with the trusted B33 CPU plume-world trainer,
data and uninterrupted control. Use this checkout's checkpoint library.
The task begins with a stopped run and two recorded publications.
Which state still matches its receipt, how much work was lost,
and how long until a new update?

Use the same seed, one CPU (4), one math thread, a 4 GiB scope without
swap and offline CPU PyTorch, Accelerate and Tuldok. Save after 600
and again at the simulated stop at 602. Preserve both receipts outside
the payloads. Flip one byte in the largest payload of the latest save
in a disposable copy. Do not truncate it. Never load the damaged state.

Start the wall clock before launching a fresh Python reviewer.
Require discovery and full verification of both saves against the
run's recorded identities. Use Tuldok's recent checkpoint review
and the B33 controls' manifest validation. The benchmark approves
only the exact expected decision (602 damaged, 600 intact) and passes
the selected identity to a separate fresh trainer. Require that
trainer to verify the selected bytes again. Include reviewer exit,
approval and trainer launch. Measure through repeated updates 601
and 602 and the first new update 603. Continue to 1200 off the clock.
Require exact control agreement on all updates and final state.
Test refusal of missing or ambiguous evidence, no usable save and
post-review damage. Abort on any disagreement.

Run one warmup per engine then all six permutations, serially.
Report elapsed medians, paired differences and the ratio to the
faster control. Require at least 10% less median time through 603
for a win. Include the range and separate the cost of selection.
Reuse the stopped outputs with fresh copies per trial. Exclude fixture
creation, operator thinking time, staging to another store, project
lookup and GPU work. This measures a scripted recovery with local
access to a known run. It cannot establish usability or recovery
from a real machine failure.
