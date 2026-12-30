# S7 · Which source cells account for the loss or gain of mass?

## Protocol before inspecting source balances

The existing S3 viewer reports the first step with more than 1%
absolute mass drift and the largest density error. Those numbers
answer different questions. For scene 33, Turn, seed 17 of the CPU
pilot the largest local error was negative at step 9 even though
the total had increased. Find the source of the imbalance.

For one transition write the forecast as a matrix applied to the
previous forecast, holding that transition's learned weights fixed.
For each source cell multiply its density by its column sum minus
one. This gives the signed change attributable to that source.
Gather normalizes rows. Scatter normalizes columns. Trace the actual
five outgoing paths including periodic boundaries. Separate positive
and negative amounts, show the net and compare the cumulative sum
to the original mass trace. Use the command at the source during
that transition. Make the distinction from destination error visible.
A cell balance accounts for mass, without identifying which features
caused the network to choose those coefficients.

Use both seeds in the restored S6 quick pair on test and both
endpoints in the interrupted S6 validation comparison on one gather
fit. Recompute on CPU FP32 from the stored input to each transition.
Require maximum absolute disagreement below 0.00001 per destination,
0.000001 of initial mass per step and 0.00001 cumulatively. Keep
roundoff visible. Report positive and negative components for the
published S3 example using its original CPU pilot if available.
Check scatter separately. Keep the two futures of each family
together and draw no new inference about architecture selection.
Leave training and stored scores unchanged.

Check the budget with an independent explicit edge sum, including
the wrap directions. Test a known failure, shifted commands,
zero initial mass, damaged forecasts and tied cells. Verify browser
synchronization, step zero, both commands, keyboard recovery from
playback and the existing viewer with the option off. Record
incremental time and storage of the optional diagnostic separately.
