# F20 · Does predicting the controller matter beyond two steps?

## Decision before training

[F19](f19-steering-tail.md) found that picking a path for an optimal
ending could hurt once learned feedback resumed. Test a bounded
alternative on fresh fits. Extend the two-step forecast by two commands
from the actual controller. Compare with an equally long forecast that
assumes free drift after step two. Neither commits to future commands.

Train 24 countdown controllers from scratch with the F18 clock recipe,
360 updates of 64 episodes each, seeds 301 through 324. Use four new
panels 718301 through 718304 with 512 starts apiece and the usual ten
approach commands. Use the same states for each fit and policy. Check
reflections but count only the original starts. Keep all fits and
starts, including ties. No claim about different training regimens.

At the first extra offer under the F18 cheap rule, compare accepting
the coast and consuming the veto with declining and retaining ordinary
veto rights. For both forecasts use F18 feedback for the second
command, then predict zero thrust (drift) or continue the policy
(feedback) for up to two more commands. Stop at the ten-command limit.
Sum differences of float32 simulator costs in float64. Require strict
savings, otherwise decline. Retain F18 intact and two-step controls.
Record the actual commands. Test decisions against separately simulated
intact and cheap trajectories. Use their better full-trip cost as a
retrospective ceiling for this single binary choice only.

For each fit average the savings over all starts in each panel, then
average the four panels. The fit is the statistical unit. Report paired
changes in millionths of a cost unit, signs, worst change, panel means
and the range of means dropping one fit at a time. Separate changed
choices that help from those that hurt, measure how much of the gap to
the ceiling remains and report extra batched policy calls.

Prefer four-step feedback for further study if the mean gain over
two-step and over drift stays positive dropping any one fit and there
are no new fit losses against intact relative to two-step. Report the
two comparisons separately even if this joint rule fails. These checks
describe sensitivity on these fits, without a population guarantee.

Use two independent CPU recoveries of Steering tail at f5b50ce0.
Require matching commands and scores, distinct producers and verified
inputs. Bound each build to four cores, 4 GiB without swap and two
concurrent jobs per stage. Leave at least 10 GiB free on the volume.
Keep the project on a child branch with its own Map and backup evidence.

## Exploratory check after seeing the primary result

Four-step feedback beat two-step on each fit but lost on 1,451 starts
where their decisions differed. Rank these losses using saved case
comparisons. For all starts simulate the decision using five commands
from the same two paths instead of four. Check how many losses against
two-step this removes or introduces, measure gains over four, and show
where the worst loss arose. Use float32 dynamics with sums of differences
in float64, and break ties by preserving the ordinary veto. This check
uses the original data and cannot select a reliable horizon for new fits.

## Evidence from 1 January 2027

Protocol f399c0b6 preceded both builds. The [study](../../../examples/model-families/depth/)
passed the joint decision rule. Feedback beat both controls on all 24
fits. The [primary results](f20-results.json) and [fifth-command
check](f20-fifth.json) keep per-fit outcomes. The fifth-command
analysis followed 30031bf6 and used the same starts.

Two private CPU recoveries of the parent built 24 fits and 24 scores
each at model-families revision 56af89e0. Each ran 8,640 optimizer
steps in total. Python 3.12, torch 2.14.0+cpu and NumPy 2.3.5 reproduced
all parameter arrays, commands, costs and scores across 96 distinct
producers. Independent policy and dynamics replay checked both possible
paths on every start. Every repeated plan showed 25 built and zero to
build. Verification of the new project backup covered 944 products.

The offline case reader found the same worst case for each fit in
both exports. The paired seed reader at 9b3439de refused a single
training arm with multiple outcomes. The study verifier therefore
aggregates the paired outcomes by fit. A native reader should support
this design without inventing a second arm.

All 72 steering tests passed. The local Map preserved the previous
343 entries and linked Steering depth to Steering tail. A refresh of
a copy with the installed software left both Map files unchanged.
Loopback Chromium with the browser sandbox and GPU disabled checked
parent and child navigation, all 24 evaluations, their training runs
and recipe links, reload and sign-out at 390 and 1440 pixels. The
private archive is steering-depth-2027-01-01.

The retained project bundle and both sets of scores are in
`Reinforcement learning/Steering depth` in the local research library.
The two saved inventories have SHA-256 digests

* `716b48a62eed80d7996fdd6af7e8db65be8cd091f41e245f2f8a4a0c1511d39e`
* `1a7b59149bdc80a6d18c95ca9d25d65055da3aa5f8143161f05c2dc65881248b`

Both retained copies reproduced the verification reports byte for byte.
