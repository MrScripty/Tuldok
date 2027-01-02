# B102 · Export a benchmark with its recorded producers

## Protocol before implementation

The new steering cohort needed one completed benchmark with 24 fits.
At b9753ea6, `tu products PROJECT benchmarks/demand --with-inputs
--save-to DIRECTORY` rejected the request. Saving current products with
lineage before selecting the benchmark wrote 658 MiB to retain 7.1 MiB.
Other studies in the project could contain private material.

Support that request in the CLI and Python. Require an explicit
benchmark or the existing single run selector. Resolve committed input
IDs including superseded products. Preserve per-root depth and history
limits and refuse incomplete chains or conflicting product identities.
Keep copying outside the project lock. Never implicitly export a whole
project or change the current selection.

Use both CPU recoveries of the steering project after outcome scoring.
For calibration and transfer in each copy, compare five paired rounds
of the existing two-command export and a direct benchmark export. Alternate
order. Time through successful completion with the same local storage and
project state. Require byte-identical selected directories including
the inventory, exactly 24 evaluations and 24 fits each, and no unrelated
products in the direct destination. Check timing separately from
verification. Target a 10% reduction in median elapsed time in each
condition. This tests Tuldok export overhead, without claiming an
advantage against a different research platform.

## Results on 1 January 2027

**All four conditions passed.** Direct export finished first in
20 of 20 pairs. All 40 destinations matched the corresponding prior
selection byte for byte, including products.json, across 241 files per
directory. The original plan IDs also reproduced both study inventories
through the Python API. Neither path ran training or evaluation.

| Copy | Benchmark | All then select (s) | Direct (s) | Time saved | All then select (MB) | Direct (MB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Study | demand | 3.060 | 0.777 | 74.6% | 715.23 | 6.15 |
| Study | transfer | 2.555 | 0.963 | 62.3% | 746.45 | 37.36 |
| Replay | demand | 2.133 | 0.604 | 71.7% | 715.23 | 6.15 |
| Replay | transfer | 3.016 | 0.654 | 78.3% | 746.45 | 37.36 |

Time includes CLI startup, reading the database, checking products and
writing the export. The separate file-by-file comparison and cleanup
are outside the timer. Sizes sum regular file lengths, including the
intermediate directory. MB uses decimal units. [All paired readings](b102-times.jsonl)
retain execution order. Other processes shared this machine. These
timings depend on how much unrelated work the project holds.

### Repeat

Use the [Steering demand study](https://github.com/MrScripty/Tuldok/pull/762)
at 8b4bf786 with 1,160 products after both stages. Timings used
the implementation in ffe70590, Python 3.12.3, PostgreSQL 16, four
logical CPUs, 4 GiB without swap and hidden CUDA devices. Use a new
temporary directory for each method. Keep it outside the source and
product trees. Set NAME to demand or transfer. The two-command route
temporarily copies unrelated private data.

```sh
tu products "$PROJECT" --with-lineage --save-to "$TMP/all" --json >/dev/null
tu select-products "$TMP/all" --benchmark "$NAME" --with-inputs --save-to "$TMP/subset" --json >/dev/null

tu products "$PROJECT" "benchmarks/$NAME" --with-inputs --save-to "$TMP/direct" --json >/dev/null
diff -qr "$TMP/subset" "$TMP/direct"
```

The first and second commands together form one timing. The third
command is the direct timing. The same export can still be checked
and narrowed offline with the existing readers. A mixed collection
requiring different versions of one input needs separate exports.
