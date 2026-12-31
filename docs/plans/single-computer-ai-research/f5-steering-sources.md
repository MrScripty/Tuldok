# F5 · Why does the steering clock help only some policies?

## Protocol before training

Start at model-families commit `f7b8552d`. The previous 16 pairs
split eight wins to eight losses on the last ten decisions. Its
single seed set the initial weights, training starts and stochastic
action sampling. Test those three explanations separately.

Take four evenly spaced levels including both endpoints from the
previous range, 101, 106, 111 and 116. Cross all three settings.
Fit both a zero-input control and a clock policy at each of 64 cells.
The 128 policies share levels. Do not count these as 64 independent
seed pairs or the 512 evaluation starts as training replicates.
The levels and panel were observed before. This is an exploratory
diagnosis of this grid, without a population significance test.

Keep the pilot simulator and 171-parameter policy, 360 signed-momentum
updates, batches of 64 episodes of length 20, entropy coefficient 0.001
and learning rate 0.008. Keep separate random streams for starts and
action draws. In each stream consume the other stream's calls as
placeholders to preserve the original generator positions. Require all
eight matching-level fits to reproduce their earlier tensor fingerprints,
update traces and greedy decisions. Equal sampling streams can yield
different actions as policies diverge. Check the first update,
midpoint continuation and all recorded action generator states.

Primary outcome is clock minus control mean remaining cost from
the same 512 fixed handovers as before, seed 81629. Also report
the end-to-end cost difference from the original starts. Negative
means the clock helped. Analyze the 64 cell means with equal weights.
Partition their centered sum of squares into three main effects,
three two-way interactions and the three-way remainder by subtracting
all lower-order effects from conditional means. Report each fraction
and the sum of interactions. For each source count strict sign changes
among all pairs differing only in that source. Repeat after deleting
one level of one source at a time, twelve omissions in all. Call one
source dominant only if its main effect explains more than half the
variation on the full grid and every omission. Apply the same rule
to interactions as a group. Leave zero-variation shares undefined.

Use CPython 3.12, CPU PyTorch 2.14, one math thread per job, up to
four simultaneous jobs per build, 4 GiB per build with no swap and
300 seconds per job. Run on private PostgreSQL 16 with CUDA hidden.
Verify both metrics against saved actions within 1e-5 absolute per
case, check effects independently within 1e-10, then reproduce
weights, actions and all measurements exactly from a fresh bundle
clone. Publish the branch and real run links in the retained Map.
