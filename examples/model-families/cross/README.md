# Why did eight controllers account for 94% of the priority gain?

**The steering rule mattered more, and the controllers mattered too.**
Giving scarce forecasts to the closest decisions helped more under
the reverse rule in both groups. The eight controllers originally
assigned reverse also benefited more than the other sixteen when
both used the same rule. These effects reinforced each other.

## Repeat the comparison with each rule held fixed

In Steering priority, every vehicle had one opportunity to coast.
After predicting two commands, the controller could ask to simulate
two more. **Near** asked when the predicted saving was within
0.00075 of zero. **Reverse** asked whenever the predicted saving
was zero or negative. Every shared request was kept. For the
remaining slots each rule used the same quota in each tick.

Here a gain means **trip cost saved by ranking eligible requests by
distance from zero instead of keeping the first ones**. In the
reverse queue that means keeping the least negative predictions.
These are millionths of a cost unit per start. Each controller
faced the same 2,048 starts at each speed.

| Controllers grouped by their earlier assignment | Reverse, faster | Near, faster | Reverse, ordinary | Near, ordinary |
| --- | ---: | ---: | ---: | ---: |
| Eight assigned reverse | 25.43 | 2.27 | 16.03 | 0.78 |
| Sixteen assigned near | 6.66 | 0.83 | 4.71 | −0.44 |

The original faster result weighted 25.43 by one third and 0.83 by
two thirds. The eight contributed 8.48 of the 9.03 average saving.
Switch all eight to near and their gain shrinks by 23.16. Switch
the other sixteen to reverse and their gain grows by just 5.83.
That difference of **17.33** shows why assigning one cause to the
whole result would be misleading.

The gap between the two original groups per start was 24.60.
Averaging the two possible orders of changing group and rule
attributes 14.50 to the rule and 10.11 to the group. Rounding
accounts for the last decimal. The rule contribution stayed larger
when dropping any one controller or panel of starts. At ordinary
speed the same comparison gave 10.20 for rule and 6.27 for group.

## Was it just more chances to change a forecast?

No. On faster trips the eight replaced 391 forecasts over 16,384
starts, the sixteen replaced 359 over 32,768. Each replacement
gained 1,066 millionths on average in the first group but only 76
in the second, after subtracting the value of the displaced forecast.
The difference in frequency accounts for 7.37 of the 24.60 gap.
The difference in net value per replacement accounts for 17.24.
This splits the same gap a second way. Adding it to the rule and
group contributions would count the difference twice.

## Would any eight controllers do?

Across all 735,471 assignments of eight to reverse the mean gain
was 5.18 at higher speed. Only 4,386 assignments had larger priority
gains than the original assignment. This ranks the effect of changing
priority. It cannot tell us which assignment has the lowest trip cost.

All inputs came from the same validation panels and existing fits.
The policies used identical network batch sizes. No trainer ran.
The ranking does not establish significance, deployment latency or
performance on new controllers. A next test could freeze an assignment
using only the frequency of competing requests on earlier trips and
test it on new fits. That would tell us how much of the selection
benefit can be predicted without using realized trip costs.
