# F33 · Does feedback preserve the steering forecast advantage after a push?

## Before scoring

[Steering fork](f32-steering-fork.md) found a lower cost on all
24 controllers when forecasting both complete trajectories rather
than their first four commands. It used exact dynamics throughout.
Branch from the retained 2a5283f2 and reuse those same frozen fits
(401–424). No new training, tuning or final test access. Use four
fresh validation panels 722001–722004 with 512 starts each and
Steering fork's speed multiplier of 1.5.

First fix each controller's choice between taking and declining
the one extra coast offer. Use the clean predictions for both
forecast lengths. Immediately after the offer's transition and cost
add a one-time velocity change of plus or minus 0.0225, half a
thrust increment. Neither forecast sees the sign. Apply both signs
to every offered start. The push has no effect without an offer or
after the last command. Compare two ways to finish each branch.

* Open loop executes the remaining planned commands.
* Feedback queries the original frozen policy on the displaced
  state from the next tick. Keep the single late veto if the
  forecast declined the offer. Taking the offer spends the veto.
  Never make a second offer.

For a fixed sequence the state change is linear in the push and
the state cost is quadratic. Equal and opposite pushes cancel
the linear term. The quadratic penalty is the same on both
paths from the same offer. Require the mean of the two open-loop
changes in cost advantage to agree with zero within 0.000003 per
trip. Check that single signs can still cause losses. Feedback can
change the sequence and break cancellation. Report how often the
two forecasts disagree, how many of those decisions help or hurt
on mean and individual outcomes, and how many changed commands
precede a loss. Compare the largest mean loss with both recorded
trajectories. Check a no-push feedback replay and reflection.

Use four-command cost minus complete cost. Average signs first,
then starts within controller and controllers equally. Do not
count signs, reflections or repeated controllers as fresh starts.
Report all panel means, leave-one-controller-out range and count
of improving fits. Call the benefit robust here only if positive
on each panel and each omission, at least half the clean mean
remains and no single-sign trip loses more than 0.01. Preserve
every miss. This is a perturbation test in one simulator.

Run the benchmark twice from independent recoveries of the parent,
one CPU thread per job, two jobs, four logical CPUs, 4 GiB without
swap, five minutes per job, no CUDA and 10 GiB free. Verify all
producer links, trajectories and scores independently. Require
distinct evaluation IDs, retained fits and zero planned rebuilds.
Save both exports, backup and native Map ancestry.

## Follow-up after the sign reversal

The complete forecast won cleanly but lost with feedback on every
panel. On these same starts check whether keeping the late veto
explains the reversal. Hold both clean choices and the two pushes
fixed. For the branch that declined the extra coast, replay the
planned prefix through the offer. From the next tick onward use
ordinary observations and the same policy without its late veto.
All other actions remain subject to the original feedback rule.
Require equality before the decision and on starts without an
offer. Validate the ordinary replay against all recorded costs.
Group by which forecast took the offer and compare mean gains
and sign-specific worst cases. Restoring a positive mean would
support the veto as a sufficient explanation for the sign here.
A negative mean leaves a loss even without that mechanism.
This is exploratory. It cannot change the original decision.
