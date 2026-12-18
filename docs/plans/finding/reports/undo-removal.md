# Undo a removal without losing the experiment

[Protocol b63416a6](../plan.md#restore-experiment-evidence-after-undoing-removal) · [Lookup exercise](receipt-check.md#looking-up-the-new-experiment) · [Project contract](../../../contracts/project-folder.md)

The store used to erase run and product records as soon as someone
marked a saved definition for removal. Revert restored the definition
from disk but had no record connecting it to the checked files.

At 2e31d855 the existing removal flag governs visibility for both
listings before applying limits. The store deletes history in the same
database transaction that deletes the definition, including import
of an external deletion and discarding a never-saved definition.
There is no extra archive or schema change. A known run ID remains
usable while pending. Hiding a listing grants no security guarantee.

## Reproduction

Use a fresh private profile and a disposable checkout of the first
Digits delivery dafede06a2 for each version. Review the validation
preview and approve the two CPU commands within the experiment budget.
Capture both listings before removal, before revert and after revert.

```bash
tu resume project study.json
tu resume project study.json --build --yes --connect cpu="$CPU" --env DATA="$DATA"
tu runs project --json
tu products project --json
tu remove project steps/neighbors
tu runs project --json
tu products project --json
tu revert project steps/neighbors
tu runs project --json
tu products project --json
tu resume project study.json --json
```

| Tuldok | Initial baseline and neighbors run prefixes | Pending | After revert | Validation | Jobs planned |
| --- | --- | --- | --- | --- | --- |
| 12d03b29 | 9daaf740ea and 773175f53c | Baseline | Baseline | Unchecked | 1 |
| 2e31d855 | 550add24d3 and 0b99b81873 | Baseline | Both | Matched | 0 |

The candidate's run and product listings each matched their own
initial JSON byte for byte. Final was omitted throughout. Git stayed
clean. No rebuild was executed after undo.

## Failures and limits

The original reopen and conflicting save tests lost history. The saved
deletion test already passed. A broader run exposed a circular import
in the first change. Keeping the reference expression with the store
resolved it. The committed candidate passed 55 checks in three groups
of 11, 28 and 16. All three named extension lookups and frozen replays
still agreed. The 25 historical objectives retained all 5,808 comparisons
with zero differences, including 594 shear, 234 transfer, 3,186 wave,
12 text and 1,782 equal-duration comparisons.

Changing the source or damaging a product still requires a job. A
failed cleanup rolls back database changes. If the file was already
deleted during save, restore its exact bytes separately before revert.
Saving the deletion and recreating the same name leaves history empty.
No earlier loss is repaired. Estimates and environment connections
still drop on request. Product files remain on disk. Resolve any
pending removals with this version before downgrading because older
versions assume cleanup already happened.
