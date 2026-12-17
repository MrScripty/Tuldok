# Independent Sol comparison

[Protocol frozen at 2acbceea](../matched.md) · [Local review](review.md) · [Earlier handoffs](handoff.md)

GPT-6.2 Sol on low reasoning effort, fresh participants throughout.
S used standalone development, T used Tuldok 35644ddc, C used
f4270bde. The authors received the same task brief and scientific Git
history per task. Recipients got the author's committed project, the
brief and installed inputs. No conversation, generated products, previous
trial directories or hints. Each Tuldok session started with an empty
private profile, database and store. The application came from the frozen
Git archive with plan directories omitted. Protocol repositories only
carried history reachable from the assigned revision. No product changes
during collection. No human intervention or participant coaching.

## Reading the measurements

Use the [original score](../brief.md). Times are seconds. Medians show
[min–max]. The baseline ceiling is 1.2 times standalone, the active
ceiling 0.75 times standalone. Use unrounded times for decisions. A
failure charges the full author or recipient budget even if the other
member succeeded. Observed time shows the actual effort including on
incomplete routes. Charged time determines the gate. A short incomplete
session cannot earn a win.

* Setup includes cloning the supplied local repository, private profile
  and server startup where used. Preparing the shared source archives,
  exporting the pinned Git histories, agent dispatch and observer
  audits are outside both clocks. Reused the [installed runtimes](digits.md#how-to-read-the-observations)
  on the same host. No new installation. Native builds count in sessions.
* The first two tables per task show author then recipient marks from
  start. Timed and CPU sum wrapped command wall and user plus system
  seconds, respectively. They include failed commands. KiB is the
  largest reported peak RSS. Failures name nonzero timed commands,
  including deliberate refusals. Untimed work such as help, reviews,
  Git, some checks and failed shell invocations stays in session time.
* Python counts added non-test Python lines. JSON counts added project
  definitions and manifests, excluding separate receipts. Work and
  products are subsets of session bytes. Session includes local scripts,
  builds, outputs and logs, excluding Git and PostgreSQL. PG is reported
  separately after shutdown. Sizes are logical bytes, not peak allocation.
* Pair total includes both setups and both sessions. Diagnosis is the
  author diagnostic window within Iterate. Iterate goes from baseline
  through recovery, Prepare from recovery through the author's finish.
  Explain, Reproduce and Extend partition the recipient session at
  explanation and replay. Extension includes any remaining verification
  and commit work. Recorded marks may lag results or bracket only one
  diagnostic command. CPU and build times overlap these windows.
* Private scoring copies retain the first author mark for each event
  and only the four recipient boundaries used by [measure.py](../measure.py). Two recipients marked
  diagnosis and recovery twice. The raw logs retain all events.
  No scored timestamp was changed. The harness refused duplicate names
  on the unfiltered logs. No inference or token meter was available.
* Launch order rotated within tasks, with starts staggered as slots
  opened. Cache warmth, simultaneous CPU work, model variability,
  reads of engineering guidance and local tool latency confound small
  differences. These are three observations per route on one host.
  Earlier agent timings are separate. The original final cases serve
  only to reproduce fixed decisions, without fresh confirmation.

## Digits

**Both gates missed.** The ceilings were 34.88 and 93.05 seconds.
The candidate shortened the original Tuldok start and reduced median
definition lines from 204 to 82. Standalone still led. Even counting
all mixed sessions at their observed time gives no effort advantage.

| Route | Baseline | Second | Charged active | Observed active | Pairs |
| --- | --- | --- | --- | --- | --- |
| S | 29.07 [19.66–41.01] | 31.03 [29.30–51.73] | 124.06 [123.03–143.91] | 124.06 [123.03–143.91] | 3/3 |
| T | 68.84 [67.74–77.12] | 71.53 [69.53–89.73] | 200.60 [196.64–202.69] | 200.60 [196.64–202.69] | 3/3 |
| C | 38.04 [37.48–57.73] | 44.26 [42.30–69.38] | 1023.28 [989.32–1500] | 195.58 [186.75–204.79] | 0/3 |

**What failed.** All nine authors produced correct science. The three
candidate authors used the trial workflow and rebuilt both validation
steps through Tuldok. All three then ran the locked final comparison
directly in Python, outside Tuldok's evidence history. The route gate
required both stages and the locked comparison on the assigned route.
Charge all three authors. The original brief permits ordinary scripts
and emphasizes validation, so also report the less restrictive reading.
Two of three candidate recipients followed both halves of the mixed
handoff successfully. The third rebuilt the saved validation case and
extended it, omitting final reproduction. Charge that recipient too.
Even accepting mixed routes yields only 2/3 complete pairs, versus 3/3
on S and T. The charges are budget penalties, not minutes spent waiting.

**Science.** Each author began at 3c37ebb. Compared original predictions
to a separate calculation with integer squared distances, training-index
ties and smallest-class voting. Matched validation and final labels and
predictions for all authors and every reproduced panel. The validation
counts were 34, 333 and 349 of 360 for majority, centroid and five
neighbors. Five corrected 18 centroid errors and introduced two. Final
counts were 37, 300 and 339 of 357, with 39 gains and zero losses versus
centroid. No inference about new writers. Eight recipients independently
tried weighting the five votes on validation. Each lost case 1242 with
zero gains. The third standalone recipient used three neighbors and got
352/360 with three gains. All nine tested extensions. These exploratory
results cannot select a new method on the reserved panel.

**Friction.** Median pair CPU was 3.21, 13.11 and 10.90 seconds for
S, T and C. Candidate recipients spent 29.05 seconds from explanation
to replay and 82.86 from replay to finish versus 12.72 and 39.79
standalone. The latter gap matters more than small CLI timing changes.
The third candidate case receipt covered validation alone. It took
two rejected view flag combinations before plain replay. The recipient
saved a reviewed definition after a dirty-source refusal. The first two
candidate recipients hit EOF at confirmation and recovered after review.
The second also encountered reuse of exploratory output, explicitly
requested a new committed run and found that a receipt for older inputs
declined changed code. Two candidate recipients retried a missing generic
Python command with the installed interpreter.

Starting Tuldok authors corrected missing metric directions, an invalid
resource field, plan flags and brittle shell parsing of product paths.
The first and third recipients committed new source after initial
extension builds failed. Standalone participants corrected CSV line
endings, a malformed edit and a guidance pagination mistake. Candidate
authors also corrected a draft control label, a failed shell lookup and
a case preview flag. All retained their initial observations and
failures. No unattended deductions on Digits.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1s20 | b2dff49de0 | 0.02 | 19.66 | 31.03 | 37.23 | 37.36 | 82.25 | 1.12 | 1.07 | 39728 | 91 | 0 | 19956 | 0 | 46329 | 0 | – |
| d2s20 | 320feb83e2 | 0.02 | 29.07 | 29.30 | 41.64 | 41.77 | 92.52 | 1.26 | 1.24 | 42712 | 129 | 0 | 12638 | 0 | 46534 | 0 | – |
| d3s20 | b3ab65ae94 | 0.02 | 41.01 | 51.73 | 60.22 | 60.36 | 111.72 | 1.41 | 1.35 | 39816 | 103 | 0 | 9828 | 0 | 46310 | 0 | – |
| d1t20 | 5f35aa80f8 | 1.25 | 77.12 | 89.73 | 89.73 | 89.87 | 188.97 | 6.30 | 5.26 | 47340 | 198 | 63 | 18415 | 441719 | 917053 | 50232544 | connect,validation-review |
| d2t20 | e9553dd1dc | 1.27 | 68.84 | 71.53 | 74.80 | 85.88 | 162.28 | 12.47 | 11.09 | 47072 | 171 | 204 | 18818 | 473768 | 1468150 | 67419360 | – |
| d3t20 | ba627029dc | 1.35 | 67.74 | 69.53 | 74.59 | 89.88 | 168.43 | 5.25 | 4.62 | 47156 | 173 | 227 | 17970 | 458175 | 1901790 | 50338674 | – |
| d1c20 | 18485e7851 | 1.26 | 38.04 | 42.30 | 53.84 | 54.00 | 135.48 | 5.22 | 4.41 | 53188 | 145 | 84 | 14227 | 44258 | 112901 | 49060300 | – |
| d2c20 | d427501bf6 | 1.28 | 57.73 | 69.38 | 69.38 | 88.19 | 139.25 | 20.70 | 4.27 | 47220 | 104 | 82 | 12470 | 40557 | 94093 | 49060300 | – |
| d3c20 | 50d672e0c4 | 1.38 | 37.48 | 44.26 | 44.26 | 58.53 | 112.90 | 9.36 | 8.72 | 432664 | 101 | 82 | 13329 | 40938 | 105214 | 48897622 | – |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pd1s20 | 7fb4ac8f38 | 0.02 | 7.47 | 21.68 | 61.47 | 1.86 | 1.81 | 40380 | 29 | 0 | 12697 | 0 | 48742 | 0 | rejected_weighted_final |
| pd2s20 | 177db595f7 | 0.02 | 7.16 | 19.88 | 80.46 | 2.02 | 1.97 | 42776 | 28 | 0 | 15978 | 0 | 71958 | 0 | – |
| pd3s20 | 6e85ab237c | 0.02 | 7.43 | 15.21 | 52.32 | 1.90 | 1.86 | 42356 | 49 | 0 | 13549 | 0 | 52143 | 0 | – |
| pd1t20 | 484b3537b1 | 1.28 | 8.01 | 27.63 | 88.74 | 5.46 | 4.75 | 47492 | 43 | 56 | 23465 | 511112 | 1045626 | 50470115 | weighted_validation |
| pd2t20 | e78069dc5f | 1.35 | 6.71 | 27.32 | 109.26 | 8.62 | 7.76 | 46980 | 111 | 76 | 27342 | 542207 | 2154192 | 67738851 | – |
| pd3t20 | 5b05d0100d | 1.41 | 8.29 | 31.30 | 95.96 | 9.37 | 8.49 | 47184 | 53 | 64 | 23718 | 541088 | 1998726 | 50372975 | extension |
| pd1c20 | aca91edd95 | 1.30 | 9.17 | 38.22 | 89.32 | 5.49 | 4.79 | 47540 | 42 | 37 | 18819 | 47048 | 94092 | 49027338 | replay-build |
| pd2c20 | a9b0ccdce8 | 1.33 | 8.96 | 29.20 | 123.28 | 7.26 | 6.63 | 47068 | 36 | 37 | 17001 | 61228 | 109025 | 49060303 | validation |
| pd3c20 | 04e1ad4012 | 1.41 | 7.00 | 37.31 | 120.16 | 10.21 | 10.00 | 432912 | 29 | 31 | 17914 | 45115 | 86111 | 49043752 | replay,replay_retry |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1s20 | 143.76 | 2.88 | 0.14 | 17.70 | 44.89 | 7.47 | 14.21 | 39.79 | 124.06 | 124.06 |
| d2s20 | 173.02 | 3.21 | 0.13 | 12.71 | 50.74 | 7.16 | 12.72 | 60.58 | 143.91 | 143.91 |
| d3s20 | 164.08 | 3.21 | 0.14 | 19.35 | 51.35 | 7.43 | 7.78 | 37.11 | 123.03 | 123.03 |
| d1t20 | 280.24 | 10.01 | 0.14 | 12.75 | 99.10 | 8.01 | 19.62 | 61.12 | 200.60 | 200.60 |
| d2t20 | 274.15 | 18.85 | 11.08 | 17.04 | 76.40 | 6.71 | 20.61 | 81.94 | 202.69 | 202.69 |
| d3t20 | 267.15 | 13.11 | 15.29 | 22.13 | 78.55 | 8.29 | 23.01 | 64.66 | 196.64 | 196.64 |
| d1c20 | 227.35 | 9.20 | 0.16 | 15.96 | 81.48 | 9.17 | 29.05 | 51.09 | 186.75 | 989.32 |
| d2c20 | 265.13 | 10.90 | 18.80 | 30.46 | 51.06 | 8.96 | 20.24 | 94.08 | 204.79 | 1023.28 |
| d3c20 | 235.86 | 18.72 | 14.27 | 21.05 | 54.37 | 7.00 | 30.31 | 82.86 | 195.58 | 1500.00 |

## Equal-duration Lab

The candidate took 145.87 seconds to baseline versus a 121.27-second
ceiling. All three candidate authors used Tuldok on the reserved panel.
The active ceiling was 191.15 seconds. Both gates missed with or
without charging the reporting and replay failures. Median pair CPU
was 305.70, 474.25 and 351.41 seconds on S, T and C. The largest median
phase gap after baseline was recipient reproduction, 132.77 seconds on
C versus 93.42 on S. Native compilation overlaps reading and coding.
No post-baseline unattended deductions were claimed.

| Route | Baseline | Second | Charged active | Observed active | Pairs |
| --- | --- | --- | --- | --- | --- |
| S | 101.06 [95.75–110.93] | 111.31 [101.32–126.37] | 254.87 [234.15–272.04] | 254.87 [234.15–272.04] | 3/3 |
| T | 205.32 [147.75–216.06] | 221.80 [160.52–226.28] | 679.99 [276.94–1145.18] | 276.94 [264.96–334.06] | 1/3 |
| C | 145.87 [133.17–216.99] | 158.16 [146.21–235.54] | 365.20 [303.54–1097.20] | 308.57 [303.54–365.20] | 2/3 |

**What the evidence supports.** Authors started at 7c02c8c5f. Every
one reproduced strict narrowing in 8/8 pairs. No endpoint achieved
both positive gains and a gap ≤ .001. This compares two discrete
operators at matched duration. It does not establish continuum
accuracy. Time-fit misses above 1% fell from eight to four of 16
and spatial misses from 16 to 13. No weak norms, failed discrete
controls or nonpositive gains. The shorter axial wave at n=26,
a=.13 got worse on the time fit even as the directional gap narrowed.

An independent scalar check used the original native fits, lattice
Fourier amplification and analytic norms. Compare each direction,
endpoint, grid, wave number and original rate for the spatial, time
and discrete methods. Each contributes a reference norm and absolute
and relative errors. The two validation pairs give 72 numbers. The
eight final pairs give 288. Check the larger of 1e-12 absolute and
1e-6 relative. The audit also compared recipient values with retained
author files. Recipients themselves had only Git and rebuilt products.

**Reporting failures.** The first T and C authors each delivered
12/16 spatial misses at half step. Their own machine reports contained
the correct 29 misses across both endpoints. Both independent recipients
caught and corrected the discrepancy. At n=30, m=1, a=.13, axial
half-step relative error was 0.0130932157, above .01. Charge both
authors because the protocol explicitly required reporting learned
misses. The correction changes no measured value or primary decision.
The second T recipient explained the final decision, then reproduced
only validation before extending it. Charge that recipient.

**Work lost to changes during execution.** The first T author edited
a tracked Python file while the native recorder was compiling. The
third T and C authors committed their new evaluators during compilation.
The recorder's declared sources were unchanged. Tuldok rejected all
three completed builds. Recorder runs lasted 70.2, 80.0 and 84.5 seconds.
The respective replacement commands, including downstream work, took
79.07, 80.71 and 82.52 seconds. Retain all of these costs. The third T
author recorded 58.02 seconds waiting before baseline. That interval
falls outside the active score. Baseline and total still count it.

**Other recovery.** The third S author diagnosed a validation miss,
then hit a tuple versus list mismatch in replay verification. Fix
7b103d68a compared both serialized representations. The original
calculation and failed replay were preserved. Use the first diagnostic
pair for the phase boundary. The later 1.27-second recovery remains
in preparation time. The first S recipient and first C author had to
source the shell timing function. The first C recipient encountered a
closed confirmation prompt. The second C author located a report CSV
through products after the table command refused it. Their recipient
fixed target placement in the supplied build example and a leftover
argument in the quarter-step extension. The second T recipient saw
81 existing project warnings.

**Extensions on validation.** The first S recipient compared against a
single semidiscrete reference. The spatial fit beat the time fit on
all four waves at both schedules. The second S recipient tested a
continuum reference. Both gaps narrowed even though the short axial
time error rose. The first T extension worsened seven of eight cases.
The second T quadratic correction worsened every short wave. The first
C recipient checked 128 intermediate observations, finding the short
axial time error first exceeded 1% at durations four and five in
original step units. The second C recipient tried quarter steps. The
short axial time error fell to 4.94% but the spatial error fell further
to 3.78%, reversing the gain.

The third S recipient also tried a common continuum endpoint and
reproduced the larger short axial error. An initially overstrict new
test was aligned with the existing discrete control tolerance. The
third T recipient mixed orientations. All four relative errors fell
while the second harmonic's absolute time error rose. That recipient
reported incidentally seeing other compiler processes in a process
listing, with no use of other results or inspection of other folders.
The third C author independently recompiled the recorder for replay
(72.55 seconds) and repeated the original validation endpoint in the
matched panel. Their 396 comparisons include 36 repeated measurements.
The third C recipient found both gaps narrowed with a shared continuum
reference, even as axial stencil error rose on both harmonics. Their
72 new observations repeated exactly. All original numbers from the
nine authors agreed with the scalar check. Eight recipients matched all
360 distinct observations exactly across isolated profiles
on the same host. The second T recipient matched the 72 validation
numbers. All extensions were exploratory and used validation only.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1s20 | 49fa10c17b | 0.32 | 95.75 | 126.37 | 136.41 | 136.45 | 212.43 | 74.64 | 134.42 | 603828 | 119 | 0 | 30291999 | 0 | 187401914 | 0 | – |
| l2s20 | f93efa9aaf | 0.31 | 101.06 | 101.32 | 115.57 | 115.74 | 190.43 | 81.62 | 146.75 | 605864 | 173 | 0 | 30293074 | 0 | 187375140 | 0 | – |
| l3s20 | e0cce9163c | 0.31 | 110.93 | 111.31 | 122.16 | 122.20 | 183.55 | 90.08 | 162.89 | 603440 | 110 | 0 | 30286443 | 0 | 187393130 | 0 | final-replay |
| l1t20 | e8962320ed | 1.58 | 216.06 | 226.28 | 230.66 | 239.25 | 304.94 | 168.57 | 290.91 | 604952 | 194 | 390 | 30283736 | 374295993 | 404726823 | 76766634 | baseline-build |
| l2t20 | f3665b77b7 | 1.65 | 147.75 | 160.52 | 171.71 | 172.47 | 227.74 | 123.66 | 189.66 | 602876 | 170 | 420 | 30286577 | 247682444 | 278098014 | 77299119 | – |
| l3t20 | 52069ebaa0 | 1.62 | 205.32 | 221.80 | 232.47 | 232.80 | 293.89 | 179.48 | 316.86 | 604132 | 164 | 315 | 30281232 | 434686061 | 465190629 | 76758808 | fits |
| l1c20 | 93756262b4 | 1.57 | 133.17 | 146.21 | 181.65 | 181.69 | 244.53 | 107.45 | 167.68 | 604040 | 177 | 372 | 30288346 | 308086223 | 338529701 | 77634985 | – |
| l2c20 | 13d6df0b55 | 1.62 | 145.87 | 158.16 | 169.43 | 170.25 | 249.57 | 101.37 | 170.16 | 603736 | 143 | 206 | 30275404 | 277804802 | 308142543 | 75890095 | – |
| l3c20 | 0011f43986 | 1.67 | 216.99 | 235.54 | 235.54 | 235.77 | 363.60 | 257.92 | 456.23 | 603844 | 170 | 390 | 30308142 | 434697145 | 622157603 | 76783384 | fits |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Session B | PG B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1s20 | c425e3fc45 | 0.31 | 7.14 | 95.36 | 155.37 | 75.06 | 134.21 | 602724 | 70 | 0 | 30308482 | 0 | 187439607 | 0 | – |
| pl2s20 | cbaf0a60aa | 0.33 | 7.66 | 109.37 | 165.50 | 89.59 | 161.42 | 602148 | 91 | 0 | 30309163 | 0 | 187405068 | 0 | – |
| pl3s20 | e152859314 | 0.34 | 7.90 | 101.32 | 161.52 | 79.54 | 142.81 | 601676 | 28 | 0 | 30294400 | 0 | 187402873 | 0 | extension-tests |
| pl1t20 | 3ef4ed0a7b | 1.69 | 7.86 | 157.94 | 245.18 | 115.70 | 183.34 | 603184 | 51 | 202 | 30304640 | 247752504 | 278174677 | 76807596 | compare |
| pl2t20 | b813f89b68 | 1.68 | 10.14 | 123.74 | 184.97 | 116.63 | 184.05 | 600696 | 61 | 188 | 30303863 | 217467610 | 247828070 | 76430399 | – |
| pl3t20 | 4504192314 | 1.66 | 6.40 | 117.50 | 188.36 | 104.93 | 169.23 | 602216 | 48 | 104 | 30296054 | 217523344 | 247930714 | 76790847 | – |
| pl1c20 | ef272f208e | 1.66 | 7.31 | 146.48 | 197.20 | 114.19 | 176.69 | 599608 | 23 | 124 | 30297471 | 217747175 | 248387069 | 78118324 | rebuild,handoff-check |
| pl2c20 | 26fe77fb97 | 1.62 | 8.60 | 141.37 | 199.83 | 105.94 | 181.25 | 601504 | 72 | 50 | 30290451 | 247654347 | 278003242 | 76733503 | replay-build,quarter-build |
| pl3c20 | a80143c880 | 1.64 | 7.33 | 113.14 | 218.59 | 100.99 | 164.87 | 603664 | 71 | 124 | 30305883 | 217540836 | 247930044 | 76872767 | – |

| Pair | Total | CPU | Diagnosis | Iterate | Prepare | Explain | Reproduce | Extend | Observed | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1s20 | 368.42 | 268.63 | 0.04 | 40.70 | 75.98 | 7.14 | 88.22 | 60.00 | 272.04 | 272.04 |
| l2s20 | 356.57 | 308.17 | 0.17 | 14.68 | 74.69 | 7.66 | 101.71 | 56.13 | 254.87 | 254.87 |
| l3s20 | 345.73 | 305.70 | 0.03 | 11.27 | 61.36 | 7.90 | 93.42 | 60.21 | 234.15 | 234.15 |
| l1t20 | 553.39 | 474.25 | 8.59 | 23.19 | 65.69 | 7.86 | 150.08 | 87.24 | 334.06 | 1145.18 |
| l2t20 | 416.04 | 373.71 | 0.76 | 24.72 | 55.27 | 10.14 | 113.61 | 61.23 | 264.96 | 679.99 |
| l3t20 | 485.54 | 486.09 | 0.33 | 27.48 | 61.09 | 6.40 | 111.10 | 70.86 | 276.94 | 276.94 |
| l1c20 | 444.96 | 344.37 | 0.04 | 48.52 | 62.84 | 7.31 | 139.17 | 50.72 | 308.57 | 1097.20 |
| l2c20 | 452.64 | 351.41 | 0.83 | 24.39 | 79.31 | 8.60 | 132.77 | 58.47 | 303.54 | 303.54 |
| l3c20 | 585.51 | 621.10 | 0.23 | 18.78 | 127.83 | 7.33 | 105.82 | 105.45 | 365.20 | 365.20 |

## Recommendation

Use standalone for a quick start. Tuldok helped preserve competing
experiments, review individual failures and check deterministic
validation files from Git. It still costs more effort to extend the
research. These data establish neither human preference nor a causal
effect of changing the model.

**First repair.** Keep a completed command's approved source revision
and check relevance of later edits using the same dependency evidence
that determines whether an existing product can be reused. A user
should be able to write an unrelated evaluator while a recorder compiles.
Retain exact approval and source checks before launching each command.
Reject changed inputs and uncertain comparisons, keep historical
provenance and require fresh review before launching subsequent work on
a changed revision. This addresses three real lost builds. It cannot
alone close the independent handoff gap.

**Evidence gap.** A validation receipt could match every byte yet say
nothing about the final comparison. Deliver the selected decision with
named supporting runs, controls and machine-derived counts. Let a
recipient see which claims were actually replayed. Test the distinction
with a missing final panel and a misreported threshold count. Neither
the original authors nor their recipients should need to count exception
IDs by hand.

## Audit the comparison

For each task and route, use the three trial names in the tables as
keys in the [review file](../README.md). The peer name adds a leading
p. Use true for baseline and second throughout. Set author false for all
three C digit authors and the first T and C Lab authors. Set recipient
false for the third C digit recipient and the second T Lab recipient.
Leave all other flags true. Use empty wait lists except for the
documented third T Lab author pause. The scoring window starts later.
Use copies of the retained private timing records with the recipient
mark filter above and the first diagnosis and recovery on l3s20. Keep
the original files. Run the scorer once per task and route. Phase
columns on failed pairs describe actual recorded work. They do not
substitute for failure charges.
