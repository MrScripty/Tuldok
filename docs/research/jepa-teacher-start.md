# Does the seed 97 advantage follow the student or the teacher?

**Starting the teacher from a different random draw hurt density
prediction in every comparison with the matching start.** This happened
with both teacher variants. Neither network consistently explained
seed 97's advantage on sharp plumes.

The [weights and windows study](jepa-seed-97.md) implicated the starting
weights. The [encoder and predictor study](jepa-initial-parts.md) changed
the encoder and its teacher together. Here we kept the student encoder
and predictor together and varied the initial teacher separately. The
full teacher sees a neighborhood. The center teacher projects the same
filter onto its central cell. Both move 1% toward the student encoder
after each update.

## Why the lead can be misleading

Each row gives mean relative density error on 64 held-out sharp plume
families. Lower is better. The last three rows average five alternatives
to seed 97. In the final row both networks use the same alternative.

| Student start | Teacher start | Full | Center | Full minus center, points |
| --- | --- | ---: | ---: | ---: |
| 97 | 97 | 26.05% | 30.64% | −4.59 |
| Other | 97 | 46.60% | 47.92% | −1.32 |
| 97 | Other | 43.84% | 44.65% | −0.81 |
| Other | Matching student | 29.59% | 29.35% | +0.24 |

Changing the student alone moved the gap by +3.27 points on average.
Changing the teacher alone moved it by +3.78. These effects overlap.
Changing both moved it by +4.83 points, 2.21 points less than their sum.

Each single change had a counterexample. Student 71 with teacher 97
*widened* the lead to 6.69 points. Full error rose to 41.52% and center
error rose to 48.22%. Teacher 83 with student 97 also widened the lead.
That is why neither passed the [consistency rule](../plans/single-computer-ai-research/w66-teacher-start.md).
Holding the student fixed and changing only the teacher made both models
worse even in the second example.

## What happens before any learning?

The student predicts a residual added to its normalized features.
We reconstructed the first training batch after seeing the scores.
We removed the predictor and gave the teacher the **same frame** as the
student. Then we restored the future frame, and finally the predictor.
The numbers below are mean smooth L1 losses in feature space.

| Teacher | Start | Same frame, no predictor | Future, no predictor | Actual first loss |
| --- | --- | ---: | ---: | ---: |
| Full | Matched | 0 | 0.00361 | 0.01690 |
| Full | Different | 0.71251 | 0.71281 | 0.71804 |
| Center | Matched | 0.00234 | 0.00516 | 0.01846 |
| Center | Different | 0.71276 | 0.71306 | 0.71828 |

Almost all of the large initial loss was already present with identical
frames. Independently drawn encoders assign different values to the
same feature channels. A student can start far from its training target
even before motion enters the task. This explains the initial loss.
It cannot tell us how much of the final penalty comes from those early
updates. The moving teacher and student subsequently change together.

## How general is the penalty?

The [complete grid](jepa-teacher-start.csv) contains six matching and
30 mismatched starts per variant. Each of the six students appears
once with its own teacher and five times with other teachers. We
compared every mismatched start to the matching one for that student.

| Outcome | Full mean penalty, points | Center mean penalty, points | Worse for full | Worse for center |
| --- | ---: | ---: | ---: | ---: |
| Sharp density | 17.53 | 17.47 | 30/30 | 30/30 |
| Ordinary density | 11.92 | 11.40 | 30/30 | 30/30 |
| Sharp edge magnitude | 3.11 | 3.91 | 27/30 | 25/30 |
| Ordinary edge magnitude | 3.78 | 1.32 | 29/30 | 25/30 |

Sharp density was primary. The other targets are exploratory. Each
model saw the same windows, and all readouts used the same calibration
families. The 30 comparisons share controls. These counts describe
this panel, with no independent replication implied.

The original six- and twelve-pair studies used matching starts. This
mismatch therefore cannot explain the original difference between
cohorts. To isolate the cost of the early mismatch, a follow-up could
restore a matching teacher at a fixed early update and measure what
persists with the student and optimizer state still intact.
