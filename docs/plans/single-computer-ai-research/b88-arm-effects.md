# B88 · Does either arm benefit from the change?

[Steering schedule](https://github.com/MrScripty/Tuldok/pull/695)
needed per-arm effects for five comparisons. The between-arm gain
in the existing reader answers which controller improved more. A
positive gain can also mean both worsened. Reconstructing effects
from separately rounded levels can lose small paired changes.

At 7d2b4389 add a descriptive by-arm mode to the existing paired
change selection. Keep the between-arm report and add both individual
improvements, by-seed values, direction counts and range after
dropping one seed. Use the existing alignment, unit and direction
checks, subtract before averaging and keep earlier response shapes
and independence assumptions unchanged. No new commands or tests of
significance. Require parity for Python, discovery, CLI and JSON.

Check both steering schedule exports against their independent
verifiers. For all ten effects compare means, 320 by-seed values and
leave-one-out bounds to 1e-12, signs and ties exactly. Require no
extra result reads or verifications over describe. Measure compact
response cost. Check unequal group counts, lower-is-better and
higher-is-better conventions, cancellation in rounded levels, multiple
pairs, refusal behavior and compatibility with the pending subset
and budget changes.

## Result on 1 January 2027

With implementation 43ef0bef, both isolated exports matched all 320
within-arm changes, ten means and 20 range endpoints per copy. Largest
absolute discrepancy 4.34e-19. All signs and ties agreed. Removing the
ten individual summaries reproduced the entire describe response.

The test covered saved evaluations on 512 mirrored starts and 32
pairs of fits. There were 64 selected result reads and 64 input tree
verification calls per mode per copy. Compact ASCII JSON grew from
101,766 to 107,528 bytes. Request this extra detail when the question
requires individual effects. The existing describe mode remains useful
for just the difference in improvement.

```sh
tu compare-saved-seeds PROJECT OUTPUTS schedule \\
  --metrics first last best permuted uniform learned \\
  --arms signal constant clock --verify-inputs --limit 1 \\
  --paired-change by-arm --pair first learned --pair last learned \\
  --pair best learned --pair permuted learned --pair uniform learned --json
```

Use the complete steering schedule export for OUTPUTS. Compare each
change's by_arm entries to the corresponding arm and before metric in
the independent verifier's summary[ARM].contrasts[BEFORE]. For the
best target versus learned pair, clock improved on 17 seeds, worsened
on three and tied on 12. Constant improved on six, worsened on five
and tied on 21. The between-arm comparison alone gives 17, four and
11 for clock relative to constant. These counts answer different
questions. The new mode adds no assumptions about independent fits.

The private steering-arm-effects-2027-01-01 evidence directory holds
compare.py, result.log, the terminal example and both suite logs.
The 74 focused tests passed and Ruff passed on changed Python files.
A disposable integration with case selection 06a7dea7 and panel
budgets 3f215718 passed 70 comparison and discovery tests plus a
selected-case check of both effects, following cases and refusing
out-of-subset selections. The integration reconciled overlapping
parser, reader and test changes locally. The PRs remain separate.
