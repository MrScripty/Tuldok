# B34 · Compare recovery cost across matched launch rounds

The [rate floor](b30-session-rates.md) in 172f13af accepts only
higher-is-better observations. The restart benchmark measures elapsed
seconds. Turning time into a reciprocal speed can change ratios of
medians with an even number of sessions. The paired mean interval
answers another question. Keep the original positive observations
and support a ceiling on the ratio of medians.

Before testing, fix the following requirements. Use the existing local
session comparison, input inventory and unit of analysis. Accept one
explicit pair of lower-is-better measurements, a positive ratio ceiling
and an expected session count. Preserve every rate check and unrequested
report. Separate strict improvement, inclusive threshold, and individual
misses. Withhold the median on an incomplete panel. An observed miss
still refutes an all-sessions claim. Reject reversed direction, mixed
criteria, missing labels and nonpositive or unrepresentable values.

Test the existing B12 restart records first. For each study and
engine compare Tuldok with both PyTorch and Accelerate independently.
Use the full new B33 measurements when available. Compare their
primary endpoint with a ceiling of 0.90 over all three paired rounds.
Passing both median checks is equivalent to clearing that threshold
against the faster baseline. Require independently calculated ratios
within 1e-12, exact decisions and consistent CLI and Python reads.
Retain original run IDs, response bytes, missing-round refusals and
a no-rebuild check in the local study. Keep these as measurements
of this machine. Three rounds cannot establish a general speedup.

## Results on December 29, 2026

Use [the session comparison](../../contracts/project-folder.md#paired-experimental-units)
with `--cost-ceiling 0.90 3` or `cost_ceiling=(0.90, 3)`. Each
ratio below divides Tuldok's median time by that control's median
time. Smaller is better. Each miss column counts individual rounds
over 0.90 out of three. The test of the two medians can pass while
one or more individual sessions miss.

| Records | Project | PyTorch ratio | Misses | Accelerate ratio | Misses | Both medians met |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| B12 | Decoder | 0.9714 | 3 | 0.9796 | 3 | No |
| B12 | Images | 0.9893 | 3 | 0.9511 | 3 | No |
| B12 | Plume | 0.9780 | 3 | 0.9521 | 3 | No |
| B33 | Decoder | 0.9678 | 2 | 1.0113 | 3 | No |
| B33 | Images | 0.8581 | 0 | 0.7337 | 1 | Yes |
| B33 | Plume | 1.0011 | 3 | 1.1075 | 3 | No |

[B12](b12-restarts.json) measured through the first repeated update.
[B33](https://github.com/MrScripty/Tuldok/pull/473) measured through the
first new update on fresh launches. The change in host conditions
and the different endpoints prevent attributing changes between rows
to a software improvement. On B33 the image result missed the
Accelerate threshold in round three. Reporting only the median would
hide that observation.

## Audit

Two separate Git projects at implementation e879352a each read the
published timings into a local dataset and three subject evaluations.
The single case in each session was recovery. Three metrics held
seconds for the decoder, images and plume. Matching by round preserved
the rotating execution order. Each check used explicit evaluation
run IDs in baseline, candidate order. No trainers were launched by
this reanalysis.

All twelve CLI JSON reports matched Python. Removing the
optional cost fields gave exactly the ordinary paired report. A separate
standard-library check reproduced each ratio, median decision,
individual miss, session label and producer from the original reports
and exported results. Complete CLI responses were 3,368–3,387 bytes.
Requiring an interval with four expected sessions returned status 3
on each deliberately incomplete request. No median decision was
issued. Each observed miss still ruled out an all-round pass.

A fresh clone and separate database and storage reproduced the
estimates, intervals, decisions and incomplete results with four
new producers per project. Each plan requested zero more work.
All 55 focused tests passed. Repeat with an isolated PostgreSQL database in
TULDOK_DATABASE_URL and the repository and tests on PYTHONPATH.

```sh
python -m unittest test_tuldok_session_rates test_tuldok_project_uncertainty \
  test_tuldok_tradeoff test_tuldok_paired_margins test_tuldok_seed_pairs
```

The private restart-costs-2026-12-29 collection retains both Git
bundles, session records, offline checker, original responses and
fresh replay evidence.
