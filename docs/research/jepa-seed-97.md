# Why did seed 97 favor the full JEPA teacher?

**The advantage followed the starting weights across all six sequences
of training windows.** In the [training scene exchange](jepa-training-scenes.md),
seed 97 favored the full teacher on sharp density even after changing
the training plumes. That seed controlled both the initial neural network
and the sequence of training examples. We changed them separately.

We trained two JEPA models in each of 36 combinations. The full teacher
sees a patch around each future cell. The other teacher uses only its
center, with the filter weights summed there. The student, optimizer,
687 updates, 96 training families and linear readout procedure stayed
the same. We calibrated on 32 ordinary plumes and scored 64 held-out
families, giving the two futures equal weight within each family.

## What happens when we change one thing?

Lower relative density error is better. The last column subtracts the
center error from the full error. Negative values favor the full teacher.
Each line after the first averages five alternatives to seed 97.

| Starting weights | Window sequence | Full error | Center error | Difference in points |
| --- | --- | ---: | ---: | ---: |
| 97 | 97 | 26.05% | 30.64% | −4.59 |
| Other | 97 | 29.59% | 29.35% | +0.24 |
| 97 | Other | 26.05% | 30.24% | −4.19 |
| Other | Same seed as weights | 31.01% | 30.01% | +1.00 |

Changing just the weights raised full-teacher error by 3.54 points
and lowered center-only error by 1.29. Together these shifts account
for 4.83 of the 5.59 points between the original pair and the mean
of the other five pairs. Each change of weights moved the comparison
in that direction, from 2.91 to 7.78 points. Omitting any one alternative
left the fraction recovered between 76% and 93%. Windows alone moved
the average by 0.40 points and one change went the opposite way.

## Does it hold across the grid?

Each cell is full minus center in percentage points. Read across a row
to hold the starting weights fixed, down a column to hold the windows
fixed. The bold diagonal repeats the six original pairs.

| Weights ↓ / Windows → | 71 | 83 | 97 | 109 | 127 | 139 | Mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 71 | **+1.23** | +1.02 | +0.28 | +2.13 | +2.18 | +1.16 | +1.33 |
| 83 | −1.14 | **−1.44** | −1.26 | −1.56 | −3.17 | −2.20 | −1.79 |
| 97 | −3.61 | −4.43 | **−4.59** | −2.59 | −6.42 | −3.88 | −4.25 |
| 109 | +4.48 | −0.39 | +3.19 | **+1.93** | +4.98 | +3.86 | +3.01 |
| 127 | +1.85 | +5.04 | +0.68 | +1.85 | **+3.02** | +2.54 | +2.50 |
| 139 | +1.00 | +0.10 | −1.68 | +0.59 | −0.84 | **+0.27** | −0.09 |
| Mean | +0.63 | −0.02 | −0.56 | +0.39 | −0.04 | +0.29 | |

Weights 83 also favored the full teacher throughout. Weights 71 and
127 always favored center. The ranking at 139 depended on which
windows were sampled. These effects can interact. Switching to 127's
windows alone increased the full teacher's advantage by 1.83 points.
After switching to 127's weights the same window change increased the
center teacher's advantage by 2.34 points.

## Do other predictions tell the same story?

These are changes from the original 97 pair, in points. Interaction
is the joint change minus the sum of the two single changes. The
[decision rule](../plans/single-computer-ai-research/w63-seed-97.md)
requires more than half recovery, consistent direction and stability
under omission. Only sharp density was primary.

| Target | Weights alone | Windows alone | Interaction | Both | Qualifying switch |
| --- | ---: | ---: | ---: | ---: | --- |
| Sharp density | +4.83 | +0.40 | +0.36 | +5.59 | Weights |
| Ordinary density | +2.55 | −0.23 | +0.07 | +2.40 | Weights |
| Sharp edge magnitude | +3.63 | +1.39 | −1.40 | +3.62 | Weights |
| Ordinary edge magnitude | +1.87 | −1.25 | +0.28 | +0.90 | Neither |

The full teacher retained a mean advantage on ordinary edge magnitude
for every fixed initialization. One of the five weight changes moved
the comparison away from the other pairs, so the rule failed there.

This explains why **one selected pair** exerted so much influence.
We reused the same test families and six seeds. We still need to
identify which initial features matter, and how learning changes them.
Swapping the encoder and predictor initializations separately would
test that question. The [calibration panel](jepa-panel-exchange.md)
also mattered in the broader six-versus-twelve comparison. This test
compares two JEPA teachers. It cannot decide whether JEPA generally
beats direct prediction.

[Download absolute errors and paired differences for all 36 cells](jepa-seed-97.csv).
