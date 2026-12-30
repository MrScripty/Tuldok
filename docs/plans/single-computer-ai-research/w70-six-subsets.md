# W70 · What changes if we keep six of the twelve JEPA pairs?

## Protocol before inspecting the subsets

[W56](w56-fit-omissions.md) omitted one fit pair at a time. Here we
hold the twelve-pair replication's training, calibration, test families
and checkpoints fixed. Enumerate all 924 choices of six complete seed
pairs from W19. Never split a direct and JEPA pair or select on results.
Compare with the original six pairs in W17 as a descriptive reference.
This is a retrospective diagnostic on known test panels.

For both sharp and ordinary plumes use percentage points of relative
gradient magnitude error, JEPA minus direct. The first route predicts
magnitude. The second predicts density and takes its spatial gradient.
Average both futures, then 64 families, then paired fits equally.
For every subset report the two gaps, their paired difference (second
minus first), and the count of families showing the same reversal.
Preserve the selected seeds. Require strictly negative first and
strictly positive second gaps in **every** subset on both panels
to say the ranking survives halving. Count ties as failures. Report
the range and the count at or below the corresponding W17 estimate
for each quantity. Check whether the W17 gap on each route can
fall inside the W19 subset range. No comparisons between individual
families across the two cohorts.

A stronger check asks which W19 families show the reversal under
every choice of six pairs, and which never do. Save per-family counts
for diagnosis. The 924 overlapping choices are dependent. Do not
compute confidence levels from them or claim a mechanism for the
difference between the original experiments.

Use verified W17 and W19 exports and their separate replays. Check
the paired starting state, sampling prefix, steps and complete test
panels. Build a CPU analysis in a private Git project and repeat in
fresh storage. Require new run IDs and identical analytical results.
Independently compute every subset contrast from raw predicted fields
and check the complementary halves against the twelve-pair mean within
1e-9 points. Reject invalid or incomplete pairs. Verify backup recovery
and Map navigation to both source studies. Use isolated PostgreSQL,
CUDA hidden, two CPU threads, one math thread and 4 GiB per client.
