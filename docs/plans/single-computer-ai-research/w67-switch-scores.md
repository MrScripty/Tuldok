# W67 · When a wider lead hides two worse scores

At d890c694 the [switch comparison](../../contracts/project-folder.md#compare-saved-switches-offline)
printed how the paired gap moved and which alternatives affected its
stability. The arm scores were available only through the structured
report. A negative change in a loss gap can look promising even when
both losses grew.

## Check on the retained JEPA teacher experiment

Use the teacher-start checkout at 593e6c6 and the two independent
product exports for that revision. Test the anchor and the three
switches per alternative. Check directions for both higher and lower
metrics, reversal of arm order, ties and mixed movement. Preserve
the JSON contract and the warning about shared observations.

```sh
tu compare-saved-switches "$PROJECT" "$EXPORT" test sharp_field \
  --arms objective center jepa --factors seed teacher_seed --anchor 97 \
  --average-over future continue turn --majority increase
```

On 30 December, replacing just the student with seed 71 widened the
full teacher's lead from 4.59 to 6.69 percentage points. Full error
rose from 26.05% to 41.52% and center error rose from 30.64% to 48.22%.
The text now shows both means and flags the two increases.

Repeat with ordinary_field, sharp_raw and ordinary_raw. An independent
reader averaged the 128 observations per arm from the exported score
files and compared the printed six-significant-digit scores and strict
direction labels. All 128 rows across four outcomes and two exports
agreed. The two exports had identical text for each outcome. The
sharp_field JSON was byte-identical to the original CLI result.

| Outcome | Both worse | Both better | Mixed or tied |
| --- | ---: | ---: | ---: |
| Sharp density | 11 | 0 | 4 |
| Ordinary density | 11 | 0 | 4 |
| Sharp magnitude | 9 | 1 | 5 |
| Ordinary magnitude | 13 | 0 | 2 |

Counts exclude the anchor. The 15 switches per outcome share a
reference. A direction label gives no uncertainty estimate. The two
new CLI checks failed before the change. All 28 tests passed with
`PYTHONPATH=.:tests python -m unittest test_tuldok_saved_switches test_tuldok_saved_conditions`.
