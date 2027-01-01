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
