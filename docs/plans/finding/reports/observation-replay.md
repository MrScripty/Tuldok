# Verify a published comparison from a completed rebuild

[Protocol 265a306c](../plan.md#check-a-published-comparison-without-rerunning-the-evaluator) · [Original recipient](full-recipients.md) · [Design](../../../decisions/project-replay-coverage.md#let-a-project-analyze-the-checked-observation-rows) · [Public interface](../../../contracts/script-v1.md#use-matched-benchmark-rows)

**All 360 observations agreed.** The second Lab author at 180a8caf4
shared 16 rounded directional gaps and named the three final producers.
That was enough to check the printed table. The nine additional
evaluator launches by the original recipient tested local repeatability.
They could not verify the unrounded author values. No new evaluation
can recover an absent record of what the author originally saw.

The original profiles still held the products. On separate disposable
copies, restore the original delivered checkout for both. Preserve
the later quarter-step work at ac9b8fff7. In the author profile write
a new file outside Git for review.

```bash
p=projects/surrogate-lab
tu handoff "$p" --validation benchmarks/equal-duration-baseline \
  --validation benchmarks/equal-duration-half \
  --final benchmarks/equal-duration-final > "$out/companion.md"
```

Share only the reviewed companion with the rebuilt profile. Use the
actual companion path in place of HANDOFF.md in its commands. For this
authorized frozen replay run the following from the recipient Git root.

```bash
tu resume projects/surrogate-lab "$out/companion.md" --include-final \
  --observations --json > "$private/check.json"
```

## Evidence

At a3e72eb9 a separate generated receipt already matched every
normalized result digest. Its local file paths allowed analysis after
the comparison. A later export for a subject can refer to a different
run. At d262d613 the same inspection can return the rows it checked.
The private full response grew from 42,553 to 123,452 bytes with
the option enabled. The generated comparison section grew from 7,604
to 7,922 bytes. Neither receipt carries individual scores.

| Selection | Result files | Observation rows | Final coverage |
| --- | ---: | ---: | --- |
| Validation | 6 | 72 | Omitted |
| Both panels | 9 | 360 | Matched |

For both profiles these selections agreed with explicit historical
plans and the files from the nine cited author runs. All nine rebuilt
run IDs differed from the cited runs. Run listings before and after
were identical within each copy. The additional quarter-step products
were outside the selected definitions. No final cases were opened
in validation-only results. Changing one final digest in a disposable
companion gave exit 1 and a final difference. No observation arrays
were returned, including for individually matching files.

The observer compared the full case, group, metric and value entries
from both profiles. All 40 discrete controls met the relative bound.
For each orientation subtract time error from spatial error using
velocity_rel_l2. Subtract axial gain from oblique gain and round to
each printed precision. All 16 gaps agreed. The frozen panel still
had 12/32 time misses and 29/32 spatial misses at 1%. Agreement on
these discrete references cannot establish continuum accuracy or
generalization. A differing digest needs a separate check against
the scientific tolerances.

## Independent use

One fresh Sol Low author and recipient per revision used only public
instructions and private profiles. Each author supplied their own
Markdown around the evidence JSON. Both companions linked all nine
producer runs and contained no individual scores, logs or machine paths.
Both recipients verified the unrounded observations and all 16 gaps.
No participant ran an evaluator or required coaching. All reported
high confidence. Keep the original recipient result separate.

| Tuldok | Author seconds | Companion bytes | Recipient seconds | Extra subject exports |
| --- | ---: | ---: | ---: | ---: |
| a3e72eb9 | 51.07 | 4,017 | 47.53 | 9 |
| d262d613 | 54.03 | 4,650 | 31.61 | 0 |

Seconds run from the start mark through finish, excluding preparation.
In the first pair both readers encountered missing python and jq
commands and recovered with python3. The recipient used CLI help and
the workflow guide, selected three local plans and exported each
subject separately. In the second pair the author recovered from an
unavailable python command and a failed pipe. They documented the
new option. The recipient first looked for HANDOFF.md in the profile
and then found it at the Git root. They used Python when jq was absent.
They opened the summary, checked all rows in a single JSON inspection
and also read a text inspection. Their saved JSON agreed with the
observer's checked rows. The private producer histories remained
unavailable. One attempt per cell with prepared builds cannot establish
a timing advantage or predict discovery by a busy original author.

## Verification and integration

After protocol 265a306c, review the [coverage tests](../plan.md#report-the-scope-of-the-matched-observations)
at 261f993b and the shared verified output at 9319228f. Then review
[analysis on request](../plan.md#return-matched-rows-for-analysis-on-request)
at 3f71db7f and d262d613. Each feature first failed four focused
tests on the prior version. During consolidation a damaged current
trial was refused with a generic error. The corrected diagnostic
identifies the missing original output and run. The current and
displaced damage checks both passed.

The integrated change passed 118 Python tests and 30 JavaScript tests.
Nine focused regressions passed again on the local candidate.
Historical statistics agreed on 5,808 comparisons and 25 objective
lines. The [desktop check](../summary_scope_check.py) on the separate
first Lab delivery showed 360 rows and three unavailable Git summaries
in [Overview](screens/observation-rows.png) at 1366 pixels and fit
the same card at 480 pixels. One receipt request served the card.
The default comparison left the individual values out of the response.
