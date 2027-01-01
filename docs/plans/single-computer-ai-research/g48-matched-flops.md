# G48 · How much matched training can every pilot finish?

## Protocol before implementation

At 595e15ae an equal-FLOP plan maximizes per-run cost under the
requested FLOP ceiling. A pilot may exceed the available hours, the
launcher wall time, the scheduled checkpoint request or its estimated
disk allowance. The original target matters for verification. Preserve
it exactly. Also give the largest equal total at or below that target
that fits each pilot's projected constraints. Include warmup and at
least one timed update. Keep exact integers through matching and
decimal FLOP strings through JSON and display.

Use the existing projection model, including retention, one incoming
replacement and growing output. Distinguish a known shortfall from an
unknown measurement. Mark unmodeled disk explicitly. State that hours
are per launch. Never change a run, apply a new target or verify against
an alternative implicitly. Cover Python, CLI and workspace with the
existing budget operation.

Check the estimate against direct enumeration across update costs,
overheads, deadlines, offsets, final-save skips and disk thresholds.
Exercise incomplete measurements, no common update, a total above
the exact JavaScript integer range, and non-default checkpoint stops.
Run the managed CPU example and inspect both browser widths with the
CPU stand-in, CUDA hidden and private PostgreSQL. Include a smaller
estimate checked against new timed work when possible. Report actual
forecast errors separately from arithmetic. Host load is uncontrolled.
No GPU training, throughput or free-space claim.
