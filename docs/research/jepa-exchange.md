# What changes when we move a JEPA predictor between models?

**The predictor alone did not give a reliable improvement in response to
commands. Its compatibility with the density readout mattered a great
deal.** Fitting a fresh linear readout removed 81% of the mean increase
in shared error after the swap on sharp plumes. This is an effect of
assembling a hybrid. It cannot explain every original JEPA result.

[Protocol and follow-up](../plans/single-computer-ai-research/w39-jepa-exchange.md)
· [Sharp differences by seed](jepa-exchange.csv)
· [Parent experiment](../plans/single-computer-ai-research/m10-paired-errors.md)

## What the intervention tells us

The two branches shared 559 updates. For 128 more, P used a paired
response loss and S used the ordinary loss with matched local gradient
norm. For each of twelve seeds we changed one or more of the trained
components while holding the scenes, commands and other components fixed.
R fits the readout anew on 32 ordinary calibration families. No test
data entered the fit. We forecast frame 16 from frame 8.

For each family, the two commands produce two futures. A mistake common
to both predictions contributes to the squared error of their midpoint
(shared). A mistake in how far the predictions move apart contributes to
the squared error of their half-difference (response). Both use the same
target energy denominator. Their sum is normalized squared error. Density
here is a separate average of relative L2 errors per future. Lower is
better throughout.

| Encoder, predictor, readout | Sharp shared | Sharp response | Sharp density | Ordinary shared | Ordinary response | Ordinary density |
|---|---:|---:|---:|---:|---:|---:|
| SSS | .048603 | .041635 | .287371 | .012624 | .013176 | .154686 |
| SSP | .050080 | .042809 | .292391 | .014418 | .013724 | .161714 |
| SPS | .066359 | .041879 | .311234 | .014999 | .013187 | .161533 |
| SPP | .055449 | .041917 | .297861 | .014211 | .013333 | .159992 |
| SPR | .052004 | .041508 | .291846 | .012991 | .013082 | .155555 |
| PSS | .053388 | .041225 | .293804 | .014129 | .013192 | .159393 |
| PSP | .051635 | .042085 | .293373 | .013881 | .013598 | .159902 |
| PSR | .049022 | .041169 | .287370 | .012741 | .013228 | .155349 |
| PPS | .063085 | .041224 | .306788 | .015576 | .013125 | .163170 |
| PPP | .051430 | .040905 | .290131 | .013023 | .013100 | .155751 |

SSR and PPR reproduce SSS and PPP. The primary SPS minus SSS sharp
comparison gave +.017756 shared [+.000927, +.034585] and +.000244
response [−.001842, +.002331]. Only two seeds improved on shared
error and five on response. **The joint requirement failed.** Density
rose by 2.39 percentage points [0.20, 4.58]. These are pointwise 95%
paired t intervals over 12 seed differences, each averaged over the
same 64 test families. They assume approximately normal independent
seed differences conditional on that panel.

Other contrasts are descriptive. On the P encoder and P readout the
same predictor change (PPP minus PSP) gave −.000204 shared and −.001180
response. With the S readout the shared effect of changing both encoder
and predictor was .008060 smaller than the sum of their separate effects.
After refitting, that interaction shrank to −.000992. The intact PPP
minus SSS difference was +.002827 shared and −.000730 response
[−.002849, +.001389]. Learned coordinates can move together. The larger
hybrid penalty would exaggerate the cost of using the paired objective.

## Can one constant fix it?

On 64 further families we compared the hybrid with two adjustments
learned on calibration data. A single constant cancels from the command
difference and from the spatially centered midpoint residual. It can
only correct the spatial mean. We verified both invariances in every case.

| Sharp mean | Shared | Centered shared | Response | Density |
|---|---:|---:|---:|---:|
| Intact SSS | .044865 | .042199 | .041871 | .285466 |
| Swap SPS | .059897 | .046618 | .041825 | .307112 |
| Change only intercept | .051020 | .046618 | .041825 | .294752 |
| Refit all coefficients | .047519 | .044011 | .041430 | .288719 |

Full refitting helped 10/12 seeds, by .012379 on average
[−.001420, +.026178]. Changing only the intercept helped 6/12, by
.008878 [−.004652, +.022408]. Twice the latter reduction minus the
former was .005377 [−.009392, +.020145]. Both required positive lower
bounds missed. On ordinary families the respective average reductions
were .001936 and .000970 with improvements on all twelve seeds.

The apparent 72% recovery on sharp plumes is a ratio of means. Seed
1709 supplied 66% of the net intercept benefit. The median benefit
was just .000388. The table shows exploratory sensitivity to removing
each seed, with 11-seed intervals using 10 degrees of freedom. All
twelve remain in the reported result.

| Omitted | Swap shared change | Lower 95% endpoint | Intercept / full benefit on second panel |
|---:|---:|---:|---:|
| 1709 | 0.010849 | 0.002846 | 50.44% |
| 1721 | 0.018188 | -0.000445 | 72.51% |
| 1723 | 0.019241 | 0.000933 | 74.81% |
| 1733 | 0.019504 | 0.001336 | 71.44% |
| 1741 | 0.019070 | 0.000685 | 69.65% |
| 1747 | 0.017770 | -0.000893 | 72.12% |
| 1753 | 0.018761 | 0.000260 | 74.43% |
| 1759 | 0.016854 | -0.001678 | 68.55% |
| 1777 | 0.018379 | -0.000222 | 86.28% |
| 1783 | 0.018875 | 0.000413 | 74.57% |
| 1787 | 0.016145 | -0.002099 | 67.43% |
| 1789 | 0.019440 | 0.001236 | 67.82% |

The CSV gives candidate minus SSS on the first panel and reductions
from SPS on the second. Before drawing a broader conclusion, repeat
on independent training seeds, recording calibration shifts before
opening test results. These interventions reuse models. They do not
isolate why JEPA and a direct model differ on spatial gradients or
whether a different data distribution would reverse the ranking.

## Reproduce and inspect

From the repository root use a configured local Tuldok database and
the CPU Python environment. Set SOURCE to the study directory in
`jepa-loss-forks-2026-12-28` with both step 687 checkpoints and NPZ
forecasts per seed. Set DEST to a new absolute path. Alternatively
clone the retained W39 study bundle to DEST and start at connect.

```bash
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python examples/plume-jepa/prepare_exchange.py "$SOURCE" "$DEST" --offset
git -C "$DEST" init
git -C "$DEST" add code project
git -C "$DEST" commit -m 'Freeze exchange inputs'
python -m tuldok_project connect "$DEST/project" cpu "$(command -v python)"
python -m tuldok_project plan "$DEST/project" steps/exchange steps/offset
python -m tuldok_project build "$DEST/project" steps/exchange steps/offset --yes
python -m tuldok_project products "$DEST/project" --save-to "$DEST-outputs"
python examples/plume-jepa/verify_exchange.py "$SOURCE" "$DEST-outputs" "$DEST-means.csv"
```

CPU Python 3.12.3, PyTorch 2.14.0+cpu, NumPy 2.3.5, safetensors 0.8.0.
Native forecast hashes matched. Two projects built from independent
M10 exports produced byte-identical CSVs. The verifier uses functional
layers and independent least squares for all 18,432 exchange rows.
The local archive `jepa-component-exchange-2026-12-29` includes the
separate offset audit for 6,144 rows, seed calculations and both
projects. Agreement within 1e−8 relative and 1e−9 absolute tolerance.
Builds took 24.7 and 29.5 seconds, then 13.6 and 14.1 seconds for the
added offset step. Both reused the exchange. Saving the research notes
left both outputs current, their references matched and run lists unchanged.
