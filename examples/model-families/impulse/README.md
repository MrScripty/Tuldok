# Does feedback preserve the steering forecast advantage after a push?

**No.** In the clean simulator a complete ten-command forecast
beat a four-command forecast on all 24 trained controllers. With
one unexpected push and normal feedback it lost on 20 of 24,
including a loss on average in all four panels.

Both forecasts decide whether to coast at the same opportunity.
We held those choices fixed. Just after that command we changed
velocity by half a thrust increment in either direction, then
averaged the two outcomes for each start. Each controller faced
the same 2,048 fresh validation starts.

| How the trip ends | Mean gain per trip, millionths | Controllers helped | Changed decisions helped / hurt |
| --- | ---: | ---: | ---: |
| No push | +140.05 | 24 | 3,455 / 0 |
| Push, keep planned commands | +140.05 | 24 | 3,455 / 0 |
| Push, respond to observed state | −65.51 | 4 | 1,303 / 2,152 |

Gain is four-command cost minus complete-forecast cost. The
forecasts agreed on 45,697 of 49,152 controller and start pairs.
The two push directions are matched interventions on each pair.
Reflections check symmetry. Neither gives additional independent
evidence.

## Why did it reverse?

With fixed commands, the same push adds the same displacement
to both paths. Squaring the state adds a term linear in the push
and a term quadratic in it. Averaging opposite pushes cancels
the linear term. The quadratic term cancels when we subtract
the two paths. The largest observed departure from this prediction
was 0.000000086. The average can still hide a large loss for
one direction, up to 0.08950 here.

Feedback lets the controller brake or coast again in response
to the changed state. The two forecasts can now produce different
corrections. Across both signs there were 4,091 individual losses.
Only seven had no command changes on either path relative to the
plan. The complete forecast optimizes the clean continuation, and
those clean trajectories no longer describe what the controller
will do.

### A trace to inspect

Select controller 415, panel 722002, start 229. The vehicle starts
to the left of the target and is moving right. The longer forecast
coasts immediately. The shorter one brakes. On the clean trip
coasting saves 0.000774. With the rightward push the immediate
cost of coasting is still lower, 0.00809 against 0.01057. Three
commands in, the coasting vehicle has overshot to +0.1113 while
the braking one remains close at −0.0106. Costs at the end are
0.06706 and 0.01697. With a leftward push coasting also loses,
by 0.00426. This is the worst loss after averaging directions.

### Was the unused veto responsible?

In a follow-up we removed the remaining veto only after declining
the extra coast. The mean gain fell further to −75.91 millionths.
The effect depends on who coasted first.

| First coast | Cases | Gain with veto | Gain without veto |
| --- | ---: | ---: | ---: |
| Complete forecast | 1,525 | −247 | +543 |
| Four-command forecast | 1,930 | −1,473 | −2,363 |

Values are millionths per trip within the subgroup. Removing
the veto reverses the first subgroup but worsens the second.
That one mechanism cannot explain the aggregate reversal.

## Decision

All four robustness criteria missed. The four feedback panel
gains were −66.74, −71.85, −68.41 and −55.06 millionths.
Omitting one controller at a time gave −70.94 to −60.02.
The worst individual loss was 0.05009 against a 0.01 ceiling.
Keep the complete forecast as a clean simulator result. Before
using it with uncertain dynamics, test planning over both possible
pushes using future feedback, with a fresh set of starts and an
explicit cost budget. This study uses one intervention size and
one deterministic simulator. It does not estimate real vehicle risk.

[Protocol and reproduction](../../../docs/plans/single-computer-ai-research/f33-steering-impulse.md)
