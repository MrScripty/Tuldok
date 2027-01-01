# F23 · Do fewer steering forecasts actually save time?

## Protocol before timing

[Steering margin](https://github.com/MrScripty/Tuldok/pull/725) spent
24.28% of the extra network rows on close decisions and recovered 49.29%
of the benefit of deeper forecasts. It still spent 810 of 1,024 extra
calls. Measure the full ten-command decision loop including sorting,
indexing, neural inference, simulation and output reductions.

Reuse both pinned exports of the validation study at a5594a87, seeds
301–324 and panels 719301–719304. They share the same 24 training runs
and have independent evaluation IDs. These are known results. The second
pass tests execution order and repeatability. It adds no independent fits.

Run the saved short, deep and close rules unchanged. Add one timing
control that does the same stable close ranking but returns an empty
selection. Compare it with short to estimate the cost of ranking and
its wrapper, and with close to measure the additional expense of
gathering selected states and making forecasts. These contrasts do
not isolate the cost of one neural call.

Require exact agreement with the saved commands, vetoes, offers,
extensions, gaps and costs for all four routes. The control must match
short. Check reflections separately. Count calls and rows with hooks
outside timing. Refuse a wrong inventory pin, producer or work count.
Verify both exports before and after. Time only the 512 original starts
per panel. Exclude setup, file access, instrumentation and verification.

Use CPU PyTorch, one math thread on core 6 at reduced priority, CUDA
hidden, 4 GiB without swap and ten minutes per export. Require 10 GiB
free before recovery. Warm each method once per fit and panel. Use two
cycles of four rotations per panel so every method occupies each slot
twice. Offset by panel. Reverse each order on replay. Save elapsed and
thread CPU nanoseconds. Summarize each method and paired ratio by
median over 32 observations per fit, then median over fits. Report
number faster and the range of medians omitting one fit.

Call close materially cheaper than deep only if at least 20 of 24 fits
are faster and both median time ratios are at most 0.90 on both passes.
Separately ask if close is efficient for average throughput. Consider
randomly choosing the deep policy for a whole panel with probability
equal to the observed close gain divided by deep gain, using short
otherwise. Report the ratio of total close time to the corresponding
weighted sum of total deep and short time. Report the share of extra
time consumed and the share of extra calls and rows. Require at least
5% lower time on both clocks in both passes to favor close over this
mixture. Use equal fit weights for gain. This is a modeled expectation
over these measurements, with no dispatch overhead or guarantee on
any individual panel. It cannot establish behavior on new starts or
a different device.

## Follow-up after seeing the two primary timing passes

The saved policy missed both gates. In the first thread timing, five
fits avoided no calls and saved 1–2% despite avoiding thousands of rows.
Seed 305 avoided 14 calls but only 252 rows across four panels. It
saved about 15%. Compare a direct intervention on the same starts
before proposing a new validation study.

Use three methods. Retain deep and close unchanged. The third rule
extends every row if at least four decisions arrive together and none
otherwise. Four is exactly where the quarter-allocation rule starts
using any extra predictions. This removes the same calls as close and
keeps all the rows of deep inside every remaining batch. Count both.
Check the new actions, choices and costs against a per-start selection
between the two saved policies using the first offer tick. Check mirror
images separately. A disagreement or work mismatch rejects the test.

Run two cycles of three rotations per panel, 24 paired times per fit.
Keep all other clock, warmup, export and CPU controls. Compare paired
ratios of the new rule against deep and close, with ranking excluded
from the new rule. Report fraction of deep gain retained and per-fit
wins and losses. Treat this as exploratory. Differences include
allocation, simulation and batching. They cannot identify the cost
of a network call in isolation. No new threshold or acceptance claim.

## What the measurements support

[Steering latency](../../../examples/model-families/latency/README.md)
explains the decision and reproduction. The primary commitment was
90fc3b4f. Both passes used ebe9aa04. The primary results and second
protocol were recorded in 8a056961 before the small-batch comparison.
Both pairs below retain every individual timing in execution order.

| [Primary comparison](f23-times.json) | Forward wall | Forward thread | Reverse wall | Reverse thread |
| --- | ---: | ---: | ---: | ---: |
| Close / deep | 0.9244 | 0.9255 | 0.9300 | 0.9302 |
| Fits faster | 24 | 24 | 23 | 23 |
| Omit one fit, minimum | 0.9176 | 0.9198 | 0.9242 | 0.9242 |
| Omit one fit, maximum | 0.9313 | 0.9312 | 0.9359 | 0.9363 |
| Rank / short | 1.0181 | 1.0186 | 1.0239 | 1.0240 |
| Close / rank | 1.2724 | 1.2724 | 1.2735 | 1.2742 |
| Total close / estimated mixture | 1.0930 | 1.1021 | 1.1112 | 1.1112 |

**Both targets were missed.** The ratio of paired times exceeded 0.90.
Total close time exceeded the mixture estimate on every clock and
pass. Work counts alone would have given a misleading cost estimate.
A Tuldok comparison should retain both the work unit and elapsed time
through the relevant decision, including selection and simulation.

| [Exploratory comparison](f23-groups.json) | Forward wall | Forward thread | Reverse wall | Reverse thread |
| --- | ---: | ---: | ---: | ---: |
| Skip small batches / deep | 0.9374 | 0.9390 | 0.9399 | 0.9395 |
| Skip small batches / close | 1.0180 | 1.0171 | 1.0110 | 1.0110 |

The first verification stopped with a 54-row discrepancy before
completing the follow-up. The check had counted two extra commands
at tick seven, where only one remained. Correcting that count and
restarting gave exact agreement on every output and work check.
The intervention saved 214 network calls and just 2,454 input rows
compared with deep. It retained 99.41% of the mean saving over short.
That ratio describes aggregate benefit. Eight controllers did worse
than deep. Test the fixed rule on fresh panels before generalizing.

### Retention and verification

The project at f6c1a0cb descends directly from a5594a87. The plan
before and after recording the analysis showed 25 built items and
zero requested builds. We verified 968 products in the new backup.
The two original exports shared all 24 fit IDs and had 48 different
score IDs. A deliberate swap of the inventory pin stopped verification.
The [comparison script](../../../examples/model-families/latency/compare.py)
reproduced both reports byte for byte from the retained copy.

Python 3.12.3, CPU torch 2.14.0, PostgreSQL 16 and Node 24 were used.
All 73 tests passed with
`python -m unittest discover -s tests -p 'test_steering*.py'` on this branch. The private archive
steering-latency-2027-01-01 contains the plans, backup, run logs,
checksums and screenshots. The local Steering latency folder includes
the analysis, raw observations, both score exports, project bundle
and backup. No extra training or new score runs were needed.

The installed reader on the workstation includes the
[run reuse change](https://github.com/MrScripty/Tuldok/pull/726).
A staged desktop refresh left both Map files unchanged. Before
publishing, the browser checked all 24 links to the trained models
and both their recorded evaluations at 390 and 1440 pixels. The first
346 entries stayed identical and the new analysis is entry 347.
This evidence covers automated navigation on that reader only.
