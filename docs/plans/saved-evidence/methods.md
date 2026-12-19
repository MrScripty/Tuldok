# Measurement context (both routes)

Source: Rheon Surrogate Lab, commit `113ad75b13d2742e0b615acfaf82b028fc16c5b8`.
This neutral extract records method, not the author interpretation. Rows
are the original committed summaries in the two `results/` CSVs; their
benchmark definitions and the two learned subjects' recipe declarations
are separate files available in the packet.

- GPU: NVIDIA GeForce RTX 5090 Laptop GPU. The harness predicted from complete
  native CPU input and compared each output with the independently owned
  native CPU reference output. For each case, two fresh processes supplied
  20 primary wall samples total; setup, warmup and forward-validation hooks
  were excluded. Reported medians are medians of per-case medians.
- One physical output advances 1/60 second. An entire block advances 1/60
  second in K1 or 4/60 seconds in K4. F64 executes a sequential N1 advance per
  output; its K-pass timing includes amortized transfer/graph overhead.
- The source describes both panels as the same 64 cases: 16 consumed fitting
  scenes at starts 0, 24, 64 and 120; four grid shapes, two cell densities.
  These are fitting scenes, not independent validation scenes. The public
  project includes ungrouped aggregates, not the original case rows or
  timing samples. It does not contain the original evaluator runs/products.
- Learned K1 and K4 are distinct fitted checkpoints. Their fit cards record
  20,000 CUDA optimizer updates for K1 and 5,000 for K4, with different
  block/history schedules. The declarations alone are not proof of matched
  actual training compute, identical settings or which variable caused a
  change. Neither operation reruns the earlier measurement.
- The CSV `max` is the largest retained per-case statistic, not the median
  across cases. For relative L2 metrics, the measurement is the worst over
  outputs within each case's own K-output block. Therefore K1 versus K4
  compares different opportunities for an error, even on the same starts.

Source method sections: `projects/surrogate-lab/notes/fits/full-ai-temporal-b1-fixed-viscosity-train--718037c1d106335e.md`
and `projects/surrogate-lab/notes/fits/full-ai-temporal-b4-fixed-viscosity-train--c46a165da290edc5.md`.
The full cards contain author conclusions and are not supplied in a blind run.
