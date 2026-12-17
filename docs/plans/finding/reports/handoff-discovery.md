# Unassisted Lab handoffs after measured counts

[Protocol 7d7aab22](../plan.md#observe-complete-lab-handoffs-after-measured-counts) · [Matched task](../matched.md) · [Scoring](../brief.md) · [Previous repeat](checked-repeat.md)

**Two of three pairs passed.** All three authors reported correct
numbers. Neither benchmark author used the [generated table](benchmark-handoff.md).
One recipient stopped at validation. Do not attribute the improvement
to automatic counts. Neither timing gate passed.

| Route | Baseline | Second | Charged active | Observed active | Pairs |
| --- | --- | --- | --- | --- | --- |
| Standalone | 101.06 [95.75–110.93] | 111.31 [101.32–126.37] | 254.87 [234.15–272.04] | 254.87 [234.15–272.04] | 3/3 |
| Starting Tuldok | 205.32 [147.75–216.06] | 221.80 [160.52–226.28] | 679.99 [276.94–1145.18] | 276.94 [264.96–334.06] | 1/3 |
| Previous repeat | 138.40 [137.36–220.37] | 151.02 [148.79–230.92] | 721.99 [283.58–1131.00] | 317.18 [283.58–326.57] | 1/3 |
| ebca841a | 140.78 [131.98–147.91] | 152.21 [143.43–160.02] | 278.86 [270.99–701.23] | 278.86 [270.99–283.45] | 2/3 |

Median seconds [range]. Baseline exceeded the 121.27 ceiling by
19.51 seconds and charged active exceeded 191.15 by 87.71 seconds.
Reproduction took 119.31 [105.74–154.63] from explanation, including
the partial replay, versus 93.42 standalone. Total time including both
setups was 441.74 [424.94–453.38]. Wrapped CPU was 332.60
[323.01–338.37] versus 305.70 standalone. Small samples on one host
cannot establish why costs changed.

## What traveled

Three fresh GPT-6.2 Sol Low authors at Lab 7c02c8c5f used the same
Tuldok archive, with internal plans omitted. Three other Sol Low
recipients received only the respective Git histories, the registered
instructions and installed tools. All explained the finding, limitation
and follow-up before running. No participant received advice on how
to use the changes. Two recipients encountered closed standard input
at confirmation and retried after review. Retain both failures.

1. **Separate JSON.** The first author froze the final benchmark at
   a21486a98. The three benchmarks declared publication tolerances
   without per-case objectives. The author supplied a correct table
   and a nine-producer JSON receipt. The handoff explicitly showed
   `--include-final` and what to expect. The recipient matched all 72
   validation values but left 288 final observations unchecked. They
   interpreted the default and the brief's phrase “after validation”
   as the selected scope. Their replay mark covers validation alone.
   The recipient explicitly disclosed this limit. Charge 600 seconds.
   The experiment cannot isolate wording from the product default.
2. **Prose and executable checks.** The second author froze the checks
   at 0090ad51b. The benchmarks declared absolute per-case objectives.
   Both benchmark authors' logs contain the handoff hint. Neither
   invoked `tu handoff`. The second named the final run IDs and gave
   instructions for exporting each subject. The recipient compared
   all 16 printed gaps and repeated every value with the rebuilt fits.
   The author's unrounded observations stayed local. Direct observer
   comparison found exact agreement on all 360.
3. **CSV steps.** The third author froze the study at 8e2aca1a7,
   invoked handoff and shared an embedded three-file receipt. No
   benchmark count rules applied. The recipient reproduced all hashes
   and all 360 distinct values. The variant repeats the 36 baseline
   values. The combined evidence covers 132 rows, including that overlap.

Each delivery included HANDOFF.md. Disconnected export review found
the JSON and embedded receipts and no structured receipt in the second
delivery. All three `saved-case --summary` calls reported no saved
validation decision. That describes the dedicated note slot correctly,
but leaves the opening view without the authors' explanations.

## Independent numerical checks

The [scalar calculation](sol.md#equal-duration-lab) checked norms and
absolute and relative errors at max(1e-12 absolute, 1e-6 relative).
All authors retained the original fits, passed the 40 discrete
controls and reproduced strict narrowing in both validation and all
eight final pairs. All gains were positive, no norm was below 1e-4
and neither schedule met the joint .001 target in any final pair.
Spatial misses fell from 16 to 13 of 16 and time misses from eight to
four. All three authors repeated their calculations with the original
fits. The fixed final cases support replication only.

The first and third recipients added independent validation comparisons
against one continuum reference. All 72 and 96 measured quantities,
respectively, matched scalar predictions including signed deviations
in the third. The absolute gap narrowed on both harmonics. The first
harmonic changed sign from −.02780 to +.00788. The second recipient
tested 128 quarter steps against their own discrete reference. All
36 new values matched. Both gaps narrowed again, but on the second
axial harmonic spatial error was .03780 and time error .04941.
**A smaller gap can accompany a reversal of the gain.** The second
extension edited shared evaluator code. Return to 180a8caf4 for the
original producer source. No extension evaluated new final cases.

## Attempt records

Use the [standard columns](sol.md#reading-the-measurements). Setup
now includes fetching only the assigned history directly from the
source repository. The previous setup excluded preparing a separate
bare export. The setup numbers are not directly comparable. No new
installation. Every profile built the native recorder once using the
offline cache, one numerical thread and two Cargo jobs. The second
author tried `plan --connect` and connected separately after refusal.
No quantified unattended deductions. Compiles overlapped other work.
Keep unwrapped help, reviews and diagnostics in elapsed time. Recipient
scoring uses the four registered boundaries. Raw marks include extra
diagnostic events. No token counter or human preference measurement.

The [observed timing option](../README.md) measures the failed pair
without changing its review flags. The unchanged default scorer was
checked byte for byte on the prior cohort. The first recipient's 112.66
seconds to partial replay cannot count as full reproduction.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c47 | c6c5569f5c | 11.29 | 147.91 | 160.02 | 170.55 | 171.06 | 249.14 | 101.48 | 168.11 | 601480 | 156 | 312 | 30281477 | 247695665 | 278109174 | 75905868 | – |
| l2c47 | 180a8caf47 | 11.27 | 140.78 | 152.21 | 185.91 | 186.05 | 224.63 | 99.40 | 165.85 | 601436 | 165 | 372 | 30279252 | 247698789 | 278249225 | 75905868 | – |
| l3c47 | 483f39f8c6 | 11.28 | 131.98 | 143.43 | 169.07 | 169.21 | 230.07 | 94.31 | 162.64 | 601736 | 138 | 136 | 30262100 | 247626490 | 277960171 | 75414939 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1c47 | fd8382a60b | 10.73 | 6.92 | 112.66 | 182.22 | 98.16 | 164.49 | 603344 | 121 | 103 | 30304794 | 217477779 | 247824911 | 76341803 | replay |
| pl2c47 | b8cf0aee15 | 10.83 | 7.72 | 162.35 | 195.01 | 107.29 | 172.52 | 601920 | 14 | 124 | 30287423 | 217519131 | 248079615 | 76799027 | baseline-build |
| pl3c47 | 1b067e0806 | 10.69 | 7.98 | 127.29 | 172.90 | 93.48 | 160.37 | 603552 | 69 | 51 | 30278053 | 217456867 | 247777908 | 76241971 | – |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c47 | 453.38 | 332.60 | 0.50 | 23.15 | 78.08 | 6.92 | 105.74 | 69.56 | 283.45 | 701.23 |
| l2c47 | 441.74 | 338.37 | 0.14 | 45.27 | 38.58 | 7.72 | 154.63 | 32.66 | 278.86 | 278.86 |
| l3c47 | 424.94 | 323.01 | 0.15 | 37.24 | 60.86 | 7.98 | 119.31 | 45.61 | 270.99 | 270.99 |
