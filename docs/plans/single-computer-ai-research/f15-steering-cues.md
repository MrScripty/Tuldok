# F15 · Does the steering veto use position or velocity?

## Before evaluation

The [schedule study](https://github.com/MrScripty/Tuldok/pull/695)
found that two starts with identical commands can need different
skip times. Test the information supplied to the decision itself.
Recover both F14 projects at a344a8ef. Reuse the 32 pairs of fits.
Draw 512 new starts with seed 717198 and pair each with its reflection.

Within each fit group the unmodified ten-step paths by their exact
signed command sequence, including starts without a veto. Use the
first orientation for matching. For each recipient, try every donor
in its group including itself. Give the late veto network one of
four observations at each step before the first veto.

| Condition | Position | Velocity |
| --- | --- | --- |
| intact | recipient | recipient |
| position | donor | recipient |
| velocity | recipient | donor |
| joint | donor | donor |

Use the same donor throughout. All physical states, proposed thrusts
and costs belong to the recipient. Only the late veto sees the changed
observation. Suppress the first nonzero thrust it vetoes and return to
normal zero-clock control on the next step. A path without a veto saves
zero. Average original cost minus new cost over donors for each start,
then all 512 starts, then equally over training seeds. No donor or
reflection counts as another fit.

The primary comparison on countdown fits is loss from replacing position
minus loss from replacing velocity, equal to velocity saving minus
position saving. Favor a cue only if its own mean loss is positive,
its excess loss has the same sign as the majority of non-tied seeds
and every mean dropping one seed keeps that sign. Otherwise leave
the ordering open. Report both individual losses, joint loss, first
veto changes and unchanged choices. Decompose each loss into newly
triggered, removed and retimed vetoes. Count exact ties. Show constant
training separately. No population significance claim.

Full observation exchange must reproduce the donor time, including
no veto. It preserves group trigger counts in expectation. Single
cue exchanges can change the count. They can also produce states
outside the training distribution. Conclusions are conditional on
the available variation in these groups and on this intervention.
A larger loss cannot establish that one input is intrinsically more
important or that the other input can safely be removed.

## Verification

Two independent CPU restores, two workers each using one math thread,
4 GiB and no swap per build. Require 64 reused fits, 64 evaluations
and no training per restore. Reconstruct commands, donor groups and
trigger times from saved weights exactly. Check every physical cost
difference within 1e-5 and saved measurements, matched-seed comparisons,
loss decompositions and average trigger conservation within 1e-12.
Test singletons, never-triggered starts, command sign, changed timing
and both changes in coverage. Require equivalent numerical outputs
under different producer IDs, verified backups and a navigable Map
with the new Git parent and all score-to-fit links.

## Additional diagnostic before reading outcomes

Mixed observations might have prompted a different thrust proposal
had the actor seen them too. Check both hybrid observations at every
step, including coasts, with the zero-clock actor. Partition the
primary contrast by whether **both** hybrid paths preserve all ten
commands. Keep the original donor weights and all starts in the
denominator. Report their respective contributions, opportunity and
changed-decision mass. This is a sensitivity check added after the
first build. It does not change the primary criteria. Agreement with
the same actions cannot establish physically plausible observations.

## Findings on 1 January 2027

**Position** met the primary criterion on the countdown fits. Read
the [worked example](../../../examples/model-families/cues/README.md)
alongside the [measurements](f15-results.json). The seed order is
201 through 232. Positive losses mean the controller saved less cost
after the exchange.

| Countdown comparison | Mean loss | Positive / negative / tied | Range dropping one seed |
| --- | ---: | ---: | ---: |
| Replace position | +0.000644931 | 25 / 1 / 6 | +0.000565903 to +0.000665760 |
| Replace velocity | +0.000083717 | 22 / 4 / 6 | +0.000074417 to +0.000096817 |
| Replace both | +0.000523224 | 21 / 0 / 11 | +0.000444527 to +0.000540102 |
| Excess loss from position | +0.000561214 | 23 / 3 / 6 | +0.000486902 to +0.000584460 |

The position and velocity exchanges had identical aggregate timing
histograms. Reversing recipient and donor reproduces the same hybrid
input and timing for the opposite exchange. The supplemental check
verified that symmetry for every countdown pairing. Retiming accounted
for about 78% of the loss after exchanging position. Different
zero-clock proposals under the mixed states accounted for about 62%
of the excess loss. Even the unchanged-proposal contribution was
positive on 20 seeds and negative on one. These are diagnostic
partitions of the same evidence.

## Verification

At Tuldok cbaf5222 the two restored copies produced identical study
revision 26d73476. Protocol 32be66aa preceded evaluator 1a563801.
The extra diagnostic c3c715ec followed the first build. Both copies
used PostgreSQL 16, Python 3.12, CPU PyTorch 2.14.0, NumPy 2.3.5 and
SafeTensors 0.8.0. Each ran 64 evaluations with all 64 fits reused,
ended with zero pending builds and verified a 704-product backup.
Each independently checked 7,864,320 physical commands and 131,072
scores. The 353,196 countdown and 369,696 constant ordered pairs in
each copy include self-pairs. Commands, times, weights, scores and
summaries agreed across the two copies with 384 distinct current
evaluation, fit and parent evaluation IDs.

Both reports matched the independent reductions. The optional
[per-arm reader](https://github.com/MrScripty/Tuldok/pull/696) at
567bef04 also verified 128 trees per copy and reproduced the eight
individual contrasts, all seed sign counts and 280 numerical checks
per copy. Maximum discrepancy 4.34e-19. Use the CLI on the full
export with the following selection.

```sh
tu compare-saved-seeds PROJECT OUTPUTS cues \\
  --metrics intact position velocity joint --arms signal constant clock \\
  --paired-change by-arm --pair position intact --pair velocity intact \\
  --pair joint intact --pair position velocity --verify-inputs --limit 1 --json
```

All 67 focused tests passed. The retained bundle clone and export
reproduced the full verification and diagnostic reports byte for byte.
The private steering-cues-2027-01-01 archive contains both workspaces,
backups, checks, logs and screens. The branch study/steering-cues
descends from study/steering-schedule. Look under **Reinforcement
learning / Steering cues** or search the Map for “steering veto use
position”. All 64 score links opened the correct fit, revision and
recipe at 390 and 1440 pixels in the staged 339-study Map. Reload
and logout passed. The installed reader used a private loopback
workspace, disposable profile, no display session and headless
Chromium with the sandbox and GPU disabled for this local test.
The shared memory mount was 32 GiB and the timeout 230 seconds.
This checks navigation under those conditions. Human usability and
GPU performance remain open.
