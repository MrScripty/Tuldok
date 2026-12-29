# B35 · Compare several outcomes on the same live fits

## Protocol before changing the reader

At 82164ba4 the offline reader can rank multiple metrics together.
The live case reader repeats checkout, evaluation and input checks
for each outcome. Use the three B20 validation projects at seeds 17
and 29. Clone their archived Git bundles into private storage. Rebuild
all nine producers per project on CPU. Keep the same products during
timing. Rank the candidate against the baseline on all directed metrics
in definition order. Preserve every row, group, count, trace, direction,
selection and lineage record of the individual calls. Recheck each
request after changes. Preserve both existing wire contracts.

Time a complete panel of two pairs with one Python client. Include
JSON encoding and exclude client opening, setup and verification. Run
one warmup and six measured rounds per project before implementation.
Afterward alternate the order of separate and combined calls across
six rounds after warmup. Use CPU 8, CUDA hidden, one math thread and
an isolated PostgreSQL 16 cluster. Require a 2× median improvement on
both six-outcome studies and report decoder timing as a single-metric
control. Separately count product checks. Require identical results
against the original responses, CLI agreement, the same producer IDs
and an independent ranking from raw files. Compare with direct Python
on indexed local outputs with digest checks. Only claim a lead over
that control for at least 10% lower median. Its inputs are preselected
and do not include verification of upstream data and fit products.
Report all misses. These are local machine timings, not researcher
outcomes or a model quality comparison.

## Results on December 29, 2026

Protocol 1658f37f, reader b84a834b. See [rounds in milliseconds](b35-timing.json).
The repeat was run after a keyword argument cleanup. Only compare
columns within the same run. Absolute times varied substantially.

| Two validation pairs | Original serial | First serial / combined | Repeat serial / combined | Repeat direct |
| --- | ---: | ---: | ---: | ---: |
| Decoder, one metric | 82.64 | 34.48 / 34.21 | 32.13 / 34.09 | 0.49 |
| Character flow, six | 2071.89 | 1024.66 / 146.09 | 991.80 / 181.27 | 0.78 |
| Plume, six | 209.87 | 672.09 / 166.48 | 233.24 / 57.43 | 1.00 |

Both six-metric panels cleared 2× in both runs. Product checks fell
from 60 to 10 per panel. The decoder repeated the same single-metric
operation in both slots with ten checks. Direct Python won on all
three. It used preselected files and returned paired scores, case IDs,
differences and producer IDs. It omitted checkout and upstream checks,
traces, summaries and other details. No diagnosis lead over Python
or time saving for a person has been demonstrated.

Every combined response, unpacked by metric, equaled the initial
single responses. All six CLI calls matched the same 26 pages after
checking their CLI metadata. A separate digest-checked file reader
reproduced the rankings, differences and producer pairs. These three
fixtures contain ungrouped rows. Tests also cover exact group pairing,
stale inputs, opposite metric directions and legacy contracts. All
27 run IDs survived the reads and matched the verified exports.

### Replay

The private paired-live-metrics-2026-12-29 archive holds the bundles,
outputs, exact drivers, answers and logs. In an empty scratch directory
copy bench.py and cli.py. Clone the three bundles as projects/byte-decoder
(08b14b3), projects/character-flow (121835f) and projects/plume-world
(c823cc0). Use Python 3.12.3, CPU PyTorch 2.14, an isolated project
home and PostgreSQL 16.15. Set PYTHONPATH to the Tuldok checkout.
For each project connect the CPU interpreter and build its validation
benchmark (span-validation, chars-validation or plume-validation)
with two recipe and evaluation workers on CPUs 8 and 10. Limit each
scope to 3 GiB without swap. Keep the project folders and database
fixed when switching Tuldok versions.

Run `taskset -c 8 python bench.py before` at 82164ba4, then
`taskset -c 8 python bench.py after` and `taskset -c 8 python cli.py`
with the new reader. Use `python bench.py final` on the same CPU to
repeat. Compare new runs against their own initial answers. Fresh
run IDs will differ. For regression checks run unittest on
test_tuldok_project_case_inspection and test_tuldok_project_http
(61 passed), test_mcp_stdio and test_mcp_observer with the locked SDK
(49 passed). The workspace author, reads and approval summary Node
suites passed 39 tests. The next comparison needs to include finding
the right producers and checking whether a case actually worsened.
