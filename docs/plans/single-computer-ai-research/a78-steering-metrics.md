# A78 · Compare the complete steering panel in one verified read

[Steering cohort](https://github.com/MrScripty/Tuldok/pull/730)
used nine outcomes and nine contrasts on 24 existing controllers.
The proposed single-arm comparison at 0bf00e1b needed two calls,
one for policy changes and one for controls. Both read and verify
the same 48 trees. Keep controls with the changes they qualify.

## Before measuring

Try one bounded request for up to 16 metrics and 16 pairs on saved
seed comparisons. Keep the 200,000 default reading limit, one million
explicit ceiling, per-seed cap, selection limits and verification.
Check the Python contract, CLI, schema and both sides of each bound.
For independent-seed inference check that Holm adjustment covers the
whole requested family, including ties. Never combine separately
adjusted results to simulate one family.

Measure the descriptive steering comparison on a private merge with
0bf00e1b and on the unmodified reader from that commit. Use the same
trusted project, inventory pin and 442,368 reading allowance in both.
Alternate order for six paired measurements on each export after a
warmup. Reverse the initial order for the second export. Use one CPU
and a 1 GiB cap per worker. Time the complete Python reads through
JSON encoding with imports excluded. Record process peak RSS and
response bytes. Keep the wider request if all old levels, rankings,
changes, runs and input records agree, both exports reduce median
wall time by at least 10%, peak RSS stays below 512 MiB and the
combined response is smaller than the two reports. Check failure
on the default allowance and on a changed inventory pin. This
measures a repeated local analysis of one validation study.

## Decision

Keep the wider saved-seed request. The default allowance and absolute
row limits are unchanged. The extra capacity lets researchers keep all
nine comparisons in the same analysis. Only use a larger allowance
after checking how much of the study needs to be read.

The protocol at 9c423868 preceded the implementation at 8a687a19.
Timing used 367d7483, a local merge with the proposed within-arm
reader at 0bf00e1b. This check needs that reader for both alternatives.
The ordinary two-arm comparison works on this change alone.

| Export | Two calls, median ms | One call, median ms | Wall time saved | Peak RSS KiB, split → joint |
| --- | ---: | ---: | ---: | ---: |
| Study | 3,573.56 | 2,524.16 | 29.37% | 53,752 → 58,984 |
| Replay | 3,898.79 | 2,555.01 | 34.47% | 53,724 → 58,852 |

The single call was faster in all 12 measured pairs. Encoded responses
fell from 85,583 to 51,964 bytes per export. The split control used
the original five policy contrasts and four comparisons of the fixed
horizons. It read short and deep reference scores twice. Each call
verified the same 24 evaluations and 24 fits. The joint report agreed
with every field of the two original reports after deduplicating the
shared metrics. This is descriptive analysis. For independent-seed
testing, separate families can give different adjusted probabilities.

All 104 tests passed on the standalone change and 108 passed on the
integration. The new boundary test first failed at the former limit.
Its first expanded fixture used a hyphen in a metric ID. Changing the
fixture to valid identifiers let the reader exercise all 16 metrics
and 16 pairs. Both steering exports agreed between the CLI and Python.
Both rejected the default allowance, a 442,367 allowance and an
incorrect inventory pin. Peak RSS describes these nine outcomes on
the shared workstation. It is not a bound on all accepted panels.

## Repeat

Use Python 3.12 and trusted Steering cohort archives. Each export
directory needs workspace/project, scores, paired.json and controls.json.
Use an independently retained inventory digest. Point the Python path
at the original within-arm reader for split and the combined checkout
for joint. Keep the current [driver](a78_replay.py) in both invocations.
From this checkout on the reference CPU run

```sh
p=docs/plans/single-computer-ai-research
CUDA_VISIBLE_DEVICES='' PYTHONPATH="$reader" systemd-run --user --scope --quiet \
  -p MemoryMax=1G -p MemorySwapMax=0 nice -n 8 taskset -c 6 \
  python "$p/a78_replay.py" "$export_directory" "$pin" "$mode"
```

In the [observations](a78-times.jsonl) round zero warms the cache.
Each process measures one method including serialization. Decoding
the previous answers and comparing fields occurs after measurement.
The steering-metrics-2027-01-01 archive holds the integration bundle,
raw timings, limit checks and test logs.
