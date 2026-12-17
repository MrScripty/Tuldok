# Repeat an extension comparison by step

[Protocol a116646f](../plan.md#reproduce-an-extension-comparison-in-a-new-profile) · [Recipient result](receipt-check.md#independent-repeat) · [Contract](../../../contracts/script-v1.md#ordinary-csv-outputs)

Use the first recipient's Git tip 2c623c7cf8 and two isolated homes,
databases and product stores. Follow the validation rebuild and
weighted build in RESULT.md. Leave the frozen final panel alone.

At 9e17afb7, pasting the original comparison failed on missing run
6c5546d2. The recipient had correctly explained that the reader
should substitute local IDs. Looking up both products reproduced
the counts. Supplying the step instead failed with an invalid run ID.

At 908728f2 this command works in both profiles.

```bash
name=exp_weighted_vote_ad35d48b9c1e96ba
tu table project "steps/$name" cases --compare steps/neighbors cases case truth weighted neighbors
```

| Profile | Weighted run | Uniform run | Local review checksum prefix |
| --- | --- | --- | --- |
| First | aebf8d91 | 599e51dc | dcf1caa174a0 |
| Second | 8e03327a | ee4909e6 | ee124aed41a6 |

Within each profile the CLI response matched the manually substituted
version byte for byte. Both returned the weighted CSV digest starting
ad5523203096 and the uniform digest starting aae516c88b55. A separate
CSV reader checked the ordered IDs 1080 through 1439, every label,
the uniform prediction included in both files and the outcome of every
pair against all 18 Python pages. All 360 pairs agreed across profiles.
There were 348 correct on both sides, 11 wrong on both, no gains,
no unpaired cases and one loss. Adding `--outcome regressed --save-review FILE`
selected case 1242, label 1, uniform 1 and weighted 2. Each review
rechecked the local producers. No runs or Git files changed in inspection.

## Why it travels

The table and case note use the build store's current product under the
same lock and visibility rule as product listings. A qualified step
resolves directly without listing history or checking job liveness.
Run IDs and prefixes still identify particular runs. The file reader
checks each product once per table. A current product can predate a
failed build. A committed review still checks the inputs and refuses
that stale result. Use the returned IDs to pin further pages. Earlier
versions require the local ID lookup. No data migration is needed.

Five initial checks failed across Python, CLI and HTTP. A wider run
caught two schema mismatches because publication omits field descriptions.
The guidance now lives in operation summaries. One test expected stale
for a required rebuild. The established refusal is not-ready. After
correction 134 checks passed on the integrated revision in groups of
33, 48 and 53. All 25 historical objectives and 5,808 statistics
matched, with no historical training. These are scripted results.
