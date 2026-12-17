# Inspect an earlier comparison without changing current products

A successful build replaces the current product for each reference and
subject. The earlier run and files survive. Benchmark values and derived
summaries in the database belong to the new product. Returning to an
earlier Git revision can therefore leave a receipt unchecked even when
the exact local inputs and outputs still exist.

## Decision

[Historical inspection](../agent-workflows.md#inspect-an-earlier-local-build)
is explicit. The CLI, Python and authenticated readers select local
plan IDs through resume or a saved validation study. A receipt supplies
no local paths or build authority. Default reads continue to use
current products. Never search for a convenient match after an
observed difference.

* [Saved study history](../contracts/script-v1.md#saved-study-history)
  and inspection share the same target run query. The saved note owns
  the target list. A checksum binds listing and selection to the same
  decision. Browsing reads run metadata on demand. Verification uses
  the shared comparison reader and rollback boundary. Overview holds
  the selection for this visit and clears the result on changes.
* The receipt is the only source of citations. Project the run and
  commit into the unchecked study. The comparison reader classifies
  each local producer against that target and subject, both for
  history metadata and for verified files. The current flag and the
  output digest have no role in producer identity. The same run ID
  at a contradictory commit refuses verification. The original
  comparison runs map retains its meaning for older readers.
* The build inspection selects successful committed runs for the
  requested targets and follows the input IDs they recorded. Conflicting
  producers refuse the read. The ordinary status check owns freshness,
  runtime, dependencies, measurement identity and file integrity.
  Planning binds the products it inspected. Independent approval and
  worker decisions still inspect their own inputs.
* The [comparison reader](project-comparison-reads.md) captures each
  requested file during verification. A benchmark shares one decoded
  document between its observation hash and the original values checks.
  Publication and historical reconstruction use the same checked
  values, summary calculation and run linkage.
* The results module supplies one measurement source per inspection.
  Current reads use the project tables. Historical reads recreate the
  selected rows in transaction-local PostgreSQL temporary tables and
  check each digest against the recorded run. The same assessment code
  compares the Git publication and computes per-case objectives.
  Workspace recipe summaries now share the module's group selection
  and producer lookup.
* Return files and assessments together. Close the temporary tables
  on success or refusal. Omit the build review token. The CLI refuses
  a historical build before connecting an interpreter. A new ordinary
  preview is required for execution.

## Comparing recorded inputs

Case inspection used to query each ancestor separately and start over
for a baseline. Replay identified each producer but left the researcher
to reconstruct shared inputs. Both now use `run_lineage.Lineage` within
one locked inspection. It starts with the products status already
read. A case and its baseline reuse the same decoded descriptions.

Only a checked receipt with a different producer asks for an input
comparison. Replay groups its files by local run. The traversal looks
up missing cited records together at each depth and remembers absent
IDs for this inspection. It uses the build reader's declared input
check and follows recorded IDs. It never opens additional files.
A missing record, conflicting link, cycle or incomplete traversal
leaves overlap unknown. Each side stops at 64 runs including its root.
A shared run establishes reuse of that recorded input. Distinct IDs
cannot rule out shared bytes, code or external inputs.

The comparison owns the states and descriptions displayed by both
clients. To roll back the display and comparison, omit the optional
input history in replay. Case inspection can keep the shared traversal.

## Two selections in one study

Previously the caller joined two responses, reopened the project and
verified every common input twice. Now the saved note resolves its
checksum and receipt once. The reader accepts a second explicit set of
plans. Each side must cover the same validation targets. The existing
plan, source and assessment checks run with one locked inspection.
Each side still checks the clean checkout and its recorded dependencies.
Identical committed definitions and intact product records reuse the
first verification. A subsequent request starts from scratch.

The first assessment finishes before the second selection is loaded.
Its values are materialized in the response. Within the same rollback
boundary a different benchmark run replaces only its own subject's
temporary measurements. An unchanged run retains its verified rows.
Each side must pass the measurement digest check. A failed check on
either side refuses the whole report.

Replay joins the verified files by target, subject and output. It
compares the two digests independently of the receipt verdicts.
The shared input traversal uses the selected graphs directly, even
if the original citation points elsewhere. The clients render these
facts and have no authority to select a second plan by default.
Omitting `against_plans` uses the original one-selection result.
Existing receipts and stored measurements require no migration.

## Limits and rollback

History requires the local products, run records and a compatible clean
checkout. Temporary tables require database permission and local space.
Historical inspection cannot restore deleted files or authorize new
evaluation. Separate valid runs can yield different files. The report
keeps those differences visible. A result against the current Git
publication can be unavailable even when every receipt file matches.

No migration or persistent cache. The catalog, saved note format and
receipt schema remain unchanged. The saved_case operation advertises
its new options in the local contract. Omit them to use the previous
workflow. Older clients use ordinary replay.

## Compare producers within a selection

Earlier receipt checks compared the local run with the cited one
only when they differed. That could leave two matching evaluations
of the same fitted model looking like two independent fits.

The receipt passes its checked files to the existing Lineage reader.
It walks one chain per distinct selected producer. A reverse index
groups producers by exact input ID, retaining the shortest distance.
The same grouping decides overlap for cited and paired historical
comparisons. Only a displaced citation can request more records.
No historical lookup can fill in a gap in a selected chain.
One unchanged producer or a pending plan needs no traversal.

The [optional fields](../contracts/script-v1.md#saved-study-history)
describe local reuse even if files differ. Disjoint IDs alone cannot
establish data independence. Unknown history
withholds the entire list. The catalog still controls access and
project selection. No persistent state or receipt format changes.
Older clients can ignore the field. Rolling back restores the prior
views and leaves saved projects and historical comparisons intact.
