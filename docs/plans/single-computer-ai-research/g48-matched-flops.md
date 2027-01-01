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

### Managed check fixed before the three trials

Use [the toy CPU decoder](g48_decoder.py) with scheduled validation
every 40 timed steps and additive snapshots every 100. Measure
160, 120 and 320 steps at batch and context (8,96), (16,96) and
(8,48), with five warmup steps per arm. Start at six trillion
estimated training FLOPs and 12 seconds per run. Save both forecasts
before training the three alternatives. Require exact matched totals,
unchanged projections, report whether each duration fits and check
scheduled storage. This short forecast exercise has no speed threshold.
Use one thread per fit, a 4 GiB cap without swap, a 60-second
per-command stop and no reserved data.

The first window left 21.859 s outside timed training. The 12 s
forecast found no common match and launched no follow-up runs. At
4b0d82eb the driver treated this as an error after saving the report.
Keep the refusal and compare again using the same three pilots at
36 s per launch. This budget was chosen after seeing the refusal.
Save the new proposal and verify only against the newly chosen total.
