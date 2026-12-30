# When does steering start to help a plume JEPA?

**The advantage for matched starting weights developed later on
sharp plumes.** It first met our persistence rule at update 256
on sharp density and at update 128 on ordinary density. Both
teacher designs gave the same answer. Our primary test on sharp
density missed the cutoff for an early effect.

We replayed [72 training runs](jepa-teacher-start.md) with the
same inputs and saved eight states of each network. At each state,
we fitted fresh linear readouts on ordinary plumes. We asked how
much better they could predict two different futures if each got its
own forecast features. The [pooled control](jepa-command-access.md)
gave both futures the same average features. Positive numbers mean
that keeping the two forecasts separate reduced relative error.

## The two starts diverge during training

Each student started with either a copy of its own encoder as the
teacher or a teacher from one of five other initializations. The
table shows the gain from separate forecasts in percentage points
for the full teacher on sharp plumes. The gap is the gain for
matched starts minus the gain for mismatches.

| Update | Matched density | Mismatched density | Density gap | Edge strength gap |
| ---: | ---: | ---: | ---: | ---: |
| 0 | −1.07 | −1.07 | 0.00 | 0.00 |
| 8 | −1.86 | −1.68 | −0.18 | −0.84 |
| 32 | −2.78 | −2.15 | −0.63 | 0.60 |
| 64 | −1.69 | −1.89 | 0.19 | 0.34 |
| 128 | 2.87 | −1.02 | 3.88 | 1.15 |
| 256 | 8.60 | −1.38 | 9.98 | 1.87 |
| 512 | 13.89 | 2.18 | 11.71 | 0.82 |
| 687 | 15.37 | 4.88 | 10.49 | 0.65 |

At update 256, matched models already benefited from keeping
commands separate. Mismatched models still did better on average
with pooled features. By 512 both benefited. The density gap stayed
large while the gap on learned edge strength narrowed.

For sharp density the first sustained crossing of half the final
10.49-point gap occurred at the 256 measurement. It also cleared
the threshold in every reduced grid when we omitted each seed
from both roles. At that update the six reduced gaps ranged from
8.91 to 10.91 points. On ordinary density the full teacher reached
6.18 points at 128 and finished at 8.36. The threshold uses each
series' own final value. It measures relative progress and cannot
date the first update that mattered.

## What could explain the delay?

The evaluation changes the sharpness of the plume while holding
the trained network fixed. The timing difference suggests checking
how features learned on ordinary plumes transfer to sharper fields.
The coefficient on the initial teacher weights in the moving
average drops from about 28% at 128 updates to 7.6% at 256. Its earlier
targets can continue to influence the student even as that direct
contribution decays. The timing alone cannot tell us whether those
targets, downstream optimization, or the linear readout drive the
gap. One useful intervention would exchange teachers at fixed
updates while holding the student, optimizer and future inputs
fixed.

The readouts reuse known families and one training stream. These
within-JEPA comparisons leave the original [six versus twelve
question](jepa-case-overlap.md) open. See the [protocol and
reproduction steps](../plans/single-computer-ai-research/w69-command-timeline.md)
and [every sampled gain and omission](../plans/single-computer-ai-research/w69-gains.csv).
