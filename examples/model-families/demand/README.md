# Can request counts predict steering gains on new controllers?

**Yes, in this simulator.** We trained 24 new controllers. Before seeing
the cost of a complete trip, we used earlier steering requests to decide
which eight controllers should use the reverse rule. Only 198 of the
735,471 possible groups of eight gained more from changing priority on
fresh trips. This is a ranking within this cohort.

## What the controller decides

After two simulated commands a controller can request two more before
choosing whether to coast. Near requests a longer look when the estimated
saving is close to zero. Reverse requests one when the saving is zero
or negative. We grant shared requests and give both rules the same
number of slots for the remaining requests at each tick.

When there are too many requests, which get the slots? We compared
arrival order with giving priority to decisions closest to zero.
On earlier trips we counted how often priority would give a slot to a
different request under reverse. We assigned reverse to the eight
controllers with the highest counts and near to the other sixteen.
No complete trip cost entered the assignment.

## Two ways to judge the result

On 2,048 fresh starts per controller, the assignment saved **6.70
millionths of trip cost** per start by changing priority. A random
eight would save 2.63 on average. But a large improvement can still
leave an expensive policy. For instance, controller 404 gained 17.95
under reverse yet still cost 42.28 more than near at close priority.

At close priority the chosen assignment cost 0.0209498 per trip.
It beat always-near by 5.92 millionths (0.028%) and always-reverse
by 12.23 millionths (0.058%). The assigned rule won on 19 of 24
controllers. All three average advantages remained positive when
omitting any one controller or any one panel of starts.

## Why did the signal carry over?

After scoring, we held the rule fixed at reverse for both groups and
compared what happened to the requests that exchanged places. We
measured how much the extra forecast helped the new recipient and
subtracted what the displaced recipient would have gained. All values
below are millionths of cost. The first three cost columns are per
replacement.

| Group | Replacements / starts | Added | Displaced | Net | Net per trip |
| --- | ---: | ---: | ---: | ---: | ---: |
| Selected eight | 382 / 16,384 | 1,534 | 333 | 1,201 | 28.01 |
| Remaining sixteen | 230 / 32,768 | 825 | 157 | 668 | 4.69 |

The selected controllers had more opportunities to improve and each
exchange helped more on average. The difference in exchange value
remains unexplained. The [per-fit results](per-fit.csv) give the count,
assignment and both gains. The last column is positive when reverse
wins. Costs there use the same millionth units.

These are faster starts on one simulator with one training recipe.
Evaluation matched network batch sizes. Counting and sorting requests
also take time. The small absolute cost advantage needs a latency
comparison before recommending deployment.
