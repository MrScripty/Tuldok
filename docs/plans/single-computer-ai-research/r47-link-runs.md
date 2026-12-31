# R47 · Can a recipient recover recorded input links from an older export?

## Decision before implementation

The [B72 experiment](https://github.com/MrScripty/Tuldok/pull/643)
needed a private script for two historical exports. The original
procedure could accept missing edges in a run log. A recovery command
should validate the named inputs and benchmark subjects against each
producer's own Git definition before writing a new copy.

Use only trusted exports and logs. Match every saved product by exact
ID, reference, subject, successful committed state and revision.
Allow other attempts in the same history. Refuse duplicate IDs, missing
sources, mismatched definitions, changed metadata and altered output
bytes. Publish only the verified trees and links, keeping command lines,
local directories and unrelated records private. Return digests of the
source inventory, history and published inventory. Keep originals intact.

Test in isolation without a database. Repeat on the retained JEPA study
and replay from B72 and compare every output and both inventory digests.
Try swapped logs. Exercise all available older JEPA copies with adjacent
histories and bundles in disposable storage. Count refusals and record
the reason for each. Recheck the originals. This cannot authenticate
the source, infer missing runs, restore omitted state or show what code
actually executed.

## Results on 30 December 2026

At 637b0ff0, the [recovery command](../../contracts/project-folder.md#recover-recorded-links-for-an-older-export)
matched the live v2 export byte for byte on a new fixture after database
access was disabled. In the two W19 archives it recovered both B72
inventory digests exactly. Each trace covered 49 trees. Swapping histories
refused both copies before publication. Both traces refused incorrect
inventory digests.

We checked every immediate `jepa-*/*/outputs/products.json` in the
retained collection with v1 format and adjacent project.bundle and
runs.json. We copied one archive at a time. Git supplied historical
documents without checking out the working tree. Two passes agreed
on the 41 recoveries and ten refusals. The second pass also checked
named outputs against their producers and gave more specific errors.

| Available history | Exports | Products | Outcome |
| --- | ---: | ---: | --- |
| Full committed runs | 41 | 2,481 | Matched 4,864 input links and 7,565 output files |
| Affine, grouping and objective studies | 7 | 211 | Logs lacked both scratch flags and inputs |
| Transfer studies | 3 | 147 | Logs had input records but lacked scratch flags. Each included 12 adopted products |

In the successful copies the exact run IDs excluded 241 other records.
Source files, inventories, Git bundles and logs retained their hashes
on success and refusal. These counts include quick runs and replays.
The temporary copies were removed after validation. This does not
change the desktop library or add resumable checkpoints.

Across 80 readable lists named runs.json under the retained research
directory (up to 16 MiB each), the only additional match with inputs
for these 358 products repeated the same shortened transfer list.
None of the four project IDs appeared in the earlier set of
[58 backup receipts](r31-library-recovery.md). Other records may exist
elsewhere. Require the original evidence before attributing a fit.
A subsequent study using an adopted model should record the exact
source on adoption and preserve the source project alongside it.

### Repeat on the private collection

Use CPython 3.12 with Tuldok dependencies, Git and a fresh private
output path. The largest original output directory held about 604 MB.
The audit checks every output file against the original and runs the
tree verifier on the published inventory. The script returns 1 if
any copy was refused. Review each reason. Keep the log private.

```sh
umask 077
PYTHONPATH="$PWD" CUDA_VISIBLE_DEVICES='' \
  systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 \
  nice -n 10 taskset -c 4,6 python3.12 \
  docs/plans/single-computer-ai-research/r47_replay.py "$COLLECTION" >"$NEW_LOG"
PYTHONPATH="$PWD:$PWD/tests" python3.12 -m unittest test_tuldok_link_saved_runs
```

With a disposable PostgreSQL test database configured, run
`test_tuldok_project_saved_products.SaveFromProject.test_recovered_links_match_live_export_after_store_becomes_unavailable`
for the live comparison.
