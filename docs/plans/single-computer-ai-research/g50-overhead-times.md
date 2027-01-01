# G50 · Where did the time outside training go?

## Protocol before implementation

[G49](https://github.com/MrScripty/Tuldok/pull/757) found that time
outside the measured window contributed the largest forecast error
in all three scheduled decoder runs. The old observations cannot
identify a cause. Measure fresh trials before targeting an optimization.

Offer an opt-in timer for up to eight disjoint sections before and
after training. Preserve all existing window formats, cost and
checkpoint semantics. Expose each duration, total outside time and
unassigned time on the run and budget. Reject overlaps and overclaims
beyond the existing half-millisecond launch rounding tolerance. Show
any rounding deficit explicitly. Never lose a product over telemetry.

On the CPU decoder, measure framework imports, setup, five warmup
updates and final weight writing. Run the three batch and context
pairs 8×96, 16×96 and 8×48 in forward then reverse order with 120
measured steps, scheduled validation and snapshots and counted FLOPs.
Use the first run to forecast its repeat. Reconcile all six command
totals from integer counters and explain the signed change by component.
Keep unassigned time separate, including shutdown. Verify exact weights,
snapshot and counts against uninstrumented runs at 8×96 before and
after the six trials. Report all times regardless of direction.

Use Python 3.12 CPU PyTorch on the shared workstation, one math thread,
four logical CPUs, 4 GiB with swap disabled and a 90 second command
limit. These observations can explain these runs only. They cannot
establish GPU behavior, timing overhead at scale or a speed gain.
