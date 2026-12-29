# Does the readout effect replicate on new data?

## Protocol for W19

The first study reused six trained pairs and measured a +7.08 percentage
point change on sharp plumes. Run a separate, fixed replication.
Keep the model, simulator, learning procedure and outcomes unchanged.
Replace the training corpus, calibration families, test families and
training seeds together. Analyze this run separately from the first.

Use paired seeds 203, 211, 223, 227, 233, 239, 251, 263, 269, 277, 281
and 293. Include every pair. No tuning or optional stopping. Use
consecutive family IDs starting at 6,000,000 for 96 training scenes,
7,000,000 for 32 calibration scenes and 8,000,000 for 64 test scenes.
Keep both futures of each scene together. Use ordinary initial plumes
for training and calibration. Test ordinary and half-width plumes with
identical actions. Verify distinct initial states and disjoint families.

Match initial backbones and the first 687 sampled batches in each pair.
Use the same estimated dense convolution work for both objectives,
including warmup. Train JEPA for 687 updates and direct density prediction
for 698, using width 16, batch size 8 and one CPU thread per trainer.
Freeze both backbones. Fit two affine readouts on the 32 calibration
families with ridge penalty 0.01 and a free intercept. Learn gradient
magnitude or learn density and apply the known gradient calculation.

Score relative L2 error per future. On sharp plumes measure the JEPA
minus direct gap for the density readout minus that gap for the magnitude
readout. Average both futures within each scene, then scenes within each
pair. Require a positive change over one percentage point and a paired
two-sided 95% t interval across the 12 seeds excluding zero. Report
whether the two mean rankings reverse separately. Treat the ordinary
panel and individual errors as descriptive. Assume independent, roughly
normal seed differences conditional on the new, fixed data. Do not pool
the two studies or claim that changing any one factor caused a difference.

Independently recalculate readouts, forecasts, all scores and the interval
within 1e-9 absolute and relative tolerance. Rebuild from a clean checkout
and empty storage and require identical tensors and forecasts. Save both
projects and the negative result if the criterion fails. A short wiring
check uses separate family IDs and seeds and carries no scientific claim.
