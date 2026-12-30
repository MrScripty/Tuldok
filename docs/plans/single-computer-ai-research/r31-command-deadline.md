# R31 · Stop a live command at its deadline between ordinary polls

## Before changing the launcher

At d890c694 a supervised decoder trial with a 30-second limit
reported success at 30.147 seconds. Elapsed time includes cleanup,
so that observation alone cannot tell us when the trainer exited.
Check whether a shorter command can keep doing work beyond its
limit and still succeed. Use an independent child which sleeps for
250 ms before publishing a marker, a 100 ms wall limit and the
ordinary half-second interval. Verify cancellation, exit status and
the marker. Check both polling and event-driven waits with a simulated
clock and include time already spent measuring disk usage.

Repeat a real 1-second boundary three times each on the original
and fixed versions. Alternate versions. Require commands sleeping
1.15 seconds to time out without a marker. Use a 0.5-second sleep
as a positive control. Measure command outcomes separately from
cleanup. Use CPU only. Keep the optional pre-timeout save and
cancellation behavior.
