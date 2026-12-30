# R24 · How much logged time lies beyond a recovery point?

## Before implementation

At 99241cfb R15 reports the last logged step and its distance from each
interrupted checkpoint. Equal distances in different trainers can mean
very different amounts of time. Expose the interval from the metric row
at the checkpoint step through the last complete metric in the parent
attempt. Use only the trainer's elapsed clock in that attempt. Preserve
unknowns. Do not label this as lost compute, time since publication,
a count of updates or a forecast of restart cost.

Use one bounded tail read per preview for all options. Keep the progress
polling path independent of history length. Reject missing boundaries,
backwards timestamps or steps, duplicate steps and malformed records
in the observed interval. Ignore a partial last line. Preserve step
gaps when durations are unknown. Keep selection and approval independent
of hints. Recompute at staging and retain that observation for the child.

Cover CLI, Python, plans, training workspace, interrupted and resumed
runs and compatibility with earlier reports. Verify both S6 attempts
from restored copies and the CPU decoder using independent full log
reads. Keep the GPU hidden. No trainer starts in those restored projects.
