# Which comparisons reach the recipient?

[Protocol at 8f672444](../plan.md#check-which-comparisons-travel-in-git) · [Reader brief](../export-reader.md) · [Decision](../../../decisions/project-export-evidence.md) · [Local API](../../../contracts/script-v1.md#local-export-review)

Two independent readers identified a missing replay receipt and two
sets of conflicting citations in the three [Digits deliveries](frozen-variant.md).
All four exploratory outputs matched the committed rebuilds according
to the authors' retained local records. Neither reader could verify
those links from the delivered Git history alone.

## What changed

At e3c7495a the inventory listed study.json in the second and third
deliveries. It gave no producing IDs for either file. At 05425934
the desktop, CLI and Python show the same committed receipts, split
validation from final and identify whether each producing revision
travels. A snapshot kept the same files and lost the cited commits.

| Delivery | History bytes | Snapshot bytes | Committed replay evidence |
| --- | ---: | ---: | --- |
| 7db4057 | 6,906 | 6,240 | No receipt. Instructions and hashes remain in HANDOFF.md |
| 26f85a2 | 7,190 | 6,504 | study.json with two validation runs and one final |
| ecb33b2 | 7,480 | 6,804 | study.json with two validation runs and one final |

Counting folder.read_folder calls around v1.preview gave two before
and one after for each of twelve previews. The six sources were the
three deliveries, Lab 682810435, Digits 166ca6b and text b959669,
each with and without history. Lab exposed four comparisons, Digits
two and text none. All twelve completed inspection within the documented
limits. A complete scan covers supported files only. The review checks
citations, leaving products, private data and scientific claims unverified.

[History preview](screens/export-evidence.png) · [Snapshot preview](screens/export-snapshot-evidence.png)

## Independent checks

Two fresh GPT-6.2 Sol Low readers worked concurrently with separate
clean copies and the same 240 second allowance. A took 50.71 seconds
and made 16 CLI calls including help. B took 58.38 seconds and made 21.
Both first checked for a default saved case on each copy. None existed.
Both then found the receipts through export review, identified the final
scope and explained the missing ancestry in snapshots. A also checked
project validity. B repeated the previews as JSON. No reported command
failures or coaching. Both expressed high confidence about the inventory
and withheld judgment on reproducibility. No productivity comparison.

Both manually compared prose to receipt IDs. The following additional
check used private author logs. For every validation target the logged
Git run and matching SHA-256 agreed with the run and cases digest in
the committed receipt. Only shortened IDs appear below.

| Delivery | Trial to committed validation run | Final run in both |
| --- | --- | --- |
| 26f85a2 | d7ce55c6 → 33ea1811 and a8a6a41b → ab60f37e | ff33b74a |
| ecb33b2 | da1abbc0 → 06f9d994 and 0bb7c036 → e18102af | 898f6702 |

The next experiment should preserve the observed trial and committed
run pair and matching output digest when the author checks a trial.
Recipients need that evidence without access to private logs.

## Repeat and regression evidence

Use the [offline harness](../README.md) and clean clones named 1, 2
and 3 under CLEAN at the three revisions above. Use absolute paths and
fresh output directories outside the clones. From Tuldok with its
package and CLI on the path, use an isolated GUI profile for the picker.

```bash
TULDOK_TEST_DESKTOP=1 xvfb-run -a python tests/research_workspace_gui.py export "$CLEAN/2/project/tuldok.json" "$DESKTOP"
python docs/plans/finding/export_check.py "$CLEAN" "$OUT" --desktop "$DESKTOP"
```

The [audit](../export_check.py) verified all six bundles and cloned
each. All trees agreed. Histories contained three commits and snapshots
one. Receipt digests, target IDs and revision reachability agreed with
preview. The picker supplied the second pair. Omit the desktop option
to test all three through Python. Snapshot sizes can vary.

Three new tests first failed on missing comparisons. Four focused
checks passed after implementation. The broader export and link run
passed 50 tests. The desktop and service run had one display skip in
36 tests, then passed that case under Xvfb. The replay and measured
export run passed 31. After integration 24 checks passed including
catalog, dependency, permission, recovery and history coverage. The
clean text installation matched both subjects and the saved review
from a 9,812 byte bundle. Desktop and CLI coverage agreed.

All 25 prior objective outcomes were preserved. The retained 594 shear,
234 transfer, 3,186 wave, 12 text and 1,782 equal-duration statistics
had zero differences. These checks preserve earlier misses. No new
scientific evaluation or human preference test was conducted.
