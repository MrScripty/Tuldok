# B43 · Which cases appear high on several rankings?

## Before implementation

[B38](b38-evaluator-cost.md) ranks by one metric, then finds other
values for the same cases. That cannot find a case outside the first
page which ranks high on two other metrics. At 80a4d6b5 a fresh
decoder profile spent 0.416 s checking product trees. Repeating the
command also repeats Git and database checks and Python imports.

Rank each requested metric separately in one checked project read.
Use independent traces, direction, summary and missing-value handling
per page. Match overlap by case and full group on the visible pages.
Exclude unavailable readings. Report one-based positions including
offset with deterministic tie ordering. Suppress overlap on an
incomplete request. Preserve single-page and comparison results.

Use the three B38 validation studies in a fresh local PostgreSQL 16
profile and relocated storage with CUDA hidden. Ask for the first
five rows of every metric in declaration order, using subject baseline.
Require exact equality to separate CLI reads for every page, including
lineage and traces. Check local Python parity. Independently calculate
all rankings and intersections from the results files. Change one byte
of a fit on a private copy per project and require refusal. Check
every original producer again and require no new launches.

Compare fresh processes running separate current CLI calls, the new
combined call and direct Python starting from a trusted run index.
Include finding the current subject and its input graph, checking the
three full product trees, ranking, matching cases and encoding results.
Give Python the same tree digest code, plus a prepared index with
current flags, run links and expected hashes. Exclude registration.
It can trust the checkout and assume complete ungrouped numeric panels.
Give all methods the same study, subject, metric IDs and page size.
Include package imports with warm Linux and Python bytecode caches.
Use one warmup per method then all six orders on CPU 4, one math
thread, no swap and a 4 GiB ceiling. Keep the one-metric decoder
as a control. Require at least 2x lower median elapsed time than
separate calls on both multi-outcome studies and no more than 10%
overhead on the decoder. Report a competitive advantage only for at
least 10% less time than the fastest alternative. Report every miss.
These are automated diagnosis times on the CPU pilot projects.

Also time the strongest existing single-request shortcut. On these
small complete panels, --show-metric with a limit of 50 can retrieve
every row once, then Python can sort each outcome. This route lacks
individual traces for the other rankings. Include it for the common
numerical answer. Rotate its position through the three-method orders
twice at the beginning, twice in the middle and twice at the end.
