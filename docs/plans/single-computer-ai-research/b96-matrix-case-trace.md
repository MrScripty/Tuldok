# B96 · Which seed drove the result for this validation case?

## Before changing the reader

A steering comparison found controller losses hidden by case
averages. A researcher can ask the explicit seed reader for a case.
The saved matrix reader already has the observations but refuses
both --case and --follow. The researcher must recover the arm field,
type, settings, benchmark and metric before switching readers.
On cfed813c the B42 panels have 14, 10 and zero mean regressions.
A successful report must be able to show a case that improved too.

Enable the existing named case and follow choices on verified
validation matrices. Preserve the design order and full rankings.
Show the absolute values and signed gaps by seed, retain both
evaluation and training identities, and give each candidate its
own follow selection. Do not read more trees, change a reading
budget, select test results or recompute scores from rounded output.
Test missing, duplicate and excessive IDs, multiple arms, reversed
seeds, a zero-loss candidate, CLI, Python and discovery.

## Timing decision

On the three trusted B42 archives, compare the original explicit
reader with settings discovered by [B93](b93-comparison-guide.md),
the matrix reader and two direct Python controls. One direct control
uses the same discovery, the other starts with prepared settings.
Use the first and last validation IDs in lexical order, supplied to
all routes. Include locating and verifying the corresponding input
trees. Return both run IDs for each arm and seed, metric, direction,
total mean, case ranks and per-seed values and changes. Separately
check following the worst five, including the empty plume result.

Warm each route, then use all 24 permutations in forward and reverse
order. Time in-process reads through encoding the common answer,
excluding writing the control code. Clear the integrity file cache
between calls. Use Python 3.12, four logical CPUs, 4 GiB memory,
no swap, no GPU and no database. Keep the feature for exact answers
and removal of manual reconstruction without extra reads. Report a
competitive timing win only for a median at least 10% below the
fastest control on both passes per project.
