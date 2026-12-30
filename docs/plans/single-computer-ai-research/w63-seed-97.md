# W63 · Does seed 97 follow the starting weights or the training windows?

## Decision before training

In the [training-scene exchange](https://github.com/MrScripty/Tuldok/pull/551)
one of the six paired seeds, 97, consistently favored the full JEPA
teacher on sharp density. Diagnose this selected example in the
[original six-pair project](w60-teacher-neighborhood.md). Keep its
96 training families, 32 calibration families, 64 test families,
optimizer, learning rate and 687 updates. Cross all six starting
weight seeds with all six original sampling streams (generator seed
one greater than the stream label). Fit both full and center-only
teachers in each cell. Keep order fixed within a stream. A stream
changes which windows occur, their frequency and their order.

Define G as full minus center relative density field error, in
percentage points on sharp plumes. Positive favors center. Average
the two futures within each family, then average across families.
For each other seed k compare four cells. The original difference
is G(k,k) − G(97,97). Change initialization alone to get G(k,97)
or sampling alone to get G(97,k). Report each change from G(97,97),
their interaction and the mean of each change over the five k.

Call a single switch sufficient to recover most of the difference
only when the mean original difference is positive, the switch
recovers strictly more than half of that mean and the change is
positive for all five alternatives. Require the first two conditions
again after dropping each k. Both or neither may qualify. Also show
the entire grid and the matched averages across all six settings of
the other factor. Report ordinary density and learned edge magnitude
as secondary checks. No additional test families, independent
replicates or statistical significance claims. This cannot establish
the cause of the entire six-versus-twelve comparison.

Use a separate two-by-two quick rehearsal first. Then run on CPU with
CUDA hidden, at most four jobs, one math thread each and a shared
5 GiB ceiling with swap off. Require historical diagonal agreement,
identical initialization hashes down each fixed-initialization group
and window hashes across each fixed stream, and exact replay from
a clean bundle and fresh storage. Independently recalculate scores
from the saved predictions and refit readouts by augmented least
squares within 1e-8. Retain the Git projects, outputs, study links,
replay instructions and verified backups. Check that a repeat plan
schedules nothing.
