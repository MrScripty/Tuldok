# Two independent contributions from one handoff

[Plan ca528971](../plan.md#start-parallel-work-from-a-delivered-study) · [Original two pairs](benchmark-evaluator.md) · [Shared instructions](../../../decisions/project-experiment-names.md#start-from-a-delivered-study) · [Agent guide](../../../agent-quickstart.md)

**Both authors found the workflow. Their eight files merged without
edits.** The two earlier pairs each preserved the original results but
could not combine their work without manual intervention. One new pair
demonstrates a viable route. It cannot establish a discovery rate.

## What changed

The previous companion left out the naming instructions that appeared
in the text preview. At 2646c363 both share the advice, using the same
path choices as the directory creator. The handoff now explains the
optional action before the counts. The 7,922-byte Lab companion grew
to 8,441 bytes. The evidence block and counts stayed byte-identical.

Repeat the [same assignment](../plan.md#extend-a-benchmark-while-preserving-its-original-replay)
on two copies of 180a8caf4 with the same 13 retained runs and the
[regenerated companion](observation-replay.md). Both fresh GPT-6.2
Sol Low authors independently invoked `tu experiment` and `tu vary`
without coaching. Both reported high confidence and limited the
claim to the four validation waves. The clocks overlapped.

| Author | Method | Report | Elapsed s | Tests s | Build s |
| --- | --- | --- | ---: | ---: | ---: |
| A | f70fb0f66 | a4fccca96 | 99.422 | 0.16 twice | 4.72 |
| B | c1451af74 | 1466f2af2 | 99.777 | 0.42 | 4.80 |

A reported an invalid hyphenated module placeholder and unavailable
jq. They used the returned module name and read JSON with Python.
B noticed the parent's result name in the first preview and replaced
it explicitly before saving. Both used the companion and CLI help.
Neither ran a failed benchmark. A tested the step size and duration.
B also checked the reference norm using the discrete eigenvalue.

## Review the merge

Each final tip retained all 13 original run records, the same nine
producers, 360 observations and nine measured counts. Each added three
runs. The two Python modules derive the same rates from different
validation configurations. Both agree exactly with the 36 observations
from the earlier quarter-step method at 6713eae36. All four controls
passed. The two absolute gaps narrowed to 0.008548 and 0.143197.
The time fit lost to the spatial fit on the second axial mode. Neither
pair met the joint target. Both implementations reuse the same stencil,
fits, grid and rate.

In another copy of the original profile at merge 66e7f4ba8, six
combined unit tests passed in 0.34 s. Review the two new commands
and three subjects per command with one numerical thread. Time and
disk estimates were absent. Allow 180 seconds around the local
build. The recorder, dataset and both fits were reused. Six new runs
succeeded in 8.69 s. Each again matched all 36 reference values.

| Name after exp_ | Discrete | Spatial | Time |
| --- | --- | --- | --- |
| equal_duration_quarter_91db0cba712c65b4 | f260e9d47 | 589c64278 | edf73e7e0 |
| quarter_step_d2f9cc90802e4012 | ffce55bb9 | 34f5383bf | a9b3d4b4e |

For the [isolation check b91b1e97](../plan.md#check-independent-changes-after-integration)
capture both with `tu handoff` and two validation selections. Commit
only a comment in A's evaluator on a disposable branch at 98853c2fe.
The plan selected only A. The original 360 observations and B's 36
observations still matched. Declining left the run listing identical.
Back at the merge all 72 observations matched with zero jobs.

## Correction and delivery

A's report gave the maximum relative control error as 3.60e-14.
Both files gave 3.5920111145605824e-14, rounding to **3.59e-14**.
The receipt checked all rows and counts but could not catch a typo
in prose. Keep the unedited submissions. In the local review clone
7e12aa366 corrected the note and cited the six runs. At db5ff74eb
HANDOFF.md includes the original receipt and links to the separate
validation receipt. No product changed or needed a rebuild.

The CLI has a preview command. An attempted `tu export --help` was
refused. Use [v1.export](../../../contracts/script-v1.md#local-export-review)
to write the reviewed local snapshot. The full Git preview included
the three source revisions cited by the 15 runs. The snapshot omitted history
and kept the citations. Review flagged 81 project warnings and 66
summaries with missing source revisions elsewhere in this repository.
The verified 9,199,143-byte bundle cloned to a single commit 93054ee
with the same tree as db5ff74eb. No local products were supplied.

## Check both copies

Use the [recipient assignment 326542b1](../plan.md#reproduce-the-integrated-study-on-another-machine-profile)
and [setup](../README.md) on a local clone of the snapshot. Use
2646c363 without internal plans. In each private profile, with a new
output directory outside Git, capture the following from the Git root
after the authorized runs have finished.

```bash
p=projects/surrogate-lab
tu runs "$p" --json > "$out/runs.json"
tu resume "$p" HANDOFF.md --include-final --observations --json > "$out/original.json"
tu resume "$p" docs/quarter-step-validation.md --observations --json > "$out/extensions.json"
tu runs "$p" --json > "$out/end"
cmp "$out/runs.json" "$out/end"
```

From the plan directory run
`python3 merged_study_check.py "$author_out" "$recipient_out"`
on trusted local captures with both product stores still available.
The [check](../merged_study_check.py) opens the specific result files
reported in each run listing, compares all rows by subject, checks
producer provenance, recounts misses and requires exactly one build
of each shared prerequisite. Keep all capture files private. In
disposable captures a substituted observation, changed producer,
omitted final, altered count and duplicate count each failed.

## Fresh recipient

One new GPT-6.2 Sol Low agent explained the original result, changing
references and a proposed continuum check before running. The initial
explanation did not give the quarter-step outcome. The subsequent
report checked both quarter methods and the gain reversal. The
recipient used the supplied CPU and offline Cargo tools, local guides
and CLI help. They reported no missing prerequisites, external help,
failed builds, tests or replay attempts and high confidence within
the tested panel. The profile supplied no older Git objects.

| Event | Seconds |
| --- | ---: |
| Setup after snapshot clone, separate | 1.97 |
| Initial explanation from start | 5.23 |
| Original build including 73.1 s recorder compilation | 91.08 |
| Both quarter-step methods, four shared products reused | 9.36 |
| Replay and interpretation from start | 139.87 |
| New continuum benchmark | 5.17 |
| Finished from start | 196.73 |

These are elapsed times with overlapping tasks. The recipient prepared
the new method while the recorder compiled. Ten existing tests and two
new ones passed. Like author B, they spotted the inherited result
identifier during preview and explicitly replaced it before saving.

The observer verified 15 distinct new producer IDs, exact agreement
on 360 original and 72 quarter-step observations, 15 independently
recomputed counts and only one run for each shared prerequisite.
The files selected at 0e1c81b matched the first replay after all
three additional subjects had run. All 22 runs succeeded. Neither
receipt nor the new validation benchmark required more jobs.

## A limit on the interpretation

The recipient registered the continuum method and tests at 3da50df
before evaluation and reported at 0e1c81b in the isolated snapshot
clone. For the [independent check 00f7c80e](../plan.md#check-the-recipients-proposed-common-reference),
use the two fitted coefficient files and the single-mode multiplier.
For wave vector k, let q = 2πk/24, S = sum(q²), F = sum(q⁴) and
a = 3.2/N for N updates. The initial norm is sqrt(24³/2). Multiply
it by the following factors to obtain the three endpoint norms.

* Continuum uses exp(−3.2 S).
* The stencil uses (1 − 4a sum(sin²(q/2))) raised to N.
* A fit with coefficients w and b uses exp(−3.2 S exp(w F/S + b a S)).
  The spatial fit has b = 0.

The same initial direction is preserved. Absolute errors are therefore
the absolute differences of norms. All 180 observations agreed at the
registered tolerance. The largest absolute discrepancy was 6.87e−14.
All 108 shared observations matched the earlier discrete-reference
files exactly. The three new run prefixes were 9299bc702 for discrete,
68edcf3bd for spatial and 603669595 for time.

| Multiplier | Signed gap at 32 | At 64 | At 128 |
| --- | ---: | ---: | ---: |
| 1 | −0.321055 | +0.091040 | +0.095984 |
| 2 | −0.037591 | −0.005174 | +0.005533 |

Against a common continuum endpoint the absolute gain gap narrowed
then widened for both validation pairs. All 12 gains were positive.
This comparison uses absolute errors and a fixed reference. The
original relative-error comparison used a different stencil endpoint
at each step size. Its narrowing still holds. These four reused waves
cannot establish convergence or predict other cases.

## Regression evidence

Both handoff tests failed on the previous rendering. The final version
passed 34 replay tests and 18 focused editor, experiment and replay
checks with two overlapping tests. Digits retained the same 360-case
response. The historical checks retained all 25 objective outcomes
and 5,808 statistics. One successful independent merge and one fresh
recipient leave the matched productivity findings unchanged.
