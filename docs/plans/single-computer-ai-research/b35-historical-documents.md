# B35 · Reopen the committed documents behind a saved comparison

## Protocol before changing the reader

At 02ce19a5, opening W19's 12 paired sharp results together runs 26
Git content commands, including one per recipe. Can we reduce this
without trusting another request's bytes? Require at most two content
commands for that selection and one per B31 case comparison. Check all
paths and individual limits first, read regular files only, bound
prefetch by count and bytes, preserve order and presence-only requests,
and reject inconsistent Git responses. No new cache or user operation.

Reuse [B31](b31-saved-case-set.md)'s four verified archives and
their frozen answers, including all 74 rankings and provenance.
Also freeze the complete W19 sharp saved-seed answer from 02ce19a5.
Require exact answers every time. No new training or test selection.
Compare both revisions in six paired CPU rounds, alternating which
runs first. Pin one thread, one core and a 3 GiB scope. In a fresh
interpreter per revision and round, instrument one warmup per panel
to count Git calls. Then time three full reads without instrumentation
and take their median. Exclude startup, assertions and JSON encoding.
Report median paired time reductions for all five panels. Aim for at
least 10% on the 24-fit read with no panel more than 10% slower.
Report B31's trusted Python control with auxiliary digest reuse on
the four ranking panels for context. It skips historical Git checks
and has no equivalent seed analysis. These warm reads on a shared
machine do not measure time to a correct research decision.

## Results on 29 December 2026

For the 24-fit study, 7ece5b41 used two Git content commands instead of
26. One read the project and benchmark, the other read the recipes.
Each ranking pair now needs one content command. Every Python read
matched the frozen answer, including ordered case identities, full
precision scores, run IDs and coverage. All 18 ranking requests and the
one saved-seed request matched through the CLI as well. The W19 seed
report remains descriptive and does not establish training lineage.

| Warm panel | Git content calls | Prior ms | Batched ms | Paired reduction | Faster rounds | Trusted Python ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Decoder | 4 → 2 | 52.36 | 44.41 | 15.03% | 5/6 | 1.07 |
| Character flow | 4 → 2 | 51.86 | 52.05 | −7.53% | 3/6 | 1.79 |
| Plume | 4 → 2 | 59.98 | 49.98 | 21.57% | 6/6 | 5.89 |
| JEPA rankings | 24 → 12 | 807.15 | 725.49 | 14.21% | 4/6 | 106.48 |
| JEPA seeds | 26 → 2 | 434.82 | 389.85 | 12.53% | 5/6 | — |

The first timing run met the target. Column times are medians of six
round medians. Compute the reduction within each round before taking
its median. JEPA seed reductions ranged from −16.9% to 35.5%.
Character flow split evenly between faster and slower rounds. Treat
latency differences cautiously on this shared machine. The reduction
in commands held in every round. The trusted control checked the same
ranked case values and counts much faster on these static exports.
It assumes trusted definitions, reuses auxiliary digests and skips
several validations. B31 included JSON encoding. B35 excludes it.

### Reproduction

[Raw times](b35-timing.csv) give milliseconds for all three reads in
each round. Run [the driver](b35_replay.py) from outside both checkouts
with the selected checkout on PYTHONPATH. Supply the B31 clone,
case and replication roots, the B31 original rankings directory and
a path for the complete W19 seed answer. Use --freeze once with
02ce19a5 to create that last file. Use --control after each pair.
The private historical-read-2026-12-29 collection contains the Git
bundles, exports, both source archives, original answers, CLI checks,
timings and replay script. Python 3.12.3 used core 12 while the
separate database tests used core 8. No GPU or model service was used.

### Fresh archive check

I repeated the same protocol from the packaged sources and four fresh
bundle clones to check reproducibility. All commands, rankings and
seed answers agreed again. [These additional rounds](b35-repeat.csv)
are a sensitivity check on the same host and data. They leave the
predeclared six-round result unchanged.

| Panel | Prior ms | Batched ms | Paired reduction | Faster rounds |
| --- | ---: | ---: | ---: | ---: |
| Decoder | 57.85 | 53.05 | 13.76% | 4/6 |
| Character flow | 56.19 | 45.99 | 20.87% | 5/6 |
| Plume | 51.84 | 65.76 | −10.85% | 3/6 |
| JEPA rankings | 776.57 | 565.21 | 10.63% | 4/6 |
| JEPA seeds | 517.87 | 410.85 | 17.69% | 6/6 |

**The full timing target did not reproduce.** Plume crossed the 10%
slowdown limit. The seed call improved in 11 of 12 paired rounds,
while both character flow and plume changed direction across sessions.
Keep the command-count and correctness findings. Before claiming reliable
latency gains across projects, repeat under more stable host load and
separate time spent validating exported files from opening definitions.
