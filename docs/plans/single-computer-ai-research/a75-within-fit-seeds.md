# A75 · Compare outcomes on one training arm

## Decision before implementation

The fresh steering experiment on project revision 56af89e0 has 24
fits with the same countdown setup. Each evaluation records five
different policies on the same starts. At 9b3439de the saved seed
reader refuses this complete design because there is only one arm.

Keep existing requests and report formats intact. Let callers opt into
descriptive changes within one arm, including multiple pairs, complete
case alignment, case rankings and follow-up details. Never invent
another arm or assume independence. Require a single complete roster,
matching units and direction, identical case and group keys and the
usual reading budget. Preserve historical recipe checks and optional
verification of fit inputs. Check Python discovery, API and CLI.

Use the two independent saved exports and trusted inventory digests.
Compare all seven contrasts over 24 seeds and four panels against the
separate trajectory verifier. Require per-seed changes, sign counts,
means and leave-one-out ranges within 1e-12, every fit linked and no
changed inputs. Check ranked cases against direct score subtraction.
Test budget refusal, missing coverage and incompatible designs. Work
offline with CUDA hidden and one numerical thread.

## Cost check before timing

The earlier case command returns at most 200 ranked rows. A single
report on one fit cannot recover a mean over 2,048 cases. Measure the
cost of retrieving the same seven contrasts together and separately
with the new reader instead. Use the first export, pin the inventory
and check every input on each call. Ask for three regressions without
follow-up detail. Compare the full change objects including ranks.
Warm each route once, then time four in-process paired rounds in
alternating order on one logical CPU with a 4 GiB limit and no swap.
Include validation and aggregation, exclude startup, printing and
serialization. Report individual times even if batching is slower.
This measures the cost of using this API on one local export.

## Matched results on 1 January 2027

At 811a012d the [CLI](../../contracts/project-folder.md#did-the-same-trained-models-do-better-under-a-different-policy)
and [Python](../../contracts/script-v1.md#compare-policies-within-the-same-fits)
examples ran on the first saved export. For the full check start
with the trusted checkout at 56af89e0. Set PROJECT to its project
folder, copy to the exported scores directory and pin to the
independent SHA-256 for its products.json.

```sh
tu compare-saved-seeds "$PROJECT" "$copy" depth --arms signal clock \
  --metrics intact lookahead drift feedback ceiling --paired-change within-arm \
  --pair intact lookahead --pair intact feedback --pair lookahead feedback \
  --pair drift feedback --pair lookahead drift --pair feedback ceiling \
  --pair lookahead ceiling --limit 3 --follow --verify-inputs \
  --expect-inventory "$pin" --reading-limit 245760 --json
```

Both exports matched independent trajectory replay for 168 per-seed
changes apiece, seven means, all signs and omission bounds within
1e-12. Each command verified 48 trees and linked all 24 fits. Direct
score subtraction confirmed mean regression counts, unanimous losses,
the first three ranks and follow-up differences on the first pair's
selected cases. Both reports had identical change objects.

Four-step feedback gained 0.000219447 over two steps across fits.
All 24 fit means improved. Across starts, **235 of 2,048** had a
worse mean, none on every fit. The largest mean decline was 0.001182
at p718301-104. Six fits did worse there. Selecting a single worst
episode answers a different question.

All 97 tests of saved conditions, switches, case comparisons and
discovery passed together. The first run caught an inconsistent test
fixture with omitted run IDs but leftover directories. Fixing the
fixture preserved the inventory refusal. Ruff passed on changed Python.

The combined request took a median **1.22 seconds** against **5.34
seconds** for seven calls, 77% less elapsed time. It won all four
rounds with identical change objects. Shared verification and parsing
both contribute. Times varied even on the same host. This comparison
covers a warm Python process and local files, without the time a person
takes to reach a decision. See [individual times](a75-cost.json).
Run [the measurement](a75_cost.py) with the project folder, scores
directory and independent inventory pin as positional arguments.
The two pins for this check were

* `716b48a62eed80d7996fdd6af7e8db65be8cd091f41e245f2f8a4a0c1511d39e`
* `1a7b59149bdc80a6d18c95ca9d25d65055da3aa5f8143161f05c2dc65881248b`

### Check with the saved design reader

After merging main at 46c5e9a6, the explicit one-arm command still
requires its setting and value. The saved design route can omit both.
All 171 tests across conditions, switches, cases, condition changes,
matrix studies and the offline v1 contract passed at 473fb08c.

With the proposed inventory diagnosis from PR 721 also present, the
two original steering exports reproduced all seven paired comparisons
and the independent case and trajectory checks. The matrix command
without manual arm settings reproduced the direct calculation in
[B93](b93-comparison-guide.md) on all three reference studies.
The private comparison-integration-2027-01-01 archive holds the checks.
