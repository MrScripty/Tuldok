# Does the reversal survive six pairs?

**Yes, on average across plumes.** We tried all 924 ways to keep six
of the twelve fitted pairs in the [replication](jepa-readouts.md).
Every choice gave the same ranking on sharp and ordinary plumes.
JEPA won when the readout learned gradient magnitude directly. Direct
training won when we predicted density and then calculated gradient
magnitude. Both routes estimate the same physical quantity. The
second score measures the resulting gradient. Density error itself is a separate measurement.

## How much can the margin move?

Each number below is the winning method's advantage in percentage
points of mean relative error. Each pair contains the direct and JEPA
fits for one seed. The two rightmost columns use the same test families.
The original six used a different panel.

| Plumes | Prediction route | Winner | Original six | All twelve | Range over six of twelve |
| --- | --- | --- | ---: | ---: | ---: |
| Sharp | Learned magnitude | JEPA | 2.57 | 4.28 | 1.95–6.60 |
| Sharp | Gradient from density | Direct | 4.51 | 4.93 | 0.33–9.54 |
| Ordinary | Learned magnitude | JEPA | 4.59 | 3.58 | 2.66–4.50 |
| Ordinary | Gradient from density | Direct | 4.42 | 5.99 | 2.77–9.22 |

On ordinary plumes even the most favorable six replication pairs fell
0.082 points short of the original JEPA advantage. On sharp plumes
the original JEPA advantage was smaller than or equal to 912 of the
924 six-pair advantages. The original advantage for direct training
fell inside the subset range for both widths.

Taking fewer fits from this replication can change the margin. It
cannot reproduce the entire original pattern. The original experiment
also changed the seeds, training scenes, calibration data and test
families. These results cannot assign the remaining difference to a
particular change. See the [training scene exchange](jepa-training-scenes.md)
for an experiment that changed those factors separately.

## Which plumes behave consistently?

For each family we averaged its two futures and then the six pairs.
We counted a reversal only when both rankings held strictly.

| Plumes | Original six | All twelve | Range across subsets | Every subset | No subset |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sharp | 47 | 57 | 31–62 | 17 | 0 |
| Ordinary | 62 | 54 | 48–61 | 39 | 2 |

Each panel contains 64 families. On sharp plumes the average ranking
always reversed, even for a subset where only 31 of 64 families
followed that pattern. On ordinary plumes families 8000030 and
8000043 never showed the reversal. They are useful cases for a
future comparison with the 39 stable families. Selecting them here
makes that follow-up exploratory.

The subsets overlap. These counts describe the saved fits and supply
no independent replications or confidence level. We trained no new
networks. The [protocol and reproduction commands](../plans/single-computer-ai-research/w70-six-subsets.md)
link the [summary](jepa-six-subsets.json) and [family counts](jepa-six-families.csv)
to both original inventories.

In the retained desktop collection, open **Map → Research library**
and search for **Does the reversal survive**. Earlier sources leads
to the two original studies. The interactive report in the local
collection shows the chosen six fits beside the six left out.
