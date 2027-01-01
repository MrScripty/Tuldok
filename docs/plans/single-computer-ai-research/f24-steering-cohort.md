# F24 · Can unrelated vehicles change a steering decision?

## Before evaluation

[Steering latency](https://github.com/MrScripty/Tuldok/pull/727)
suggested extending forecasts only for groups of four or more
simultaneous offers. It retained 99.41% of the aggregate benefit of
predicting four commands instead of two on the panels used to choose
that rule. A deployment batching decision might now affect behavior.

Use the same 24 countdown controllers (seeds 301–324) from Steering
depth. Keep training and test data untouched. Use fresh validation
panels 720301–720304 of 512 starts each, preserving the usual ten
commands and one veto. Run a reflected copy as a check only.

1. Compare short (two commands), deep (up to four) and group
   (extend for four or more first offers on the same tick) on each
   whole panel. Average the ten-command cost equally over starts,
   panels and fits. Favor group on these panels if deep beats short,
   group retains at least 95% of deep's mean saving overall and
   after omitting any one fit, and avoids at least 10% of the
   additional network calls. Count input rows separately. Make no
   latency claim from these counts.
2. Partition each panel into four groups of 128 in two ways. Keep
   consecutive rows together or deal them round robin. Restore
   original order before comparing. Execute all three policies on
   both partitions. Require identical short and deep commands,
   costs and first offers across all layouts. Any change in a group
   command between the two equal-size layouts rejects individual
   invariance even if the aggregate criterion passes. Count changed
   assignments, changed commands, help, harm and ties. Trace every
   command difference to a threshold crossing and a disagreement
   between short and deep. Keep a reproducible example.
3. Reconstruct both complete paths independently using each saved
   model. Verify assignments, commands, costs, recorded work and all
   readings. Retain per-fit effects and per-panel means. Starts
   share a controller and group decisions. Do not count them as
   independent fits. This is a validation check on fixed controllers.

Recover Steering latency at f6c1a0cb twice with separate PostgreSQL
databases. Require 24 existing fits, only 24 new CPU evaluations per
copy, no GPU and no training. Use one math thread, at most two workers,
four logical CPUs, 4 GiB RAM and no swap per build. Start with 10 GiB
free. Check distinct evaluation producers, identical fit IDs, weights
and outputs on replay. Retain the child project and both exports.
