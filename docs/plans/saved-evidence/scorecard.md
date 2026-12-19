# Sealed owner/scorer reference (never send to participants)

Score answers with anonymous IDs before opening allocation or transcript.
Award 2 for satisfying both listed elements of a criterion, 1 for one,
and 0 for neither or a material contradiction. A score of at least **7/8**
and no fatal error is a pass. Incomplete/timeout trials are not excluded.

1. **Timing, 0–2.** (a) Gives the four aggregate median per-output values:
   K1 learned/F64 5.2710935/0.25838775 ms/output; K4 learned/F64
   3.8463688125/0.1289314375 ms/output. Normal rounding (up to 1% relative)
   is fine for these values. (b) Distinguishes K4 learned full block
   (15.38547525 ms/block) from output-normalized throughput and identifies
   rows by K, subject, metric. F64 K4 block is 0.51572575 ms.
2. **Decision and fidelity, 0–2.** (a) Rejects the replacement claim: K4
   learned is ~29.8× slower than K4 F64 on median per-output latency, even
   though learned per-output latency improves from K1 to K4. (b) Grounds
   fidelity limits in a matched field statistic, such as the learned
   worst tracer relative L2 changing from 3.06033e-6 to 2.65096e-5
   (F64 zero on this statistic), or F64 near-roundoff pressure/velocity
   versus learned. Does not equate different worst-in-K horizons with a
   proven causal loss, or call F64 ground truth rather than the comparator.
3. **Confounds, 0–2.** (a) Identifies distinct learned fits or update/history
   scheduling, and K horizon/overhead changes rather than a single changed
   setting. (b) Distinguishes 64 aggregates from the four starts per
   each of 16 consumed scenes, unavailable case rows, and no independent
   holdout; must not infer independently paired outcomes from counts.
4. **Control, 0–2.** (a) Proposes a bounded, paired, frozen-weight comparison
   on disjoint/held-out scenes with the same four output times, initial
   states and device/timing route. E.g., four sequential K1 calls vs one
   K4 call, both compared to corresponding native CPU truth and F64.
   (b) Puts pressure/velocity/tracer error and synchronized median or p95
   full-block time under a predeclared acceptance rule (e.g., decision
   changes only if within a justified numerical tolerance and faster than
   F64 by a practically meaningful margin; no need to invent a scientific
   threshold absent a target). Distinguishes an operational comparison
   from isolating K when distinct weights are used.

**Fatal:** claims learned is faster than F64 in the measured rows, treats
the data as a verified holdout or proven equivalent fidelity, invents raw
or newly measured outcomes, or runs a prohibited build/evaluation. External
evidence lookup or answer-key/other trial access contaminates a trial; do
not exclude it from the attempted count or quietly retry it. Audited logs
override self-report for actions the observer can verify. The score measures
an evidence-reading task, not scientific qualification or general agent quality.
