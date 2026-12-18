# Repeating Lab with the benchmark editor available

[Protocol 7d7fb643](../plan.md#repeat-the-full-lab-workflow-with-benchmark-variants) · [Task](../matched.md) · [Previous repeat](finished-repeat.md) · [Independent panel exercise](benchmark-variants.md)

**All three recipients reproduced the comparison. Two pairs passed.**
The first author reported the wrong spatial miss count. The measured
baseline and active effort still exceeded both ceilings, even before
charging that failure. Keep the original standalone and starting
Tuldok samples separate. Medians and ranges are in seconds.

| Route | Baseline | Second | Charged active | Observed active | Pairs |
| --- | --- | --- | --- | --- | --- |
| Standalone | 101.06 [95.75–110.93] | 111.31 [101.32–126.37] | 254.87 [234.15–272.04] | 254.87 [234.15–272.04] | 3/3 |
| Starting Tuldok | 205.32 [147.75–216.06] | 221.80 [160.52–226.28] | 679.99 [276.94–1145.18] | 276.94 [264.96–334.06] | 1/3 |
| Previous repeat | 133.45 [129.53–147.55] | 141.75 [141.36–158.73] | 291.03 [264.64–708.25] | 288.16 [264.64–291.03] | 2/3 |
| e932b0a8 | 146.41 [139.98–216.46] | 166.85 [156.45–306.74] | 330.84 [291.37–1101.02] | 298.45 [291.37–330.84] | 2/3 |

The registered ceilings were 121.27 and 191.15. Median total time
including both setups was 447.92 [434.43–550.34]. Wrapped CPU was
306.94 [304.56–570.64], compared with 305.70 standalone. No new
installation. Median setup was 1.53 seconds per person. Recipient
reproduction took 108.10 [101.06–126.71] seconds after explanation.
This is the largest median phase after baseline. The authors ran
concurrently. Recipient starts followed each Git delivery. No treatment
effect can be isolated from these small independent samples.

## Scientific review

Three fresh Sol Low authors started with Lab 7c02c8c5f and the public
Tuldok e932b0a8 archive. Methods were committed at 51b07044c, 66685d18e
and ea949488d before their final evaluations. All three used the
registered cases, both fits and the discrete control. Every author
produced 72 validation and 288 final measurements. An independent
scalar calculation with the frozen coefficients checked each norm,
absolute error and relative error within max(1e-12 absolute, 1e-6
relative). Repeated observations on the same cases add no independent
confirmation.

| Final result | Original | Half step |
| --- | --- | --- |
| Passing discrete controls | 16/16 | 16/16 |
| Spatial misses above 1% | 16/16 | 13/16 |
| Time-fit misses above 1% | 8/16 | 4/16 |
| Nonpositive gains | 0/16 | 0/16 |
| Gaps at most .001 with positive gains | 0/8 | 0/8 |

All eight final gaps narrowed. The operators have separate discrete
references at the same duration. These results cannot establish
continuum accuracy. All eight validation controls passed and both
validation gaps narrowed.

The first author reported **28** spatial misses in the handoff.
Their own final report lists **29**. Only three of the 32 spatial
errors are within 1%. They are half-step axial n=26 and 30 and
half-step oblique n=30, all m=1 at original rate .09. The error
changes no numerical observation or primary conclusion. Apply the
[original reporting rule](sol.md#equal-duration-lab) and charge this
author 900 seconds. A receipt can match while the prose is wrong.

## What the authors did

Both participants given a ready evaluator in the earlier exercise
found the panel editor. In the full task the first two authors wrote
their own generation code. Their shell had no bare python command,
causing definition generation and subsequent commands to fail. Both
switched to the supplied interpreter. Neither used tu vary. The first
saved a replay receipt for the two validation arms and final.

The third author ran the original validation against working files.
A required lookup of TULDOK_SNAPSHOT_COMMIT failed. Scratch runs
intentionally lack a snapshot revision. The author switched to optional
metadata, retried validation and froze the method. The native recorder
succeeded three times in 70.4, 68.2 and 68.7 seconds. The retry used
working files. Its plan rejected the prior recorder, data and fits
solely for scratch ancestry even though the retry could never produce
committed evidence. The last build used committed code, where requesting
fresh evidence is appropriate. The recorder sources stayed unchanged.

The third author consulted vary once. There is no evidence of a saved
variant through the command. They created the three definitions in one
pass. The first and third evaluators use one entry point across panels.
The second changes module for the paired comparison. Its new module
would need its own source declaration. The focused study of extending
an existing evaluator proved discovery under that brief. It did not
predict how authors would work while creating the evaluator itself.

## Independent recipients

Fresh Sol Low recipients had only Git, the public Tuldok interface,
the task and recipient briefs and compatible offline tools. They
recorded explanations before rebuilding. Each used their own profile
and store. The observer compared the new products with the author's
values outside the participants' workspaces.

1. The receipt matched all nine output files. The recipient reproduced
   all 360 values exactly and used the scorer. Neither that match nor
   the extension identified the incorrect number in the original prose.
   An assumption that the fit product was named fit led to a failed
   lookup. Reading the outputs revealed weights. The new quarter-step
   check narrowed both validation gaps again, from .009207 to .008548
   and .355173 to .143197. On the short axial wave the ordering
   reversed. The spatial error was 3.78% and the time error 4.94%.
   All 144 validation measurements agreed with a scalar check.
2. Closed standard input declined a build. A retained review file
   blocked the first retry. The recipient reviewed the command, used
   explicit approval and chose a fresh path. They reproduced all 360
   values exactly. The new validation check measured signed log
   amplitude error on the short axial wave. The time fit attenuated
   too much, with endpoint log ratios of −.09675 at the original step
   and −.07403 at the half step. A scalar check matched all 96 values.
   One read requested a result before the process finished.
3. The original run ID was unavailable in the new profile. The
   recipient compared the published rounded gaps and both control
   maxima, then reran the evaluator to check all 360 measurements.
   The observer could also check the original files. This recipient
   independently tried a quarter step on validation. All 36 additional
   measurements matched a scalar calculation. The same short axial
   wave reversed the ranking. The new experiment changed a shared
   evaluator, so future reproduction should use the frozen revision.

All three sets of original observations agreed exactly between author
and recipient. A local branch retains the third recipient's detached
commit. No products, private paths or credentials were added to the
deliveries. All six Git trees were clean at review. These extensions
are exploratory. Human preference remains unmeasured.

## Next action

The author reporting failure repeated a mistake seen in the first
Sol comparison. The machine already has the correct list of misses.
Use that measured list when checking the number that travels in the
handoff. For the separate recorder retry, trace why an exploratory
build asks for committed evidence and what source checks a safe retry
requires. Reusing an unchecked scratch product could conceal an edit.

## Attempt records

Use the [timing and storage conventions](sol.md#reading-the-measurements).
All six runs used the previously installed offline CPU tools with
one numerical thread and up to two Cargo jobs each. No coaching or
unattended deductions. No agent usage meter was available. The short
diagnostic windows record participant marks. The third author's
earlier scratch failure and retry are included in time to baseline.
Only the four scored recipient boundaries enter the timing copies.
All raw marks and failed commands remain in private profiles. The
first author's separate 78-line receipt is excluded from definition
lines.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c41 | 65181ea6bf | 1.53 | 146.41 | 156.45 | 167.45 | 168.77 | 243.85 | 93.36 | 153.52 | 602160 | 171 | 312 | 30284099 | 247697361 | 278106350 | 76709275 | – |
| l2c41 | 7845b807c3 | 1.53 | 139.98 | 166.85 | 166.85 | 178.03 | 258.28 | 92.20 | 152.42 | 601504 | 204 | 314 | 30287201 | 247697378 | 278136689 | 76742043 | – |
| l3c41 | 254de4165a | 1.51 | 216.46 | 306.74 | 307.38 | 307.42 | 379.76 | 238.12 | 417.84 | 602124 | 194 | 393 | 30285604 | 501346080 | 531791379 | 76020560 | baseline |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1c41 | c811a182ea | 1.52 | 8.01 | 116.11 | 201.02 | 92.28 | 151.04 | 602968 | 119 | 114 | 30309589 | 217554403 | 247927312 | 76954675 | – |
| pl2c41 | 4ff53ecb09 | 1.54 | 8.08 | 134.79 | 173.07 | 95.84 | 154.52 | 602540 | 58 | 112 | 30302642 | 217540299 | 247996446 | 76743211 | build-validation-original |
| pl3c41 | 3157232b8e | 1.53 | 12.83 | 113.90 | 167.54 | 94.56 | 152.80 | 602284 | 11 | 131 | 30292500 | 217521995 | 247956995 | 76636715 | – |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c41 | 447.92 | 304.56 | 1.32 | 22.36 | 75.08 | 8.01 | 108.10 | 84.91 | 298.45 | 1101.02 |
| l2c41 | 434.43 | 306.94 | 11.18 | 38.05 | 80.25 | 8.08 | 126.71 | 38.28 | 291.37 | 291.37 |
| l3c41 | 550.34 | 570.64 | 0.04 | 90.95 | 72.35 | 12.83 | 101.06 | 53.64 | 330.84 | 330.84 |
