# B72 · Which regressions have intact recorded inputs?

## Protocol before implementation

At b487bbfb, flipping one byte of a fit in each disposable B42
export left the ordinary saved seed ranking unchanged. The decoder,
image and plume comparisons reported 14, 10 and zero regressions.
Their reports correctly marked fit lineage unverified. A separate
benchmark input audit refused the damaged fit. Repair restored all
three audits. A researcher needs one way to request both checks
against the same inventory.

Offer an explicit check in Python and the CLI for one or several
metrics. Require a complete recorded input graph from every scored
evaluation, verify each distinct output tree once, and compare the
declared inputs of each fitted recipe with its recorded links. If
a fit predates the evaluation, compare the run definition including
resolved settings at both commits. Fail on missing or mismatched
evidence. Preserve partial exports for ordinary descriptive use.
Optionally require a separately recorded SHA-256 of products.json.
Reject a changed inventory even when the change affects only an
upstream record. A result cannot attest to who made the inventory,
actual trainer execution, independence, or the correctness of a study.

Check both API forms and CLI output, damaged inputs, unrelated trees,
partial copies, stale settings, legitimate evaluation-only changes,
a shared dataset, input links and concurrent metadata changes. On the
three CPU pilots verify exact results and run identities before and
after damage to temporary copies. Preserve the source checksum lists.

## Comparison before timing

Give every method a Git project, trusted complete export, benchmark,
metric and arm specification. Use B58's NLL, energy and endpoint
comparisons at limit 200. Require the same seed assignments, ordered
regressions, counts worse on every seed and exact run identities for
every contributing output. Include discovery of the historical Git
definitions, inventory parsing and verification of the full chain.
Compare the existing two Python calls, the new combined request and
a direct Python control for these known inline recipes. Test serial
and parallel hashing on the direct path. For all controls verify the
same bytes, including evaluation trees, and require refusal on damage.
Keep times for clean runs only. Exclude creating the readers, copies,
installation and interpreter startup. Record setup separately.

Use CPython 3.12, CPUs 4 and 6 with 4 GiB, no swap, hidden CUDA,
warm filesystem caches and fresh per-request state. Warm each method
once, then run all 24 method orders per study. Record every answer
digest and elapsed time. A speed advantage requires at least 10% less
median time than the faster direct control. Apply that threshold
separately against the earlier workflow. Flag slowdowns over 10%.
Treat these as repeated software checks under shared load. They
cannot establish researcher task time.

## Additional checks before replay

The first timing series shared CPU affinity with regression tests.
Keep it and repeat once on the same cores after those tests exit.
Report both, including misses. Avoid timing inferences across series.

The W19 twelve-pair replication and replay each have a v1 product
export and their own runs.json. Require explicit refusal of the
unlinked originals. In fresh copies test whether the recorded run
IDs, subjects, references, commit, success and scratch flags agree
for every product. Use only their recorded input links, without
inferring any relationship from names. Require matching checksums
before and after. Verify all 49 trees in each linked copy and compare
the ordinary and sharp rankings with the original descriptive results.
Check reversed logs across the two copies, disagreement on identity
and a changed probe. Leave the originals unchanged. Treat attachments
as historical evidence from trusted files. Do not attach a checkpoint
or infer fit independence.

## Results on 30 December

Run the [reader](b72_replay.py) from the repository root with
the original B42 study directories, assertions enabled and an unused
output path. The [measurements](b72-times.jsonl) label each series
and store one common answer digest per study per series. Every call
had to return the same encoded answer. The first time in each list
is the warmup. These are median milliseconds over the remaining 24
calls. Setup covers the Git clone and copy of the export once per
study. The second series still shared the workstation.

```sh
PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0 \
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 4,6 python3.12 \
  docs/plans/single-computer-ai-research/b72_replay.py "$B42" "$NEW"
```

| Series | Study | Setup | Separate | Combined | Direct | Direct with read-ahead |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Decoder | 87.0 | 76.61 | 65.34 | 53.14 | 40.58 |
| 1 | Images | 224.2 | 76.22 | 75.64 | 59.52 | 56.88 |
| 1 | Plume | 78.1 | 89.85 | 86.20 | 72.71 | 73.24 |
| 2 | Decoder | 42.6 | 37.88 | 37.40 | 25.53 | 22.91 |
| 2 | Images | 221.1 | 54.64 | 53.21 | 41.43 | 39.53 |
| 2 | Plume | 75.1 | 76.29 | 74.23 | 59.62 | 58.99 |

All 600 answers including warmups agreed. Each comparison covered
four evaluations, four fits and a shared dataset. All four methods
identified each damaged fit and dataset in separate trials, giving
24 refusals per series. All recovered after repair. Checksums for
358 source files remained unchanged.

Only the decoder in series 1 cleared the improvement target over
separate calls. The combined API took 19–61% longer than the faster
direct reader in series 1 and 26–63% longer in series 2. Every study
missed the competitive target in both series. The direct readers
assume trusted single-commit studies with inline settings. They share
Tuldok's tree hashing and use one Git batch. A useful follow-up is
to time historical document lookup separately from hashing. These
measurements cover the Python implementation before the final CLI
duplicate option check and minor unpacking edits in 841b018a.

## Historical JEPA comparison

The [earlier seed study](b58-seed-metrics.md) used descriptive
scores. The strict check rejected both unlinked W19 exports.
A one-off local script matched all 49 records in each trusted history
and published new copies with their recorded links. Swapped histories
and a changed commit failed matching. The comparison checked 24
evaluations, 24 fits and one dataset in each copy. Altering one probe
failed verification in each copy and restoring it passed. All 302
original files retained their checksums.

The linked copies reproduced all four rankings exactly. Across 64
cases, JEPA had higher mean error on 48 ordinary cases and 40 sharp
cases. Only two ordinary and zero sharp cases had higher error at
every seed. These outcomes combine both readouts and commanded
futures. This replay adds no independent fits or evidence for the
cause of the cohort difference. History attachment is experimental.
The supported export path is `products --with-lineage`.
