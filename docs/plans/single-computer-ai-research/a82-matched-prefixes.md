# A82 · Did the same policy improve more on matched starts?

## Before implementation

At f1763479 answering this question for [Steering shift](https://github.com/MrScripty/Tuldok/pull/741)
requires two pinned within-arm reads, a manual match of case suffixes
and group labels and arithmetic outside the reader. The two filters
alone do not prove one-to-one correspondence. Add a paired prefix
to the same within-arm comparison. Preserve other requests.

Pair literal disjoint prefixes with the same expected case count,
nonempty identical suffixes and exact group labels. Charge the full
declared panel before selection. Compute differences in improvement
at matched reading level before averaging groups within a case,
cases within a fit and fits equally. Report both effects, their
difference and which seeds changed winner. Keep primary ranking
and case selection scoped to the original prefix. No independence
or statistical test follows from this matching.

Check lower and higher metrics, ties, unequal group sizes, large
offsets, multiple contrasts, malformed selection, unmatched keys,
changed history, full reading limits and CLI and Python discovery.
Require one capture per evaluation. Check both shift exports and
each controller against the original raw paired trajectories. Run
the original two verified filtered reads plus a numerical join
on stable copies as a timing control. Exclude interpreter startup
and imports, include encoding common results and clear process
file caches. Warm both paths then alternate their order for six
pairs per export and reverse the starting method on replay.
Record elapsed and process CPU time. Require a 10% reduction in
median elapsed time on each export for a speed claim. Use CPU only.

## Results on 1 January 2027

Both [Steering shift exports](https://github.com/MrScripty/Tuldok/pull/741)
gave the same answers. The combined read captured 24 evaluations once
each. For each export I recomputed all eight contrasts from the 786,432
raw readings. All 192 fit and contrast combinations agreed within
1e-12 on each effect and its difference. The strict winner changes
for near versus reverse were seed 316 at unrestricted work and 311,
317 and 322 at matched work. Ties did not qualify. Relative to always
using near, the chosen rule gained an extra 2.58 millionths of cost
per trip at higher speed without the cap. With the cap its improvement
fell by 2.77 millionths. These are descriptive changes on reused fits.

| Export | Two reads | One matched read | Elapsed reduction | CPU seconds before → after |
| --- | ---: | ---: | ---: | ---: |
| Study | 13.08 s | 7.60 s | 41.9% | 12.47 → 7.42 |
| Replay | 12.61 s | 7.74 s | 38.6% | 12.53 → 7.68 |

Both medians cleared the target. These are shared workstation
measurements with four logical CPUs available and a 4 GiB limit.
Other tests ran concurrently. The old join assumes the two panels
already correspond. It skips checking suffixes and group labels.
The new report uses 67,242 compact bytes versus 114,707 for two
full reports, partly because only the primary cases have rankings.
Neither timing nor size estimates whole research task cost.

Run [the replay driver](a82_replay.py) with this checkout on
`PYTHONPATH`, passing a clean f1763479 checkout and the archive parent
of `study` and `replay`. Each needs `workspace/project`, `scores` and
the original pair of filtered reports in `paired.json`. In [the recorded
rows](a82-times.jsonl), each method lists elapsed and CPU nanoseconds
per call with warmup first. The digest covers sorted compact JSON.
Both final CLI reports reproduced their digests. Changing one byte
on a disposable copy of a saved result caused a verification refusal
with empty standard output.

137 focused tests passed. A private integration with the pending
comparison changes passed 307 tests and reproduced the effects and
winner changes on both exports. The PR targets main independently.
