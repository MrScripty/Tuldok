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
