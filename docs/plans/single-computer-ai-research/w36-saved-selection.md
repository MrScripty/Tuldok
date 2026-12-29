# W36 · Reuse selected saved outputs offline

W35 needs 60 frozen networks. The existing three saved projects contain
220 products per build, including unrelated evaluation arrays and
training datasets. Measure full copies against extracting just those
60 recipe outputs from the same verified exports. Keep every selected
byte, tree digest, run identity and origin flag. The resulting folder
must pass ordinary offline verification and reproduce the same W35
observations and weights with no project database or retraining.

Offer explicit reference or run selectors and an all-recipes shortcut
through the CLI and v1. Reuse the current manifest and copying rules.
Reject empty or ambiguous requests, overwrites, writes into the source,
changed metadata during copy and corrupt selected outputs. Avoid reading
unselected payloads and clearly limit verification claims to copied
products. Verify failures leave no newly usable manifest. Test hidden
files, empty directories, links, clean and partial copies. Compare bytes
and elapsed time locally. No time threshold or cold-cache claim.

## Evidence on December 28, 2026

72 tests passed across selection, saved products, offline indexes and
comparisons, CLI and v1 on an isolated local PostgreSQL cluster.
The copy itself runs offline. Each of six exports was verified before
timing. The baseline used Python shutil.copytree followed by full
verification. The recipe operation included copying and verification.
We alternated order between the original and replay cohorts, timing
one warm pass per method with Python 3.12.3 on the same disk.

| Three cohorts | All 220 products | 60 recipe products |
| --- | ---: | ---: |
| Original | 617,293,430 bytes in 0.475 s | 6,375,593 bytes in 0.041 s |
| Replay | 617,293,374 bytes in 0.479 s | 6,375,537 bytes in 0.042 s |

Count logical file bytes, including inventories. The alternative
omits unrelated runs, so this measures the task of preparing the
models for analysis. It cannot replace a full backup. Reverification
matched every selected product record. Running the W35 probes again
from the original subsets reproduced all 240 coefficient vectors
and 184,320 observations exactly. The command-response analysis also
matched across the independently trained subsets. No training ran.
