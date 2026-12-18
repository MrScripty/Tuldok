# Findings

All reproduced findings have regression tests. See the ledger for the repairs and reruns.

* D1–3 (high, builds). A filename diff misses changed linked code, redirected roots and
  archive substitutions. Compare delivered inputs and prove agreement with clean builds.
* D4–6 (high, snapshot). Private attributes and refs affect deliveries. A hard-linked edit
  can poison a rebuild. Isolate archives and recover original bytes in a disposable store.
* D7 (high, sharing). Empty required directories survive review. Exercise both bundle modes
  through rejection, repair and independent execution.
* C/D (high, execution and presentation). Sweep and serving paths can rely on current flags
  without checking the producing inputs. Exercise stale and intact trials, models and results.
* F (recovery). Scratch comparisons were refused as intended but the workspace
  requested them before showing recovery. Use the same reason on the results
  page and skip both statistical requests until the rebuild completes.

At b1974e54 an independent review exposed five additional failures. The
four boundary assertions, 16 entry-point subtests and clock-seeded build
all failed in a private database or local Git fixture. Four broken versioned
recipients failed to run. All four repaired controls ran. See G through J
in the plan and ledger.
