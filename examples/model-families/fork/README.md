# Can both steering paths be forecast together?

**Yes, when the simulator is deterministic and only one optional
choice remains.** The complete forecast beat four-command forecasts
on cost and time. Giving the two-command policy the same opportunity
to batch ordinary calls reduced the CPU advantage to about 8%.
That misses our 10% requirement against both alternatives.

A point mass has ten commands to brake near its target. Its controller
can veto thrust once. We offer one extra opportunity to use that veto
when coasting would lower immediate cost. If the controller declines
the offer it keeps the ordinary veto for later. It gets no second
offer. All forecasts use exactly the same weights and simulator.

## Why the result changes

Two or four commands can miss a later braking cost that reverses an
early lead. The full forecast simulates both alternatives from the
starting state, then chooses the cheaper complete sequence before
execution. With exact dynamics and this limited choice, the predicted
cost equals the realized cost. The improvement follows from the
decision rule. It does not show that training improved, that this
is the best sequence of ten commands, or that the rule survives
unobserved disturbances.

On 24 existing controllers with 2,048 fresh starts each, the full
forecast changed 3,428 of 49,152 choices against four commands.
All changes helped. The worst increase in cost was zero. Mean
cost fell 0.634%. All 24 controllers improved. In millionths of
cost per trip, the four panel gains were 156.9, 130.1, 111.0 and
131.8. Omitting each controller in turn gave 125.6–137.8.
Against two commands all 8,102 changes helped and cost fell 2.075%.

## What does it cost to simulate two paths?

At each tick one network call handles the ordinary action, late veto,
alternate action and their reflections for every start. The shorter
forecasts gather only the rows that need lookahead. They make more
calls and process fewer rows. The follow-up batches their ordinary
queries too. It preserves all commands and removes 30 calls per batch.

| Forecast | Mean cost | Network rows | Calls before → after batching |
|---|---:|---:|---:|
| Two | 0.021207 | 2,121,612 | 4,402 → 1,522 |
| Four | 0.020900 | 2,429,862 | 5,460 → 2,580 |
| Complete | 0.020767 | 2,949,120 | 960 → 960 |

Milliseconds summed over the 96 batch medians. Each pair gives the
first order and the reversed order. Compare methods within one session.
The workstation's speed varied between sessions.

| Ordinary queries | Forecast | Elapsed ms | Thread ms |
|---|---|---:|---:|
| Original | Two | 658 / 562 | 651 / 561 |
| Original | Four | 992 / 842 | 974 / 841 |
| Original | Complete | 552 / 461 | 532 / 459 |
| Batched | Two | 725 / 801 | 697 / 699 |
| Batched | Four | 1,146 / 1,166 | 1,089 / 1,086 |
| Batched | Complete | 664 / 668 | 639 / 639 |

The first comparison cleared both criteria. The stronger control
changed the decision. Complete saved 8.4% and 16.5% elapsed against
batched two, with thread savings of 8.3% and 8.6%. Against batched
four it saved over 41% on both clocks. This comparison changes the
schedule and volume of work together. It cannot isolate the time
spent in each network call. See the [protocol and reproduction guide](../../../docs/plans/single-computer-ai-research/f32-steering-fork.md).
