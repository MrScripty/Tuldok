# W52 · Check interactions within a sampling stream

## Protocol before implementation

In W50, two selected initializations each used the same two sampling
streams. W51 showed why the ordinary factorial analysis must refuse
repeated cells. Calling the four combinations independent seeds would
give misleading uncertainty. The selected metric also includes two
readout methods whose rankings can disagree. Averaging them would
answer a different question.

Extend the existing factorial read to keep the two levels of one
explicit recipe setting separate within each seed. Also allow separate
results by a recorded group field, including without an extra recipe
setting. Keep these estimates descriptive. Return all cells and
conditional effects with their evidence. Never manufacture new seed
IDs, pool streams, construct intervals or select an arm. Retain the
ordinary interface and refusals. Require a complete design, disjoint
fit histories, matched case and group keys, no missing scores and one
remaining design across the entire selection. Bound output groups.
Reject comparisons where two levels of the chosen evaluation field
cover different cases or remaining group keys.

Use the retained W50 bundle at 9aa329a0. Build all 65 runs from a
clean clone with hidden CUDA, two single-threaded workers, 3 GiB
total memory, 30 minutes and 3 GB scratch. Keep the training targets
and scores unchanged. Read sharp and ordinary errors separately by
stream and method through Python and CLI. Require identical JSON,
unchanged run records and no new work on replan. Compare each of the
128 cell means to W50's frozen CSV within 1e-9 percentage points.
Check every reported effect against independent arithmetic. Check
that error reductions computed from the cells recover the recorded
first-update and head decisions. Keep the full evidence. This is a
workflow and reproduction test on known observations.

## Results on 29 December 2026

Rebuilt [the first-update study](https://github.com/MrScripty/Tuldok/pull/476)
from the archived Git bundle on 02ce19a5. All 65 runs succeeded.
The new plan requested zero work. The same study again gave
“Duplicate cell for seed 227” without a block. On 704fe021 run

```sh
tu factorial project test sharp \
  --factor weights 227 233 --factor moments 227 233 --factor head 227 233 \
  --block stream 227 233 --group-by method --json
```

Repeat with `ordinary`. See the [Python and reading guide](../../contracts/project-folder.md#repeated-settings-and-evaluation-groups-within-each-seed).
The table shows the effect of changing the head donor on sharp
gradient magnitude calculated via density. Positive numbers below
are **reductions** in error in percentage points. The command reports
signed changes in the original metric. Multiply by −100 to convert.

| Initial backbone | Stream | Head with weights and moments from 227 | Head with both from 233 | Head averaged over all four combinations |
| ---: | ---: | ---: | ---: | ---: |
| 227 | 227 | 6.72 | 3.39 | 6.05 |
| 227 | 233 | 6.02 | 2.40 | 5.94 |
| 233 | 227 | 1.94 | 8.75 | 4.95 |
| 233 | 233 | 0.50 | 5.77 | 5.73 |

W50 asked about changing only the head at the starting state. For
the last row, half the full gain is about 1.25 points. Using the
average 5.73 in place of 0.50 would turn a miss into a pass. The
head met the threshold in three of four blocks. The first backbone
update alone met it in zero. Neither passed the all-block rule.
These results concern the direct comparator. JEPA was held fixed.

### Checks and limits

* The two Python and CLI reports agreed. The text summaries showed
  eight rows each. The independent check traced every cell through
  the evaluation and training runs and compared all 128 cell means
  to the original CSV. The largest absolute difference was zero.
  The 208 effects agreed with explicit differences of those means
  within 1.6e-14 percentage points. Both interfaces left all 65 run
  records unchanged. The W50 tensor and forecast verifier reproduced
  the original report byte for byte. The audit rejected four changes made
  to both outputs together, covering the producer, label order, a
  cell value and a three-way interaction sign.
* The branch passed 61 tests including the CPU wave study. After
  clarifying the text and adding a sign reversal test, all 19
  factorial tests passed. A local integration with PRs 468–477
  passed 42 tests and produced byte-identical text and JSON reports.
  This includes the improved duplicate diagnostic in PR 475.
* Python 3.12.3, PyTorch 2.14.0+cpu and PostgreSQL 16 ran locally.
  The two single-threaded workers initially shared a core.
  After 16 fits I allowed subsequent launches on two cores. The
  build took 633 seconds. No time advantage is inferred.
* The private jepa-blocked-effects-2026-12-29 collection includes
  the bundle, verified products, captures, code and the independent
  arithmetic check. Run `python3 branch/verify.py` there. Repeating
  these selected seeds adds no independent observations. Common
  omissions across all fits still require checking the design.
