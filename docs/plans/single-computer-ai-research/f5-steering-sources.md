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

## Results on December 30

See the [study and commands](../../../examples/model-families/sources/)
and [full cost differences by cell](f5-results.json). The axes are
`init` (weights), `starts` (training starts) and `seed` (action
sampling), each ordered 101, 106, 111, 116. Protocol `f576a306`
preceded training. Tuldok `bb875a8c` built the retained project at
`afb5edc3` on branch `study/steering-sources`.

No individual source met the dominance rule. Combined interactions
met it for both outcomes. Their share ranged from 68.6% to 90.1%
across the twelve omissions for late cost and from 64.1% to 88.5%
for total cost. The observed full-grid shares were 85.5% and 81.8%.

**Post hoc check.** A large share can arise from the number of
interaction terms alone. For either nonconstant outcome, uniform
permutation of the fixed gaps gives expected share 54/63. As a
check, for each outcome start a fresh NumPy default generator with
seed 52817. Use `permuted` on 10,000 copies of the 64 gaps in row
order along axis 1. Subtract the sum of the three marginal mean
variances divided by the total variance from one. The central 95%
of these shuffled shares spanned 71.4–95.5% for late cost and
72.0–95.4% for total cost. Neither observation is unusual against
that reference. These are descriptive rearrangements of shared
cells. They do not give uncertainty across new training seeds.
The predeclared rule alone is insufficient to infer a mechanism.

### Verification

* Both builds passed 256 runs with three CPU jobs at a time per
  build. The second used a bundle clone and separate storage and
  database. Both later plans requested zero builds. The 128 sets
  of model tensors, all update traces and episode arrays and
  131,072 measurements matched exactly. Both verified backups
  contained 128 published step-180 output checkpoints.
* All eight same-level fits matched the earlier tensor fingerprints,
  traces and decisions. All 128 generator traces matched their
  corresponding earlier action streams. On the clock fit with
  settings 101, 106, 111 the trainer restored step 180 and matched
  steps 181–360 and final weights. Changing the training-start seed
  invalidated the checkpoint. This was a trainer-level restore.
* Ten steering and model-family tests passed. An independent
  conditional-sum calculation agreed with the component shares
  within 1e-10 on both exports, both outcomes and every omission.
* The retained Map links this revision to its immediate Git parent.
  In an isolated copy of the installed workspace all 128 evaluations
  opened their fits and recipes at widths 390 and 1440. Reload and
  sign-out passed. The run graph exporter was `536a4477`. All 328
  earlier entries survived publication unchanged.
