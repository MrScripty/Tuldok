# B62 · Which condition changes the winner on one case?

## Decision before implementation

At 08999d2b the offline two-by-two report compares the arms across
seeds and counts cases with a reversal. It does not identify the
two exceptional ordinary families observed in [W70](https://github.com/MrScripty/Tuldok/pull/615)
or show which arm, method and command produced a particular difference.

Support a list of case IDs or the complete case table in the CLI and
Python. Retain paired seed order, individual arm scores, pooled and
split differences, run IDs, metric direction and all verification
limits. Never restrict validation or recalculate the full report on
just the requested cases. Keep old reports identical by default.
Check missing and repeated IDs, reversed labels, shuffled rows,
within-pair cancellation and an invalid unselected case. Make the
operation discoverable from the offline evidence capabilities.

Use trusted copies of W19 and its replay. Check both test widths,
all 64 families and all 12 paired seeds against an independent reader.
Retain strict ties. For the two families with zero ordinary reversals
in W70, distinguish a failure to win learned magnitude from a failure
to lose the derived comparison. Count all 924 subsets by command and
after pooling, keeping a pair together. Compare with the 39 always
reversing families. These are exploratory cases selected on the same
panel. A command contrast can localize a discrepancy. It cannot show
why a particular training run learned it. No training or network access.
Use isolated CPU clients with two threads and a 4 GiB memory limit.

## Results on December 30

The new [case lookup](../../contracts/project-folder.md#compare-saved-conditions-offline)
at 63d705b7 shows that the two ordinary families both **lost JEPA's
advantage on the learned magnitude route**. Across the twelve fitted
pairs direct prediction won on both methods and on both commands.
Keeping only six pairs sometimes changed this for a single command.

| Ordinary family | Future | Learned gap | Derived gap | Reversals in 924 subsets |
| --- | --- | ---: | ---: | ---: |
| 8000030 | Continue | +1.29 | +2.28 | 181 |
| 8000030 | Turn | +4.98 | +4.88 | 0 |
| 8000030 | Pooled | +3.13 | +3.58 | 0 |
| 8000043 | Continue | +11.53 | +5.61 | 0 |
| 8000043 | Turn | +5.23 | +5.29 | 2 |
| 8000043 | Pooled | +8.38 | +5.45 | 0 |

Gaps are JEPA minus direct in percentage points of relative gradient
magnitude error. Positive favors direct training. The learned route
predicts magnitude. The derived route calculates it from predicted
density. The same six paired seeds must favor JEPA on average for
learned magnitude and direct on average for the derived quantity.
Neither case met this rule after pooling. For family 8000030 the best
six-pair pooled learned gap was +0.057 points, very close to a tie.
For 8000043 it was +2.516. There were no exact ties.

### Does a stable pooled ranking hold for both commands?

Count families that met the rule for every subset after pooling.
Then check each command separately within those families.

| Panel | Stable pooled | Also stable on continue | Also stable on turn | Stable on both |
| --- | ---: | ---: | ---: | ---: |
| Ordinary | 39 | 31 | 29 | 22 |
| Sharp | 17 | 11 | 4 | 3 |

On sharp plumes, 14 of the 17 apparently stable families had a subset
where at least one command failed the rule. Pair selection and command
averaging can both hide variation. The same fits and test scenes appear
in many contrasts. This exploratory check neither estimates a population
rate nor attributes the difference to a particular internal mechanism.

### Verification

The comparison confirmed the inventory digests of the original and
replay exports and used their separate Git bundles. Independently,
NumPy recomputed relative L2 errors directly from the prediction and
truth arrays. All 12,288 arm readings across two copies, two widths,
two methods, two commands, twelve paired fits, two arms and 64 families
matched to absolute tolerance 1e-12. Pooled and per-level gaps, seed
order and run identities also agreed. A matrix calculation reproduced
all command and pooled subset counts. The pooled counts match W70.
The original and replay produced identical CSV files.

With a private PostgreSQL database for fixtures, the saved conditions,
offline evidence, saved cases, script v1, saved evidence CLI and saved
switches suites passed 82 tests. Real-data checks used an isolated
network namespace, no GPU and no database. The private archive retains
both exports' reports, comparison tables and checks.

### Reproduce

Use a checkout at the W19 evaluation revision `5d24de06` and its
verified product export. Run the [complete reconstruction](b62_replay.py)
from the application checkout. Columns named for each command and
the pool give the reversal counts. The remaining numeric columns
give the twelve-pair gaps in percentage points.

```sh
export PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES=''
python -m tuldok_project compare-saved-conditions "$PROJECT" "$OUTPUTS" test ordinary \
  --arms objective direct jepa --change method magnitude density \
  --split future continue turn --case scene-8000030 --case scene-8000043
python docs/plans/single-computer-ai-research/b62_replay.py "$PROJECT" "$OUTPUTS" > cases.csv
```
