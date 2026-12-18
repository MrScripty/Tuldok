# Equal-duration Lab trials before product changes

[Protocol and timing rules](../brief.md) · [Environment and table conventions](digits.md)

All authors received 7c02c8c5, including the prior findings and the new
decision. Each compiled the pinned native recorder offline and fitted on
the same 20 positive rates from 28 records. Use two Cargo jobs and one
numerical thread. Setup excludes compilation. CPU measures all wrapped
commands, including rejected builds. The original check produced 81
warnings on older definitions. Do not rebuild those campaigns.

| Median seconds [range] | Standalone | Starting Tuldok |
| --- | --- | --- |
| Baseline | 176.98 [168.55–186.24] | 310.03 [309.31–316.25] |
| Second validation | 177.29 [169.05–186.58] | 317.24 [314.84–318.97] |
| Active through independent handoff | 254.55 [238.45–266.84] | 315.60 [263.46–315.96] |

Each route completed 3/3. The candidate must reach 212.38 s to first
result and 190.91 s active after it on the same workload. Use unrounded
values for decisions. Task order follows the digit report. Author plus
recipient active seconds were 266.84, 238.45, 254.55 and 315.96, 263.46,
315.60. After baseline authors reported 0, 0, 0 and 0, 16.15, 2.72 s
unattended. Recipients reported 3.77, 32.49, 15.07 and 42.16, 54.06,
15.03 s. I used their explicit interval corrections over wider elapsed
polling windows and charged other short or uncertain waits as active.
The first standalone recipient estimated four additional five-second
polls. Excluding them would lower the standalone median to 246.84 s.
Elapsed effort remains an estimate. The separate publication retry
overlapped later handoff work after the recipient recorder builds.

| Trial | Tip | Setup | Baseline | Second | Diagnose | Recover | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| l1s | 30b0767173 | 0.27 | 168.55 | 169.05 | 172.06 | 179.53 | 239.13 | 138.43 | 189.18 | 600204 | 111 | 0 | 30299079 | 0 | – |
| l2s | aa65cbb5b1 | 0.24 | 186.24 | 186.58 | 191.24 | 197.70 | 246.48 | 154.62 | 199.22 | 599828 | 126 | 0 | 30292648 | 0 | – |
| l3s | d69d2d6c4f | 0.28 | 176.98 | 177.29 | 182.92 | 191.63 | 246.15 | 143.78 | 192.18 | 601056 | 151 | 0 | 30294048 | 0 | – |
| l1t | ddc208ccd0 | 1.58 | 310.03 | 317.24 | 326.77 | 327.02 | 409.60 | 283.75 | 409.51 | 600448 | 172 | 153 | 30275970 | 434641389 | train |
| l2t | f2e2818848 | 1.57 | 309.31 | 314.84 | 333.63 | 333.67 | 398.15 | 284.74 | 395.53 | 602948 | 179 | 369 | 30274567 | 404483388 | train,train2 |
| l3t | 915d2cab34 | 1.63 | 316.25 | 318.97 | 323.20 | 333.52 | 398.20 | 273.28 | 393.58 | 603220 | 153 | 113 | 30282581 | 374239417 | fits |

| Trial | Tip | Setup | Explain | Replay | Finish | Timed | CPU | KiB | Python | JSON | Work B | Products B | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pl1s | da07ecc2c9 | 0.30 | 14.42 | 132.83 | 200.03 | 110.07 | 196.45 | 603456 | 51 | 0 | 30311505 | 0 | – |
| pl2s | ae13593767 | 0.27 | 11.38 | 152.09 | 210.70 | 114.36 | 206.93 | 601444 | 17 | 0 | 30297511 | 0 | – |
| pl3s | 02bbc46094 | 0.25 | 13.91 | 131.10 | 200.44 | 111.16 | 200.23 | 601104 | 55 | 0 | 30304808 | 0 | – |
| pl1t | 4773e34ff7 | 1.54 | 12.26 | 173.30 | 258.55 | 141.39 | 235.14 | 601296 | 61 | 29 | 30290713 | 217463866 | – |
| pl2t | 2e2b03c24b | 1.54 | 12.90 | 182.77 | 244.82 | 138.13 | 228.69 | 602304 | 64 | 0 | 30285810 | 187297854 | – |
| pl3t | 3ba48a2a7b | 1.63 | 12.32 | 184.53 | 251.41 | 142.04 | 228.32 | 601456 | 9 | 27 | 30291062 | 217463627 | – |

