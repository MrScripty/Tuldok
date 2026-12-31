# B66 · Find the inputs behind a group of scores

## Decision before implementation

Use the [B57](b57-shared-inputs.md) exports on the same Linux
workstation with cf0916c6 as the reference. The question is which
fits and datasets produced the recorded evaluations. Locate the
benchmark runs in each supplied directory, verify their entire input
graphs and return every run, digest and input edge in canonical ID
order. Give all readers the directory. Include reading products.json
to identify the scores. Exclude finding that directory, installation,
starting Python and human interpretation. This measures one part of
diagnosis. Treat the local archives as trusted, stable inputs.

In an exploratory trial with IDs supplied, one worker per tree
increased median warm times on all four exports and first-read times
on two. Keep the existing hashing schedule. At cf0916c6 each selector
scans the inventory and the final read repeats parsing, graph cycle
detection and field validation even when the original bytes match.
Avoid repeated scans and validation inside one request. Require
two independent reads including root membership, full validation on
changed bytes, no retained metadata across requests and the same
errors for changed files, aliases, ambiguous selectors and cycles.

Measure prior and current Tuldok and direct Python with the B57 serial
and parallel tree checks. Give Python one parse, indexed lookup and
a byte comparison on reread. Include the same UTF-8 JSON result
encoding on all paths. Clear the process file digest cache before
each first read, then immediately time a second complete request.
Keep OS caches warm. Use one untimed warmup order and all 24 orders
of the four methods per directory, then repeat in reverse project
and order sequence. Require exact agreement with the independent
B57 traversal and equality of both Tuldok reports including order.
Use a persistent CPU interpreter pinned to CPUs 4, 6, 8 and 10
with a 4 GiB memory ceiling, no swap and CUDA hidden. Record host
pressure and all times. Treat repeats as observations on one host.

Require at least 10% less median time for repeat inspection of
the 72-fit teacher-start export against the previous version in
both passes. Report each smaller project and first reads separately.
Flag any repeatable slowdown over 10%. For a competitive gain require
at least 10% less median time than the faster direct control in both
passes for that task. Keep that decision separate from an internal
gain. Exercise a changed upstream byte and metadata on copies. Check
both reported errors and recovery with the original bytes restored.

## Results with supplied run IDs collected in Python

At d38ada74 the prior and current reports agreed in order. All
1,600 timed and warmup answers matched after sorting. The 72-fit
teacher-start graph included 145 distinct runs. Each other graph had
nine. Median milliseconds are shown in forward / reverse order.
[Raw nanoseconds and pressure](b66-times.jsonl) include the warmup
at index zero. Each first read resets the process digest cache.
The second inspection reuses stable file digests, never an earlier
metadata verdict.

| Study | Read | Prior | Indexed | Direct serial | Direct parallel |
| --- | --- | ---: | ---: | ---: | ---: |
| Decoder | First | 9.788 / 9.232 | 9.732 / 8.960 | 18.206 / 17.201 | 9.115 / 8.772 |
| Images | First | 19.419 / 18.908 | 19.311 / 18.711 | 30.693 / 30.289 | 18.965 / 18.293 |
| Plume | First | 31.615 / 29.278 | 30.532 / 28.763 | 46.356 / 43.075 | 29.972 / 28.933 |
| JEPA | First | 100.614 / 100.030 | 97.064 / 99.286 | 223.531 / 202.933 | 103.325 / 98.956 |
| Decoder | Repeat | 0.917 / 0.867 | 0.756 / 0.788 | 0.607 / 0.503 | 0.499 / 0.529 |
| Images | Repeat | 0.945 / 0.870 | 0.867 / 0.848 | 0.653 / 0.586 | 0.532 / 0.574 |
| Plume | Repeat | 1.361 / 1.469 | 1.515 / 1.319 | 1.396 / 1.203 | 1.206 / 1.120 |
| JEPA | Repeat | 12.096 / 11.048 | 9.751 / 9.176 | 6.523 / 6.680 | 6.571 / 6.212 |

The repeat JEPA saving of 19.4% and 16.9% cleared the internal
target. No competitive threshold passed. Repeat plume time rose
11.3% on the first pass but fell 10.2% on the second. CPU load
varied during the trial. Other tests ran on separate cores.
Direct Python trusts the graph and skips checking inventory
structure, cycles and directory membership. Both Tuldok versions
ran those checks. The indexed version validated unchanged graphs
once and read the manifest and directory membership twice.
It retained the original manifest bytes during the request, up
to the 16 MiB inventory limit.

Changing the first byte of a dataset or the inventory in each
copy with size and modification time preserved produced eight
refusals. Restoring the bytes reproduced each original report.

Use Python 3.12 with the [B57 inputs](b57-shared-inputs.md),
OLD at cf0916c6, the application at d38ada74 and a new output path.

```sh
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
plan=docs/plans/single-computer-ai-research
systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 taskset -c 4,6,8,10 \
  python "$plan/b66_replay.py" "$OLD" "$SOURCE" "$OUT"
```

## Follow-up decision

The timed clients still parsed the inventory themselves to enumerate
IDs before calling Tuldok. Let the CLI and Python clients request
one entire saved benchmark directly, with an optional inventory digest
from Map. Verify equivalence to explicitly selected roots including
order, reject changed bytes before publication, preserve the 256-run
limit and never mix unrelated benchmarks. Verify the four copies
offline with the application interpreter. Keep this separate from
the timed comparison above.

## Named benchmark checks at 5b64a7ef

Using the application interpreter with an unavailable database,
look up the SHA-256 of products.json for the matching export in
[Map](https://github.com/MrScripty/Tuldok/pull/611). Compare it to
the independently retained export list. Use the
[CLI](../../contracts/project-folder.md#trace-a-saved-result-offline)
and [Python](../../contracts/script-v1.md#trace-a-saved-result)
to trace the benchmark. Require both complete reports to equal
the explicit run ID report and another CLI call with an incorrect
digest to exit 1 with empty standard output.

| Study in Map | Benchmark | Evaluations | Runs including inputs |
| --- | --- | ---: | ---: |
| Full and local attention | span-validation | 4 | 9 |
| Character flow · paired validation | chars-validation | 4 | 9 |
| Plume · paired validation | plume-validation | 4 | 9 |
| JEPA · Starting teacher and student | test | 72 | 145 |

All four reports matched and all four incorrect digests were refused.
For instance the teacher-start check needed one benchmark name in
place of 72 run IDs. It covered the 72 evaluations, 72 recipes and
one shared dataset. No timing or human task claim follows from this
check. A digest taken from an untrusted replacement export cannot
establish that it is the intended copy. The private
diagnosis-inputs-2026-12-30 archive holds the reports, scripts and logs.
