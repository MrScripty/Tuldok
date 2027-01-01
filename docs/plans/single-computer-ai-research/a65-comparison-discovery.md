# A65 · Can an offline reader find the right comparison?

On 30 December 2026 the interface review flagged three missing Python
descriptors. At 00bbee81, checking every public `compare_saved_*`
signature against `v1.capabilities()["offline_evidence"]` exposed five
omissions. Product comparison was missing too. Saved weight scans
already had a separate summary, which remains available.

The [catalog](../../contracts/script-v1.md#choose-a-saved-comparison)
now covers all ten readers on this revision. It adds 5,114 bytes to
compact UTF-8 JSON for Python capabilities (106,289 to 111,403).
The offline section grows from 8,676 to 13,790 bytes. Existing entries
and managed operations compare equal. No MCP tools were added.

## Check against research data

With CUDA hidden and no database URL, validate JSON arguments against
the discovered schema, resolve the advertised Python function and check
its result format and keys. Pass the original and rebuilt exports
separately. Treat rebuilds as reproducibility checks.

* For [steering](https://github.com/MrScripty/Tuldok/pull/656), compare
  the timing benchmark's zero outcome across clock, constant and shuffle.
  Every matched difference and run identity agreed with the multi-outcome
  report. Clock beat constant on 16 of 32 seeds and lost on 16. For seed
  201, recomputing constant minus clock from 512 paired starts gave
  +0.0118688874 on average and +0.0563792214 at the worst case. Single
  and multi-metric rankings selected the same worst case.
* Repeat the [JEPA teacher switch](w67-switch-scores.md). The original
  sharp-field report matched in full. The rebuild matched the anchor gap
  (−0.04589094), every switch effect, means, omissions and majority check.
* Compare the retained decoder exports before and after evaluation
  recovery. Three runs were shared and no product changed. Exact
  and NumPy scans covered all 50,563,072 stored values in the model
  file. Bytes matched and the difference norm was zero. These were
  the same saved weights, so this cannot establish independent training.

## Prevent regressions

The offline tests compare required and optional arguments to Python
signatures, exercise valid and invalid schemas and check returned keys
for each new format. The [MCP handoff](a33-handoff-regression.md) now
requires the current server to return all typed findings on both routes.
The older response fixture remains in `test_study_findings`. Both live
routes cited the correct producers, reported two missed objectives and
refused a stale selection. These tests cannot establish whether an
unfamiliar researcher can interpret the evidence.

Local evidence is in `comparison-discovery-2026-12-30` under Tuldok
Research, including the verification script, logs and checksum inventory.
