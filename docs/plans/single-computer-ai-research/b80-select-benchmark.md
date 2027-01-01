# B80 · Keep a steering comparison and its inputs in the Map

The coasting study had 320 current products spanning three study
revisions. Its new benchmark had 64 evaluations against 64 reused
fits. Selecting `--run benchmarks/coasting` correctly refused an
ambiguous reference. Making a smaller copy for the Map required
extracting 64 IDs from the verified report and building 64 arguments.

[Select all saved subjects](../../contracts/project-folder.md#take-selected-saved-runs-to-a-new-analysis)
of one benchmark explicitly. The reference has to match exactly.
A saved subset does not prove that all planned subjects ran. Missing
evidence remains an error when requesting a complete comparison.

```bash
tu select-products "$full" --benchmark coasting --with-inputs --save-to "$scores"
tu verify-products "$scores" --trace-benchmark coasting
```

On the original and independently rebuilt [coasting studies](https://github.com/MrScripty/Tuldok/pull/665),
this produced the same inventory bytes and files as giving all 64 IDs
in inventory order. All 128 product records and their links matched
each source trace. The inventory was 59,429 bytes on the original.
Adding it again to a private copy of the new desktop Map matched all
128 runs and updated zero entries.

The retained library grew from 5,927,530 to 6,145,941 bytes with the
study, backup record and focused graph. We also tested adding complete
inventories to a disposable copy. After adding the timing and reflection
replays it reached 6,560,872 bytes. Adding the full original coasting
export and then its full replay took that copy to 7,149,242 and
7,737,612 bytes respectively. These extra inventories stayed private
to the test copy. The 8 MiB limit remains unchanged. Separate
inventories with overlapping runs still repeat information.

The local map-capacity-2026-12-31 archive contains the measurements.
The selection and Map suites passed 34 tests. Another 32 checks
passed on integration tree b9a423a4 with the origin audit, verified
paired changes and score traces.
