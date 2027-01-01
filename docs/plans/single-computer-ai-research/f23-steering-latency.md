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
