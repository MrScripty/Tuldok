# A79 · Does a mean depend on two fits?

The Steering gate validation result favored the reversal policy on
average. Sixteen of 24 fits favored the other rule. Leaving out one
fit at a time did not change the sign. Omitting 308 and 311 together
did. A check of every pair on the verified individual paths gave a
mean of +7.853345 millionths of cost saved, median −5.486597 and
minimum remaining mean −3.109384. These are exploratory diagnostics.

Give saved seed comparisons with at least three seeds the median
and both extremes after omitting two seeds. Include which entries
produce each bound so a researcher can find the evaluation and fit.
Preserve seed order, one- and two-seed results, case summaries, signs,
the existing omit-one range, reading budgets and statistical tests.
Report the extrema as sensitivity only. Do not imply permission to
discard seeds. Avoid enumerating all pairs in the reader.

Check against exhaustive omissions on small arrays including ties,
negative means and a dominant fit. Check the two independent Steering
gate exports against all 276 omissions and require the same results
in the CLI and Python. Verify existing saved comparisons and matrices.

## Result at d03b5eaf

The [seed comparison](../../contracts/script-v1.md#check-whether-two-seeds-determine-the-direction)
sorts the seed differences once. The two highest values leave the
lowest mean when removed. The two lowest leave the highest. Summing
the remaining terms directly avoids subtracting a large effect from
a rounded total. Tests checked all pairs on 1,080 small arrays,
plus a dominant fit, short panels, order and ties. 181 tests passed
on the branch.

### JEPA replication

On the retained 12-seed replication, the mean error for sharp plumes
pooled over both readouts switches direction even under one omission.
Separating the readouts gives a different interpretation. The table
shows JEPA minus direct relative L2 error in percentage points. A
positive error difference favors direct. Each range covers all 66
ways of leaving out two matched fits.

| Sharp plumes | Mean | Median | Minimum remaining mean | Maximum remaining mean |
| --- | ---: | ---: | ---: | ---: |
| Pooled | +0.33 | +1.30 | −0.55 | +1.42 |
| Density readout | +4.93 | +5.05 | +3.47 | +6.72 |
| Gradient magnitude readout | −4.28 | −5.30 | −5.18 | −3.65 |
| Density gap minus magnitude gap | +9.21 | +8.49 | +7.38 | +10.65 |

All 12 paired interactions were positive. No pair of omitted seeds
explains away the difference in the readouts on these data. This
does not establish what caused it. The reader reports the pooled
metric. The [independent check](a79_jepa.py) also separates the
four method and future groups in each of 64 scenes, weighting them
equally. Both archived evaluations agreed. The legacy exports have
no fit links. The pinned input request correctly refused them.
The replay checked the two inventory digests separately, then used
the descriptive reader with unverified fit lineage. To repeat, put
the checkout on `PYTHONPATH` and pass the project folder from the
replication bundle at 5d24de06 and the trusted jepa-replication-2026-12-28
archive directory to the script.

### Steering integration

A private integration at c73b5ad6 used the provisional within-arm
reader at 0bf00e1b and hidden loss report at 29828a19. It connects
both diagnostics to the single-arm text renderer. This branch targets
main independently. The integration passed 187 tests. Both copies of
Steering gate and Steering cohort agreed between text, CLI JSON and
Python on the extrema. All four reports agreed with exhaustive
calculations on 276 pairs each. Each request read 24 score files
and verified all 48 trees. The archival evidence including the
integration bundle is in steering-gate-2027-01-01 under Tuldok Research.

Steering gate's remaining mean ranged from −3.109384 (omit 308
and 311) to +12.884629 (omit 306 and 315) millionths of cost saved.
The median favored the other policy. In the earlier grouping study
even the smallest remaining mean stayed positive, while the median
was zero. These checks describe the retained controllers. They do
not measure the probability of success on a new controller.
