# Repeating Lab with count checks and working-file recovery

[Protocol 1f944a16](../plan.md#repeat-the-lab-handoff-with-checked-counts-and-working-file-reuse) · [Task](../matched.md) · [Previous repeat](panel-repeat.md) · [Scoring](../brief.md)

**One of three pairs passed.** Two recipients reproduced the whole
comparison. One of those authors misreported a required count. A
different recipient stopped at validation. Neither timing gate passed.
Use median seconds [range] and keep the earlier cohorts separate.

| Route | Baseline | Second | Charged active | Observed active | Pairs |
| --- | --- | --- | --- | --- | --- |
| Standalone | 101.06 [95.75–110.93] | 111.31 [101.32–126.37] | 254.87 [234.15–272.04] | 254.87 [234.15–272.04] | 3/3 |
| Starting Tuldok | 205.32 [147.75–216.06] | 221.80 [160.52–226.28] | 679.99 [276.94–1145.18] | 276.94 [264.96–334.06] | 1/3 |
| Previous repeat | 146.41 [139.98–216.46] | 166.85 [156.45–306.74] | 330.84 [291.37–1101.02] | 298.45 [291.37–330.84] | 2/3 |
| a753e1c6 | 138.40 [137.36–220.37] | 151.02 [148.79–230.92] | 721.99 [283.58–1131.00] | 317.18 [283.58–326.57] | 1/3 |

The ceilings remain 121.27 seconds to baseline and 191.15 active.
Both were missed even before charging failures. Total time including
both setups was 467.14 [425.18–540.72] seconds. Wrapped CPU was
342.51 [333.63–474.94] seconds compared with 305.70 standalone.
Three attempts cannot isolate a treatment effect.

## What the authors found

All three independent GPT-6.2 Sol Low authors produced the registered
72 validation and 288 final observations. They started from Lab
7c02c8c5f and Tuldok a753e1c6. The final products name methods frozen
at 6dc35e47f, 112569c93 and 1e5ff3c73 respectively. The authors made no further
changes to the evaluators or benchmark definitions before delivery.
The [independent scalar calculation](sol.md#equal-duration-lab)
checked every reference norm, absolute error and relative error at
the larger of 1e-12 absolute and 1e-6 relative tolerance.

All eight final gaps narrowed, all gains were positive and neither
endpoint achieved a gap at most .001 in any pair. The largest gap
fell from .972535 to .385846 at n=26, m=2 and original rate .13.
All 40 discrete controls passed including validation. No reference
norm fell below 1e-4. The time fit missed 1% on eight of 16 original
and four of 16 half-step final cases. The spatial fit missed on 16
and 13 respectively. The comparison uses different discrete references
at equal duration. Repeating the fixed cases adds no independent
confirmation and does not establish continuum accuracy.

Only the first author produced a structured count receipt. Its three
counts were correct, including 29 spatial and 12 time-fit misses.
The receipt stayed private. All three delivered executable review
code and prose via Git. The second handoff claimed 12 spatial misses
out of 16 half-step cases and named n30-m1-a13-axial as a pass.
Its relative error was .0130932157. The author's own report lists
it among the misses. Apply the [original reporting rule](sol.md#equal-duration-lab)
and charge that author 900 seconds. One author used the optional
check. The same mistake remains possible when transcribing a list.

## Why one recorder ran twice

No author needed a working-file retry. This sample cannot measure
the effect of the [working-file fix](working-retry.md). A separate
failure cost the second author 78.06 seconds on the first committed
build. While the recorder compiled, the author added three benchmark
drafts with empty objective lists. At completion the command reopened
the whole folder. Import rejected all three drafts. Progress and run
lookup also failed. After the author repaired the definitions, recorder
905b203c was recorded as unknown. Its executable existed but there
was no accepted product. A new build compiled the recorder again
in 73.5 seconds. The two executables had identical SHA-256 hashes.
The author recovered without assistance. The first and third authors
compiled once each and reused those inputs.
A [subsequent diagnostic](run-completion.md) checks the repair separately.

## Independent recipients

The recipients explained the result and its limits before running.
They had the Git checkout, original instructions and installed tools.
No author product store or full-precision values traveled. The first
two compared reported results at the displayed precision and replayed
the numerical checks. The observer compared the new files directly.

1. The first recipient reproduced all 360 values exactly. They wrote a
   local check for the published numbers and used the delivered review
   code on new products. Their validation extension used a separate
   Python script. Both outputs repeated byte for byte.
2. The second reproduced all 360 values exactly. Their first verification
   failed on the handoff's count. They checked the exceptional case,
   corrected the handoff and repeated the check successfully. Keep
   the author's failure and the recipient's success separate. A new
   continuum test initially required 14 decimal places. The recipient
   allowed 12 after differences below 9e-15, without changing the
   calculation or registered replay tolerances.
3. The third recipient matched all 72 validation values but omitted
   the 288 final values. They interpreted the validation restriction
   on new work as covering the unchanged replay too. Their marked
   replay time covers validation only. Charge 600 seconds. An initial
   closed input stream declined the build. The recipient approved
   the saved plan after inspecting it. A separate log inspection had
   a shell syntax error. Neither failure prevented the extension.

All three chose the same validation question independently. What
happens if both endpoints are compared with the exact continuum
solution? For the second axial harmonic the time fit's relative
error against the continuous mode increased from .93158 to 1.94051,
even though error against each discrete reference decreased.
The continuous reference is the original mode scaled by the exponential
of minus 3.2 times the squared wave number in radians per cell.
Using the frozen coefficients and scalar amplitudes matched 40,
72 and 96 reported quantities respectively. The extensions vary in
whether they report absolute errors and include both stencil controls.
This observation covers only the validation grid and fixed duration.

## Attempt records

Use the [timing and storage conventions](sol.md#reading-the-measurements).
Six fresh profiles used the frozen public archive, installed offline
CPU runtime, one numerical thread each and two Cargo jobs per recorder.
Only reachable Git history went to recipients. The clock gap after
setup preceded the first start mark. The isolated preparation harness
check ran at low priority during the cohort and used no training jobs.
The [updated preparation script](../plan.md#isolate-the-assigned-history-in-the-comparison-harness)
was kept separate from all six trials. No new installation, coaching
or agent usage counter. The second author identified 20 seconds of
polling before baseline, outside the active interval. Keep original
marks and all failed commands. Recipient scoring uses start, explain,
replay and finish. No human preference was measured.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c44 | b8cece3431 | 1.59 | 138.40 | 151.02 | 163.48 | 163.61 | 262.69 | 100.11 | 166.63 | 602868 | 182 | 384 | 30272861 | 247700711 | 278052872 | 75810335 | – |
| l2c44 | 758fe5e235 | 1.55 | 220.37 | 230.92 | 237.62 | 237.80 | 306.55 | 176.11 | 306.48 | 602180 | 156 | 375 | 30279991 | 374295030 | 404805459 | 76678687 | fits |
| l3c44 | 36735678b1 | 1.55 | 137.36 | 148.79 | 164.88 | 165.27 | 259.35 | 115.12 | 178.49 | 603956 | 212 | 500 | 30297546 | 217497180 | 247975216 | 75859487 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1c44 | a8823be06f | 1.60 | 7.38 | 126.94 | 159.29 | 102.16 | 167.00 | 603472 | 54 | 0 | 30283849 | 187301884 | 217641560 | 75793287 | – |
| pl2c44 | 0c8a531414 | 1.63 | 9.27 | 149.82 | 231.00 | 104.58 | 168.46 | 602752 | 43 | 117 | 30295035 | 217537344 | 247940063 | 76776258 | verify-replay,test-continuum |
| pl3c44 | 725a51d1a1 | 1.66 | 6.72 | 124.61 | 204.58 | 99.56 | 164.02 | 600276 | 53 | 107 | 30312495 | 217490663 | 247883073 | 76456770 | validation-build |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1c44 | 425.18 | 333.63 | 0.13 | 25.21 | 99.08 | 7.38 | 119.57 | 32.35 | 283.58 | 283.58 |
| l2c44 | 540.72 | 474.94 | 0.18 | 17.43 | 68.75 | 9.27 | 140.56 | 81.17 | 317.18 | 1131.00 |
| l3c44 | 467.14 | 342.51 | 0.38 | 27.91 | 94.08 | 6.72 | 117.89 | 79.97 | 326.57 | 721.99 |
