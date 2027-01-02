# How long does it take to justify steering calibration?

**Keep the fixed near rule for short jobs.** Choosing a rule separately
for each controller lowered average trip cost by 0.028% against always
using near. For one block of trips the extra calibration cost 73–76%
more elapsed time. After 15 blocks, projected overhead falls inside
the 5% budget against near. It takes 16 blocks against reverse. That
threshold allows a small slowdown. It is not a speedup.

We tested 24 trained controllers that decide when to skip thrust.
Each controller sees four batches of 512 trips per block. The steering
policies can look further ahead when two possible commands have similar
costs. Near and reverse spend the same number of network calls and
rows on different trips. We counted competing requests on earlier
trips, then chose reverse for the eight controllers where prioritizing
close decisions most often changed who got an extra forecast.

| Policy | Mean trip cost | First run, 49,152 trips, ms | Reversed run, ms |
| --- | ---: | ---: | ---: |
| Always near | 0.020956 | 805 | 800 |
| Always reverse | 0.020962 | 804 | 798 |
| Assigned, including calibration | 0.020950 | 1,395 | 1,407 |
| Assigned, after calibration | 0.020950 | 805 | 798 |
| Always short | 0.021055 | 609 | 603 |
| Always deep | 0.020781 | 899 | 892 |

Each time sums the median for every batch. The budget calculation
reuses these measured rates and charges calibration once. We have
no evidence that the choice will stay useful for 15 blocks on new
trips. The validation starts were the same in both copies.

## A simpler alternative

Alternating between short and deep forecasts on whole batches lowered
cost more than switching between near and reverse. Across all six ways
of picking two deep batches, reconstructing the work from measured
batches gave 2.9–4.1% fewer network calls but about 4.7% more rows than
the assigned policy. A row count alone would miss that tradeoff.

We then ran two alternating schedules directly. We gave the assigned
policy its calibration for free. Positive percentages mean savings.

| First forecast | Cost saved | First run elapsed | Second run elapsed | First run CPU | Second run CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Deep | 0.184% | 4.2% | 5.6% | 6.4% | 5.4% |
| Short | 0.116% | −17.5% | 10.2% | 7.6% | 10.0% |

**Neither schedule passed the 5% speed requirement in both runs.**
Time spent on the CPU fell consistently. Elapsed time was sensitive
to a few delays. For controller 401 in the first run, starting short
had a 445 ms gap between median elapsed and thread time. The assigned
policy had a 153 ms gap. We kept every observation. These clocks
cannot identify what else ran or establish that one method caused
the delay.

The [protocol and reproduction guide](../../../docs/plans/single-computer-ai-research/f31-steering-routing.md)
separates the original timing question from the exploratory schedules.
All results are from CPU simulation on previously scored trips.