## What consumed the time

Standalone compiled in 132.07, 146.47 and 137.64 seconds while authoring
the evaluator. Generation took 0.55, 0.58 and 0.48 seconds. Fitting and
scoring the first validation panel took under one second each.
All three Tuldok authors also wrote code while building. On 35644ddc
the recorder ended in failure after 128.6, 142.2 and 139.7 seconds.
The first staged study files and the other two changed HEAD. Tuldok
correctly refused to accept changed checkout state, but authors had
no early warning. They repeated compilation in stable checkouts.
The retries including baseline cost 121.69, 103.20 and 96.62 seconds.
Trial l2t also had a CLI option ordering failure before execution.
Its diagnosis mark excludes about 11.4 s writing the diagnostic,
already charged in total active time. Stages can be queued together.

Total author directories without Git or PostgreSQL were 187–188 MB
standalone versus 405–465 MB managed, including failed outputs. Each
managed author wrote definitions. Two used steps and one used three
benchmarks. The largest observed avoidable cost is a wasted compilation.
Keep the approved tree fixed and offer a separate working tree for the
next change. Do not skip input checks, silently move the approved commit
or reclassify draft products as committed.

## Scientific checks

The final absolute gap narrowed on 8/8 matched pairs. None met .001.
Time missed 1% on 8/16 full and 4/16 half cases. Spatial missed 16/16
and 13/16. All 32 final Fourier controls passed their relative limit.
All gains were positive. Separate discrete references mean the study
cannot establish continuum accuracy. Four short axial half-step waves
still missed. See Lab HANDOFF.md at 30b076717 for the signed damping
diagnosis and replay from a clean native bank.

For each author I normalized by grid, harmonic, original rate, step
count, orientation, method and metric. All 360 unique validation and
final observations per author matched scalar mode expectations at
the registered absolute and relative tolerances. I used the fitted
coefficients from validation, initial norm sqrt(n³/2), Euler multiplier
1 − 2a(3 − sum cos q) and scalar learned decay from the registered
formula. This verifies endpoint evaluation conditional on the fits.
The six repeated evaluations of one fixed panel count as one test of
the prediction. No inference from the number of implementations.

## Clean handoffs

All recipients explained narrowing, remaining misses and limited scope
before rebuilding. The shared Git reports rounded values. Recipients
used local repeats and often scalar checks to fill the precision gap.
I compared every recipient's normalized values against the original
private artifacts. Each reproduced all 360 exactly. Those artifacts
were unavailable to the recipient. The standalone variants examined
a spatial correction, a quarter step and a discrete time feature.
Managed recipients tried a sixth-order correction, a diagnostic
consuming Tuldok fits and a quarter step. At a quarter step the short
axial time error reached 4.94% versus 3.78% spatial on validation.
These extensions are exploratory. No original outputs were replaced.

No recipient execution failures. One queried products before training
finished. Assistance comprised the supplied environment, local engineering
guidance, Git, public examples, CLI help and project instructions. No
human interventions or measured model token data.

## Separate publication incident

A subsequent coordinator build of the managed benchmark at fb3da4c
used shell offline settings without forwarding them into the worker's
filtered environment. Rustup attempted to install components in the
disposable home. I cancelled run 186f216ed3b0 at 104.3 s. Its private
.rustup had reached 303 MiB. This breached the offline constraint.
The profile remains isolated and excluded from trials and reuse.
Participant recorder logs show compilation without corresponding download
messages. The harness at 699017d3 uses installed Cargo directly, offline
metadata and the existing cache even in a filtered environment.

The separate clean retry selected installed Cargo directly and forwarded
offline settings. It compiled in 71 seconds without concurrent recorder
builds. At Lab 5e457420e the 288 case measurements exactly matched
standalone. The same worker reported 1,782 matching statistics against
Git and zero repeat jobs. This is a publication check, separate from the
fresh handoffs above. An initial coordinator comparison script repeated
the n prefix in a case key. Corrected it and checked all rows before commit.
